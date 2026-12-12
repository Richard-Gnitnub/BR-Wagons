#!/usr/bin/env python3
"""Verify the delivered STEP and saved FCStd presentation properties.

Run from this pack with: QT_QPA_PLATFORM=offscreen /usr/bin/python3 verify_export_views.py
The native GUI state is read, not saved. This is not an OpenGL visual inspection.
"""
import argparse,hashlib,json,math,os,re,sys,time,zipfile
from pathlib import Path
import xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parent
ap=argparse.ArgumentParser();ap.add_argument('--root',type=Path,default=ROOT);args=ap.parse_args();ROOT=args.root.resolve()
for path in ['/usr/lib/freecad/lib','/usr/lib/freecad/Mod','/usr/lib/freecad/Mod/Part','/usr/lib/freecad-python3/lib']:
    if os.path.isdir(path) and path not in sys.path:sys.path.append(path)
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import FreeCAD as A,Part
manifest=json.loads((ROOT/'build_manifest.json').read_text());scene=json.loads((ROOT/'render_scene.json').read_text())
colours={x['name']:x['color'] for x in scene};names=manifest['printed_parts']+manifest['reference_parts']
report={'model':manifest['model'],'freecad_version':A.Version(),'occt':Part.OCC_VERSION,'checks':[],
        'limitations':['FreeCAD OpenGL visual inspection NOT RUN; display properties and camera persistence are inspected as saved data.',
                       'STEP preserves boundary geometry only; it does not carry the native construction history.']}
started=time.time();sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()

def check(name,passed,**data):
    report['checks'].append({'check':name,'status':'PASS' if passed else 'FAIL',**data});print(('PASS ' if passed else 'FAIL ')+name,flush=True)

def bounds(sh):return [getattr(sh.BoundBox,k) for k in ['XMin','XMax','YMin','YMax','ZMin','ZMax']]

# Match STEP solids geometrically to manifest entries; never assume export order.
step=ROOT/(manifest['model']+'.step');step_hash=sha(step);shape=Part.read(str(step));solids=list(shape.Solids)
remaining=set(range(len(solids)));matched=[];ambiguities=[]
bound_tol=0.0001
for part in manifest['parts']:
    expected=part['assembly_bounds_mm']
    candidates=[i for i in remaining if max(abs(a-b) for a,b in zip(bounds(solids[i]),expected))<=bound_tol]
    if len(candidates)!=1:
        ambiguities.append({'part':part['name'],'candidate_solid_indices':candidates});continue
    i=candidates[0];remaining.remove(i);solid=solids[i];actual=bounds(solid)
    volume_error=abs(solid.Volume-part['volume_mm3']);volume_tol=max(0.00001,abs(part['volume_mm3'])*1e-7)
    size=[solid.BoundBox.XLength,solid.BoundBox.YLength,solid.BoundBox.ZLength]
    bound_error=max(abs(a-b) for a,b in zip(actual,expected));size_error=max(abs(a-b) for a,b in zip(size,part['size_mm']))
    valid=solid.isValid()
    matched.append({'part':part['name'],'matched_step_solid_index':i,'valid':valid,'volume_mm3':solid.Volume,
                    'volume_error_mm3':volume_error,'volume_tolerance_mm3':volume_tol,'bounds_mm':actual,'size_mm':size,
                    'maximum_bound_error_mm':bound_error,'maximum_size_error_mm':size_error,
                    'status':'PASS' if valid and volume_error<=volume_tol and bound_error<=bound_tol and size_error<=2*bound_tol else 'FAIL'})
check('Delivered STEP readback',len(solids)==len(manifest['parts'])==23 and not remaining and not ambiguities and all(x['status']=='PASS' for x in matched),
      file=step.name,sha256=step_hash,solid_count=len(solids),expected_solids=23,parts=matched,
      matching_method='Unique assembled bounding box match within 0.0001 mm, followed by validity, volume and size checks; original solid ordering is ignored.',
      unmatched_solid_indices=sorted(remaining),ambiguous_matches=ambiguities)

