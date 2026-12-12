"""Read-only rigid-body curve assessment of the actual delivered native solids.

Run with FreeCAD's Python libraries, e.g. /usr/bin/python3 source/curve_assessment.py.
The master is never saved or edited. Rotations affect temporary BRep copies only.
This is a sampled digital clearance study, not a track-running qualification.
"""
import os,sys,json,math,time,hashlib,argparse
from pathlib import Path
sys.path.insert(0,'/usr/lib/freecad-python3/lib')
import FreeCAD as App
for sub in ('Ext','Mod/Part','Mod/MeshPart'):
    sys.path.append(str(Path(App.getResourceDir())/sub))
import Part

ROOT=Path(__file__).resolve().parents[1]
V=App.Vector
VOL_TOL=1e-6

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def val(sheet,key):
    q=getattr(sheet,key)
    return float(q.Value if hasattr(q,'Value') else q)
def bbox(s):return s.optimalBoundingBox(False,False)
def bb_distance(a,b):
    return math.sqrt(sum(max(0.,lo2-hi1,lo1-hi2)**2 for lo1,hi1,lo2,hi2 in
             [(a.XMin,a.XMax,b.XMin,b.XMax),(a.YMin,a.YMax,b.YMin,b.YMax),(a.ZMin,a.ZMax,b.ZMin,b.ZMax)]))
def move(s,angle=0.,centre=(0,0,0),translation=(0,0,0)):
    out=s.copy()
    if abs(angle)>1e-12:out.rotate(V(*centre),V(0,0,1),angle)
    if any(translation):out.translate(V(*translation))
    return out
def contact(a,b,dist=False):
    A=bbox(a);B=bbox(b);gap=bb_distance(A,B)
    volume=a.common(b).Volume if gap<=1e-7 else 0.
    distance=a.distToShape(b)[0] if dist else None
    return {'volume_mm3':float(volume),'minimum_distance_mm':None if distance is None else float(distance)}

def curve_geometry(R,BC,WB,L,W):
    rb=math.sqrt(R*R-(WB/2)**2)
    rc=math.sqrt(rb*rb-(BC/2)**2)
    theta=math.asin(BC/(2*rb))
    # R is axle-centre track radius; the body centre and buffers are chord points.
    return dict(radius_mm=R,bogie_pivot_radius_mm=rb,body_centre_radius_mm=rc,
                bogie_yaw_deg=math.degrees(theta),axle_angle_of_attack_deg=math.degrees(math.asin(WB/(2*R))),centre_inset_mm=R-rc,
                buffer_plane_centre_endthrow_mm=math.hypot(rc,L/2)-R,
                outer_end_corner_throw_mm=math.hypot(rc+W/2,L/2)-R,
                inner_body_midpoint_inset_mm=R-(rc-W/2),
                corner_throw_scope='Nominal BodyWidth rectangular envelope only; projecting guides, lugs and handbrake are excluded from this analytic corner formula. No loading-gauge or infrastructure-clearance claim.')

def assess_bogies(shapes,rows,geo,BC):
    moving=[r for r in rows if r.get('bogie')]
    fixed=[r for r in rows if not r.get('bogie')]
    fixed_bb={r['id']:bbox(shapes[r['id']]) for r in fixed}
    result=[]
    theta=geo['bogie_yaw_deg'];steps=max(1,math.ceil(theta))
    samples=[theta*k/steps for k in range(steps+1)]
    for bend in [-1,1]:
        hits=[];endpoint=[];tested=0
        for step,angle in enumerate(samples):
            for a in moving:
                sg=-1 if a['bogie']=='A' else 1
                rot=sg*bend*angle
                s=move(shapes[a['id']],rot,(sg*BC/2,0,0));sb=bbox(s)
                for b in fixed:
                    lower=bb_distance(sb,fixed_bb[b['id']])
                    if lower>1e-7 and not(step==steps and lower<1.0):continue
                    c=contact(s,shapes[b['id']],dist=step==steps)
                    tested+=1
                    if c['volume_mm3']>VOL_TOL:
                        h=dict(moving=a['id'],fixed=b['id'],bogie_yaw_deg=rot,**c)
                        hits.append(h)
                        print('BOGIE_CLASH',geo['radius_mm'],bend,h,flush=True)
                    if step==steps and c['minimum_distance_mm'] is not None and c['minimum_distance_mm']<1.0:
                        endpoint.append(dict(moving=a['id'],fixed=b['id'],**c))
        result.append(dict(bend=bend,max_bogie_yaw_deg=theta,sample_angles_deg=[bend*a for a in samples],
                           angular_step_deg=theta/steps,exact_candidate_pairs=tested,
                           positive_volume_contacts=hits,endpoint_near_contacts=endpoint,
                           status='FAIL' if hits else 'PASS'))
        print('BOGIE_RADIUS_DONE',geo['radius_mm'],bend,'HITS',len(hits),'PAIRS',tested,flush=True)
    return result

