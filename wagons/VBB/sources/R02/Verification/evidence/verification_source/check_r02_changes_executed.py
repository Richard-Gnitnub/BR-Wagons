"""Targeted R02 stock-FreeCAD edits and unchanged-FDM evidence reconciliation.

Does not import project build helpers or save the release document. Native edits
are made only in memory after opening an explicit file copy. FDM reconciliation
uses exact delivered STL hashes and the scoped R01 diagnostic report; it does not
claim fresh slicing, resin supports, hardware fit or physical qualification.

Run with a FreeCAD-capable Python (tested /usr/bin/python3):
  python3 source/check_r02_changes.py --work-dir /tmp/vbb_r02_checks
After exports are stable:
  python3 source/check_r02_changes.py --fdm-only --r01-root ../VBB_R01
"""
from pathlib import Path
import argparse
from datetime import datetime, timezone
import hashlib
import json
import shutil
import sys
import time
import traceback

ROOT=Path(__file__).resolve().parents[1]
FDM_IDS=['Structural_Floor','Bearing_Block_AL','Bearing_Block_AR','Bearing_Block_BL','Bearing_Block_BR','Bearing_Fit_Coupon']


def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(2**20),b''):h.update(block)
    return h.hexdigest()


def write(path,obj):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(obj,indent=2)+'\n')


def close(a,b,tol=1e-5):return len(a)==len(b) and max([0]+[abs(x-y) for x,y in zip(a,b)])<=tol


def r01_baseline(args):
    """Prefer preserved sibling evidence; otherwise use the packaged record."""
    old=Path(args.r01_root).expanduser().resolve()
    paths=[old/'VBB_R01.FCStd',old/'evidence'/'independent_validation.json',
           old/'evidence'/'build_manifest.json',old/'evidence'/'fdm_diagnostic'/'FDM_Slice_Summary.json']
    if all(p.is_file() for p in paths):
        v=json.loads(paths[1].read_text());m=json.loads(paths[2].read_text());s=json.loads(paths[3].read_text())
        return {'source':'preserved sibling R01 files','native_file_hashed_now':True,'root':str(old),
                'native_sha256':sha(paths[0]),'bound_native_sha256':v['sha256'],
                'native_parts':v['parts'],'manifest_parts':{p['id']:p for p in m['parts']},
                'slice_parts':{p['name']:p for p in s['parts']},'meshing':m['meshing'],
                'slice_summary_sha256':sha(paths[3]),'slicer':s['slicer'],
                'source_settings':s['settings'],'not_run':s['not_run']}
    recorded=ROOT/'evidence'/'r01_fdm_baseline.json'
    if not recorded.is_file():return None
    b=json.loads(recorded.read_text())
    return {'source':'bundled recorded R01 baseline; earlier native file not reopened here',
            'native_file_hashed_now':False,'root':None,'record_sha256':sha(recorded),
            'native_sha256':b['r01_native_sha256'],'bound_native_sha256':b['r01_validation_bound_native_sha256'],
            'native_parts':b['native_parts'],'manifest_parts':b['manifest_parts'],
            'slice_parts':b['slice_parts'],'meshing':b['meshing'],
            'slice_summary_sha256':b['r01_slice_summary_sha256'],'slicer':b['slicer'],
            'source_settings':b['source_settings'],'not_run':b['not_run']}


