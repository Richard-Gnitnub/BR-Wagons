"""Independent saved-document validation for BR Ferry Van R01.

Imports stock FreeCAD/Part, never the builder or project geometry helpers.
Works on disposable copies and never saves the delivered master. Ordinary
parameter changes are measured, reversed in the SAME document, then saved,
closed and reopened. The checks are limited digital evidence, not print or
running qualification.

Example:
  QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/validate_native.py --phase all
"""
import argparse, collections, datetime, hashlib, json, math, shutil, sys, time
from pathlib import Path
for candidate in ('/usr/lib/freecad/lib','/usr/lib/freecad-python3/lib'):
    if Path(candidate).exists():
        sys.path.insert(0,candidate)
import FreeCAD as App
import Part
V=App.Vector
ROOT=Path(__file__).resolve().parents[1]
TOL_MM=1e-6
TOL_VOLUME=1e-6


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def utc():
    import datetime as date_module
    return date_module.datetime.now(date_module.timezone.utc).isoformat()


def bound(s):
    # Explicitly ignore any cached display/export triangulation and avoid
    # enlarging measured extents by per-edge shape tolerances.
    b=s.optimalBoundingBox(False,False)
    return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]


def signature(s):
    return {'volume_mm3':float(s.Volume),'bbox_mm':bound(s),
            'valid':not s.isNull() and s.isValid(),'solids':len(s.Solids)}


def value(doc,key):
    q=getattr(doc.Parameters,key)
    return float(q.Value if hasattr(q,'Value') else q)


def definitions(doc):
    result={}
    for group,role in [('ComponentDefinitions','physical'),('TrialCoupons','coupon'),('BoughtReferences','reference')]:
        obj=doc.getObject(group)
        if not obj:continue
        for p in obj.Group:
            if hasattr(p,'Shape') and hasattr(p,'PartID'):
                result[p.PartID]={'object':p,'role':role}
    return result


def snapshot(doc):
    return {k:signature(v['object'].Shape)|{'object':v['object'].Name,'role':v['role']}
            for k,v in definitions(doc).items()}


def compare(a,b):
    changes=[]
    for k in a:
        if k not in b:
            changes.append({'id':k,'missing':True});continue
        dv=abs(a[k]['volume_mm3']-b[k]['volume_mm3'])
        db=max(abs(x-y) for x,y in zip(a[k]['bbox_mm'],b[k]['bbox_mm']))
        vt=max(1e-5,abs(a[k]['volume_mm3'])*1e-8)
        if dv>vt or db>TOL_MM or not b[k]['valid'] or a[k]['solids']!=b[k]['solids']:
            changes.append({'id':k,'volume_delta_mm3':dv,'volume_tolerance_mm3':vt,
                            'max_bound_delta_mm':db,'before_solids':a[k]['solids'],
                            'after_solids':b[k]['solids'],'valid':b[k]['valid']})
    for k in b:
        if k not in a:changes.append({'id':k,'unexpected':True})
    return changes


def line_intervals(shape,start,end,axis):
    """Exact native intersection of a bounded line and solid, sorted/merged."""
    cut=shape.common(Part.makeLine(V(*start),V(*end)))
    raw=[]
    for edge in cut.Edges:
        xyz=[tuple(v.Point)[axis] for v in edge.Vertexes]
        if xyz and max(xyz)-min(xyz)>1e-8:raw.append([min(xyz),max(xyz)])
    raw.sort();merged=[]
    for a,b in raw:
        if merged and a<=merged[-1][1]+1e-7:merged[-1][1]=max(merged[-1][1],b)
        else:merged.append([a,b])
    return merged


def centred_gap(intervals):
    left=[b for a,b in intervals if b<=1e-7]
    right=[a for a,b in intervals if a>=-1e-7]
    if not left or not right:raise RuntimeError('Could not find two sides of an open centre: '+repr(intervals))
    return min(right)-max(left)


def cyl_faces(shape,radius=None,axis=(0,1,0)):
    out=[]
    for face in shape.Faces:
        sf=face.Surface
        if not isinstance(sf,Part.Cylinder):continue
        if abs(sf.Axis.dot(V(*axis)))<.999999:continue
        if radius is not None and abs(sf.Radius-radius)>1e-6:continue
        out.append({'radius_mm':float(sf.Radius),'centre_mm':list(sf.Center),
                    'axis':list(sf.Axis),'area_mm2':face.Area})
    return out