def buffer_pairs(left,right):
    out=[]
    for aid,a in left.items():
        for bid,b in right.items():
            c=contact(a,b,True)
            out.append(dict(left=aid,right=bid,**c,status='FAIL' if c['volume_mm3']>VOL_TOL else 'PASS'))
    return out

def drawbar_check(shapes,rows,geo,BC,q,end,yaw,bend):
    ident='15_NEM_Drawbar_'+end
    if ident not in shapes:return {'status':'NOT RUN','notes':'Drawbar object absent'}
    sg=-1 if end=='A' else 1
    moving=move(shapes[ident],yaw,(sg*q,0,0));M=bbox(moving)
    hits=[];near=[]
    for r in rows:
        rid=r['id']
        if rid==ident or rid.startswith('15_NEM_Drawbar_'):continue
        s=shapes[rid]
        if r.get('bogie'):
            bs=-1 if r['bogie']=='A' else 1
            s=move(s,bs*bend*geo['bogie_yaw_deg'],(bs*BC/2,0,0))
        if bb_distance(M,bbox(s))>1.0:continue
        c=contact(moving,s,True)
        if c['volume_mm3']>VOL_TOL:hits.append(dict(part=rid,**c))
        if c['minimum_distance_mm']<1.0:near.append(dict(part=rid,**c))
    return dict(end=end,yaw_deg=yaw,bend=bend,status='FAIL' if hits else 'PASS',
                positive_volume_contacts=hits,near_contacts=near,
                scope='Native drawbar and NEM socket only. Coupling head, centring spring and actual mounting screw envelope unselected/unmeasured.')

def equal_cars(shapes,rows,geo,P,g,reverse=False,bend=1):
    R=geo['radius_mm'];rc=geo['body_centre_radius_mm'];L=P['LengthOverBuffers']
    BC=P['BogieCentres'];q=P['FrameLength']/2-P['CouplingPivotInset']
    K=L-2*q+g
    if not reverse:
        t=math.atan2(q,rc)+math.asin(K/(2*math.hypot(rc,q)))
        D=2*rc*math.sin(t)
        angle1=-bend*math.degrees(t);angle2=bend*math.degrees(t)
        trans1=(-D/2,0,0);trans2=(D/2,0,0)
        projected_gap=D-L*math.cos(t)
        lateral=0.
        yaw1=bend*math.degrees(t);yaw2=-bend*math.degrees(t)
        facing_yaw=2*math.degrees(t)
        correspondence_overlap=P['BufferFaceWidth']*math.cos(t)
        track_valid=True
    else:
        H=math.hypot(rc,q)
        z=(R*R+rc*rc+q*q-K*K/4)/(2*R)
        if abs(z/H)>1:return dict(straight_buffer_gap_mm=g,status='NOT RUN',notes='No real symmetric reverse-curve placement for assumed fixed pivot-link span')
        t=math.atan2(q,rc)+math.acos(z/H)
        angle1=angle2=-bend*math.degrees(t)
        trans1=(-rc*math.sin(t),bend*(R-rc*math.cos(t)),0)
        trans2=(rc*math.sin(t),-bend*(R-rc*math.cos(t)),0)
        projected_gap=2*R*math.sin(t)-L
        lateral=2*(rc-R*math.cos(t))
        yaw1=yaw2=bend*math.degrees(math.atan2(lateral,projected_gap+L-2*q))
        facing_yaw=0.
        correspondence_overlap=P['BufferFaceWidth']-abs(lateral)
        # Extreme inner axle must remain on its own arc for this construction.
        track_valid=t>math.asin(P['BogieCentres']/(2*geo['bogie_pivot_radius_mm']))+math.asin(P['BogieWheelbase']/(2*R))
    a={k:move(v,angle1,translation=trans1) for k,v in shapes.items() if k.startswith('13_Buffer_B')}
    b={k:move(v,angle2,translation=trans2) for k,v in shapes.items() if k.startswith('13_Buffer_A')}
    pairs=buffer_pairs(a,b)
    d1=drawbar_check(shapes,rows,geo,BC,q,'B',yaw1,bend)
    d2=drawbar_check(shapes,rows,geo,BC,q,'A',yaw2,-bend if reverse else bend)
    return dict(straight_buffer_gap_mm=g,bend=bend,virtual_coupling_pivot_span_mm=K,
                body_heading_deg=[angle1,angle2],body_translations_mm=[trans1,trans2],
                relative_body_heading_deg=facing_yaw,buffer_plane_projected_centre_gap_mm=projected_gap,
                buffer_plane_lateral_offset_mm=bend*lateral,
                corresponding_buffer_head_transverse_projection_overlap_mm=correspondence_overlap,
                native_buffer_pairs=pairs,drawbar_clearance=[d1,d2],
                inner_axles_remain_on_respective_arcs=track_valid,
                status='FAIL' if any(p['status']=='FAIL' for p in pairs) or any(d['status']=='FAIL' for d in [d1,d2]) else 'PASS',
                qualification='Fixed span between native coupling pivots, calibrated to stated straight buffer gap. No selected coupling head or sprung-buffer compression is simulated. Reverse case has tangent arcs meeting directly with no intervening straight.' if reverse else 'Fixed span between native coupling pivots, calibrated to stated straight buffer gap. No selected coupling head or sprung-buffer compression is simulated.')

