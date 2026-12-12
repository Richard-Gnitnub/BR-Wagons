#!/usr/bin/env python3
"""Independent native validation for the HAA R02 detail revision.

Use a disposable copy. The R01 and R02 source files are never saved or changed.
Actual geometry probes are declared in a small JSON specification, so this
validator does not depend on the revision builder's implementation functions.

Example:
 /usr/bin/python3 validate_r02.py MODEL.FCStd components.json \
   --baseline R01.FCStd --baseline-manifest R01_components.json \
   --spec r02_validation_spec.json --output validation

Spec keys: baseline_sha256, changed_sources, added_sources, removed_sources,
protected_features, edits. An edit declares alias/new_text and probes:
 {"object":"BrakePivot","measure":"centre_x","delta_factor":1}.
Supported geometric measures: bbox_[xyz]min/max/len, centre_[xyz], volume,
solid_count and face_count. A probe may use mode greater/less instead of a
delta_factor. An edit with mode='explode' checks actual arrangement movement.
Source manifest explode values are factors multiplied by Parameters.ExplodeGap.
"""
import argparse, hashlib, json, shutil, sys, time, traceback
from pathlib import Path
sys.path.append('/usr/lib/freecad-python3/lib')
import FreeCAD as App
import Part

LENGTH_TOL = 1e-5
CLASH_TOL = 1e-5
MASS_REL_TOL = 1e-5  # 0.001%; integration variability, not a clash tolerance.
R01_SHA = '3f1ed822e3ee8f3836adaaee43978d296708a5fa4a5d848c3b251a9ea6f22cdb'

def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def qfloat(value): return float(value.Value if hasattr(value, 'Value') else value)
def xyz(v): return [float(v.x), float(v.y), float(v.z)]
def mass_centre(shape):
    # Some native MultiFuse results use a Compound wrapper around a solid.
    # The generic Compound lacks CenterOfMass in FreeCAD 1.0's Python API.
    solids=shape.Solids
    total=sum(float(s.Volume) for s in solids)
    if total<=0:return None
    return [sum(float(s.Volume)*xyz(s.CenterOfMass)[i] for s in solids)/total for i in range(3)]
def near(a, b, tol=LENGTH_TOL): return abs(a-b) <= tol
def names(path):
    data=json.loads(Path(path).read_text())
    return data['components'] if isinstance(data, dict) else data
def bounds(shape):
    b=shape.optimalBoundingBox()
    return [b.XMin,b.XMax,b.YMin,b.YMax,b.ZMin,b.ZMax]
def shape_hash(shape):
    return hashlib.sha256(shape.exportBrepToString().encode('utf-8')).hexdigest()
def invalids(doc):
    return [{'name':o.Name,'type':o.TypeId,'state':list(o.State),'status':o.getStatusString()}
            for o in doc.Objects if any(x in o.State for x in ('Invalid','Error'))]
def shape_sample(ob):
    if ob is None: return {'missing':True,'valid':False,'solids':0}
    s=ob.Shape
    if s.isNull(): return {'name':ob.Name,'type':ob.TypeId,'null':True,'valid':False,'solids':0,'volume':0.0,'state':list(ob.State)}
    b=s.optimalBoundingBox()
    return {'name':ob.Name,'type':ob.TypeId,'valid':bool(s.isValid()),'null':False,
            'solids':len(s.Solids),'faces':len(s.Faces),'edges':len(s.Edges),
            'volume':float(s.Volume),'area':float(s.Area),'bbox':bounds(s),
            'size':[b.XLength,b.YLength,b.ZLength],'centre':xyz(b.Center),
            'mass_centre':mass_centre(s),'state':list(ob.State)}
def geometry(doc, components):
    rows={c['name']:{**shape_sample(doc.getObject(c['name'])), 'printable':bool(c.get('print',True))} for c in components}
    bad=[n for n,r in rows.items() if not r.get('valid') or r.get('solids') != 1 or any(s in r.get('state',[]) for s in ('Invalid','Error'))]
    errors=invalids(doc)
    return {'status':'PASS' if not bad and not errors else 'FAIL','components':rows,'failed_components':bad,'invalid_features':errors}
