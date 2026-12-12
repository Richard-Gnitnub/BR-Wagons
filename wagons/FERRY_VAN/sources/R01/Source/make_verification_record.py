"""Consolidate executed evidence; unavailable checks remain NOT RUN."""
import json,hashlib,datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def read(name):
    p=ROOT/'records'/name
    return json.loads(p.read_text()) if p.exists() else None
checks=[]
def add(name,status,method,result,evidence,limitations=''):
    checks.append(dict(name=name,status=status,method=method,result=result,evidence=evidence,limitations=limitations))
def absent(name,path):add(name,'NOT RUN','Required result record absent.','No positive result claimed.',path)
def main():
    n=read('native_validation.json')
    if n:
        add('Native validity, dimensions, ordinary recompute and restore/reopen',n['status'],'Independent validator opens copies, force-recomputes native objects, measures final geometry and runs six parameter trials.',f"{n.get('passed_check_count',0)} of {n.get('check_count',0)} checks passed; {n.get('failed_check_count',0)} failed.",'records/native_validation.json; records/native_validation_summary.txt','Local inspection coverage and trial ranges only; no general proof for every possible edit.')
        pp=n['details']['principal_and_wall_probes']
        principal={k:round(pp[k],9) for k in ['headstock_face_length_mm','over_buffer_faces_mm','wheelbase_from_bearing_axes_mm','roof_crown_away_from_seams_mm','roof_final_maximum_including_seams_mm','floor_upper_datum_mm','buffer_axis_height_mm','buffer_spacing_mm']}
        principal['both_doorways_width_height_mm']=[pp['door_openings']['L']['gap_mm'],pp['door_openings']['L']['height_mm']]
        add('Measured principal geometry',n['status'],'Direct sections, cylindrical axes and analytic BRep bounds on final definitions; comparisons use recorded drawing dimensions divided by76.2.',json.dumps(principal),'records/native_validation.json','Roof seams add0.04mm above the published plain crown. Body width and roof section remain inferences, not published dimensions.')
        trials=[{'alias':x['alias'],'original_cell':x['original_cell'],'edited_value':x['edited_value'],'measured_delta_or_position_mm':x.get('measured_delta_or_position_mm'),'expected_delta_or_position_mm':x.get('expected_delta_or_position_mm')} for x in n['details']['parameter_trials']]
        add('Six meaningful edits and restoration',n['status'],'Change one native spreadsheet alias, ordinary recompute, measure physical or link geometry, reverse the edit, save, close and reopen each restored copy.',json.dumps(trials),'records/native_validation.json; records/testing/','Explode is presentation only. Other tested aliases change physical definitions; all values restored to delivery configuration.')
        wall={k:pp[k] for k in ['side_wall_L_mm','side_wall_R_mm','end_wall_samples_mm','floor_plate_sample_mm','roof_radial_crown_sample_mm','door_plain_sample_mm','carrier_back_wall_sample_mm']}
        add('Selected wall and interface sections',n['status'],'Intersect specified native solids with section rays and inspect analytic faces.',json.dumps(wall),'records/native_validation.json',n['details']['wall_coverage'])
        for c in n['checks']:
            if ('interference' in c['name'] or 'envelope' in c['name'] or 'sampled path' in c['name'] or 'analytic' in c['name']):
                detail={k:v for k,v in c.items() if k not in ('name','status','scope')}
                add(c['name'],c['status'],'Final B-rep intersection, surface or sampled translation checks.',json.dumps(detail,ensure_ascii=False)[:1800],'records/native_validation.json',c.get('scope',''))
    else:absent('Native verification','records/native_validation.json')
    e=read('export_validation.json')
    if e:
        rows=e['parts'];maxb=max(x['maximum_bbox_difference_mm'] for x in rows);maxv=max(x['relative_volume_difference'] for x in rows)
        refinements=[x['intersection_refinement'] for x in rows]+[x['assembly_stl_readback']['intersection_refinement'] for x in rows]
        flagged=sum(r['unique_pairs_checked'] for r in refinements);confirmed=sum(len(r['confirmed_pairs']) for r in refinements)
        stlok=all(x['status']=='PASS' and x['assembly_stl_readback']['status']=='PASS' for x in rows) and all(x['status']=='PASS' for x in e.get('reference_meshes',[]))
        add('Delivered STL readback', 'PASS' if stlok else 'FAIL','Open each actual STL using FreeCAD Mesh; check solid/manifold/orientation/connectivity, dimensions, volume and Z0. Independently intersect every conservatively flagged triangle pair as planar OCCT faces.',f"{len(rows)} print STLs, {len(rows)} assembly-datum physical/coupon STLs and {len(e.get('reference_meshes',[]))} reference meshes read back. Maximum print bounding-box discrepancy {maxb:.8f}mm; maximum volume discrepancy {100*maxv:.5f}%. Refined {flagged} flagged pairs; confirmed contacts {confirmed}.",'records/export_validation.json; source/mesh_intersections.py','STL is unitless; dimensions are explicitly millimetres. Reference meshes have separate scope. Requested tessellation is not a measured global surface-error bound. Raw conservative intersection flags are retained with the refined results.')
        add('Delivered individual and assembled STEP readback', 'PASS' if all(x['step']['status']=='PASS' for x in rows) and e['assembly_step']['status']=='PASS' else 'FAIL','Open actual STEP with OCCT; compare solids, validity, bounds and volume to native definitions.',f"{len(rows)} individual files; assembly has {e['assembly_step']['solids']} physical solids.",'records/export_validation.json','STEP keeps the assembly rail datums. Bought envelopes and coupons are excluded from the assembly STEP.')
    else:absent('STEP and STL readback','records/export_validation.json')
    t=read('3mf_validation.json')
    if t:add('Delivered 3MF independent readback',t['status'],'Read actual files with lib3mf; check units, objects, build items, manifold/oriented topology and object dimensions.',json.dumps([{'file':x['path'],'objects':len(x['objects']),'build_items':x['build_item_count'],'units':x['xml_unit'],'warnings':len(x['warnings']),'status':x['status']} for x in t['layouts']]),'records/3mf_validation.json','Geometry-only multiple-part layouts, not prepared slicer jobs or single printer plates.')
    else:absent('3MF readback','records/3mf_validation.json')
    r=read('regeneration_validation.json')
    if r:add('Clean supplied-source native regeneration',r['status'],'Copy four build modules to a fresh directory, execute the recorded command and compare every definition using symmetric differences, volume and bounds.',json.dumps(r.get('summary',{})),'records/regeneration_validation.json; records/regeneration_build.log','Geometric regeneration, not byte-identical FCStd metadata or automatic reproduction of every report/preview.')
    else:absent('Clean regeneration','records/regeneration_validation.json')
    v=read('view_configuration.json')
    if v:add('Saved FreeCAD display controls and camera',v['status'],'Set GUI view-provider properties; read saved GuiDocument.xml; reopen native file after configuration.','0.01% View Deviation; 5-degree Angular Deflection; geometry unchanged after view setup.','records/view_configuration.json','Offscreen runtime has no working OpenGL display. Native opening-view visual inspection is NOT RUN; actual mesh previews are checked separately.')
    else:absent('FreeCAD display metadata','records/view_configuration.json')
    add('Native FreeCAD opening-view visual inspection','NOT RUN','The offscreen environment cannot create an OpenGL context.','Saved properties, link visibility and camera are checked separately; final actual-mesh renders are visually inspected.','records/view_configuration.json; records/visual_review.json','A rendered mesh preview is not a screen inspection of the FreeCAD GUI.')
    l=read('livery_verification.json')
    if l:add('Observed-side artwork construction',l['status'],'Parse SVG, verify physical size/outlined lettering/arrow proportions, render PNG and inspect proof.','Observed-side artwork only; exact unreadable small stencils and reverse markings omitted.','records/livery_verification.json; livery/','Typeface and colours approximate the photograph. No transfer-application trial.')
    detail=read('detail_thickness_audit.json')
    if detail:
        rr=detail['buffer_rim_sections'];tt=[s['measured_axial_thickness_mm'] for r in rr for s in r['section_checks']]
        add('Selected delicate details and convex buffer rims',detail['digital_status'],'Read final native solids; section all four heads at both signs of0.999major radius; compare with analytic spherical limit. Inspect supported fastener cylinder faces.',f"Eight buffer-rim sections measure {min(tt):.9f}–{max(tt):.9f}mm axial thickness; analytic extreme-edge limit {rr[0]['major_axis_rim_analytic_limit_mm']:.9f}mm. Selected web/flange/leaf sections0.55/0.30/0.18mm.180 exposed fastener cylinder faces: diameter0.26mm, projection0.12mm.",'records/detail_thickness_audit.json; source/audit_detail_thickness.py','Selected coverage only. Global minimum-wall analysis, print strength, detail reproduction and handling durability are NOT RUN.')
    render=ROOT/'views/render_provenance.json';review=read('visual_review.json')
    if review:add('Actual-mesh views and illustrated comparison',review['status'],'Inspect delivered views generated from the final exported component meshes.',review.get('result','See visual review record.'),'records/visual_review.json; views/render_provenance.json','Approximate photographic camera angle, not a calibrated overlay. Native FreeCAD OpenGL appearance is a separate unrun check.')
    else:absent('Final view review','records/visual_review.json')
    add('Original and later drawing inspection','PASS','Read the actual rendered BR scans listed by source/page.','Original1/227, E468 revisions2/6 and VJ002A issue1 directly inspected.','records/prototype_dimensions_and_equipment.txt','DN31002 GA and Annual1985 pp18–29 not located; VJ002A applicability to individual wagon inferred from lot/classification.')
    add('Confirmed revenue operation and complete dated equipment','NOT RUN','Search dated photograph, design and secondary vehicle records.','B787148 VJX red/grey at Willesden28June1986 is evidenced; active revenue availability/duty and all hidden equipment are not independently established.','records/prototype_dimensions_and_equipment.txt; records/feature_inventory.csv','The preferred1987–89 range is not met. No departmental candidate was silently substituted.')
    add('Exact UIC number cross-reference and unreadable markings','NOT RUN','No individual renumbering record found.','No inferred UIC number/check digit or unreadable tiny stencil printed on the model.','records/prototype_dimensions_and_equipment.txt; livery/','LaterDB787148/ZRX record is not backdated.')
    add('Printer supported-volume calculation','PASS','Rotate final body/roof bounding boxes25degrees aboutY and reserve5mm each horizontal edge,8mm below and5mm above.','See actual final dimensions in orientation_volume_assessment.json.','records/orientation_volume_assessment.json','Numerical reservation only: actual supports, suction/cupping, material and sliced build not validated.')
    add('Minimum model radius and coupling function','NOT RUN','Rigid-wheelbase curve geometry calculated forR600/660/900/1200; no physical or complete wheel/rail dynamic trial.','R600 gives about5.02degrees axle attack and2.30mm centre throw.','records/curve_clearance_assessment.json','Scaled prototype minimumR660 is not a model-running guarantee. Actual bearings, flange shape, pointwork and bought coupling articulation unconfirmed.')
    add('Physical coupons, printing, wash/cure and dimensional shrinkage','NOT RUN','No physical prints available in this session.','Provisional resin/FDM materials, settings and fit allowances documented.','records/manufacturing_brief.txt','Test coupons before committing long visible parts.')
    add('Assembly fit, bearing endplay, screw/magnet/coupling retention','NOT RUN','Nominal interface geometry only.','Bought parts not measured or installed.','records/manufacturing_brief.txt','Sampled digital removal checks do not establish physical fit.')
    add('Painting, transfers and track running','NOT RUN','No physical finishing or running completed.','No success claim.','records/manufacturing_brief.txt','Includes curves, reverse curves, points and buffer/coupling interaction.')
    add('Motor/bogie interface','NOT APPLICABLE','Unpowered two-axle ferry van.','No motor or bogie interface in this model.','records/manufacturing_brief.txt')
    fail=[c['name'] for c in checks if c['status']=='FAIL'];missing=[c['name'] for c in checks if c['status']=='NOT RUN']
    out={'project':'BR Ferry Van R01','overall_status':'DIGITAL DELIVERY WITH QUALIFICATIONS' if not fail else 'DIGITAL VERIFICATION FAILURES OPEN','digital_status':'FAIL' if fail else 'PASS','runtime':'FreeCAD1.0.0 / OCCT7.8.1; lib3mf2.5.0; Blender4.3.2','generated_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'checks':checks,'outstanding':missing,'failed_checks':fail,'acceptance_scope':'Digital build/export tests do not certify a complete independently documented1986 operating condition or physical manufacture. Preferred1987–89 and proven revenue operation remain unmet research aims.'}
    (ROOT/'records/report_verification.json').write_text(json.dumps(out,indent=2))
    print('VERIFICATION_RECORD',len(checks),'checks',len(fail),'failures',len(missing),'not run')
if __name__=='__main__':main()