def vba_comparison(shapes,P,radii,root):
    donor=root.parent/'references/extracted/BR_VBA_200586_R01_Complete_Pack/VBA_R01/VBA_R01.FCStd'
    if not donor.exists():return {'status':'NOT RUN','notes':'Actual VBA donor native file unavailable'}
    before=sha(donor);d=App.openDocument(str(donor))
    sheets=[o for o in d.Objects if o.TypeId=='Spreadsheet::Sheet' and hasattr(o,'FrameLength')]
    if not sheets:
        App.closeDocument(d.Name);return {'status':'NOT RUN','notes':'VBA dimension sheet not found'}
    p=sheets[0];pv={k:val(p,k) for k in ['FrameLength','BufferProjection','Wheelbase','BufferHeight','BufferSpacing','BufferHeadDia']}
    Lv=pv['FrameLength']+2*pv['BufferProjection'];Lh=P['LengthOverBuffers']
    buffs={o.Name:Part.getShape(o) for o in d.Objects if o.Name in ['HydraulicBufferAL','HydraulicBufferAR']}
    cases=[]
    for geo in radii:
        R=geo['radius_mm'];rh=geo['body_centre_radius_mm'];rv=math.sqrt(R*R-(pv['Wheelbase']/2)**2)
        A=rh+rv;B=(Lh+Lv)/2;g=4.
        t=math.atan2(B,A)+math.asin(g/math.hypot(A,B))
        shift=(rh+rv)*math.cos(t)/2
        ca=(-rh*math.sin(t),shift-rh*math.cos(t),0)
        cb=(rv*math.sin(t),shift-rv*math.cos(t),0)
        left={k:move(v,-math.degrees(t),translation=ca) for k,v in shapes.items() if k.startswith('13_Buffer_B')}
        right={k:move(v,math.degrees(t),translation=cb) for k,v in buffs.items()}
        pairs=buffer_pairs(left,right)
        lateral=(rh-rv)*math.cos(t)+(Lh-Lv)/2*math.sin(t)
        cases.append(dict(radius_mm=R,assumed_projected_central_buffer_gap_mm=g,
                    relative_body_heading_deg=2*math.degrees(t),buffer_centre_lateral_offset_mm=lateral,
                    native_buffer_pairs=pairs,status='FAIL' if any(x['status']=='FAIL' for x in pairs) else 'PASS'))
    App.closeDocument(d.Name)
    return dict(status='FAIL' if any(c['status']=='FAIL' for c in cases) else 'PASS',donor=str(donor),donor_sha256_before=before,donor_sha256_after=sha(donor),
                actual_native_dimensions_mm=pv,length_over_buffers_mm=Lv,
                buffer_height_difference_Holdall_minus_VBA_mm=P['BufferHeight']-pv['BufferHeight'],cases=cases,
                qualification='Actual accepted VBA native dimensions and buffer solids read without alteration. Qualified comparison placement holds a4mm projected central gap; it is not a selected-coupling kinematic solution. VBA wheel tread profile and full mixed-stock swept envelope are not tested here.')