def compare_metrics(before, after, selected=None):
    checks=[]
    for name in selected or list(before['components']):
        a=before['components'].get(name,{});b=after['components'].get(name,{})
        dv=b.get('volume',0)-a.get('volume',0)
        db=max([abs(v-w) for v,w in zip(a.get('bbox',[]),b.get('bbox',[]))] or [float('inf')])
        okay=bool(a.get('valid') and b.get('valid') and a.get('solids')==b.get('solids')==1 and db<=LENGTH_TOL and abs(dv)<=max(CLASH_TOL,abs(a.get('volume',0))*MASS_REL_TOL))
        checks.append({'name':name,'volume_delta_mm3':dv,'maximum_bound_delta_mm':db,'pass':okay})
    return {'status':'PASS' if all(x['pass'] for x in checks) else 'FAIL','checks':checks}
def exact_difference(a,b):
    # FreeCAD's element-map wrapper can throw NullShapeException when identical
    # Compound wrappers subtract to nothing. Subtract their constituent solids
    # directly. This is exactly A\B, with each B solid removed successively.
    def subtract(left,right):
        pieces=list(left.Solids);valid=bool(left.isValid() and right.isValid())
        for cutter in right.Solids:
            next_pieces=[]
            for solid in pieces:
                result=solid.cut(cutter)
                valid=valid and (result.isNull() or result.isValid())
                if not result.isNull():next_pieces.extend(result.Solids)
            pieces=next_pieces
            if not pieces:break
        return {'valid':bool(valid),'volume_mm3':sum(float(s.Volume) for s in pieces),
                'solids':len(pieces),'faces':sum(len(s.Faces) for s in pieces),
                'edges':sum(len(s.Edges) for s in pieces)}
    rows={'lost':subtract(a,b),'gained':subtract(b,a),
          'method':'Bidirectional native BRep cuts on constituent solids; empty results retained as zero material'}
    rows['pass']=all(rows[k]['valid'] and abs(rows[k]['volume_mm3'])<=CLASH_TOL for k in ('lost','gained'))
    return rows
def protected_comparison(base_doc, new_doc, object_names):
    checks=[]
    for name in object_names:
        a=base_doc.getObject(name);b=new_doc.getObject(name)
        if a is None or b is None:
            checks.append({'name':name,'pass':False,'error':'Missing protected native object'});continue
        if a.Shape.isNull() or b.Shape.isNull() or not a.Shape.isValid() or not b.Shape.isValid():
            checks.append({'name':name,'pass':False,'error':'Null or invalid protected shape'});continue
        ar=shape_sample(a);br=shape_sample(b)
        delta=float(b.Shape.Volume-a.Shape.Volume)
        bound_error=max(abs(v-w) for v,w in zip(ar['bbox'],br['bbox']))
        same=shape_hash(a.Shape)==shape_hash(b.Shape)
        row={'name':name,'baseline':ar,'revised':br,'reported_volume_delta_mm3':delta,
             'maximum_bound_delta_mm':bound_error,'serialised_brep_identical':same}
        if same:
            row.update(pass_=True,method='Identical serialised native BRep')
        else:
            row['exact_difference']=exact_difference(a.Shape,b.Shape)
            row.update(pass_=row['exact_difference']['pass'] and bound_error<=LENGTH_TOL,
                       method='Bidirectional native BRep difference because serialised representations differ')
        row['pass']=row.pop('pass_');checks.append(row)
    return {'status':'PASS' if all(c['pass'] for c in checks) else 'FAIL','checks':checks}