def native(args):
    # Saved native features must work without locating any creation helpers.
    here=str(Path(__file__).parent)
    sys.path[:]=[p for p in sys.path if p not in ('',here)]
    sys.path.insert(0,args.freecad_lib)
    import FreeCAD as App
    import Part
    import Sketcher
    run_started=time.perf_counter()
    master=Path(args.file).resolve();before_hash=sha(master)
    work=Path(args.work_dir).resolve();work.mkdir(parents=True,exist_ok=True)
    copied=work/'VBB_R02_targeted_copy.FCStd';shutil.copy2(master,copied)
    output=ROOT/'evidence'/'r02_targeted_native_edits.json'
    report={'status':'RUNNING','release_file':str(master),'release_sha256_before':before_hash,
            'started_utc':datetime.now(timezone.utc).isoformat(),
            'executed_checker_sha256':sha(Path(__file__)),
            'executed_checker_source':str(Path(__file__).resolve().relative_to(ROOT)),
            'method':'Fresh file copy opened in stock FreeCAD without build helpers; ordinary sheet edits and document recompute; reset mode explicitly recorded; neither release nor copy saved.',
            'reset_mode':args.reset_mode,
            'runtime':App.Version(),'occ':Part.OCC_VERSION,'checks':[],'edit_tests':[],
            'not_run':['New FDM slicing','Resin slicing/support layout','Physical print, fit, cure or track running'],
            'timing_scope':'Observed wall times in the tested hosted FreeCAD runtime; not a benchmark on the user computer.'}
    write(output,report);d=None
    def check(name,passed,**facts):
        e={'name':name,'passed':bool(passed),**facts};report['checks'].append(e);print(json.dumps(e),flush=True);return bool(passed)
    def bbox(o):
        b=o.Shape.optimalBoundingBox();return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]
    def metrics(o,valid=False):
        q=o.Shape
        out={'object':o.Name,'bbox_mm':bbox(o),'volume_mm3':q.Volume,'solids':len(q.Solids)}
        if valid:out['valid']=not q.isNull() and q.isValid()
        return out
    def same(a,b):return close(a['bbox_mm'],b['bbox_mm']) and abs(a['volume_mm3']-b['volume_mm3'])<1e-4 and a['solids']==b['solids']
    def errors():return [{'object':o.Name,'state':list(o.State),'status':o.getStatusString()} for o in d.Objects if any(s in o.State for s in ('Error','Invalid'))]
    try:
        stage=time.perf_counter();d=App.openDocument(str(copied));d.recompute()
        report['open_and_initial_recompute_seconds']=time.perf_counter()-stage
        p=d.getObject('Parameters')
        parts={o.PartID:o for o in d.Objects if 'PartID' in o.PropertiesList}
        links={o.Name:o for o in d.Objects if o.TypeId=='App::Link' and o.Name.startswith(('Assembled_','Exploded_'))}
        l=parts['Handbrake_L'];r=parts['Handbrake_R'];body=parts['01_BodyShell']
        report['object_count']=len(d.Objects)
        imported=[m for m in ('native','vbb_body','vbb_chassis','build_vbb') if m in sys.modules]
        check('no project build helpers imported',not imported,imported_modules=imported)
        cs={k:metrics(o,True) for k,o in parts.items() if k.startswith('Screw_Coupling_') and k.endswith('_REFERENCE')}
        check('two bought screw-coupling references are valid single solids',len(cs)==2 and all(m['valid'] and m['solids']==1 for m in cs.values()),parts=cs)
        for ident in cs:
            check(ident+' shared assembled/exploded definitions',all(links[pre+ident].getLinkedObject()==parts[ident] for pre in ('Assembled_','Exploded_')))
        retained_path=ROOT/'evidence'/'retained_handbrake_test.json'
        if args.only and 'HandbrakeLengthL' not in args.only and retained_path.is_file():
            retained=json.loads(retained_path.read_text());identity=[]
            for ident,ref in retained['reference_shapes'].items():
                path=ROOT/ref['file'];oldshape=Part.Shape();oldshape.read(str(path))
                current=parts[ident].Shape
                missing=oldshape.cut(current).Volume;extra=current.cut(oldshape).Volume
                shared=all(links[pre+ident].getLinkedObject()==parts[ident] for pre in ('Assembled_','Exploded_'))
                identity.append({'part':ident,'baseline_brep_sha256':sha(path),
                                 'baseline_hash_matches':sha(path)==ref['sha256'],
                                 'missing_volume_mm3':missing,'extra_volume_mm3':extra,
                                 'shared_final_links':shared,
                                 'passed':sha(path)==ref['sha256'] and missing<1e-7 and extra<1e-7 and shared})
            retained_ok=retained['earlier_trial']['passed'] and retained['earlier_trial'].get('restored_geometry_and_values',False)
            check('retained earlier handbrake trial applies to identical final geometry',retained_ok and len(identity)==2 and all(q['passed'] for q in identity),
                  earlier_native_sha256=retained['earlier_native_sha256'],earlier_trial=retained['earlier_trial'],
                  final_geometry_comparison=identity,fresh_parameter_trial_in_this_run=False,
                  scope='Earlier stock-recompute edit and ordinary restore retained only for unchanged L/R geometry; both final links checked here.')
        report['fdm_native_metrics']={k:metrics(parts[k],True) for k in FDM_IDS}
        baseline=r01_baseline(args)
        comparisons=[]
        if baseline is not None:
            for k,m in report['fdm_native_metrics'].items():
                old=baseline['native_parts'][k]
                comparisons.append({'part':k,'volume_difference_mm3':m['volume_mm3']-old['volume_mm3'],
                                    'max_bbox_difference_mm':max(abs(a-b) for a,b in zip(m['bbox_mm'],old['bbox'])),
                                    'valid':m['valid'],'solids':m['solids'],
                                    'passed':m['valid'] and m['solids']==1 and abs(m['volume_mm3']-old['volume_mm3'])<1e-6 and close(m['bbox_mm'],old['bbox'],1e-7)})
            check('six native FDM parts retain R01 validated geometry metrics',baseline['native_sha256']==baseline['bound_native_sha256'] and all(v['passed'] for v in comparisons),
                  r01_native_sha256=baseline['native_sha256'],r01_validation_bound_native_sha256=baseline['bound_native_sha256'],
                  baseline_source=baseline['source'],earlier_native_file_hashed_now=baseline['native_file_hashed_now'],comparisons=comparisons,
                  limit='Volume, precise bounds and single-solid validity comparison; exact sliced-input identity is established separately by STL hashes.')
        else:
            report['r01_geometry_comparison']={'status':'NOT RUN','reason':'Neither sibling R01 nor bundled recorded baseline is present; targeted R02 edits still run.'}
        def value(alias):
            v=getattr(p,alias);return float(v.Value if hasattr(v,'Value') else v)
        def all_link_metrics(ids):
            return {pre+k:metrics(links[pre+k]) for k in ids for pre in ('Assembled_','Exploded_')}
        def field_radii():
            fields=[o for o in d.Objects if o.TypeId=='Sketcher::SketchObject' and o.Name.startswith('Side') and o.Name.endswith('FixingsProfile')]
            return {o.Name:[float(g.Radius) for g in o.Geometry if hasattr(g,'Radius')] for o in fields}
        def wells():
            out=[]
            for tool in d.Objects:
                if 'LatchWell' not in tool.Name or tool.TypeId!='Part::Box':continue
                b=tool.Shape.optimalBoundingBox();side=1 if b.Center.y>0 else -1
                # A section 0.1 mm below the well top lies above the supported
                # spindle. It measures the actual open width in the final body,
                # rather than merely re-reading a cutter's Length property.
                y=side*(value('BodyWidth')/2-value('RecessDepth')/2)
                z=b.ZMax-.1;xc=b.Center.x
                line=Part.makeLine(App.Vector(xc-4,y,z),App.Vector(xc+4,y,z))
                edges=body.Shape.common(line).Edges
                ints=sorted((min(v.Point.x for v in e.Vertexes),max(v.Point.x for v in e.Vertexes)) for e in edges)
                # Merge touching collinear wall intervals before finding gaps.
                merged=[]
                for a,bb in ints:
                    if merged and a<=merged[-1][1]+1e-6:merged[-1][1]=max(merged[-1][1],bb)
                    else:merged.append([a,bb])
                gaps=[merged[i+1][0]-merged[i][1] for i in range(len(merged)-1)]
                out.append({'tool':tool.Name,'side':side,'tool_width_mm':b.XLength,'centre_x_mm':xc,
                            'actual_body_open_width_mm':max(gaps) if gaps else None,'intervals_mm':merged})
            return out
        baseline_parts={k:metrics(parts[k]) for k in ('Handbrake_L','Handbrake_R','01_BodyShell')}
        baseline_links=all_link_metrics(('Handbrake_L','Handbrake_R','01_BodyShell'))
        baseline_radii=field_radii()
        print('BASELINE_READY',len(baseline_radii),'fixing fields',flush=True)
        trials=[('HandbrakeLengthL',value('HandbrakeLengthL')+2),('RivetDiameter',0.26),('RecessWidth',4.0)]
        if args.only:trials=[t for t in trials if t[0] in args.only]
        report['selected_parameter_trials']=[t[0] for t in trials]
        for alias,new in trials:
            addr=p.getCellFromAlias(alias);contents=p.getContents(addr);old=value(alias)
            trial={'parameter':alias,'before_mm':old,'trial_mm':new};report['edit_tests'].append(trial)
            trial_started=time.perf_counter()
            print('EDIT_START',alias,old,new,flush=True)
            try:
                stage=time.perf_counter();p.set(addr,str(new)+' mm');d.recompute()
                trial['recompute_seconds']=time.perf_counter()-stage
                stage=time.perf_counter()
                if alias=='HandbrakeLengthL':
                    lm,rm=metrics(l,True),metrics(r,True);after_links=all_link_metrics(('Handbrake_L','Handbrake_R'))
                    delta=new-old;ld=lm['bbox_mm'][3]-baseline_parts['Handbrake_L']['bbox_mm'][3]
                    link_d={pre:after_links[pre+'Handbrake_L']['bbox_mm'][3]-baseline_links[pre+'Handbrake_L']['bbox_mm'][3] for pre in ('Assembled_','Exploded_')}
                    fixed_r=same(rm,baseline_parts['Handbrake_R']) and all(same(after_links[pre+'Handbrake_R'],baseline_links[pre+'Handbrake_R']) for pre in ('Assembled_','Exploded_'))
                    shared=all(links[pre+'Handbrake_L'].getLinkedObject()==l for pre in ('Assembled_','Exploded_'))
                    passed=lm['valid'] and lm['solids']==1 and rm['valid'] and abs(ld-delta)<1e-5 and all(abs(v-delta)<1e-5 for v in link_d.values()) and fixed_r and shared and lm['volume_mm3']>baseline_parts['Handbrake_L']['volume_mm3']
                    trial['measured']={'L_final_xmax_delta_mm':ld,'L_link_xmax_delta_mm':link_d,'R_geometry_and_links_fixed':fixed_r,'L_links_share_definition':shared,'L_shape':lm,'R_shape':rm}
                elif alias=='RivetDiameter':
                    rr=field_radii();bm=metrics(body,True);bl=all_link_metrics(('01_BodyShell',))
                    total=sum(len(v) for v in rr.values());rad_ok=bool(rr) and all(len(rr[k])==len(baseline_radii[k]) for k in rr) and all(abs(rad-new/2)<1e-8 for vv in rr.values() for rad in vv)
                    dv=bm['volume_mm3']-baseline_parts['01_BodyShell']['volume_mm3'];links_ok=all(abs(v['volume_mm3']-bm['volume_mm3'])<1e-6 for v in bl.values())
                    passed=rad_ok and bm['valid'] and bm['solids']==1 and dv>0.001 and links_ok
                    trial['measured']={'native_fixing_fields':len(rr),'native_circle_count':total,'radius_mm_min':min(v for vv in rr.values() for v in vv),'radius_mm_max':max(v for vv in rr.values() for v in vv),'body_volume_increase_mm3':dv,'body_valid_single_solid':bm['valid'] and bm['solids']==1,'body_link_volumes_follow':links_ok}
                else:
                    ww=wells();bm=metrics(body,True);bl=all_link_metrics(('01_BodyShell',))
                    widths_ok=len(ww)==6 and all(v['actual_body_open_width_mm'] is not None and abs(v['actual_body_open_width_mm']-new)<1e-5 and abs(v['tool_width_mm']-new)<1e-5 for v in ww)
                    dv=bm['volume_mm3']-baseline_parts['01_BodyShell']['volume_mm3'];links_ok=all(abs(v['volume_mm3']-bm['volume_mm3'])<1e-6 for v in bl.values())
                    passed=widths_ok and bm['valid'] and bm['solids']==1 and dv<-0.001 and links_ok
                    trial['measured']={'actual_well_sections':ww,'body_volume_change_mm3':dv,'body_valid_single_solid':bm['valid'] and bm['solids']==1,'body_link_volumes_follow':links_ok}
                bad=errors();trial['native_errors']=bad;trial['passed']=bool(passed and not bad)
                trial['measurement_and_check_seconds']=time.perf_counter()-stage
                print('EDIT_RESULT',json.dumps(trial),flush=True)
            finally:
                stage=time.perf_counter()
                if args.reset_mode=='reopen':
                    App.closeDocument(d.Name);d=App.openDocument(str(copied));d.recompute()
                    p=d.getObject('Parameters')
                    parts={o.PartID:o for o in d.Objects if 'PartID' in o.PropertiesList}
                    links={o.Name:o for o in d.Objects if o.TypeId=='App::Link' and o.Name.startswith(('Assembled_','Exploded_'))}
                    l=parts['Handbrake_L'];r=parts['Handbrake_R'];body=parts['01_BodyShell']
                    trial['reset_method']='Discard unsaved edit, close document and reopen unchanged file copy; NOT an ordinary reverse parameter edit.'
                else:
                    p.set(addr,contents);d.recompute()
                    trial['reset_method']='Ordinary reverse sheet edit followed by recompute.'
                trial['reset_seconds']=time.perf_counter()-stage
                stage=time.perf_counter()
                restored={k:metrics(parts[k]) for k in baseline_parts}
                restored_links=all_link_metrics(('Handbrake_L','Handbrake_R','01_BodyShell'))
                restore_ok=all(same(restored[k],baseline_parts[k]) for k in restored) and all(same(restored_links[k],baseline_links[k]) for k in restored_links) and abs(value(alias)-old)<1e-9 and not errors()
                trial['reset_geometry_and_values']=restore_ok
                trial['reset_check_seconds']=time.perf_counter()-stage
                trial['total_trial_seconds']=time.perf_counter()-trial_started
                print('RESET',alias,args.reset_mode,restore_ok,flush=True)
                write(output,report)
                if not restore_ok:raise RuntimeError('Restoration failed for '+alias)
        check('targeted native edits propagate and return to baseline',bool(report['edit_tests']) and all(x.get('passed') and x.get('reset_geometry_and_values') for x in report['edit_tests']),reset_mode=args.reset_mode)
        check('no final native feature errors',not errors(),errors=errors())
        report['status']='PASS' if all(x['passed'] for x in report['checks']) else 'FAIL'
    except Exception:
        report['status']='ERROR';report['exception']=traceback.format_exc();print(report['exception'],flush=True)
    finally:
        if d is not None:App.closeDocument(d.Name)
        report['release_sha256_after']=sha(master)
        report['elapsed_seconds']=time.perf_counter()-run_started
        check('release native file unchanged',report['release_sha256_after']==before_hash)
        if report['release_sha256_after']!=before_hash:report['status']='FAIL'
        write(output,report)
    print('TARGETED_NATIVE_STATUS',report['status'],str(output),flush=True)
    return 0 if report['status']=='PASS' else 2