def headstock_outer_face(shape,end):
    # End steps can project beyond the buffer beam. Select the major X-normal
    # faces of the actual final beam, rather than its complete accessory bounds.
    faces=[(f.Area,f.BoundBox.XMin) for f in shape.Faces if f.BoundBox.XLength<TOL_MM]
    largest=max(a for a,x in faces)
    stations=[x for a,x in faces if a>largest*.5]
    return min(stations) if end<0 else max(stations)


def probes(doc):
    parts=definitions(doc);s=lambda k:parts[k]['object'].Shape
    P=lambda k:value(doc,k)
    body=s('01_BodyShell');roof=s('02_Roof')
    floor=P('FloorHeight');width=P('BodyWidth');length=P('FrameLength')
    wall=P('Wall');eave=P('RoofEave')
    sideints=line_intervals(body,(.30*length,-25,floor+4),(.30*length,25,floor+4),1)
    leftwall=next((b-a for a,b in sideints if a<0),None)
    rightwall=next((b-a for a,b in sideints if a>0),None)
    xints=line_intervals(body,(-110,0,floor+8),(110,0,floor+8),0)
    floorints=line_intervals(s('05_StructuralFloor'),(.18*length,4,0),(.18*length,4,25),2)
    roofints=line_intervals(roof,(3,0,35),(3,0,55),2)
    doorints=line_intervals(s('03_Door_L'),(2,-25,floor+10),(2,0,floor+10),1)
    openings={}
    for sign,label in [(-1,'L'),(1,'R')]:
        y=sign*(width/2-wall/2);z=floor+P('DoorHeight')*.42
        ints=line_intervals(body,(-110,y,z),(110,y,z),0)
        vertical=line_intervals(body,(0,y,0),(0,y,60),2)
        actual_floor=floorints[-1][1]
        top=min(a for a,b in vertical if a>=actual_floor-TOL_MM and b>actual_floor+TOL_MM)
        openings[label]={'gap_mm':centred_gap(ints),'intervals_mm':ints,'probe_mm':[y,z],
                         'height_mm':top-actual_floor,'opening_top_z_mm':top,
                         'floor_datum_z_mm':actual_floor,'vertical_intervals_mm':vertical}
    by=line_intervals(body,(0,-25,eave-1),(0,25,eave-1),1)
    ry=line_intervals(roof,(0,-25,eave-1),(0,25,eave-1),1)
    gaps={}
    for sign,label in [(-1,'L'),(1,'R')]:
        bw=[x for x in by if (x[0]+x[1])*sign>0]
        rw=[x for x in ry if (x[0]+x[1])*sign>0]
        if not bw or not rw:raise RuntimeError('Roof/body lip section missing on '+label)
        gaps[label]=(min(a for a,b in bw)-max(b for a,b in rw)) if sign>0 else (min(a for a,b in rw)-max(b for a,b in bw))
    bearing={}
    for k in ['14_Bearing_AL','14_Bearing_AR','14_Bearing_BL','14_Bearing_BR']:
        faces=cyl_faces(s(k),P('BearingDiameter')/2)
        bearing[k]={'bore_diameter_mm':2*faces[0]['radius_mm'] if faces else None,
                    'axes':faces,'volume_mm3':s(k).Volume}
    bax=[v['axes'][0]['centre_mm'][0] for v in bearing.values() if v['axes']]
    baz=[v['axes'][0]['centre_mm'][2] for v in bearing.values() if v['axes']]
    bbs={k:bound(s(k)) for k in ['24_Buffer_AL','24_Buffer_AR','24_Buffer_BL','24_Buffer_BR']}
    cc={k:[(bb[i]+bb[i+3])/2 for i in range(3)] for k,bb in bbs.items()}
    carrier=s('14_Bearing_AR');borex=P('Wheelbase')/-2;az=P('WheelDiameter')/2
    backints=line_intervals(carrier,(borex,10,az),(borex,20,az),1)
    ellipses=[];spheres=[]
    for key in bbs:
        for face in s(key).Faces:
            surface=face.Surface
            if isinstance(surface,Part.Sphere):
                spheres.append({'part':key,'radius_mm':surface.Radius,'centre_mm':list(surface.Center)})
        for edge in s(key).Edges:
            curve=edge.Curve
            if isinstance(curve,Part.Ellipse):
                ellipses.append({'part':key,'major_radius_mm':curve.MajorRadius,
                                 'minor_radius_mm':curve.MinorRadius,'centre_mm':list(curve.Center)})
    springradii=sorted(set(round(f.Surface.Radius,9) for f in s('10_Suspension_AL').Faces
                           if isinstance(f.Surface,Part.Cylinder) and f.Surface.Radius>10))
    fb=P('FloorHeight')-P('FloorThickness')
    webz=fb-P('SolebarDepth')/2
    webints=line_intervals(s('06_Solebar_L'),(0,-20,webz),(0,-10,webz),1)
    flangeints=line_intervals(s('06_Solebar_L'),(0,-14.9,fb-.6),(0,-14.9,fb+.2),2)
    return {
      'headstock_face_length_mm':headstock_outer_face(s('08_Headstock_B'),1)-headstock_outer_face(s('08_Headstock_A'),-1),
      'over_buffer_faces_mm':max(v[3] for v in bbs.values())-min(v[0] for v in bbs.values()),
      'wheelbase_from_bearing_axes_mm':max(bax)-min(bax),
      'bearing_axis_heights_mm':baz,
      'roof_maximum_width_mm':bound(roof)[4]-bound(roof)[1],
      'roof_crown_away_from_seams_mm':roofints[-1][1],
      'roof_final_maximum_including_seams_mm':bound(roof)[5],
      'floor_upper_datum_mm':floorints[-1][1],
      'buffer_axis_height_mm':cc['24_Buffer_AL'][2],
      'buffer_spacing_mm':cc['24_Buffer_AR'][1]-cc['24_Buffer_AL'][1],
      'buffer_head_width_mm':bbs['24_Buffer_AL'][4]-bbs['24_Buffer_AL'][1],
      'buffer_head_height_mm':bbs['24_Buffer_AL'][5]-bbs['24_Buffer_AL'][2],
      'side_wall_L_mm':leftwall,'side_wall_R_mm':rightwall,
      'end_wall_samples_mm':[b-a for a,b in xints],
      'floor_plate_sample_mm':floorints[-1][1]-floorints[-1][0],
      'roof_radial_crown_sample_mm':roofints[-1][1]-roofints[-1][0],
      'door_plain_sample_mm':max(b-a for a,b in doorints),
      'carrier_back_wall_sample_mm':sum(b-a for a,b in backints),
      'door_openings':openings,'roof_side_gaps_mm':gaps,'bearing_seats':bearing,
      'probe_intervals_mm':{'sidewalls':sideints,'ends':xints,'floor':floorints,'roof':roofints,
                            'door':doorints,'roof_lips':ry,'body_at_lips':by,'bearing_back':backints},
      'native_roof_cylinders':cyl_faces(roof,axis=(1,0,0)),
      'native_buffer_ellipses':ellipses,'native_buffer_spheres':spheres,
      'native_spring_leaf_radii_mm':springradii,
      'solebar_web_sample_mm':sum(b-a for a,b in webints),
      'solebar_top_flange_sample_mm':sum(b-a for a,b in flangeints),
    }


