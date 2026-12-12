#!/usr/bin/env python3
"""Independent saved-solid BBA running-envelope assessment.

Run with stock FreeCAD's Python library available, for example:
  /usr/bin/python3 source/curve_assessment.py --project .

No project geometry builder is imported. The delivered FCStd and manifest are
read directly. The script never saves changes to the model. Physical running,
spring behaviour, wheel profile compatibility and coupling performance remain
NOT RUN. A finite angle sweep is not a continuous collision proof.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
import time
import traceback
import gc


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as handle:
        for block in iter(lambda: handle.read(1024*1024), b''):
            h.update(block)
    return h.hexdigest()


def value(sheet, name):
    v = getattr(sheet, name)
    return float(v.Value if hasattr(v, 'Value') else v)


def kinematics(radius, span, overbuffers, frame_length, width, wheelbase):
    half = span/2.0
    chord_radius = math.sqrt(radius*radius-half*half)
    return dict(radius_mm=radius,
                bogie_yaw_deg=math.degrees(math.asin(half/radius)),
                centre_throw_mm=radius-chord_radius,
                headstock_centre_outward_throw_mm=math.hypot(frame_length/2, chord_radius)-radius,
                buffer_centre_outward_throw_mm=math.hypot(overbuffers/2, chord_radius)-radius,
                body_outer_corner_outward_envelope_mm=math.hypot(overbuffers/2, chord_radius+width/2)-radius,
                bogie_axle_radial_angle_deg=math.degrees(math.asin(wheelbase/(2*radius))))


def rotate_point(p, angle, centre=(0.0, 0.0)):
    c, s = math.cos(angle), math.sin(angle)
    return (centre[0]+c*p[0]-s*p[1], centre[1]+s*p[0]+c*p[1])


def projection(a, b):
    return a[0]*b[0]+a[1]*b[1]


def end_points(poses, lengths):
    return [rotate_point((lengths[0]/2, 0), poses[0]['angle'], poses[0]['centre']),
            rotate_point((-lengths[1]/2, 0), poses[1]['angle'], poses[1]['centre'])]


def gap_geometry(poses, lengths):
    ends = end_points(poses, lengths)
    angle = (poses[0]['angle']+poses[1]['angle'])/2
    t, n = (math.cos(angle), math.sin(angle)), (-math.sin(angle), math.cos(angle))
    difference = (ends[1][0]-ends[0][0], ends[1][1]-ends[0][1])
    return projection(difference, t), projection(difference, n), ends


def same_curve_poses(radius, spans, lengths, gap):
    d1 = math.sqrt(radius*radius-(spans[0]/2)**2)
    d2 = math.sqrt(radius*radius-(spans[1]/2)**2)
    def poses(theta):
        return [dict(centre=(0.0, 0.0), angle=0.0),
                dict(centre=(d2*math.sin(theta), d1-d2*math.cos(theta)), angle=theta)]
    low, high = 0.0, min(1.5, (sum(lengths)/2+gap+100)/radius)
    for unused in range(65):
        mid = (low+high)/2
        if gap_geometry(poses(mid), lengths)[0] < gap:
            low = mid
        else:
            high = mid
    return poses((low+high)/2)


def reverse_track(s, radius):
    """Continuous tangent at zero, immediate +1/R to -1/R curvature."""
    return (radius*math.sin(s/radius),
            (1 if s < 0 else -1)*radius*(1-math.cos(s/radius)))


def reverse_pose(mid_arc, span, radius):
    low, high = span/2.0, span
    for unused in range(55):
        u = (low+high)/2
        a, b = reverse_track(mid_arc-u, radius), reverse_track(mid_arc+u, radius)
        if math.hypot(b[0]-a[0], b[1]-a[1]) < span:
            low = u
        else:
            high = u
    u = (low+high)/2
    a, b = reverse_track(mid_arc-u, radius), reverse_track(mid_arc+u, radius)
    centre = ((a[0]+b[0])/2, (a[1]+b[1])/2)
    return dict(centre=centre, angle=math.atan2(b[1]-a[1], b[0]-a[0]),
                support_track_s=[mid_arc-u, mid_arc+u])


def reverse_curve_poses(radius, spans, lengths, gap, joint_track_x=0.0):
    # Solve the two body positions with exact Euclidean support spans. The mean
    # coupling-face centre lies at a chosen longitudinal station near the
    # curvature reversal; prescribed gap is measured along mean body heading.
    v = [-(lengths[0]/2+gap/2)+joint_track_x,
          lengths[1]/2+gap/2+joint_track_x]
    def residual(q):
        poses = [reverse_pose(q[i], spans[i], radius) for i in range(2)]
        long_gap, lateral_gap, ends = gap_geometry(poses, lengths)
        return [(ends[0][0]+ends[1][0])/2-joint_track_x, long_gap-gap], poses
    for unused in range(30):
        f, result = residual(v)
        if max(abs(x) for x in f) < 1e-9:
            return result
        step = .001
        columns = []
        for k in range(2):
            vv = list(v);vv[k] += step
            ff, unused_pose = residual(vv)
            columns.append([(ff[j]-f[j])/step for j in range(2)])
        a, b = columns[0][0], columns[1][0]
        c, d = columns[0][1], columns[1][1]
        determinant = a*d-b*c
        if abs(determinant) < 1e-12:
            raise RuntimeError('Reverse curve position solver singular')
        delta = [(d*f[0]-b*f[1])/determinant, (-c*f[0]+a*f[1])/determinant]
        v = [v[i]-delta[i] for i in range(2)]
    raise RuntimeError('Reverse curve position solver did not converge')


def buffer_projection(poses, models):
    """Conservative face edge gap and overlap in a common bisector plane.

    This is an analytic disk-envelope screen, then checked with actual saved
    solids separately. A negative forward gap flags buffer faces passing even
    if a thin head has already passed completely through its mate's plane.
    """
    mid_angle = (poses[0]['angle']+poses[1]['angle'])/2
    tangent = (math.cos(mid_angle), math.sin(mid_angle))
    normal = (-math.sin(mid_angle), math.cos(mid_angle))
    result = []
    for side in [-1, 1]:
        p = [rotate_point((models[i]['length']/2*(1 if i == 0 else -1),
                           side*models[i]['buffer_spacing']/2),
                          poses[i]['angle'], poses[i]['centre']) for i in range(2)]
        diff = (p[1][0]-p[0][0], p[1][1]-p[0][1])
        forward = projection(diff, tangent)
        lateral = projection(diff, normal)
        edge_reach = sum(models[i]['buffer_radius']*abs(math.sin(poses[i]['angle']-mid_angle)) for i in range(2))
        overlap = sum(models[i]['buffer_radius']*abs(math.cos(poses[i]['angle']-mid_angle)) for i in range(2))-abs(lateral)
        result.append(dict(side=side, centre_forward_gap_mm=forward,
                           conservative_face_edge_gap_mm=forward-edge_reach,
                           lateral_centre_offset_mm=lateral,
                           projected_face_overlap_mm=overlap))
    return result


def bbox_distance(a, b):
    return math.sqrt(sum(max(0.0, lo1-hi2, lo2-hi1)**2 for lo1, hi1, lo2, hi2 in
                         [(a.XMin,a.XMax,b.XMin,b.XMax),
                          (a.YMin,a.YMax,b.YMin,b.YMax),
                          (a.ZMin,a.ZMax,b.ZMin,b.ZMax)]))


def measured_shape(obj):
    # Queries never change this shape. Reuse the saved topology rather than
    # duplicating large perforated native deck faces for every comparison.
    shape = obj.Shape
    return shape, shape.optimalBoundingBox()


def expected_support(a, b):
    # Only suppress these pairs from the minimum *free* clearance statistic.
    # Their actual penetration volumes are still tested and never suppressed.
    return (a.startswith('FBT6_Central_Bolster') or a.startswith('FBT6_Bolster')) and (
        b.startswith('UF01_') or b.startswith('UF04_') or 'Pivot' in b or 'Retain' in b)


def compare_sets(moving, fixed, tolerance=1e-5, minimum=True):
    collisions, near = [], []
    candidates = []
    comparisons = 0
    for a in moving:
        for b in fixed:
            lower = bbox_distance(a['bbox'], b['bbox'])
            if lower < 1e-7:
                common = a['shape'].common(b['shape'])
                comparisons += 1
                volume = common.Volume if not common.isNull() else 0.0
                if volume > tolerance:
                    collisions.append(dict(moving=a['id'], fixed=b['id'], intersection_mm3=volume))
            if minimum and not expected_support(a['id'], b['id']):
                candidates.append((lower, a, b))
    best = float('inf')
    for lower, a, b in sorted(candidates, key=lambda row: row[0]):
        if lower > best+1e-7:
            break
        distance = a['shape'].distToShape(b['shape'])[0]
        if distance < best-1e-7:
            best = distance;near = []
        if abs(distance-best) <= 1e-7:
            near.append(dict(moving=a['id'], fixed=b['id'], clearance_mm=distance))
    return dict(status='FAIL' if collisions else 'PASS', collisions=collisions,
                minimum_free_clearance_mm=None if not math.isfinite(best) else best,
                minimum_pairs=near, exact_boolean_pairs=comparisons)


def transformed(shape, pose, App):
    out = shape.copy()
    placement = App.Placement(App.Vector(pose['centre'][0], pose['centre'][1], 0),
                              App.Rotation(App.Vector(0,0,1), math.degrees(pose['angle'])))
    out.Placement = placement.multiply(out.Placement)
    return out


def rotated_about(shape, angle_degrees, pivot_x, App):
    """Rigidly move an actual saved native shape without rebuilding its tree."""
    out=shape.copy()
    rotation=App.Rotation(App.Vector(0,0,1),angle_degrees)
    transform=App.Placement(App.Vector(),rotation,App.Vector(pivot_x,0,0))
    out.Placement=transform.multiply(out.Placement)
    return out


def pair_assessment(radius, models, shape_sets, App, reverse=False, station=0.0):
    rows = []
    for gap in [0.0,1.0,2.0,3.0,4.0,5.0,6.0,8.0,10.0,12.0]:
        spans = [m['span'] for m in models]
        lengths = [m['length'] for m in models]
        if reverse:
            poses = reverse_curve_poses(radius, spans, lengths, gap, station)
        else:
            poses = same_curve_poses(radius, spans, lengths, gap)
        long_gap, lateral_gap, ends = gap_geometry(poses, lengths)
        disks = buffer_projection(poses, models)
        native_intersections = []
        for i, a in enumerate(shape_sets[0]):
            aa = transformed(a, poses[0], App)
            for j, b in enumerate(shape_sets[1]):
                bb = transformed(b, poses[1], App)
                if bbox_distance(aa.BoundBox, bb.BoundBox) < 1e-7:
                    common = aa.common(bb)
                    volume = common.Volume if not common.isNull() else 0.0
                    if volume > 1e-5:
                        native_intersections.append(dict(first_buffer=i,second_buffer=j,intersection_mm3=volume))
        interference = bool(native_intersections) or any(d['conservative_face_edge_gap_mm'] < -1e-6 and d['projected_face_overlap_mm'] > 0 for d in disks)
        miss = any(d['projected_face_overlap_mm'] <= 0 for d in disks)
        rows.append(dict(prescribed_face_centre_gap_mm=gap,
                         achieved_longitudinal_gap_mm=long_gap,
                         lateral_face_centre_offset_mm=lateral_gap,
                         body_angle_difference_deg=math.degrees(poses[1]['angle']-poses[0]['angle']),
                         status='FAIL' if interference or miss else 'PASS',
                         scope='Rigid buffer envelopes only; no bought coupling has been validated',
                         face_passing_or_collision=interference,
                         face_overlap_lost=miss,
                         buffer_projection=disks,native_intersections=native_intersections))
    passed = [r['prescribed_face_centre_gap_mm'] for r in rows if r['status']=='PASS']
    return dict(radius_mm=radius, scenario='immediate_reverse_curve' if reverse else 'same_constant_curve',
                joint_station_x_mm=station if reverse else None,
                vehicles=[m['name'] for m in models],
                smallest_tested_buffer_gap_passing_mm=min(passed) if passed else None,
                coupling_compatibility='NOT RUN',physical_running='NOT RUN', samples=rows)


def assess(project, donor=None, sweep_step=.5, resume=False):
    try:
        import FreeCAD as App
    except ImportError:
        sys.path[:0] = ['/usr/lib/freecad-python3/lib','/usr/lib/freecad/lib']
        import FreeCAD as App
    import Part
    start = time.time()
    root = Path(project).resolve()
    master = root/'BR_BBA_R01.FCStd'
    manifest_path = root/'records'/'component_manifest.json'
    before_hash = sha256(master)
    manifest_hash=sha256(manifest_path)
    source_hash=sha256(__file__)
    checkpoint_path=root/'records'/'curve_assessment_checkpoint.json'
    saved={}
    if resume and checkpoint_path.exists():
        candidate=json.loads(checkpoint_path.read_text())
        if all(candidate.get(k)==v for k,v in [('master_sha256',before_hash),('manifest_sha256',manifest_hash),('source_sha256',source_hash),('sweep_step',sweep_step)]):
            saved=candidate
    def checkpoint(stage,**updates):
        saved.update(dict(master_sha256=before_hash,manifest_sha256=manifest_hash,
                          source_sha256=source_hash,sweep_step=sweep_step,stage=stage))
        saved.update(updates)
        checkpoint_path.write_text(json.dumps(saved,indent=2),encoding='utf-8')
    manifest = json.loads(manifest_path.read_text())
    doc = App.openDocument(str(master));doc.recompute()
    p = doc.getObject('Parameters')
    def set_angle(name, number):
        p.set(p.getCellFromAlias(name), '%.10f deg' % number)
    span, length = value(p,'BogieCentres'), value(p,'LengthOverBuffers')
    radii = [600.0,900.0,1200.0]
    analytic = [kinematics(r,span,length,value(p,'FrameLength'),value(p,'ExtremeWidth'),value(p,'BogieWheelbase')) for r in radii]
    bogie_records, body_records = {'A':[],'B':[]}, []
    for rec in manifest:
        if rec.get('coupon'):
            continue
        for inst in rec.get('instances',[]):
            if inst['role'] != 'assembled':
                continue
            row = dict(id=rec['id'],name=inst['name'],object=doc.getObject(inst['name']),record=rec)
            if inst.get('bogie_end'):
                bogie_records[inst['bogie_end']].append(row)
            else:
                body_records.append(row)
    # Clip saved native body solids to each complete moving envelope once. This
    # is an exact Boolean clipping operation, not a mesh substitution. It avoids
    # repeatedly intersecting the entire long chassis and high end structures.
    clipped = {'A':[],'B':[]}
    for end, sign in [('A',-1),('B',1)]:
        clip = Part.makeBox(70,60,value(p,'PivotSeatZ')+1.0,
                            App.Vector(sign*span/2-35,-30,-.1))
        cb = clip.BoundBox
        for row in body_records:
            source, sb = measured_shape(row['object'])
            if bbox_distance(cb,sb) > 1e-7:
                continue
            cropped = source.common(clip)
            if not cropped.isNull() and cropped.Volume > 1e-8:
                clipped[end].append(dict(id=row['id'],shape=cropped,bbox=cropped.optimalBoundingBox()))
    maximum = analytic[0]['bogie_yaw_deg']
    angles = {0.0,-maximum,maximum}
    for a in analytic:
        angles.update([-a['bogie_yaw_deg'],a['bogie_yaw_deg']])
    n = int(math.ceil(maximum/sweep_step))
    angles.update(k*sweep_step for k in range(-n,n+1))
    sweeps = list(saved.get('native_bogie_sweep',[]))
    # The spreadsheet is intentionally left untouched here. Recomputing every
    # source expression for a presentation-only yaw would also rebuild the
    # perforated deck. Native edit/recompute is verified by the separate native
    # validator; this independent sweep copies the actual saved Link shapes and
    # changes only their rigid placements about the measured pivot locations.
    # It never replaces solids with mesh collision proxies.
    baseline={end:[dict(id=r['id'],shape=r['object'].Shape.copy()) for r in bogie_records[end]] for end in ['A','B']}
    def moving_bogie(end,curve_yaw):
        sign=-1 if end=='A' else 1
        delta=sign*curve_yaw-value(p,'BogieYaw'+end)
        result=[]
        for rec in baseline[end]:
            shape=rotated_about(rec['shape'],delta,sign*span/2,App)
            result.append(dict(id=rec['id'],shape=shape,bbox=shape.optimalBoundingBox()))
        return result
    print('Saved native geometry prepared; %d angle samples' % len(angles),flush=True)
    for a in sorted(angles):
        if any(abs(s['curve_direction_angle_deg']-a)<1e-9 for s in sweeps):
            continue
        row = dict(curve_direction_angle_deg=a,ends={})
        for end in ['A','B']:
            row['ends'][end]=compare_sets(moving_bogie(end,a),clipped[end])
        row['status']='FAIL' if any(x['status']=='FAIL' for x in row['ends'].values()) else 'PASS'
        sweeps.append(row)
        checkpoint('native_bogie_sweep',native_bogie_sweep=sweeps)
        print('Bogie yaw %.6f deg: %s' % (a,row['status']),flush=True)
    # Independent NEM swing-arm clearance at the most demanding tested bogie
    # yaw in either direction. Head length/retention remain bought-item checks.
    coupling=list(saved.get('native_coupling_swing',[]))
    arms=[r for r in body_records if r['id'].startswith('CP01_')]
    stationary=[]
    for rec in body_records:
        if rec in arms:continue
        shape,bbox=measured_shape(rec['object']);stationary.append(dict(id=rec['id'],shape=shape,bbox=bbox))
    for bogie_yaw in [-maximum,maximum]:
        fixed=stationary+moving_bogie('A',bogie_yaw)+moving_bogie('B',bogie_yaw)
        for yaw in [-15.0,-10.0,0.0,10.0,15.0]:
            if any(abs(s['bogie_yaw_deg']-bogie_yaw)<1e-9 and abs(s['arm_yaw_deg']-yaw)<1e-9 for s in coupling):
                continue
            moving=[]
            for rec in arms:
                end=rec['record']['yaw_tag']
                desired=yaw if end=='A' else -yaw
                expression=rec['record']['pivot_expr'].replace('$','Parameters.')
                pivot=p.evalExpression(expression).Value
                shape=rotated_about(rec['object'].Shape,desired-value(p,'CouplingYaw'+end),pivot,App)
                moving.append(dict(id=rec['id'],shape=shape,bbox=shape.optimalBoundingBox()))
            result=compare_sets(moving,fixed,minimum=False)
            coupling.append(dict(bogie_yaw_deg=bogie_yaw,arm_yaw_deg=yaw,**result))
            checkpoint('native_coupling_swing',native_bogie_sweep=sweeps,native_coupling_swing=coupling)
            print('Coupling yaw %.1f / bogie %.3f: %s' % (yaw,bogie_yaw,result['status']),flush=True)
    # Dimensional service access is measured with a real solid tool cylinder.
    print('Starting service access checks',flush=True)
    service=[]
    for end,sign in [('A',-1),('B',1)]:
        washer_top=value(p,'PivotSeatZ')-(value(p,'BogieBolsterThickness')+1.4+value(p,'PivotAxialPlay'))
        access=Part.makeCylinder(1.5,washer_top-.3+5,App.Vector(sign*span/2,0,-5))
        ab=access.BoundBox;hits=[]
        for rec in body_records+bogie_records[end]:
            # Screw/washer envelopes occupy the end of the driver route by
            # design. Access is checked to the washer bottom, not through them.
            if 'Retain' in rec['id'] or 'Pivot_Screw' in rec['id'] or 'Pivot_Washer' in rec['id']:
                continue
            s,bb=measured_shape(rec['object'])
            if bbox_distance(ab,bb)<1e-7:
                common=access.common(s);vol=common.Volume if not common.isNull() else 0
                if vol>1e-5:hits.append(dict(id=rec['id'],intersection_mm3=vol))
        shoulder=doc.getObject('PivotShoulder'+end)
        pb=shoulder.Shape.optimalBoundingBox() if shoulder else None
        service.append(dict(end=end,status='FAIL' if hits else 'PASS',
                            driver_envelope_diameter_mm=3.0,
                            driver_route_z_mm=[-5,washer_top-.3],obstructions=hits,
                            measured_shoulder_bottom_z_mm=pb.ZMin if pb else None,
                            intended_washer_top_z_mm=washer_top,
                            radial_pivot_clearance_mm=(value(p,'BogiePivotBore')-value(p,'BodyPivotShoulder'))/2,
                            total_diametral_pivot_clearance_mm=value(p,'BogiePivotBore')-value(p,'BodyPivotShoulder'),
                            total_axial_free_play_mm=value(p,'PivotAxialPlay'),
                            physical_service_trial='NOT RUN'))
    checkpoint('service_access',retention_and_service_access=service)
    print('Service access checks completed',flush=True)
    # Buffer mating comparisons are deliberately independent of an unselected
    # commercial coupling. The supplied gap is a scenario variable, not a claim
    # about Kadee, tension-lock or another manufacturer's reach.
    print('Starting wheel/disc interface checks',flush=True)
    wheel_disc=[]
    for axle in ['A','B']:
        wheel=doc.getObject('FBT6_'+axle+'_DapolWheelsetReference')
        for side in ['L','R']:
            disc=doc.getObject('FBT6_'+side+axle+'_DiscAndCalliper')
            if wheel and disc:
                clearance=wheel.Shape.distToShape(disc.Shape)[0]
                common=wheel.Shape.common(disc.Shape)
                volume=common.Volume if not common.isNull() else 0.0
                wheel_disc.append(dict(axle=axle,side=side,
                                       minimum_native_distance_mm=clearance,
                                       intersection_mm3=volume,
                                       status='PASS' if clearance>0 and volume<1e-5 else 'FAIL',
                                       bought_wheel_width_and_flange_profile='PROVISIONAL; physical measurement NOT RUN'))
    interfaces=dict(wheel_to_stationary_disc=wheel_disc,
                    nem_nominal_top_above_rail_mm=value(p,'CouplingTop'),
                    nem_trial_cavity_top_mm=value(p,'CouplingTop')+value(p,'CouplingFit'),
                    nem_trial_cavity_width_mm=value(p,'CouplingWidth')+2*value(p,'CouplingFit'),
                    nem_trial_cavity_height_mm=value(p,'CouplingHeight')+2*value(p,'CouplingFit'),
                    nem_clearance_per_side_mm=value(p,'CouplingFit'),
                    nem_standard_conformance='NOT RUN: deliberately oversized trial fit; actual shank, latch and gauge tests required',
                    nominal_bearing_virtual_contact_span_mm=2*(value(p,'BogieCarrierInnerY')+value(p,'BearingConeDepth')),
                    nominal_axle_total_end_float_mm=2*(value(p,'BogieCarrierInnerY')+value(p,'BearingConeDepth'))-value(p,'BogieAxleLength'),
                    bearing_span_status='PROVISIONAL cone depth; carrier slots and coupon required',
                    side_bearer_vertical_gap_mm=value(p,'BogieSideBearerGap'),
                    rocking_note='Three-point support intent and non-load-bearing side-pad gap are model engineering. Flat-pad edge contact, washer restraint and actual track twist require physical trials; yaw sweep does not certify roll or pitch.')
    checkpoint('interfaces',wheel_bearing_and_nem_interfaces=interfaces)
    print('Wheel/disc interface checks completed',flush=True)
    model=dict(name='BR BBA R01',span=span,length=length,
               buffer_spacing=value(p,'BufferSpacing'),buffer_radius=value(p,'BufferHeadDiameter')/2)
    bba_front=[doc.getObject('BufferAssemblyB'+s).Shape.copy() for s in ['L','R']]
    bba_rear=[doc.getObject('BufferAssemblyA'+s).Shape.copy() for s in ['L','R']]
    comparisons=[]
    peers=[(model,bba_rear)]
    donor_record=dict(status='NOT RUN',reason='No VBA file path supplied; working NEM interface absent from inspected donor')
    donor_doc=None
    # Only four copied buffer solids and scalar measurements are needed below.
    # Release the substantial BBA tree and sweep operands before opening the
    # equally detailed donor document. This also keeps the verification useful
    # on machines with modest memory.
    baseline.clear();clipped.clear();stationary.clear();body_records.clear()
    bogie_records.clear();arms.clear();fixed.clear();moving.clear()
    App.closeDocument(doc.Name);doc=None;p=None;gc.collect()
    print('BBA document released after clearance checks',flush=True)
    if donor:
        print('Opening VBA donor for native buffer comparison',flush=True)
        donor_path=Path(donor).resolve();donor_hash=sha256(donor_path)
        donor_doc=App.openDocument(str(donor_path));donor_doc.recompute()
        buffers={suffix:donor_doc.getObject('HydraulicBuffer'+suffix).Shape.copy() for suffix in ['AL','AR','BL','BR']}
        allbb=Part.Compound(list(buffers.values())).optimalBoundingBox()
        donor_length=allbb.XLength
        # These saved donor object centres are cross-checked with the native
        # record. Rounded convex heads add to the cylinder end dimension.
        boxes=[donor_doc.getObject('BearingBlock'+suffix).Shape.optimalBoundingBox() for suffix in ['AL','BL']]
        donor_span=abs((boxes[1].XMin+boxes[1].XMax-boxes[0].XMin-boxes[0].XMax)/2)
        bbs=[buffers[s].optimalBoundingBox() for s in ['AL','AR']]
        donor_spacing=abs((bbs[1].YMin+bbs[1].YMax-bbs[0].YMin-bbs[0].YMax)/2)
        radius=max(bb.YLength for bb in bbs)/2
        peer=dict(name='VBA 200586 R01 actual donor',span=donor_span,length=donor_length,
                  buffer_spacing=donor_spacing,buffer_radius=radius)
        peers.append((peer,[buffers['AL'],buffers['AR']]))
        donor_record=dict(status='PASS',file=str(donor_path),sha256=donor_hash,
                           measured_dimensions=peer,
                           coupling_interface='NOT APPLICABLE: saved donor has schematic screw-coupling references; no NEM socket',
                           preserved=donor_hash==sha256(donor_path))
        App.closeDocument(donor_doc.Name);donor_doc=None;gc.collect()
        print('VBA donor geometry extracted',flush=True)
    for peer,peer_rear in peers:
        for radius in radii:
            comparisons.append(pair_assessment(radius,[model,peer],[bba_front,peer_rear],App))
            for station in [-50.0,0.0,50.0]:
                comparisons.append(pair_assessment(radius,[model,peer],[bba_front,peer_rear],App,True,station))
            print('Buffer comparison %s R%.0f complete' % (peer['name'],radius),flush=True)
    after_hash=sha256(master)
    report=dict(schema='BBA-R01-native-curve-assessment-1',
                master=str(master),master_sha256=before_hash,manifest_sha256=manifest_hash,
                source_sha256=source_hash,
                freecad_version=App.Version(),seconds=round(time.time()-start,3),
                status='FAIL' if any(s['status']=='FAIL' for s in sweeps+coupling+service) else 'PASS',
                status_scope='Bogie-to-body, coupling-arm swing and service tool clearance. Buffer-pair scenario statuses are reported independently; no physical running acceptance is implied.',
                physical_running='NOT RUN',physical_wheel_profile_fit='NOT RUN',physical_coupling_retention='NOT RUN',
                methods=dict(native_bogie_body_sweep='Actual saved App::Link solids; placement-only native shape copies about saved pivot datums; exact cropped native body solids; common-volume threshold1e-5 mm3; bounded finite sweep',
                             ordinary_parameter_recompute='Delivered model opened and ordinarily recomputed once; spreadsheet unchanged. Parametric yaw mutation is covered separately by native validation, not claimed by this rigid-placement sweep.',
                             curve_pairs='Exact circular/reverse-track support chords; specified straight-equivalent face-centre gaps; analytical disk projection plus actual saved buffer solids',
                             track_path_assumption='Bogie pivots follow the nominal track centreline. Finite bogie-wheelbase chord correction is about0.144/0.096/0.072 mm atR600/900/1200, with less than0.002 degree yaw correction; the +/-7 degree sweep covers that correction atR600. No conicity or wheel/rail creep calculation.',
                             sweep_step_degrees=sweep_step,samples=len(sweeps),
                             limits='Finite sampled sweep; no dynamics, track twist, turnout flange paths, springing, resin shrinkage, coupling slack or running-force model. Buffer pair PASS is only that stated geometric scenario.'),
                analytic_geometry=analytic,native_bogie_sweep=sweeps,
                native_coupling_swing=coupling,retention_and_service_access=service,
                wheel_bearing_and_nem_interfaces=interfaces,
                buffer_pair_scenarios=comparisons,donor_comparison=donor_record,
                delivered_master_preserved=dict(status='PASS' if before_hash==after_hash else 'FAIL',before_sha256=before_hash,after_sha256=after_hash))
    (root/'records'/'curve_clearance_assessment.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    checkpoint('completed',status=report['status'])
    if doc:App.closeDocument(doc.Name)
    if donor_doc:App.closeDocument(donor_doc.Name)
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--project',default=str(Path(__file__).resolve().parents[1]))
    parser.add_argument('--vba-donor')
    parser.add_argument('--sweep-step',type=float,default=.5)
    parser.add_argument('--resume',action='store_true',help='Resume matching saved geometry, manifest, script and angle-step checkpoints only')
    args=parser.parse_args()
    try:
        report=assess(args.project,args.vba_donor,args.sweep_step,args.resume)
        print(json.dumps(dict(status=report['status'],seconds=report['seconds'],physical_running='NOT RUN'),indent=2))
    except BaseException:
        traceback.print_exc(file=sys.__stderr__)
        sys.__stderr__.flush()
        raise