def fdm(args):
    baseline=r01_baseline(args)
    if baseline is None:raise RuntimeError('FDM comparison needs either sibling R01 or evidence/r01_fdm_baseline.json.')
    current=Path(args.file).resolve().parent
    new_manifest=json.loads((current/'evidence'/'build_manifest.json').read_text())
    oldparts=baseline['manifest_parts'];newparts={x['id']:x for x in new_manifest['parts']}
    sliced=baseline['slice_parts']
    r={'status':'RUNNING','scope':'Exact FDM input identity across R01 and R02; previously scoped R01 diagnostic evidence reused, not rerun.',
       'executed_checker_sha256':sha(Path(__file__)),'baseline_source':baseline['source'],
       'r01_native_sha256':baseline['native_sha256'],'r02_native_sha256':sha(args.file),
       'r01_slice_summary_sha256':baseline['slice_summary_sha256'],'source_slicer':baseline['slicer'],'source_settings':baseline['source_settings'],
       'parts':[],'not_run':baseline['not_run']}
    for ident in FDM_IDS:
        a=oldparts[ident];b=newparts[ident];s=sliced[ident]
        bp=current/b['stl'];bh=sha(bp)
        ap=Path(baseline['root'])/a['stl'] if baseline.get('root') else None
        ah=sha(ap) if ap is not None and ap.is_file() else s['input_sha256']
        geom=abs(a['volume_mm3']-b['volume_mm3'])<1e-6 and close(a['bbox'],b['bbox'],1e-7)
        transform=a['print_rotation_axis_angle']==b['print_rotation_axis_angle'] and close(a['print_translation'],b['print_translation'],1e-7)
        row={'part':ident,'r01_stl_sha256':ah,'r02_stl_sha256':bh,'r01_sliced_input_sha256':s['input_sha256'],
             'exact_stl_bytes_identical':ah==bh,'matches_previously_sliced_input':bh==s['input_sha256'],
             'r01_stl_hashed_now':ap is not None and ap.is_file(),
             'native_manifest_geometry_metrics_identical':geom,'print_transform_identical':transform,
             'triangles_r01':a['triangles'],'triangles_r02':b['triangles'],
             'retained_diagnostic_layers':s['layers'],'retained_brim_mm':s['brim_mm'],'retained_warnings':s['warnings']}
        row['passed']=ah==bh==s['input_sha256'] and geom and transform and a['triangles']==b['triangles'] and s['status']=='PASS'
        r['parts'].append(row);print(json.dumps(row),flush=True)
    r['meshing_settings_identical']=baseline['meshing']==new_manifest['meshing']
    r['status']='PASS' if all(x['passed'] for x in r['parts']) and r['meshing_settings_identical'] else 'FAIL'
    r['conclusion']='All six FDM STL inputs are byte-identical to those previously diagnostically sliced. Reusing that precise scope is justified; no new machine qualification or physical-fit claim.' if r['status']=='PASS' else 'A mismatch prevents blanket reuse; inspect the listed part differences before any claim.'
    output=ROOT/'evidence'/'r02_fdm_evidence_reuse.json';write(output,r)
    print('FDM_RECONCILIATION_STATUS',r['status'],str(output),flush=True)
    return 0 if r['status']=='PASS' else 2


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--file',default=str(ROOT/'VBB_R02.FCStd'))
    ap.add_argument('--r01-root',default=str(ROOT.parent/'VBB_R01'))
    ap.add_argument('--freecad-lib',default='/usr/lib/freecad-python3/lib')
    ap.add_argument('--work-dir',default='/tmp/vbb_r02_targeted_checks');ap.add_argument('--fdm-only',action='store_true')
    ap.add_argument('--only',nargs='+',choices=['HandbrakeLengthL','RivetDiameter','RecessWidth'],help='Restrict fresh parameter trials; default tests all three.')
    ap.add_argument('--reset-mode',choices=['edit','reopen'],default='edit',help='edit tests ordinary reverse edits; reopen discards each trial and reloads baseline without saving.')
    args=ap.parse_args();sys.exit(fdm(args) if args.fdm_only else native(args))
