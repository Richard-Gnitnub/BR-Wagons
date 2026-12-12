"""Read-only selected delicate-section audit; no printability certification."""
import json,hashlib,math
from pathlib import Path
import validate_native as native

ROOT=Path(__file__).resolve().parents[1]


def main():
    path=ROOT/'BR_Ferry_Van_R01.FCStd'
    checksum=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    initial_hash=checksum(path)
    validation_path=ROOT/'records/native_validation.json'
    prior=json.loads(validation_path.read_text())
    if prior['status']!='PASS' or prior['master_sha256']!=initial_hash:
        raise RuntimeError('The independent native PASS report must refer to this exact master.')
    doc=native.App.openDocument(str(path));doc.recompute();parts=native.definitions(doc)
    samples=[]
    for ident in ['24_Buffer_AL','24_Buffer_AR','24_Buffer_BL','24_Buffer_BR']:
        shape=parts[ident]['object'].Shape
        spheres=[face.Surface for face in shape.Faces if isinstance(face.Surface,native.Part.Sphere)]
        ellipses=[edge.Curve for edge in shape.Edges if isinstance(edge.Curve,native.Part.Ellipse)]
        sphere=spheres[0];ellipse=ellipses[0]
        radius=float(sphere.Radius);major=float(ellipse.MajorRadius)
        sign=-1 if ident.split('_')[-1].startswith('A') else 1
        apex_x=sphere.Center.x+sign*radius;rear_x=ellipse.Center.x
        centre_thickness=abs(apex_x-rear_x)
        limiting=centre_thickness-(radius-math.sqrt(radius*radius-major*major))
        rows=[]
        for side in [-1,1]:
            y=ellipse.Center.y+side*.999*major;z=ellipse.Center.z
            intervals=native.line_intervals(shape,(rear_x-2,y,z),(rear_x+2,y,z),0)
            measured=sum(b-a for a,b in intervals)
            analytic=centre_thickness-(radius-math.sqrt(radius*radius-(.999*major)**2))
            rows.append({'major_axis_side':side,'station_mm':[y,z],'fraction_of_major_radius':.999,
                         'native_intervals_x_mm':intervals,'measured_axial_thickness_mm':measured,
                         'analytic_at_station_mm':analytic,'difference_mm':measured-analytic,
                         'status':'PASS' if len(intervals)==1 and abs(measured-analytic)<1e-5 else 'FAIL'})
        samples.append({'part':ident,'sphere_radius_mm':radius,'ellipse_major_radius_mm':major,
                        'rear_oval_plane_x_mm':rear_x,'sphere_apex_x_mm':apex_x,
                        'centre_axial_thickness_mm':centre_thickness,
                        'major_axis_rim_analytic_limit_mm':limiting,'section_checks':rows,
                        'qualification':'Analytic limit of the chosen inferred convex face, not a prototype measurement or global minimum-wall analysis.'})
    # Inspect actual exposed cylindrical fastener walls on the final shell.
    # Their axial extent is the projection, not a structural wall thickness.
    body=parts['01_BodyShell']['object'].Shape
    fasteners=[];target_radius=native.value(doc,'FastenerDiameter')/2
    for index,face in enumerate(body.Faces,1):
        surface=face.Surface
        if not isinstance(surface,native.Part.Cylinder):continue
        if abs(surface.Radius-target_radius)>1e-7 or abs(surface.Axis.dot(native.V(0,1,0)))<.999999:continue
        bounds=native.bound(face)
        fasteners.append({'face_index':index,'diameter_mm':2*surface.Radius,
                          'axial_exposed_projection_mm':bounds[4]-bounds[1],
                          'centre_mm':list(surface.Center)})
    p=prior['details']['principal_and_wall_probes'];radii=p['native_spring_leaf_radii_mm']
    covered={'solebar_web_mm':p['solebar_web_sample_mm'],'solebar_top_flange_mm':p['solebar_top_flange_sample_mm'],
             'selected_leaf_pack_radial_material_mm':max(radii)-min(radii),
             'source':'native_validation.json selected final-solid sections and analytic cylindrical faces',
             'source_sha256':checksum(validation_path),'scope':'Previously checked selected sections; no new global wall search.'}
    nominal={'supported_fastener_diameter_mm':native.value(doc,'FastenerDiameter'),
             'supported_fastener_projection_mm':native.value(doc,'FastenerRelief')}
    native.App.closeDocument(doc.Name)
    unchanged=checksum(path)==initial_hash
    good=unchanged and all(r['status']=='PASS' for b in samples for r in b['section_checks'])
    projections=[r['axial_exposed_projection_mm'] for r in fasteners]
    result={'schema':'BR-Ferry-selected-detail-thickness-1','digital_status':'PASS' if good else 'FAIL',
            'master_sha256':initial_hash,'master_unchanged':unchanged,
            'method':'Fresh stock-FreeCAD read, actual final-solid line sections and native analytic surface geometry. No edits, builder execution or save.',
            'buffer_rim_sections':samples,'existing_section_coverage':covered,
            'supported_fastener_nominals':nominal,
            'supported_body_fastener_inspection':{'inspected_lateral_faces':len(fasteners),
              'minimum_exposed_projection_mm':min(projections) if projections else None,
              'maximum_exposed_projection_mm':max(projections) if projections else None,
              'fully_exposed_nominal_examples':[r for r in fasteners if abs(r['axial_exposed_projection_mm']-nominal['supported_fastener_projection_mm'])<1e-6][:4],
              'scope':'Y-axis cylindrical fastener faces of the final body shell at nominal radius only; door/end/buffer fasteners are outside this sample.'},
            'global_minimum_wall_analysis':'NOT RUN','physical_printing':'NOT RUN','washing_and_curing':'NOT RUN',
            'physical_strength_and_handling':'NOT RUN','coupon_validation':'NOT RUN',
            'interpretation':'The approximately 0.228 mm axial buffer rim and 0.18 mm supported leaf bands are delicate. Digital thickness agreement does not establish successful resin reproduction, cured strength or handling durability. Material, orientation and coupon trials remain provisional.'}
    (ROOT/'records/detail_thickness_audit.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'digital_status':result['digital_status'],
                      'rim_limit_mm':samples[0]['major_axis_rim_analytic_limit_mm'],
                      'rim_section_mm':[r['measured_axial_thickness_mm'] for r in samples[0]['section_checks']],
                      'covered_sections':covered,'fastener_faces':len(fasteners),
                      'fastener_projection_range_mm':[min(projections),max(projections)] if projections else None},indent=2))
    return 0 if good else 2


if __name__=='__main__':
    raise SystemExit(main())