def main(root=None):
    global ROOT
    if root:ROOT=Path(root).resolve()
    start=time.time();m=json.loads((ROOT/'records/build_manifest.json').read_text())
    path=ROOT/m['native_file'];before=sha(path)
    d=App.openDocument(str(path));d.recompute()
    p=d.getObject('Parameters')
    keys=['LengthOverBuffers','FrameLength','BodyWidth','BogieCentres','BogieWheelbase','BufferHeight','BufferSpacing','BufferFaceWidth','CouplingPivotInset']
    P={k:val(p,k) for k in keys}
    rows=[r for r in m['parts'] if not r.get('coupon')]
    shapes={r['id']:Part.getShape(d.getObject(r['object_name'])) for r in rows}
    rec=dict(project='Norsk_Hydro_Holdall_R01',native_file=path.name,native_sha256_before=before,
             assessment_source_sha256=sha(__file__),runtime=App.Version(),occ=Part.OCC_VERSION,
             dimensions_mm=P,assumptions=[
              'All dimensions are model millimetres. Track radius follows axle centres in a horizontal plane; no cant, track twist or flange/rail contact is simulated.',
              'Bogie pivot radius rb=sqrt(R²−(wheelbase/2)²); body-centre radius rc=sqrt(rb²−(bogie-centres/2)²); yaw=asin(bogie-centres/(2rb)).',
              'Native moving parts include both complete bogies, bought wheelset and bearing envelopes. Native fixed parts include body, chassis, handbrake, drawbars, through pipe and washer references.',
              'Bogie rotations are tested at uniform increments no larger than1degree, including zero and endpoint, in both curve directions. These are exact BRep intersections at sampled positions, not a continuous swept-volume proof.',
              'Positive-volume threshold1e−6mm³ distinguishes contact from penetration. Intended zero-volume pivot/support contact is retained.',
              'Equal-car coupling comparison uses a rigid virtual link between native drawbar pivots. Its span equals2(buffer-face-to-pivot)+the assumed straight buffer gap.',
              'Actual coupling heads, coupling springs and bought screw envelopes remain unselected/unmeasured. Native NEM drawbar articulation is assessed separately.',
              'Buffers remain rigid and uncompressed. Their actual candidate native shapes are compared, including spherical faces. Prototype buffer strokes are unknown.',
              'Immediate reverse-curve case assumes equal and opposite tangent arcs with no intermediate straight and the coupler midpoint at the reversal. Each vehicle stays wholly on its own curvature.',
              'Bogie subtype, wheelbase and centre distance are historical inferences. Geometry results are conditional on the delivered candidate dimensions.'
              ,'Analytic outer-corner throw uses the nominal BodyWidth rectangle. Actual fittings extend beyond that rectangle. Native internal sweeps include the final fittings; no external structure/loading-gauge compliance is claimed.'
              ,'The later Touax family sheet gives50m prototype minimum radius, equivalent to656.168mm at1:76.2. The600mm model test is deliberately below that later-family figure; applicability to012 in1988 is not established.'
             ],radii=[],checks=[],issues=[])
    geos=[curve_geometry(R,P['BogieCentres'],P['BogieWheelbase'],P['LengthOverBuffers'],P['BodyWidth']) for R in [600.,900.,1200.]]
    for geo in geos:
        print('RADIUS_START',geo['radius_mm'],flush=True)
        geo['bogie_clearance']=assess_bogies(shapes,rows,geo,P['BogieCentres'])
        geo['equal_Holdalls_constant_curve']=[];geo['equal_Holdalls_reverse_curve']=[]
        for gap in [2.,4.,6.,8.]:
            for bend in [-1,1]:
                for reverse,key in [(False,'equal_Holdalls_constant_curve'),(True,'equal_Holdalls_reverse_curve')]:
                    c=equal_cars(shapes,rows,geo,P,gap,reverse,bend);geo[key].append(c)
                    if c['status']=='FAIL':print('COUPLING_CASE_FAIL',geo['radius_mm'],gap,bend,key,flush=True)
        rec['radii'].append(geo)
        (ROOT/'records/curve_assessment_partial.json').write_text(json.dumps(rec,indent=2))
        print('RADIUS_COMPLETE',geo['radius_mm'],flush=True)
    rec['VBA_comparison']=vba_comparison(shapes,P,geos,ROOT)
    for c in rec['VBA_comparison'].get('cases',[]):
        rec['checks'].append(dict(id=f"VBA_buffer_comparison_{int(c['radius_mm'])}",status=c['status'],
            method='Actual native VBA and Holdall buffer solids at qualified4mm projected central gap',
            measured={'minimum_distance_mm':min(x['minimum_distance_mm'] for x in c['native_buffer_pairs']),
                      'maximum_intersection_mm3':max(x['volume_mm3'] for x in c['native_buffer_pairs'])},
            expected='No native buffer penetration at the declared placement',
            notes=rec['VBA_comparison']['qualification']))
    for geo in rec['radii']:
        R=int(geo['radius_mm'])
        hits=[h for b in geo['bogie_clearance'] for h in b['positive_volume_contacts']]
        rec['checks'].append(dict(id=f'curve_{R}_bogie_clearance',status='FAIL' if hits else 'PASS',
             method='Exact native BRep intersections at <=1degree sampled rotations, both directions',
             measured={'positive_volume_contact_samples':len(hits),'maximum_yaw_deg':geo['bogie_yaw_deg']},
             expected='No unintended positive-volume interference in sampled positions',
             notes='This result does not prove unsampled continuous clearance or physical running.'))
        if hits:
            pairs=sorted(set((h['moving'],h['fixed']) for h in hits))
            rec['issues'].append(dict(severity='FAIL',radius_mm=R,topic='Bogie rotation',pairs=pairs,
                 notes='Preserve as an unresolved native interference unless a documented design correction is separately approved and reverified.'))
        for label,key in [('constant','equal_Holdalls_constant_curve'),('reverse','equal_Holdalls_reverse_curve')]:
            for c in geo[key]:
                g=c['straight_buffer_gap_mm'];bend=c['bend']
                rec['checks'].append(dict(id=f'curve_{R}_{label}_gap{g:g}_bend{bend}',status=c['status'],
                    method='Native buffer solid intersections and articulated NEM drawbar checks under declared virtual coupling constraint',
                    measured={'relative_body_heading_deg':c['relative_body_heading_deg'],
                              'buffer_centre_gap_mm':c['buffer_plane_projected_centre_gap_mm'],
                              'buffer_centre_lateral_offset_mm':c['buffer_plane_lateral_offset_mm'],
                              'maximum_buffer_intersection_mm3':max(p['volume_mm3'] for p in c['native_buffer_pairs'])},
                    expected='No rigid-buffer penetration or native drawbar collision for this placement',
                    notes=c['qualification']))
                if c['status']=='FAIL':rec['issues'].append(dict(severity='FAIL',radius_mm=R,topic=f'{label} curve buffer/drawbar',gap_mm=g,bend=bend))
                if label=='reverse' and c['corresponding_buffer_head_transverse_projection_overlap_mm']<0:
                    rec['issues'].append(dict(severity='PROVISIONAL',radius_mm=R,topic='Reverse curve matching buffer heads lose transverse projection overlap',gap_mm=g,bend=bend,
                         overlap_mm=c['corresponding_buffer_head_transverse_projection_overlap_mm'],notes='Buffer-locking and compression/transition behaviour require chosen couplings and physical trials.'))
    App.closeDocument(d.Name)
    after=sha(path);rec['native_sha256_after']=after
    rec['checks'] += [dict(id='native_preservation',status='PASS' if before==after else 'FAIL',method='SHA256 before/after read-only assessment',measured={'before':before,'after':after},expected='Identical hash',notes='No native save was requested.'),
      dict(id='physical_track_running',status='NOT RUN',method='Physical trial',measured=None,expected='Print, assemble, select/measure couplings and run on real track',notes='Static geometry and planar kinematics cannot establish successful running.'),
      dict(id='coupling_head_operation',status='NOT RUN',method='Selected bought coupling trial',measured=None,expected='Actual coupling SKU, height, swing, compression and reverse-curve behaviour established',notes='Native NEM socket only; no arbitrary coupling head geometry assumed.'),
      dict(id='continuous_geometric_sweep',status='NOT RUN',method='Continuous exact swept-volume analysis',measured=None,expected='Continuous clearance if certification is required',notes='This report performs bounded angular samples, explicitly not continuous swept-volume proof.')]
    rec['elapsed_seconds']=time.time()-start
    rec['status']='FAIL' if any(c['status']=='FAIL' for c in rec['checks']) else 'PASS'
    rec['scope']='Digital rigid-body candidate assessment only. FAIL cases and all NOT RUN physical checks remain outstanding.'
    out=ROOT/'records/curve_assessment.json';out.write_text(json.dumps(rec,indent=2))
    print('ASSESSMENT_DONE',rec['status'],'SECONDS',rec['elapsed_seconds'],flush=True)
    return rec

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--root',type=Path);args=ap.parse_args()
    main(args.root);sys.stdout.flush();sys.stderr.flush();os._exit(0)