class Audit:
    def __init__(self,args):
        self.args=args;self.root=args.root.resolve();self.master=self.root/'BR_Ferry_Van_R01.FCStd'
        self.work=self.root/'records/testing';self.work.mkdir(parents=True,exist_ok=True)
        self.path=self.root/'records'/('native_validation.json' if args.phase=='all' else 'native_'+args.phase+'.json')
        self.report={'schema':'BR-Ferry-independent-native-validation-1','phase':args.phase,'started_utc':utc(),
          'master':str(self.master.relative_to(self.root)),'master_sha256':sha(self.master),
          'validator_sha256':sha(__file__),'runtime':App.Version(),'occ':Part.OCC_VERSION,
          'method':'Stock FreeCAD and Part; project source builders/helpers never imported. Disposable native copies only.',
          'checks':[],'details':{},'status':'RUNNING','physical_status':'NOT RUN'}
    def write(self):
        self.path.write_text(json.dumps(self.report,indent=2))
    def check(self,name,ok,**evidence):
        self.report['checks'].append({'name':name,'status':'PASS' if ok else 'FAIL',**evidence})
        self.write();print(('PASS ' if ok else 'FAIL ')+name,flush=True)
    def numeric(self,name,measured,expected,tol=TOL_MM,**extra):
        self.check(name,measured is not None and abs(measured-expected)<=tol,
                   measured_mm=measured,expected_mm=expected,tolerance_mm=tol,
                   delta_mm=None if measured is None else measured-expected,**extra)
    def open(self,path):
        d=App.openDocument(str(path));d.recompute();return d
    def shape_checks(self,d,label):
        snap=snapshot(d)
        physical=[(k,v) for k,v in snap.items() if v['role']!='reference']
        self.check(label+' printable parts and coupons valid single solids',
                   all(v['valid'] and v['solids']==1 for k,v in physical),
                   checked=len(physical),failures=[{'id':k,**v} for k,v in physical if not v['valid'] or v['solids']!=1])
        errors=[{'object':o.Name,'state':list(o.State),'status':o.getStatusString()} for o in d.Objects if 'Invalid' in o.State or 'Error' in o.State]
        self.check(label+' native states',not errors,errors=errors)
        return snap
    def links(self,d,label):
        rows=[]
        for ident,v in definitions(d).items():
            if v['role']=='coupon':continue
            source=v['object'];ss=source.Shape
            for pre in ['A_','E_']:
                q=d.getObject(pre+ident)
                if q is None:
                    rows.append({'id':ident,'link':pre+ident,'pass':False,'reason':'missing'});continue
                actual=q.Shape;expected=ss.copy();expected.Placement=q.LinkPlacement.multiply(expected.Placement)
                bv=max(abs(a-b) for a,b in zip(bound(actual),bound(expected)))
                dv=abs(actual.Volume-ss.Volume)
                good=q.LinkedObject==source and bv<TOL_MM and dv<max(1e-5,abs(ss.Volume)*1e-8)
                rows.append({'id':ident,'link':q.Name,'target':q.LinkedObject.Name,
                             'offset_mm':list(q.LinkPlacement.Base),'bound_delta_mm':bv,
                             'volume_delta_mm3':dv,'pass':good})
        self.check(label+' linked arrangements match their definitions',all(r['pass'] for r in rows),
                   count=len(rows),failures=[r for r in rows if not r['pass']])
        return rows
    def baseline(self,d):
        snap=self.shape_checks(d,'Saved master');self.report['details']['baseline_shapes']=snap
        self.report['details']['baseline_links']=self.links(d,'Saved master')
        python=[{'name':o.Name,'type':o.TypeId} for o in d.Objects if 'Python' in o.TypeId]
        self.check('Self-contained native construction',not python,python_objects=python,
                   object_count=len(d.Objects),object_types=dict(collections.Counter(o.TypeId for o in d.Objects)))
        if not self.args.skip_force:
            for o in d.Objects:o.touch()
            d.recompute()
            forced=self.shape_checks(d,'Forced native recompute')
            self.check('Forced recompute preserves native geometry',not compare(snap,forced),differences=compare(snap,forced))
        p=probes(d);self.report['details']['principal_and_wall_probes']=p
        P=lambda key:value(d,key)
        for name,key,expected in [
          ('Length over actual headstock faces','headstock_face_length_mm',P('FrameLength')),
          ('Length over actual buffer faces','over_buffer_faces_mm',P('FrameLength')+2*P('BufferProjection')),
          ('Wheelbase from final bearing-seat axes','wheelbase_from_bearing_axes_mm',P('Wheelbase')),
          ('Roof chord width','roof_maximum_width_mm',P('RoofWidth')),
          ('Roof crown away from raised seams','roof_crown_away_from_seams_mm',P('RoofCrown')),
          ('Floor upper datum','floor_upper_datum_mm',P('FloorHeight')),
          ('Buffer centre height','buffer_axis_height_mm',P('BufferHeight')),
          ('Buffer transverse centres','buffer_spacing_mm',P('BufferSpacing')),
          ('Oval buffer width','buffer_head_width_mm',P('BufferHeadWidth')),
          ('Oval buffer height','buffer_head_height_mm',P('BufferHeadHeight')),
          ('Body wall left selected section','side_wall_L_mm',P('Wall')),
          ('Body wall right selected section','side_wall_R_mm',P('Wall')),
          ('Floor thickness selected section','floor_plate_sample_mm',P('FloorThickness')),
          ('Roof radial thickness at crown','roof_radial_crown_sample_mm',P('RoofThickness')),
          ('Door thickness selected plain section','door_plain_sample_mm',P('DoorThickness')),
        ]:self.numeric(name,p[key],expected)
        for side in ['L','R']:
            self.numeric('Door clear gap '+side,p['door_openings'][side]['gap_mm'],P('DoorOpening'))
            self.numeric('Door clear height '+side,p['door_openings'][side]['height_mm'],P('DoorHeight'),
                         scope='Final shell vertical section at doorway centre, measured above the final floor upper face.')
            self.numeric('Roof locator side gap '+side,p['roof_side_gaps_mm'][side],P('JointClearance'))
        for ident,row in p['bearing_seats'].items():
            self.numeric(ident+' bore diameter from final cylindrical faces',row['bore_diameter_mm'],P('BearingDiameter'))
        sourcepath=self.root/'records/dimensions_source_data.json'
        if sourcepath.exists():
            sd=json.loads(sourcepath.read_text());den=sd['scale_denominator']
            self.report['details']['dimensional_reference']={'file':str(sourcepath.relative_to(self.root)),
              'sha256':sha(sourcepath),'source':sd['source'],'scale_denominator':den,
              'scope':'Agreement with the recorded transcription of inspected design sheet; not an independent prototype survey.'}
            self.check('Scale metadata equals the specified 1:76.2 denominator',abs(P('Scale')-76.2)<1e-12,
                       measured_denominator=P('Scale'),expected_denominator=76.2,
                       scope='Informational dimensionless metadata; model dimensions are already converted to millimetres.')
            mapping={'LengthOverHeadstocks':'headstock_face_length_mm','LengthOverBuffers':'over_buffer_faces_mm',
              'Wheelbase':'wheelbase_from_bearing_axes_mm','OverallHeightAboveRail':'roof_crown_away_from_seams_mm',
              'FloorHeightAboveRail':'floor_upper_datum_mm','BufferHeightAboveRail':'buffer_axis_height_mm',
              'BufferCentreSpacing':'buffer_spacing_mm','BufferHeadWidth':'buffer_head_width_mm','BufferHeadHeight':'buffer_head_height_mm'}
            for name,key in mapping.items():
                full=sd['parameters'][name]['prototype_mm']
                self.numeric('Published design / 76.2: '+name,p[key],full/76.2,
                             prototype_mm=full,reference=sd['source'])
            for side in ['L','R']:
                self.numeric('Published design / 76.2: DoorOpeningHeight '+side,
                             p['door_openings'][side]['height_mm'],sd['parameters']['DoorOpeningHeight']['prototype_mm']/76.2,
                             prototype_mm=sd['parameters']['DoorOpeningHeight']['prototype_mm'],reference=sd['source'])
        self.check('Rail datum agrees with nominal wheel radius at all bearing axes',
                   all(abs(z-P('WheelDiameter')/2)<TOL_MM for z in p['bearing_axis_heights_mm']),
                   bearing_axis_heights_mm=p['bearing_axis_heights_mm'],expected_mm=P('WheelDiameter')/2,
                   scope='Rail Z=0 is a design coordinate; tyre and rail contact remains untested.')
        self.check('Selected bearing back-wall section remains material',p['carrier_back_wall_sample_mm']>=.5,
                   measured_mm=p['carrier_back_wall_sample_mm'],criterion_mm=.5)
        roofradii={round(x['radius_mm'],6) for x in p['native_roof_cylinders']}
        self.check('Roof retains true analytic inner and outer cylindrical faces',
                   round(P('RoofRadius'),6) in roofradii and round(P('RoofRadius')-P('RoofThickness'),6) in roofradii,
                   radii_mm=sorted(roofradii))
        ell=p['native_buffer_ellipses']
        self.check('All four oval buffer heads retain analytic ellipse edges',
                   len(set(x['part'] for x in ell))==4 and all(abs(x['major_radius_mm']*2-P('BufferHeadWidth'))<TOL_MM and
                     abs(x['minor_radius_mm']*2-P('BufferHeadHeight'))<TOL_MM for x in ell),
                   inspected_edges=ell,
                   scope='True rear oval boundary retained; intersection of the convex face with the oval edge need not itself be an ellipse.')
        if hasattr(d.Parameters,'BufferFaceRadius'):
            spheres=p['native_buffer_spheres']
            self.check('All four buffer contact faces retain true analytic spherical curvature',
                       len(set(x['part'] for x in spheres))==4 and
                       all(abs(x['radius_mm']-P('BufferFaceRadius'))<TOL_MM for x in spheres),
                       measured_surfaces=spheres,expected_radius_mm=P('BufferFaceRadius'),
                       scope='Verification of the chosen inferred surface, not a published prototype radius.')
        sr=p['native_spring_leaf_radii_mm']
        self.numeric('Selected spring leaf radial material from analytic faces',
                     sr[-1]-sr[0] if len(sr)==2 else None,P('SpringLeafThickness'),
                     coverage='One complete cosmetic spring pack; separated leaf bands are locally supported by the centre clip and rear bridges.')
        self.numeric('Selected solebar web thickness',p['solebar_web_sample_mm'],P('SolebarWeb'))
        self.numeric('Selected solebar top flange thickness',p['solebar_top_flange_sample_mm'],.30)
        phys={k:v['object'].Shape for k,v in definitions(d).items() if v['role']=='physical'}
        overall=[min(bound(s)[i] for s in phys.values()) for i in range(3)]+[max(bound(s)[i] for s in phys.values()) for i in range(3,6)]
        self.report['details']['assembled_printed_bounds_mm']=overall
        self.check('Model fitted width stays within published extreme-width envelope',overall[4]-overall[1]<=P('OverallWidth')+TOL_MM,
                   measured_mm=overall[4]-overall[1],published_limit_mm=P('OverallWidth'),
                   scope='Envelope ceiling only; no claim that an unmeasured projection exactly fills the published maximum.')
        self.report['details']['wall_coverage']='Selected two sidewalls, both end-wall centre sections, one floor section, one plain door section, crown roof thickness, one blind bearing back wall, solebar web and flange and one leaf-pack analytic radial thickness. Not a global minimum-wall certification; physically printing delicate sections remains NOT RUN.'
        self.collisions(d,phys)
        self.sweeps(d,phys)
        trial=self.work/'baseline_reopened.FCStd';d.saveAs(str(trial));App.closeDocument(d.Name);d=self.open(trial)
        reopened=self.shape_checks(d,'Saved copy reopened')
        self.check('Save close reopen preserves baseline geometry',not compare(snap,reopened),differences=compare(snap,reopened))
        self.links(d,'Saved copy reopened')
        return d
    def collisions(self,d,phys):
        rows=[];keys=list(phys)
        bounds={k:s.optimalBoundingBox(False,False) for k,s in phys.items()}
        for i,a in enumerate(keys):
            for b in keys[i+1:]:
                sa,sb=phys[a],phys[b]
                if not bounds[a].intersect(bounds[b]):continue
                common=sa.common(sb);volume=sum(abs(x.Volume) for x in common.Solids)
                if volume>TOL_VOLUME:rows.append({'a':a,'b':b,'intersection_mm3':volume})
        self.report['details']['physical_intersections']=rows
        self.check('Distinct physical printable components have no finite-volume interference',not rows,
                   pair_count=len(keys)*(len(keys)-1)//2,volume_threshold_mm3=TOL_VOLUME,interferences=rows,
                   scope='Touching glue/contact faces allowed; no positive overlap has been automatically excused as intentional.')
        wheel=[]
        for ident,v in definitions(d).items():
            if not ident.startswith('REF_Wheelset_'):continue
            for k,s in phys.items():
                if not bounds[k].intersect(v['object'].Shape.optimalBoundingBox(False,False)):continue
                common=s.common(v['object'].Shape);vol=sum(abs(x.Volume) for x in common.Solids)
                if vol>TOL_VOLUME:wheel.append({'wheelset':ident,'part':k,'intersection_mm3':vol})
        self.report['details']['wheel_envelope_intersections']=wheel
        self.check('Nominal wheel and shaft envelopes clear printed components',not wheel,
                   interferences=wheel,volume_threshold_mm3=TOL_VOLUME,
                   scope='Only the recorded nominal envelopes; actual wheel profile, bearings, points and wheel/rail contact untested.')
    def sweeps(self,d,phys):
        cases=[('Roof upward removal',['02_Roof'],[],(0,0,1),[0,.25,.5,1,2,4,8,16,32])]
        for end in ['A','B']:
            cases.append(('Wheelset '+end+' and carrier downward removal',['14_Bearing_'+end+'L','14_Bearing_'+end+'R'],
                          ['REF_Wheelset_'+end],(0,0,-1),[0,.25,.5,1,2,4,8,16]))
        results=[];defs=definitions(d)
        for name,moving,refs,direction,offsets in cases:
            print('SERVICE_PATH_START '+name,flush=True)
            # Keep moving components separate. Their assembled relative positions
            # already share the document datum, so no geometric fusion/compound
            # is needed to test a rigid group translation.
            moving_shapes={k:phys[k] for k in moving}
            moving_shapes.update({k:defs[k]['object'].Shape for k in refs})
            rows=[]
            for offset in offsets:
                print('SERVICE_PATH_SAMPLE '+name+' '+str(offset),flush=True)
                overlaps=[]
                for moving_id,shape in moving_shapes.items():
                    shifted=shape.copy();shifted.translate(V(*direction)*offset)
                    for k,s in phys.items():
                        if k in moving or not shifted.optimalBoundingBox(False,False).intersect(s.optimalBoundingBox(False,False)):continue
                        common=shifted.common(s);vol=sum(abs(x.Volume) for x in common.Solids)
                        if vol>TOL_VOLUME:overlaps.append({'moving_part':moving_id,'static_part':k,'intersection_mm3':vol})
                rows.append({'travel_mm':offset,'interferences':overlaps})
            results.append({'name':name,'moving_parts':moving,'references':refs,'direction':direction,'samples':rows})
            self.check(name+' sampled path',not any(r['interferences'] for r in rows),samples=rows,
                       scope='Sampled translations after releasing retaining hardware. No continuous collision-free-path proof or physical fit claim.')
        self.report['details']['service_path_samples']=results
    def edits(self,d):
        baseline=snapshot(d);baseprobes=probes(d);trials=[]
        configs=[('FrameLength',value(d,'FrameLength')+2.0),('DoorOpening',value(d,'DoorOpening')+1.0),
                 ('Wall',1.15),('JointClearance',.20),('BearingDiameter',2.25),('Explode',.5)]
        for alias,new in configs:
            P=d.Parameters;cell=P.getCellFromAlias(alias);old=P.getContents(cell)
            oldnum=value(d,alias);t=time.time();P.set(cell,str(new)+('' if alias=='Explode' else ' mm'));d.recompute()
            edited=self.shape_checks(d,'Edit '+alias);links=self.links(d,'Edit '+alias);ep=probes(d)
            if alias=='FrameLength':
                actual=ep['headstock_face_length_mm']-baseprobes['headstock_face_length_mm'];expect=new-oldnum
            elif alias=='DoorOpening':
                actual=ep['door_openings']['L']['gap_mm']-baseprobes['door_openings']['L']['gap_mm'];expect=new-oldnum
            elif alias=='Wall':actual=ep['side_wall_L_mm']-baseprobes['side_wall_L_mm'];expect=new-oldnum
            elif alias=='JointClearance':actual=ep['roof_side_gaps_mm']['L']-baseprobes['roof_side_gaps_mm']['L'];expect=new-oldnum
            elif alias=='BearingDiameter':
                actual=ep['bearing_seats']['14_Bearing_AL']['bore_diameter_mm']-baseprobes['bearing_seats']['14_Bearing_AL']['bore_diameter_mm'];expect=new-oldnum
            else:
                actual=d.getObject('E_02_Roof').LinkPlacement.Base.z
                expect=50*new
            self.numeric('Meaningful native geometry response '+alias,actual,expect)
            changed=compare(baseline,edited)
            if alias=='Explode':
                self.check('Explosion changes presentation only',not changed,definition_differences=changed)
            else:
                self.check('Edit '+alias+' changes a physical definition',any(x.get('id') in definitions(d) and definitions(d)[x['id']]['role']=='physical' for x in changed),changed_definitions=[x.get('id') for x in changed])
            trial={'alias':alias,'original_cell':old,'edited_value':new,'ordinary_recompute_seconds':time.time()-t,
                   'measured_delta_or_position_mm':actual,'expected_delta_or_position_mm':expect,
                   'changed_definitions':changed,'edited_probes':ep,'links':links}
            P.set(cell,old);d.recompute()
            restored=self.shape_checks(d,'Restored '+alias);differences=compare(baseline,restored)
            self.check('Same document restores '+alias,not differences,differences=differences)
            self.links(d,'Restored '+alias)
            path=self.work/('restored_'+alias+'.FCStd');d.saveAs(str(path));App.closeDocument(d.Name);d=self.open(path)
            reopened=self.shape_checks(d,'Reopened restored '+alias);differences=compare(baseline,reopened)
            self.check('Restored '+alias+' survives save close reopen',not differences,differences=differences)
            self.links(d,'Reopened restored '+alias)
            trial['restored_saved_copy']=str(path.relative_to(self.root));trial['restored_saved_sha256']=sha(path)
            trials.append(trial);self.report['details']['parameter_trials']=trials;self.write()
        return d
    def run(self):
        self.write();temp=self.work/'input_copy.FCStd';shutil.copy2(self.master,temp);d=self.open(temp)
        try:
            if self.args.phase in ['baseline','all']:d=self.baseline(d)
            if self.args.phase in ['edits','all']:d=self.edits(d)
            App.closeDocument(d.Name)
            self.check('Delivered master remains byte-for-byte unchanged',sha(self.master)==self.report['master_sha256'],after_sha256=sha(self.master))
            self.report['status']='FAIL' if any(x['status']=='FAIL' for x in self.report['checks']) else 'PASS'
        except Exception as e:
            import traceback
            self.report['status']='FAIL';self.report['exception']=repr(e);self.report['traceback']=traceback.format_exc()
            try:App.closeDocument(d.Name)
            except:pass
            print(self.report['traceback'],flush=True)
        self.report['finished_utc']=utc()
        self.report['not_run']=['Physical printing','Washing and curing','Bought hardware measurement and cured fit',
             'Transfer application','Physical assembly and track running','Global minimum-wall analysis',
             'Actual wheel/rail contact and coupled reverse-curve behaviour']
        self.report['check_count']=len(self.report['checks'])
        self.report['passed_check_count']=sum(x['status']=='PASS' for x in self.report['checks'])
        self.report['failed_check_count']=sum(x['status']=='FAIL' for x in self.report['checks'])
        self.write()
        summary=self.path.with_name(self.path.stem+'_summary.txt')
        lines=['BR Ferry Van R01 independent native verification',
               'Digital status: '+self.report['status'],
               'Master SHA-256: '+self.report['master_sha256'],
               'Checks: %d PASS, %d FAIL'%(self.report['passed_check_count'],self.report['failed_check_count']),
               'Scope: stock FreeCAD saved geometry and parameter/assembly checks; no physical qualification.',
               '']
        detail=self.report['details'];p=detail.get('principal_and_wall_probes',{})
        if p:
            lines+=['MEASURED DELIVERY GEOMETRY (mm)',
                    'Datum: longitudinal X, transverse Y, rail top Z=0; Side L negative Y, End A negative X.',
                    'Reference: VJ002A transcription in dimensions_source_data.json; scale 1:76.2.']
            for label,key in [
              ('Headstock outside faces','headstock_face_length_mm'),('Buffer outside faces','over_buffer_faces_mm'),
              ('Wheelbase from bearing-seat axes','wheelbase_from_bearing_axes_mm'),('Roof chord','roof_maximum_width_mm'),
              ('Roof crown excluding raised seams','roof_crown_away_from_seams_mm'),
              ('Roof maximum including seams','roof_final_maximum_including_seams_mm'),
              ('Floor upper datum','floor_upper_datum_mm'),('Buffer axis height','buffer_axis_height_mm'),
              ('Buffer transverse centres','buffer_spacing_mm'),('Buffer head width','buffer_head_width_mm'),
              ('Buffer head height','buffer_head_height_mm'),('Left sidewall sample','side_wall_L_mm'),
              ('Right sidewall sample','side_wall_R_mm'),('Floor sample','floor_plate_sample_mm'),
              ('Roof radial crown sample','roof_radial_crown_sample_mm'),('Plain door sample','door_plain_sample_mm'),
              ('Blind-bearing backwall sample','carrier_back_wall_sample_mm'),
              ('Solebar web sample','solebar_web_sample_mm'),('Solebar flange sample','solebar_top_flange_sample_mm')]:
                if key in p:lines.append('%s: %.9f'%(label,p[key]))
            lines+=['Door opening L/R: %.9f / %.9f'%(p['door_openings']['L']['gap_mm'],p['door_openings']['R']['gap_mm']),
                    'Door clear height above measured floor L/R: %.9f / %.9f'%(p['door_openings']['L']['height_mm'],p['door_openings']['R']['height_mm']),
                    'Roof locator clearance L/R, PER SIDE: %.9f / %.9f'%(p['roof_side_gaps_mm']['L'],p['roof_side_gaps_mm']['R']),
                    detail.get('wall_coverage',''),'']
        trials=detail.get('parameter_trials',[])
        if trials:
            lines+=['ORDINARY NATIVE RECOMPUTE TRIALS',
                    'Each edit was measured, restored in the same document, saved, closed and reopened.']
            for tr in trials:
                lines.append('%s: %s -> %s; measured delta/position %.9f mm; expected %.9f mm; %d definition changes.'%
                    (tr['alias'],tr['original_cell'],tr['edited_value'],tr['measured_delta_or_position_mm'],
                     tr['expected_delta_or_position_mm'],len(tr['changed_definitions'])))
            lines+=['Explosion is a placement-only presentation control; it changes no component definition.','']
        if 'physical_intersections' in detail:
            lines+=['ASSEMBLY INSPECTION',
              'Physical component overlaps above 0.000001 mm^3: %d'%len(detail['physical_intersections']),
              'Nominal wheel/shaft envelope overlaps above 0.000001 mm^3: %d'%len(detail.get('wheel_envelope_intersections',[])),
              'Service paths are sampled translations after releasing retaining hardware; they do not prove a continuous path or cured fit.','']
        lines+=['COMPLETE CHECK INVENTORY']
        lines.extend(c['status']+' | '+c['name'] for c in self.report['checks'])
        lines+=['']+['NOT RUN | '+x for x in self.report['not_run']]
        if 'exception' in self.report:lines+=['ERROR | '+self.report['exception']]
        summary.write_text('\n'.join(lines)+'\n')
        print('RESULT',self.report['status'],self.report['passed_check_count'],self.report['failed_check_count'],flush=True)
        return 0 if self.report['status']=='PASS' else 2


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root',type=Path,default=ROOT)
    ap.add_argument('--phase',choices=['baseline','edits','all'],default='all')
    ap.add_argument('--skip-force',action='store_true',help='Skip force-touch baseline where a prior same-geometry force check is retained.')
    args=ap.parse_args()
    sys.exit(Audit(args).run())
