#!/usr/bin/env python3
"""Targeted verification of the new OTA conversion, native edits and STEP.

Run after the linked presentation is saved. Inherited bearing fits and running
trials are deliberately outside this check. CAD mutations use a private copy.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import shutil
import sys
import zipfile
import xml.etree.ElementTree as ET
for p in ('/usr/lib/freecad-python3/lib', '/usr/lib/freecad/Mod'):
    if p not in sys.path: sys.path.append(p)
import FreeCAD as App
import Part
from geometry_checks import (solid_record, native_errors, intersection_audit,
                             deck_hardware_audit, parameter, digest, log)

ROOT = Path(__file__).resolve().parent
M = json.loads((ROOT / 'build_manifest.json').read_text())
SOURCE = ROOT / (M['document'] + '.FCStd')
REPORT = {'subject': 'OTA112380 T01', 'physical_print': 'NOT RUN',
          'bearing_fit': 'NOT RUN — inherited interfaces; not the task scope',
          'track_running': 'NOT RUN', 'slicing': 'NOT RUN — no slicer installed',
          'mesh_error_bound_measured': 'NOT RUN — recorded deflections are requested mesher settings'}


def save():
    (ROOT / 'verification_ota_t01.json').write_text(json.dumps(REPORT, indent=2))


def dimensions(doc):
    rows = []
    def check(label, observed, expected, tolerance=1e-5):
        rows.append({'name':label,'observed_mm':observed,'expected_mm':expected,
                     'error_mm':observed-expected,'pass':abs(observed-expected)<=tolerance})
    frame = doc.getObject('MainFrame').Shape.BoundBox
    check('Native main-frame length',frame.XLength,10450/76.2)
    wheel_centres = [doc.getObject('WheelsetReference'+t).Shape.BoundBox.Center.x for t in 'AB']
    check('Actual wheelset centre spacing',wheel_centres[1]-wheel_centres[0],6320/76.2)
    floor = doc.getObject(M['floor_part']).Shape.BoundBox
    check('Finished OTA timber floor height',floor.ZMax,1288/76.2)
    check('Retained recessed deck top',frame.ZMax,1288/76.2-parameter(doc,'FloorInsertThickness'))
    for name in M['end_parts']:
        shape = doc.getObject(name).Shape
        check(name+' total height above rail',shape.BoundBox.ZMax,3658/76.2)
        upper = [v.Point for v in shape.Vertexes if v.Point.z > 29.0]
        check(name+' upper end maximum width',max(p.y for p in upper)-min(p.y for p in upper),2435/76.2)
        top = [p for p in upper if abs(p.z-shape.BoundBox.ZMax)<1e-6]
        check(name+' flat top width',max(p.y for p in top)-min(p.y for p in top),1524/76.2)
    for side in ('Left','Right'):
        stakes = sorted([doc.getObject(n).Shape.BoundBox.Center.x for n in M['stake_parts'] if side in n])
        if len(stakes)!=9: raise ValueError('Expected nine stakes on '+side)
        for i,(actual,prototype) in enumerate(zip(stakes,[-4550,-3550,-1850,-850,0,850,1850,3550,4550]),1):
            check('%s stake %d X station'%(side,i),actual,prototype/76.2)
    furniture = [doc.getObject(n).Shape.BoundBox for n in M['side_furniture_parts']]
    check('Width across OTA side furniture',max(b.YMax for b in furniture)-min(b.YMin for b in furniture),2621/76.2)
    buffers = [doc.getObject(n).Shape.BoundBox for n in M['buffer_parts']]
    if buffers:
        check('Actual length over buffer faces',max(b.XMax for b in buffers)-min(b.XMin for b in buffers),11490/76.2)
        for name in M['buffer_parts']:
            bb=doc.getObject(name).Shape.BoundBox
            check(name+' vertical centre',bb.Center.z,1060/76.2)
            check(name+' lateral centre',abs(bb.Center.y),1714/2/76.2)
            check(name+' head diameter',bb.ZLength,457/76.2)
    return {'checks':rows,'pass':all(r['pass'] for r in rows)}


def native_edits():
    work=ROOT/'verification_work'; work.mkdir(exist_ok=True)
    path=work/'OTA_Native_Edit_Trial.FCStd'
    shutil.copy2(SOURCE,path)
    doc=App.openDocument(str(path)); doc.recompute()
    rows=M['parameter_rows']; results=[]
    baseline={n:doc.getObject(n).Shape.Volume for n in M['printed_parts']}
    try:
        for alias,new_text,kind in [('PrototypeOTAEndTop','3734.2 mm','height'),
                                    ('OTAEndWallThickness','0.7 mm','thickness')]:
            cell='B'+str(rows[alias]); old=doc.Parameters.getContents(cell)
            before={n:doc.getObject(n).Shape.BoundBox for n in M['end_parts']}
            doc.Parameters.set(cell,new_text); doc.recompute()
            evidence=[]
            for name in M['end_parts']:
                obj=doc.getObject(name); bb=obj.Shape.BoundBox
                delta=bb.ZMax-before[name].ZMax if kind=='height' else bb.XLength-before[name].XLength
                expected=1.0 if kind=='height' else 0.1
                link=doc.getObject('Exploded_'+name)
                link_follows=link is not None and abs(link.Shape.Volume-obj.Shape.Volume)<1e-6
                evidence.append({'name':name,'measured_dimension_delta_mm':delta,
                                 'expected_delta_mm':expected,'volume_change_mm3':obj.Shape.Volume-baseline[name],
                                 'valid_single_solid':obj.Shape.isValid() and len(obj.Shape.Solids)==1,
                                 'exploded_link_follows':link_follows,
                                 'pass':abs(delta-expected)<1e-5 and link_follows and obj.Shape.isValid()})
            errors=native_errors(doc)
            doc.Parameters.set(cell,old);doc.recompute()
            restored=max(abs(doc.getObject(n).Shape.Volume-v) for n,v in baseline.items())
            result={'control':alias,'baseline':old,'trial':new_text,'evidence':evidence,
                    'native_errors':errors,'maximum_restored_volume_error_mm3':restored,
                    'pass':all(e['pass'] for e in evidence) and not errors and restored<1e-5}
            results.append(result);log('NATIVE EDIT '+alias+' '+str(result['pass']))
        doc.save()
    finally:
        App.closeDocument(doc.Name)
    reopened=App.openDocument(str(path));reopened.recompute()
    restored=max(abs(reopened.getObject(n).Shape.Volume-v) for n,v in baseline.items())
    errors=native_errors(reopened);App.closeDocument(reopened.Name)
    return {'trials':results,'restored_copy_reopened':True,
            'reopened_maximum_volume_error_mm3':restored,'reopened_errors':errors,
            'pass':all(r['pass'] for r in results) and restored<1e-5 and not errors}


def check_views():
    ns={'manifest':M};exec((ROOT/'presentation_common.py').read_text(),ns)
    names=M['printed_parts']+M['reference_parts']; results=[]
    for suffix in ('','_Exploded'):
        path=ROOT/(M['document']+suffix+'.FCStd');old=digest(path)
        doc=App.openDocument(str(path));doc.recompute()
        checks=[]
        for name in names:
            source=doc.getObject(name);link=doc.getObject('Exploded_'+name)
            offset=ns['exploded_offset'](name)
            a,b=source.Shape.BoundBox,link.Shape.BoundBox
            measured=(b.XMin-a.XMin,b.YMin-a.YMin,b.ZMin-a.ZMin)
            checks.append({'name':name,'linked_object':link.LinkedObject.Name,
                           'offset_error_mm':max(abs(x-y) for x,y in zip(measured,offset)),
                           'volume_error_mm3':link.Shape.Volume-source.Shape.Volume,
                           'pass':link.LinkedObject.Name==name and
                           max(abs(x-y) for x,y in zip(measured,offset))<1e-6 and
                           abs(link.Shape.Volume-source.Shape.Volume)<1e-6})
        display_sources={}
        for name in names:
            provider=doc.getObject(name)
            while provider.TypeId=='App::Link':
                provider=provider.LinkedObject
            display_sources[name]=provider.Name
        baseline_volumes={r['name']:r['volume_mm3'] for r in REPORT.get('printed_solids',[])}
        geometry_volume_errors={n:doc.getObject(n).Shape.Volume-baseline_volumes[n] for n in M['printed_parts'] if n in baseline_volumes}
        dimension_recheck=dimensions(doc)
        errors=native_errors(doc);App.closeDocument(doc.Name)
        with zipfile.ZipFile(path) as z:
            gui=ET.fromstring(z.read('GuiDocument.xml'))
        vis={};settings=[];providers={node.get('name'):node for node in gui.iter('ViewProvider')}
        for name,node in providers.items():
            p=node.find("./Properties/Property[@name='Visibility']/Bool")
            if p is not None:vis[name]=p.get('value').lower()=='true'
        for name in names:
            provider_name=display_sources[name]
            node=providers.get(provider_name)
            values={}
            if node is not None:
                for key in ('Deviation','AngularDeflection'):
                    item=node.find("./Properties/Property[@name='%s']"%key)
                    if item is not None and len(item):values[key]=float(item[0].get('value'))
            settings.append({'name':name,'effective_source_view_provider':provider_name,
                             'inherited_from_linked_source':provider_name!=name,
                             'values':values,'pass':abs(values.get('Deviation',-1)-0.01)<1e-8 and
                             abs(values.get('AngularDeflection',-1)-5.0)<1e-8})
        exp=bool(suffix)
        visible=all(vis.get(n)==(not exp) and vis.get('Exploded_'+n)==exp for n in names)
        result={'file':path.name,'link_count':len(checks),'links':checks,'native_errors':errors,
                'saved_visibility_correct':visible,'display_settings':settings,'source_unchanged':digest(path)==old,
                'printed_volume_errors_from_verified_baseline_mm3':geometry_volume_errors,'dimensions_rechecked':dimension_recheck,
                'pass':all(r['pass'] for r in checks) and not errors and visible and
                       all(s['pass'] for s in settings) and digest(path)==old and dimension_recheck['pass'] and
                       len(geometry_volume_errors)==len(M['printed_parts']) and max(abs(x) for x in geometry_volume_errors.values())<1e-5}
        results.append(result);log('NATIVE VIEWS '+path.name+' '+str(result['pass']))
    return {'documents':results,'pass':all(r['pass'] for r in results)}


def main():
    p=argparse.ArgumentParser();p.add_argument('--baseline-only',action='store_true');args=p.parse_args()
    old=digest(SOURCE);REPORT['source_sha256_before']=old
    doc=App.openDocument(str(SOURCE));doc.recompute()
    REPORT['printed_solids']=[solid_record(doc,n) for n in M['printed_parts']]
    REPORT['native_feature_errors']=native_errors(doc)
    sketches=[o for o in doc.Objects if o.TypeId=='Sketcher::SketchObject']
    REPORT['native_construction']={'total_objects':len(doc.Objects),'sketch_count':len(sketches),'fully_constrained_sketches':sum(bool(o.FullyConstrained) for o in sketches),'unconstrained_sketches':[o.Name for o in sketches if not o.FullyConstrained],'bare_frozen_shape_features':[o.Name for o in doc.Objects if o.TypeId=='Part::Feature'],'external_links':[o.Name for o in doc.Objects if o.TypeId=='App::Link' and getattr(o.LinkedObject,'Document',doc)!=doc]}
    REPORT['dimensions']=dimensions(doc);save();log('DIMENSIONS CHECKED')
    REPORT['part_inventory']={'printed_count':len(M['printed_parts']),
                              'stake_count':len(M['stake_parts']),'winch_count':len(M['winch_features']),
                              'end_count':len(M['end_parts']),
                              'removed_oca_parts_absent':not any(doc.getObject(n) for n in ['BodyDoorLeftA','BodyStanchionLeftA','T04FrameFoldedCleat1Body']),
                              'pass':len(M['stake_parts'])==18 and len(M['winch_features'])==16 and len(M['end_parts'])==2}
    REPORT['intersections']=intersection_audit(doc,M['body_parts'],M['printed_parts'],M['reference_parts'])
    REPORT['changed_deck_interfaces']=deck_hardware_audit(doc);save()
    volumes=sorted(doc.getObject(n).Shape.Volume for n in M['printed_parts'])
    App.closeDocument(doc.Name)
    shape=Part.read(str(ROOT/(M['document']+'.step')))
    step_volumes=sorted(s.Volume for s in shape.Solids)
    error=max(abs(a-b) for a,b in zip(volumes,step_volumes)) if len(volumes)==len(step_volumes) else None
    REPORT['step_reimport']={'valid':shape.isValid(),'solids':len(shape.Solids),'maximum_volume_delta_mm3':error,
                            'pass':shape.isValid() and error is not None and error<1e-4}
    REPORT['baseline_pass']=all(r['pass'] for r in REPORT['printed_solids']) and not REPORT['native_feature_errors'] and all(REPORT[k]['pass'] for k in ['dimensions','part_inventory','intersections','changed_deck_interfaces','step_reimport'])
    save()
    if not args.baseline_only and REPORT['baseline_pass']:
        REPORT['native_edits']=native_edits();save()
        REPORT['views']=check_views();save()
    REPORT['source_unchanged']=digest(SOURCE)==old
    REPORT['PASS']=REPORT['baseline_pass'] and REPORT['source_unchanged'] and (args.baseline_only or (REPORT['native_edits']['pass'] and REPORT['views']['pass']))
    REPORT['baseline_only']=args.baseline_only;save()
    log('OTA VERIFICATION '+str(REPORT['PASS']))
    return 0 if REPORT['PASS'] else 1


if __name__=='__main__':sys.exit(main())