def links(doc, components):
    gap=qfloat(doc.Parameters.ExplodeGap);checks=[];bad=[]
    for c in components:
        ob=doc.getObject(c['name'])
        if ob is None or ob.Shape.isNull():bad.append(c['name']);continue
        for prefix,parent_name in [('A_','Assembled_View'),('E_','Exploded_View')]:
            name=prefix+c['name'];link=doc.getObject(name);parent=doc.getObject(parent_name)
            if link is None or parent is None:
                checks.append({'name':name,'pass':False,'missing':True});bad.append(name);continue
            off=[0.,0.,0.] if prefix=='A_' else [float(f)*gap for f in c.get('explode',(0,0,0))]
            sb=bounds(ob.Shape);lb=bounds(link.Shape);expected=[sb[j]+off[j//2] for j in range(6)]
            target=getattr(link,'LinkedObject',None)
            targetname=target.Name if target is not None and hasattr(target,'Name') else str(target)
            samevol=near(link.Shape.Volume,ob.Shape.Volume,max(CLASH_TOL,abs(ob.Shape.Volume)*1e-8))
            okay=bool(samevol and all(near(a,b) for a,b in zip(lb,expected)) and all(near(a,b) for a,b in zip(xyz(link.Placement.Base),off)) and targetname==ob.Name and getattr(link,'LinkTransform',False))
            if not okay:bad.append(name)
            par=xyz(parent.Placement.Base)
            checks.append({'name':name,'linked_object':targetname,'link_transform':bool(getattr(link,'LinkTransform',False)),
                           'source_volume':float(ob.Shape.Volume),'link_volume':float(link.Shape.Volume),
                           'link_bbox_in_container':lb,'expected_bbox_in_container':expected,
                           'link_translation':xyz(link.Placement.Base),'expected_translation':off,
                           'parent_translation':par,'rendered_global_bbox':[lb[j]+par[j//2] for j in range(6)],'pass':okay})
    return {'status':'PASS' if not bad else 'FAIL','failures':bad,'links':checks}
def interference(doc, components, out):
    rows=[];clashes=[];not_run=[];numerical=[];physical=0;reference=0
    for i,ca in enumerate(components):
        a=doc.getObject(ca['name'])
        for cb in components[i+1:]:
            b=doc.getObject(cb['name']);pair_kind='physical_vs_physical' if ca.get('print',True) and cb.get('print',True) else 'reference_involving'
            if pair_kind=='physical_vs_physical':physical+=1
            else:reference+=1
            row={'a':ca['name'],'b':cb['name'],'pair_kind':pair_kind}
            if a is None or b is None or a.Shape.isNull() or b.Shape.isNull() or not a.Shape.isValid() or not b.Shape.isValid():
                row.update(status='NOT RUN',reason='Invalid or missing source');not_run.append(row.copy());rows.append(row);continue
            sa,sb=a.Shape,b.Shape;ba,bb=sa.BoundBox,sb.BoundBox
            overlap=[min(ba.XMax,bb.XMax)-max(ba.XMin,bb.XMin),min(ba.YMax,bb.YMax)-max(ba.YMin,bb.YMin),min(ba.ZMax,bb.ZMax)-max(ba.ZMin,bb.ZMin)]
            row['bbox_overlap_lengths_mm']=overlap
            if any(v < -1e-7 for v in overlap):
                row.update(status='PASS',classification='separated_bounding_boxes',common_volume_mm3=0.,method='Axis-aligned enclosures prove separation')
            else:
                try:
                    common=sa.common(sb);volume=float(common.Volume)
                    row.update(common_volume_mm3=volume,common_solids=len(common.Solids),common_faces=len(common.Faces),common_edges=len(common.Edges),method='Open CASCADE exact BRep common')
                    if len(common.Vertexes):row['common_bounds_mm']=bounds(common)
                    if volume>CLASH_TOL:
                        row.update(status='FAIL',classification='positive_volume_interference');clashes.append(row.copy())
                        print('CLASH',a.Name,b.Name,volume,flush=True)
                    elif volume>1e-12:
                        row.update(status='PASS',classification='numerical_positive_volume_within_declared_threshold');numerical.append(row.copy())
                    else:row.update(status='PASS',classification='zero_common_volume')
                except Exception as e:
                    row.update(status='NOT RUN',reason=str(e));not_run.append(row.copy())
            rows.append(row)
        (out/'interference_progress.json').write_text(json.dumps({'status':'RUNNING','pairs_checked':len(rows),'clashes':clashes,'not_run_pairs':not_run},indent=2)+'\n')
    result={'status':'FAIL' if clashes or not_run else 'PASS','total_pairs':len(rows),'physical_pairs':physical,
            'reference_involving_pairs':reference,'threshold_mm3':CLASH_TOL,'clashes':clashes,
            'numerical_positive_overlaps':numerical,'not_run_pairs':not_run,'pairs':rows}
    (out/'interference.json').write_text(json.dumps(result,indent=2)+'\n');return result
def measure(doc, probe):
    ob=doc.getObject(probe['object'])
    if ob is None:raise ValueError('Missing probe object '+probe['object'])
    s=ob.Shape;b=s.optimalBoundingBox();m=probe['measure']
    values={'bbox_xmin':b.XMin,'bbox_xmax':b.XMax,'bbox_xlen':b.XLength,
            'bbox_ymin':b.YMin,'bbox_ymax':b.YMax,'bbox_ylen':b.YLength,
            'bbox_zmin':b.ZMin,'bbox_zmax':b.ZMax,'bbox_zlen':b.ZLength,
            'centre_x':b.Center.x,'centre_y':b.Center.y,'centre_z':b.Center.z,
            'volume':s.Volume,'face_count':len(s.Faces),'solid_count':len(s.Solids)}
    if m not in values:raise ValueError('Unsupported geometric probe '+m)
    return float(values[m])

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('master');ap.add_argument('components');ap.add_argument('--baseline',required=True)
    ap.add_argument('--baseline-manifest',required=True);ap.add_argument('--spec',required=True)
    ap.add_argument('--output');ap.add_argument('--skip-edits',action='store_true');ap.add_argument('--skip-interference',action='store_true')
    args=ap.parse_args();source=Path(args.master).resolve();baseline_path=Path(args.baseline).resolve()
    out=Path(args.output).resolve() if args.output else source.parent/'validation';out.mkdir(parents=True,exist_ok=True)
    cs=names(args.components);old_cs=names(args.baseline_manifest);spec=json.loads(Path(args.spec).read_text())
    source_hash=sha(source);baseline_hash=sha(baseline_path)
    if baseline_hash!=spec.get('baseline_sha256',R01_SHA):raise ValueError('R01 baseline identity does not match the accepted release')
    work=out/'native_validation_work';work.mkdir(exist_ok=True);copied=work/'HAA_R02_Validation_Copy.FCStd';shutil.copy2(source,copied)
    report={'source_master':str(source),'source_sha256':source_hash,'baseline_master':str(baseline_path),'baseline_sha256':baseline_hash,
            'tested_copy':str(copied),'manifest':str(Path(args.components).resolve()),'spec':spec,
            'method':'Standard native FreeCAD operations on a disposable copy; no source writes',
            'runtime':{'FreeCAD':App.Version(),'OCC':Part.OCC_VERSION},'length_tolerance_mm':LENGTH_TOL,
            'interference_volume_tolerance_mm3':CLASH_TOL,'restoration_mass_relative_tolerance':MASS_REL_TOL,
            'scope':'R02 changed-detail checks, accepted R01 geometry preservation, all native sources and links, all pair intersections. R01 historical checks are not relabelled as new R02 checks.',
            'phases':{},'started_epoch':time.time()}
    doc=old_doc=None
    def checkpoint():
        report['updated_epoch']=time.time();(out/'master_validation.json').write_text(json.dumps(report,indent=2)+'\n')
    def log(msg):print(msg,flush=True)
    try:
        old_doc=App.openDocument(str(baseline_path));old_doc.recompute()
        doc=App.openDocument(str(copied));doc.recompute()
        initial=geometry(doc,cs);initial_links=links(doc,cs)
        initial_shapes={c['name']:doc.getObject(c['name']).Shape.copy() for c in cs if doc.getObject(c['name']) is not None and not doc.getObject(c['name']).Shape.isNull()}
        sketches=[o for o in doc.Objects if o.TypeId=='Sketcher::SketchObject']
        all_constrained=all(o.FullyConstrained for o in sketches)
        python=[o.Name for o in doc.Objects if 'Python' in o.TypeId]
        bare=[o.Name for o in doc.Objects if o.TypeId=='Part::Feature']
        report['phases']['baseline']={'geometry':initial,'links':initial_links,'sketches':{'total':len(sketches),'fully_constrained':sum(bool(o.FullyConstrained) for o in sketches),'not_fully_constrained':[o.Name for o in sketches if not o.FullyConstrained]},'python_proxy_features':python,'bare_part_features':bare}
        checkpoint();log('BASELINE '+initial['status']+'; LINKS '+initial_links['status'])
        if args.skip_interference:report['phases']['interference']={'status':'NOT RUN','reason':'Explicit --skip-interference option'}
        else:report['phases']['interference']=interference(doc,cs,out)
        checkpoint();log('INTERFERENCE '+report['phases']['interference']['status'])
        old_names={c['name'] for c in old_cs};new_names={c['name'] for c in cs};changed=set(spec.get('changed_sources',[]))
        added=new_names-old_names;removed=old_names-new_names
        unknown_changed=changed-(old_names | new_names)
        topology_ok=added==set(spec.get('added_sources',[])) and removed==set(spec.get('removed_sources',[])) and not unknown_changed
        protected=sorted((old_names & new_names)-changed)
        protected=list(dict.fromkeys(protected+spec.get('protected_features',[])))
        preservation=protected_comparison(old_doc,doc,protected)
        preservation.update(changed_sources=sorted(changed),added_sources=sorted(added),removed_sources=sorted(removed),unknown_changed_sources=sorted(unknown_changed),component_inventory_matches_declared_revision=topology_ok)
        if not topology_ok:preservation['status']='FAIL'
        report['phases']['preservation']=preservation;checkpoint();log('PRESERVATION '+preservation['status'])
        tests=spec.get('edits',[]);report['phases']['edits']={}
        if args.skip_edits or not tests:
            report['phases']['edits']={'status':'NOT RUN','reason':'Explicit skip option or empty declared edit set'}
        elif initial['status']!='PASS':
            report['phases']['edits']={'status':'NOT RUN','reason':'Invalid initial geometry'}
        else:
            p=doc.Parameters
            for test in tests:
                alias=test['alias'];cell=p.getCellFromAlias(alias);old_text=p.getContents(cell);old_value=qfloat(getattr(p,alias))
                before=geometry(doc,cs);before_links=links(doc,cs)
                probes=test.get('probes',[]);before_values=[measure(doc,x) for x in probes]
                p.set(cell,test['new_text']);doc.recompute();new_value=qfloat(getattr(p,alias));delta=new_value-old_value
                after=geometry(doc,cs);after_links=links(doc,cs);checks=[]
                for probe,old in zip(probes,before_values):
                    new=measure(doc,probe);mode=probe.get('mode','delta');actual=new-old
                    if mode=='greater':expected=old;okay=new>old
                    elif mode=='less':expected=old;okay=new<old
                    else:
                        expected=delta*float(probe['delta_factor']);okay=near(actual,expected,float(probe.get('tolerance',LENGTH_TOL)))
                    checks.append({'probe':probe,'before':old,'after':new,'actual_delta':actual,'expected':expected,'parameter_delta':delta,'pass':bool(okay)})
                unaffected=sorted(new_names-set(test.get('affected_sources',changed)))
                scope=compare_metrics(before,after,unaffected)
                checks.append({'check':'Other source geometries remain unchanged','detail':scope,'pass':scope['status']=='PASS'})
                if test.get('mode')=='explode':
                    checks.append({'check':'All source geometry unchanged by presentation edit','detail':compare_metrics(before,after),'pass':compare_metrics(before,after)['status']=='PASS'})
                    old_link_rows={r['name']:r for r in before_links['links']}
                    for c in cs:
                        for prefix in ('A_','E_'):
                            name=prefix+c['name'];b0=old_link_rows[name]['link_bbox_in_container'];b1=bounds(doc.getObject(name).Shape)
                            factors=[0,0,0] if prefix=='A_' else c.get('explode',(0,0,0))
                            for ax in range(3):
                                actual=b1[2*ax]-b0[2*ax];expected=float(factors[ax])*delta
                                checks.append({'check':name+' axis '+str(ax)+' movement','actual_delta_mm':actual,'expected_delta_mm':expected,'pass':near(actual,expected)})
                if not probes and test.get('mode')!='explode':checks.append({'check':'Actual geometric probes supplied','pass':False})
                entry={'old_text':old_text,'new_text':test['new_text'],'old_value':old_value,'new_value':new_value,'checks':checks,'geometry_after':after,'links_after':after_links}
                p.set(cell,old_text);doc.recompute();restored=geometry(doc,cs)
                entry['restoration']=compare_metrics(before,restored);entry['restored_links']=links(doc,cs)
                entry['status']='PASS' if all(c['pass'] for c in checks) and after['status']=='PASS' and after_links['status']=='PASS' and entry['restoration']['status']=='PASS' and entry['restored_links']['status']=='PASS' and not restored['invalid_features'] else 'FAIL'
                report['phases']['edits'][alias]=entry;checkpoint();log('EDIT '+alias+' '+entry['status'])
        final=geometry(doc,cs);report['phases']['restoration']=compare_metrics(initial,final)
        exact=[]
        for name,s in initial_shapes.items():
            now=doc.getObject(name).Shape;delta=float(now.Volume-s.Volume)
            if abs(delta)>CLASH_TOL or max(abs(a-b) for a,b in zip(bounds(s),bounds(now)))>LENGTH_TOL:
                result=exact_difference(s,now);exact.append({'name':name,'reported_volume_delta_mm3':delta,**result})
        report['phases']['exact_restoration']={'status':'PASS' if all(r['pass'] for r in exact) else 'FAIL','checks':exact,'note':'Exact bidirectional differences wherever restored mass or bounds drift beyond strict numerical threshold; all other components match measured dimensions and tight mass checks.'}
        checkpoint()
        doc.recompute();doc.save();docname=doc.Name;App.closeDocument(docname);doc=None
        doc=App.openDocument(str(copied));doc.recompute();reopened=geometry(doc,cs);reopened_links=links(doc,cs);reopen_compare=compare_metrics(initial,reopened)
        report['phases']['clean_reopen']={'status':'PASS' if reopened['status']=='PASS' and reopened_links['status']=='PASS' and reopen_compare['status']=='PASS' else 'FAIL','geometry':reopened,'links':reopened_links,'baseline_comparison':reopen_compare}
        report['original_master_unchanged']=sha(source)==source_hash;report['r01_master_unchanged']=sha(baseline_path)==baseline_hash
        statuses=[initial['status'],initial_links['status'],preservation['status'],report['phases']['interference']['status'],report['phases']['restoration']['status'],report['phases']['exact_restoration']['status'],report['phases']['clean_reopen']['status']]
        edits=report['phases']['edits'];statuses.extend([edits['status']] if 'status' in edits else [v['status'] for v in edits.values()])
        structural=all_constrained and not python and not bare and report['original_master_unchanged'] and report['r01_master_unchanged']
        report['status']='FAIL' if not structural or 'FAIL' in statuses else 'NOT RUN' if 'NOT RUN' in statuses else 'PASS'
        report['finished_epoch']=time.time();checkpoint();log('FINAL '+report['status'])
    except Exception as e:
        report.update(status='FAIL',exception=str(e),traceback=traceback.format_exc(),original_master_unchanged=sha(source)==source_hash,r01_master_unchanged=sha(baseline_path)==baseline_hash)
        checkpoint();raise
    finally:
        for document in [doc,old_doc]:
            if document is not None:
                try:App.closeDocument(document.Name)
                except Exception:pass
    return 0 if report['status']=='PASS' else 2

if __name__=='__main__':sys.exit(main())