import FreeCADGui as G
G.showMainWindow()
for suffix,is_exploded,direction in [('',False,(105,-230,145)),('_Exploded',True,(110,-235,180))]:
    file=ROOT/(manifest['model']+suffix+'.FCStd');before_hash=sha(file);d=A.openDocument(str(file))
    # Inspect the exact saved XML camera, not an animated live GUI transition.
    with zipfile.ZipFile(file) as archive:
        gui=ET.fromstring(archive.read('GuiDocument.xml'))
        camera_text=gui.find('Camera').attrib['settings']
    def vec_field(name):return [float(v) for v in re.search(r'\b'+name+r'\s+([^\n]+)',camera_text).group(1).split()]
    orientation=vec_field('orientation');rotation=A.Rotation(A.Vector(*orientation[:3]),math.degrees(orientation[3]))
    back=rotation.multVec(A.Vector(0,0,1));wanted=A.Vector(*direction);wanted.normalize()
    angle=math.degrees(back.getAngle(wanted));height=vec_field('height')[0];near=vec_field('nearDistance')[0];far=vec_field('farDistance')[0]
    focal=vec_field('focalDistance')[0];position=vec_field('position')
    expected_group={'AssembledView':not is_exploded,'ExplodedView':is_exploded,'ComponentDefinitions':False,'BoughtPartDefinitions':False,'TrialCoupons':False}
    group_state={n:bool(d.getObject(n).ViewObject.Visibility) for n in expected_group}
    issues=[];settings=[]
    for n in names:
        source=d.getObject(n);v=source.ViewObject
        actual_colour=list(v.ShapeColor)[:3]
        expected_colour=[round(float(c)*255)/255 for c in colours[n]]
        source_state={'name':n,'visibility':bool(v.Visibility),'deviation_percent':float(v.Deviation),
                      'angular_deflection_degrees':float(v.AngularDeflection),'display_mode':str(v.DisplayMode),
                      'colour':actual_colour,'expected_colour_after_8bit_storage':expected_colour,'line_width':float(v.LineWidth)}
        settings.append(source_state)
        if source_state['visibility'] or abs(source_state['deviation_percent']-0.01)>1e-9 or abs(source_state['angular_deflection_degrees']-2)>1e-9:
            issues.append({'object':n,'issue':'Incorrect source visibility/tessellation'})
        if source_state['display_mode']!='Flat Lines' or max(abs(a-b) for a,b in zip(actual_colour,expected_colour))>1e-6:
            issues.append({'object':n,'issue':'Incorrect source colour/display mode'})
        for prefix,wanted_visible in [('Assembled_',not is_exploded),('Exploded_',is_exploded)]:
            link=d.getObject(prefix+n);lv=link.ViewObject
            if bool(lv.Visibility)!=wanted_visible or bool(lv.OverrideMaterial):issues.append({'object':prefix+n,'issue':'Incorrect link visibility/material override'})
    active_prefix='Exploded_' if is_exploded else 'Assembled_'
    expected_visible={active_prefix+n for n in names}|{'ExplodedView' if is_exploded else 'AssembledView'}
    visible={o.Name for o in d.Objects if o.ViewObject and bool(o.ViewObject.Visibility)}
    unexpected=sorted(visible-expected_visible);missing=sorted(expected_visible-visible)
    camera_ok='OrthographicCamera' in camera_text and angle<0.001 and height>0 and focal>0 and far>near>=0 and all(math.isfinite(v) for v in position+orientation)
    check('Saved native presentation '+('exploded' if is_exploded else 'assembled'),camera_ok and not issues and not unexpected and not missing and group_state==expected_group,
          file=file.name,sha256=before_hash,source_count=len(names),visible_link_count=sum(n.startswith(active_prefix) for n in visible),
          groups=group_state,display_settings=settings,issues=issues,unexpected_visible_objects=unexpected,missing_visible_objects=missing,
          camera={'type':'OrthographicCamera','saved_position_mm':position,'saved_orientation_axis_angle_radians':orientation,
                  'saved_back_direction':list(back),'expected_back_direction':list(wanted),'angular_error_degrees':angle,
                  'height_mm':height,'near_distance_mm':near,'far_distance_mm':far,'focal_distance_mm':focal,
                  'scope':'Saved numeric camera settings; no OpenGL image inspected.'})
    A.closeDocument(d.Name)
    check('Read-only property inspection '+file.name,sha(file)==before_hash)
G.getMainWindow().hide()
check('STEP file unchanged after readback',sha(step)==step_hash)
report['overall_status']='PASS' if all(x['status']=='PASS' for x in report['checks']) else 'FAIL'
report['elapsed_seconds']=round(time.time()-started,3)
json_path=ROOT/'export_view_verification.json';json_path.write_text(json.dumps(report,indent=2))
lines=['SEAHORSE R01 — STEP AND SAVED PRESENTATION VERIFICATION',
       'Overall: '+report['overall_status'],
       'STEP: '+str(len(solids))+' solids read back and matched by geometry, independent of ordering.',
       'Master and companion: saved visibility, source colour, display mode, 0.01% deviation, 2-degree angular deflection and camera directions inspected.',
       'FreeCAD OpenGL visual inspection: NOT RUN. These are numeric persisted-state checks.',
       '']+[x['status']+': '+x['check'] for x in report['checks']]
(ROOT/'export_view_verification.txt').write_text('\n'.join(lines)+'\n',encoding='utf-8')
print('EXPORT_VIEW_VERIFICATION_COMPLETE',report['overall_status'],json_path,flush=True)
