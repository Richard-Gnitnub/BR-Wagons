#!/usr/bin/env python3
"""Independent checks of the saved OTA Ex-VDA R01 document.

No builder or custom geometry module is imported. Ordinary parameter edits use
an isolated copy; delivered master and donor are opened without saving. Tests
measure actual native shapes, boolean intersections and linked placements.

Run with FreeCAD's Python environment, for example:
  /usr/bin/python3 source/verify_ota_independent.py --phase baseline
  /usr/bin/python3 source/verify_ota_independent.py --phase edits
  /usr/bin/python3 source/verify_ota_independent.py --phase reuse --donor PATH

A PASS means only the stated digital criterion passed. Exact prototype detail,
actual purchased hardware, printing, washing, curing, assembly and running are
not certified. All dimensions are millimetres and volumes are cubic millimetres.
"""
import argparse, hashlib, itertools, json, math, os, re, shutil, sys, time, traceback
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
for p in ['/usr/lib/freecad/lib','/usr/lib/freecad-python3/lib','/usr/share/freecad/Mod']:
    if p not in sys.path and Path(p).exists(): sys.path.append(p)
import FreeCAD as App
import Part, Sketcher, PartDesign

ROOT=Path(__file__).resolve().parents[1]
LINEAR_TOL=1e-5
VOLUME_TOL=1e-5
V=App.Vector

def digest(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def bb(shape):
    b=shape.optimalBoundingBox(False,False)
    return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]
def getshape(obj):
    if hasattr(obj,'Shape'): return obj.Shape
    return Part.getShape(obj)
def num(sheet,alias):
    try:q=getattr(sheet,alias)
    except AttributeError:
        cell=sheet.getCellFromAlias(alias)
        if not cell:raise
        raw=sheet.get(cell)
        if str(raw).startswith('='):q=sheet.evalExpression(str(raw)[1:])
        else:
            try:q=App.Units.Quantity(str(raw))
            except Exception:q=float(raw)
    return float(q.Value if hasattr(q,'Value') else q)
def close(doc):
    if doc is not None and doc.Name in App.listDocuments(): App.closeDocument(doc.Name)
def errors(doc):
    return [{'object':o.Name,'state':list(o.State),'detail':o.getStatusString()}
      for o in doc.Objects if any(x in o.State for x in ['Invalid','Error'])]
def descendants(group):
    out=[]
    for o in group.Group:
        if o.TypeId=='App::DocumentObjectGroup': out.extend(descendants(o))
        else: out.append(o)
    return out

def components(doc,group='ComponentDefinitions'):
    g=doc.getObject(group)
    if g is None: return {}
    result={}
    for o in descendants(g):
        ident=str(getattr(o,'PartID',o.Name))
        if ident in result: raise ValueError('Duplicate PartID '+ident)
        result[ident]=o
    return result

def shapeinfo(obj):
    s=getshape(obj);null=s.isNull()
    return {'name':obj.Name,'type':obj.TypeId,'null':null,
      'valid':False if null else s.isValid(),'solids':len(s.Solids),
      'faces':len(s.Faces),'volume_mm3':0.0 if null else s.Volume,
      'bbox_mm':None if null else bb(s)}
def snapshot(parts): return {k:shapeinfo(o) for k,o in parts.items()}
def differences(a,b):
    out=[]
    for k,x in a.items():
        if k not in b: out.append({'id':k,'missing':True});continue
        y=b[k];dv=y['volume_mm3']-x['volume_mm3']
        db=max(abs(v-w) for v,w in zip(x['bbox_mm'],y['bbox_mm']))
        if abs(dv)>max(VOLUME_TOL,abs(x['volume_mm3'])*1e-9) or db>LINEAR_TOL:
            out.append({'id':k,'volume_delta_mm3':dv,'bbox_max_delta_mm':db})
    return out

def sheetvalues(sheet):
    out={}
    for c in sheet.getNonEmptyCells():
        alias=sheet.getAlias(c)
        if alias:
            try:out[alias]=num(sheet,alias)
            except Exception:out[alias]=sheet.get(c)
    return out

def cylinder_axes(obj,radius,axis='y'):
    out=[]
    for f in getshape(obj).Faces:
        s=f.Surface
        if isinstance(s,Part.Cylinder) and abs(s.Radius-radius)<LINEAR_TOL and abs(abs(getattr(s.Axis,axis))-1)<LINEAR_TOL:
            c=s.Center;v=[c.x,c.y,c.z]
            if not any(max(abs(a-b) for a,b in zip(v,w))<LINEAR_TOL for w in out):out.append(v)
    return out

def principal(doc,parts):
    p=doc.Parameters;result={}
    all_bounds=[bb(getshape(o)) for o in parts.values()]
    if all_bounds:
        result['maximum_printable_assembly_width_mm']=max(b[4] for b in all_bounds)-min(b[1] for b in all_bounds)
        result['maximum_printable_assembly_y_limits_mm']=[min(b[1] for b in all_bounds),max(b[4] for b in all_bounds)]
    headstocks=[bb(getshape(o)) for k,o in parts.items() if k.startswith('Headstock_')]
    if len(headstocks)==2:result['headstock_front_spacing_mm']=max(b[3] for b in headstocks)-min(b[0] for b in headstocks)
    buffers=[o for k,o in parts.items() if 'buffer' in k.lower()]
    if buffers:
        bounds=[bb(getshape(o)) for o in buffers]
        result['buffer_front_span_mm']=max(b[3] for b in bounds)-min(b[0] for b in bounds)
        result['buffer_count']=len(buffers)
        head_centres=[]
        for obj in buffers:
            for f in getshape(obj).Faces:
                if isinstance(f.Surface,Part.Sphere):
                    c=f.Surface.Center;value=[c.x,c.y,c.z]
                    if not any(max(abs(a-b) for a,b in zip(value,v))<LINEAR_TOL for v in head_centres):head_centres.append(value)
        if len(head_centres)==4:
            result['buffer_sphere_centres_mm']=head_centres
            result['buffer_head_spacing_mm']=max(v[1] for v in head_centres)-min(v[1] for v in head_centres)
            result['buffer_axis_height_mm']=sum(v[2] for v in head_centres)/4
            result['buffer_axis_height_spread_mm']=max(v[2] for v in head_centres)-min(v[2] for v in head_centres)
    centres=[]
    if p.getCellFromAlias('BearingDiameter'):
        for k,o in parts.items():
            if 'bearing' in k.lower() and 'coupon' not in k.lower():
                centres.extend(cylinder_axes(o,num(p,'BearingDiameter')/2))
    if centres:
        xs=sorted(set(round(v[0],7) for v in centres));result['bearing_cup_axes_mm']=centres
        result['wheelbase_between_cup_axes_mm']=max(xs)-min(xs)
    stakes=[(k,o) for k,o in parts.items() if any(t in k.lower() for t in ('stanchion','stake')) and not any(t in k.lower() for t in ('socket','pocket','coupon','strip','retention','pin'))]
    if stakes:
        result['stanchions']={k:{'z_min':bb(getshape(o))[2],'z_max':bb(getshape(o))[5],'height':bb(getshape(o))[5]-bb(getshape(o))[2]} for k,o in stakes}
    return result

def link_report(doc,parts):
    report=[];bad=[]
    for ident,source in parts.items():
        links=[o for o in doc.Objects if o.TypeId=='App::Link' and o.LinkedObject==source and (o.Name.startswith('Assembled_') or o.Name.startswith('Exploded_'))]
        rec={'id':ident,'source':source.Name,'links':[]}
        if len(links)!=2:
            bad.append({'id':ident,'reason':'Expected one assembled and one exploded link','count':len(links)})
        for o in links:
            expected=getshape(source).copy()
            expected.transformShape(o.LinkPlacement.toMatrix(),True)
            actual=getshape(o)
            dv=actual.Volume-expected.Volume
            delta=max(abs(a-b) for a,b in zip(bb(actual),bb(expected)))
            ok=abs(dv)<max(VOLUME_TOL,abs(expected.Volume)*1e-9) and delta<LINEAR_TOL
            row={'name':o.Name,'volume_delta_mm3':dv,'bbox_delta_mm':delta,
              'offset_mm':list(o.LinkPlacement.Base),'rotation_quaternion':list(o.LinkPlacement.Rotation.Q),'follows_source':ok}
            rec['links'].append(row)
            if not ok:bad.append({'id':ident,'link':o.Name,'reason':'Linked shape does not agree with transformed source','measurements':row})
        report.append(rec)
    return {'parts':report,'failures':bad}

def bounds_overlap(a,b): return all(min(a[i+3],b[i+3])-max(a[i],b[i])>LINEAR_TOL for i in range(3))
def bounds_near(a,b,tol=LINEAR_TOL):return all(min(a[i+3],b[i+3])-max(a[i],b[i])>=-tol for i in range(3))

def collisions(parts,declared=None):
    """Any positive unapproved inter-part volume is a failure, never auto-repaired.

    Optional declarations must enumerate exact pairs with a reason. They remain
    explicit exceptions, with their measured volumes, rather than disappearing
    into a blanket PASS. Surface contact is distinguished from positive overlap.
    """
    declared=declared or []
    pair_notes={tuple(sorted(r['parts'])):r for r in declared if len(r.get('parts',[]))==2 and r.get('reason')}
    shapes={k:getshape(o) for k,o in parts.items()};bounds={k:bb(s) for k,s in shapes.items()}
    overlaps=[];contacts=[];exceptions=[];problems=[];boolean_count=0
    for a,b in itertools.combinations(parts,2):
        if not bounds_near(bounds[a],bounds[b]):continue
        if not bounds_overlap(bounds[a],bounds[b]):
            distance=shapes[a].distToShape(shapes[b])[0]
            if distance<LINEAR_TOL:contacts.append({'parts':[a,b],'minimum_distance_mm':distance,'kind':'surface contact','status':'PASS'})
            continue
        try:
            volume=shapes[a].common(shapes[b]).Volume;boolean_count+=1
            if volume>VOLUME_TOL:
                note=pair_notes.get(tuple(sorted((a,b))))
                rec={'parts':[a,b],'overlap_mm3':volume,'kind':'positive volume'}
                if note:
                    rec.update({'status':'NOT APPLICABLE','declaration':note,'qualification':'Documented intentional overlap; not a zero-interference PASS.'});exceptions.append(rec)
                else:rec['status']='FAIL';overlaps.append(rec)
            else:
                distance=shapes[a].distToShape(shapes[b])[0]
                if distance<LINEAR_TOL:contacts.append({'parts':[a,b],'minimum_distance_mm':distance,'volume_mm3':volume,'kind':'surface contact','status':'PASS'})
        except Exception as e:problems.append({'parts':[a,b],'error':repr(e),'status':'FAIL'})
    return {'total_pairs':len(parts)*(len(parts)-1)//2,'boolean_pairs':boolean_count,'unexpected_overlaps':overlaps,
      'surface_contacts':contacts,'declared_intentional_volume':exceptions,'calculation_errors':problems,
      'volume_tolerance_mm3':VOLUME_TOL,'scope':'All unique pairs of final printable vehicle components; coupons and reference hardware excluded.'}

def planar_crossings(shape,point,axis):
    """Coordinates of actual axial planar faces on one bounded probe line.

    A vertex-to-face distance confirms that a trimmed face contains the sample.
    This deliberately avoids solid/common/line Boolean operations, which exited
    the runtime during the first trial. It is a local face inspection, not a
    general ray tracer or global wall-thickness certificate.
    """
    i='xyz'.index(axis);out=[]
    for face in shape.Faces:
        surf=face.Surface
        if not isinstance(surf,Part.Plane) or abs(abs(getattr(surf.Axis,axis))-1)>LINEAR_TOL:continue
        b=bb(face)
        if any(not b[j]-LINEAR_TOL<=point[j]<=b[j+3]+LINEAR_TOL for j in range(3) if j!=i):continue
        q=list(point);q[i]=(b[i]+b[i+3])/2
        if face.distToShape(Part.Vertex(V(*q)))[0]>LINEAR_TOL:continue
        if not any(abs(v-q[i])<LINEAR_TOL for v in out):out.append(q[i])
    return sorted(out)

def pocket_probes(doc,parts):
    """Locate native rectangular cut tools driven by PocketClearance and measure
    open intervals in their actual final socket component, through pocket centre.
    Calibration/tool extents are reported separately from measured gaps.
    """
    p=doc.Parameters;tools=[]
    for o in doc.Objects:
        if o.TypeId!='Part::Box' or not re.fullmatch(r'OTA_PocketSocket[LR][0-9]+',o.Name):continue
        expr=' '.join(str(e) for _,e in getattr(o,'ExpressionEngine',[]))
        if 'PocketClearance' in expr:tools.append(o)
    probes=[]
    for tool in tools:
        tb=bb(getshape(tool));cx=(tb[0]+tb[3])/2;cy=(tb[1]+tb[4])/2
        # Mid-foot section avoids the floor of the pocket and its top lip.
        z=num(p,'FloorHeight')+1.0 if p.getCellFromAlias('FloorHeight') else tb[2]+.55*(tb[5]-tb[2])
        for ident,obj in parts.items():
            if not ident.startswith('Socket_Rail_'):continue
            sh=getshape(obj);ob=bb(sh)
            if not (ob[0]-1<cx<ob[3]+1 and ob[1]-1<cy<ob[4]+1 and ob[2]<z<ob[5]):continue
            measured={}
            for axis,i,other in [('x',0,cy),('y',1,cx)]:
                coordinate=cx if axis=='x' else cy
                crossings=planar_crossings(sh,[cx,cy,z],axis)
                lower=[v for v in crossings if v<coordinate-LINEAR_TOL]
                upper=[v for v in crossings if v>coordinate+LINEAR_TOL]
                if lower and upper:
                    limits=[max(lower),min(upper)]
                    measured[axis]={'gap_mm':limits[1]-limits[0],'limits_mm':limits,'actual_planar_face_coordinates_mm':crossings}
            if measured:
                probes.append({'tool':tool.Name,'part':ident,'section_z_mm':z,'tool_bbox_mm':tb,'measured':measured})
    return probes

def local_sections(doc,parts):
    p=doc.Parameters;result={};floor=num(p,'FloorHeight')
    decks={k:o for k,o in parts.items() if k.startswith('Deck_Panel_')}
    result['deck_planes']={k:{'bottom_z':bb(getshape(o))[2],'top_z':bb(getshape(o))[5],'bounding_thickness_mm':bb(getshape(o))[5]-bb(getshape(o))[2]} for k,o in decks.items()}
    ends=[o for k,o in parts.items() if k.startswith('Retained_End_')]
    if len(ends)==2:
        crossings=sorted(v for o in ends for v in planar_crossings(getshape(o),[0,0,floor+5],'x'))
        negative=[v for v in crossings if v<0];positive=[v for v in crossings if v>0]
        if negative and positive:
            limits=[max(negative),min(positive)]
            result['clear_inner_end_panel_spacing']={'gap_mm':limits[1]-limits[0],'limits_mm':limits,'actual_planar_face_coordinates_mm':crossings,'coverage':'Longitudinal planar face samples Y=0, Z=floor+5mm; inner panel planes only, not global minimum allowing projecting toe lands/seams.'}
    walls=[]
    for k,o in parts.items():
        if not re.fullmatch(r'Stanchion_[LR][0-9]+',k):continue
        b=bb(getshape(o));x=(b[0]+b[3])/2;y=(b[1]+b[4])/2;z=floor+10
        axes={}
        bores=[]
        for face in getshape(o).Faces:
            surf=face.Surface;fb=bb(face)
            if isinstance(surf,Part.Cylinder) and abs(abs(surf.Axis.z)-1)<LINEAR_TOL and fb[2]<z<fb[5] and abs(surf.Center.x-x)<LINEAR_TOL and abs(surf.Center.y-y)<LINEAR_TOL:
                bores.append({'radius_mm':surf.Radius,'axis_x_mm':surf.Center.x,'axis_y_mm':surf.Center.y})
        for axis,alias in [('x','StanchionSection'),('y','StanchionDepth')]:
            crossings=planar_crossings(getshape(o),[x,y,z],axis);coordinate=x if axis=='x' else y
            section=num(p,alias) if p.getCellFromAlias(alias) else num(p,'StanchionSection')
            expected=(section-num(p,'StanchionWireBore'))/2
            walls_here=[]
            if len(bores)==1 and len(crossings)==2:
                r=bores[0]['radius_mm'];walls_here=[coordinate-r-crossings[0],crossings[1]-coordinate-r]
            axes[axis]={'actual_planar_face_coordinates_mm':crossings,'sampled_walls_mm':walls_here,'expected_each_wall_mm':expected}
        walls.append({'id':k,'section_z':z,'bore_cylindrical_faces':bores,'axes':axes})
    result['reinforced_stanchion_wall_sections']=walls
    by_id={w['id']:w for w in walls};inner_widths=[]
    for index in range(1,9):
        left=by_id.get('Stanchion_L'+str(index));right=by_id.get('Stanchion_R'+str(index))
        if left and right:
            ly=left['axes']['y']['actual_planar_face_coordinates_mm'];ry=right['axes']['y']['actual_planar_face_coordinates_mm']
            if len(ly)==2 and len(ry)==2:inner_widths.append({'station':index,'inner_y_limits_mm':[max(ly),min(ry)],'width_mm':min(ry)-max(ly),'sample_z_mm':floor+10})
    result['stanchion_inner_plane_widths']=inner_widths
    result['coverage']='Specified line samples only. No global minimum wall-thickness certification.'
    return result

def carrier_head_checks(doc,parts):
    """Inspect the delivered floor/deck surfaces and an explicit idealised head.

    The candidate M1.6 ISO14581 screw has published maximum head diameter3.0mm
    and countersunk head height0.96mm. Its detailed rim/fillets are unmeasured.
    The reference here is a90-degree3.0mm cone terminating at1.6mm shaft diameter,
    plus a0.26mm neck: an engineering envelope, not a purchased-hardware test.
    """
    p=doc.Parameters;floor=getshape(parts['Structural_Floor']);rows=[]
    decks={k:getshape(o) for k,o in parts.items() if k.startswith('Deck_Panel_')}
    for face in floor.Faces:
        if not isinstance(face.Surface,Part.Cone):continue
        b=bb(face);cx=(b[0]+b[3])/2;cy=(b[1]+b[4])/2;circles=[]
        for edge in face.Edges:
            curve=edge.Curve
            if isinstance(curve,Part.Circle):
                value={'diameter_mm':2*curve.Radius,'z_mm':curve.Center.z}
                if value not in circles:circles.append(value)
        circles.sort(key=lambda v:v['z_mm'])
        if len(circles)!=2:continue
        low,high=circles;depth=high['z_mm']-low['z_mm']
        included=2*math.degrees(math.atan((high['diameter_mm']-low['diameter_mm'])/(2*depth)))
        cylinders=[]
        for f in floor.Faces:
            surf=f.Surface;fb=bb(f)
            if isinstance(surf,Part.Cylinder) and abs(surf.Center.x-cx)<LINEAR_TOL and abs(surf.Center.y-cy)<LINEAR_TOL and abs(surf.Radius-.95)<LINEAR_TOL:
                cylinders.append({'diameter_mm':2*surf.Radius,'z_min_mm':fb[2],'z_max_mm':fb[5],'web_mm':fb[5]-fb[2]})
        reliefs=[]
        for ident,shape in decks.items():
            for f in shape.Faces:
                surf=f.Surface;fb=bb(f)
                if isinstance(surf,Part.Cylinder) and abs(surf.Center.x-cx)<LINEAR_TOL and abs(surf.Center.y-cy)<LINEAR_TOL:
                    ceiling=fb[5];samples=[]
                    for label,x in [('centre',cx),('nearest_board_joint',round(cx/num(p,'DeckBoardPitch'))*num(p,'DeckBoardPitch'))]:
                        crossings=planar_crossings(shape,[x,cy,ceiling],'z')
                        upper=[v for v in crossings if v>ceiling+LINEAR_TOL]
                        samples.append({'sample':label,'x_mm':x,'y_mm':cy,'actual_z_planes_mm':crossings,'remaining_wall_mm':min(upper)-ceiling if upper else None})
                    reliefs.append({'part':ident,'diameter_mm':2*surf.Radius,'depth_mm':fb[5]-fb[2],'ceiling_z_mm':ceiling,'remaining_deck_samples':samples})
        # A nominal90-degree head seats0.10mm below the3.20mm mouth.
        top=high['z_mm']-(high['diameter_mm']-3.0)/2
        head=Part.makeCone(.8,1.5,.7,V(cx,cy,top-.7)).fuse(Part.makeCylinder(.8,.26,V(cx,cy,top-.96)))
        overlap_floor=head.common(floor).Volume
        overlap_deck={k:head.common(sh).Volume for k,sh in decks.items()}
        rows.append({'axis_xy_mm':[cx,cy],'native_cone_boundary_circles':circles,'countersink_depth_mm':depth,'included_angle_degrees':included,
          'actual_throat_cylinders':cylinders,'actual_deck_reliefs':reliefs,'idealised_head_top_z_mm':top,'idealised_head_floor_overlap_mm3':overlap_floor,
          'idealised_head_deck_overlaps_mm3':overlap_deck,'idealised_head_top_to_deck_relief_ceiling_mm':[r['ceiling_z_mm']-top for r in reliefs]})
    return {'seats':rows,'scope':'All four actual floor conical seats, throat cylinders and actual deck cylindrical reliefs; bounded remaining-wall samples at screw centre and closest board joint. Idealised head profile only. Physical screw seating, torque and thin-web strength NOT RUN.',
      'candidate_source':'https://www.accu.co.uk/api/product-datasheet?id=474255','candidate':'SHK-M1.6-4-V2-A2, ISO14581, T5, M1.6x4;3.0mm maximum diameter,0.96mm countersunk length. No purchase or measured sample claimed.'}

def bought_interface_checks(doc,parts):
    p=doc.Parameters;references={k:o for k,o in components(doc,'BoughtComponents').items() if k=='Air_Pipe_REFERENCE' or k.startswith('Screw_Coupling_')}
    intersections=[];problems=[];shapes={k:shapeinfo(o) for k,o in references.items()};booleans=0;wire_clearances={}
    for ident,reference in references.items():
        shape=getshape(reference);b=bb(shape)
        for part,obj in parts.items():
            target=getshape(obj)
            if not bounds_overlap(b,bb(target)):continue
            try:
                volume=shape.common(target).Volume;booleans+=1
                if volume>VOLUME_TOL:intersections.append({'reference':ident,'part':part,'intersection_mm3':volume})
            except Exception as ex:problems.append({'reference':ident,'part':part,'error':repr(ex)})
        if ident=='Air_Pipe_REFERENCE':
            for part in ['Structural_Floor','Headstock_A','Headstock_B','Disc_Brakes_A','Disc_Brakes_B','Distributor_Inferred']:
                wire_clearances[part]=shape.distToShape(getshape(parts[part]))[0]
    slots=[]
    for end,tag in [(-1,'A'),(1,'B')]:
        x=end*(num(p,'FrameLength')/2-num(p,'HeadstockThickness')/2);z=num(p,'BufferHeight');measurements={}
        for axis,coordinate in [('y',0),('z',z)]:
            crossing=planar_crossings(getshape(parts['Headstock_'+tag]),[x,0,z],axis)
            lower=[v for v in crossing if v<coordinate-LINEAR_TOL];upper=[v for v in crossing if v>coordinate+LINEAR_TOL]
            if lower and upper:
                limits=[max(lower),min(upper)];measurements[axis]={'limits_mm':limits,'opening_mm':limits[1]-limits[0],'actual_planar_faces_mm':crossing}
        slots.append({'end':tag,'sample_x_mm':x,'sample_z_mm':z,'measurements':measurements})
    return {'reference_shapes':shapes,'boolean_pairs':booleans,'intersections':intersections,'calculation_errors':problems,'air_wire_minimum_distances_mm':wire_clearances,'coupling_pilot_slots':slots,
      'qualification':'Nominal inferred wire route and approximate screw-coupling visual envelopes only; no measured product geometry or certified coupling articulation, shank retention or operational fit. Pilot slots are manufacturing starts for bought screw couplings, not NEM pockets.'}

class Record:
    def __init__(self,args):
        self.path=args.out;self.data={'scope':'Performed digital checks only. No physical manufacture or running test.','phase':args.phase,'verifier_sha256':digest(__file__),
          'native_runtime':App.Version(),'occ':Part.OCC_VERSION,'checks':[],'physical':{'status':'NOT RUN','items':['Printing','washing','curing','actual bearing/wheel measurements','assembly fit','stanchion durability','transfers','loaded stability','track running','slicer/support preparation']}}
    def add(self,name,status,evidence,criterion=None):
        self.data['checks'].append({'name':name,'status':status,'criterion':criterion,'evidence':evidence});self.save()
        print(status,name,flush=True)
    def check(self,name,ok,evidence,criterion=None):self.add(name,'PASS' if ok else 'FAIL',evidence,criterion)
    def save(self):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        self.path.write_text(json.dumps(self.data,indent=2,default=str))
    def finish(self):
        checks=self.data['checks'];self.data['counts']={k:sum(x['status']==k for x in checks) for k in ['PASS','FAIL','NOT RUN','NOT APPLICABLE']}
        self.data['status']='FAIL' if self.data['counts']['FAIL'] else 'PASS'
        self.data['completed_utc']=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime());self.save()

def baseline(args,R):
    d=App.openDocument(str(args.model));d.recompute();parts=components(d);coupons=components(d,'TrialCoupons');snap=snapshot(parts);csnap=snapshot(coupons)
    R.check('native_component_validity',bool(parts) and all(x['valid'] and x['solids']==1 for x in snap.values()),snap,'Every final vehicle component valid and exactly one solid')
    R.check('native_coupon_validity',bool(coupons) and all(x['valid'] and x['solids']==1 for x in csnap.values()),csnap)
    R.check('native_error_states',not errors(d),errors(d))
    custom=[{'name':o.Name,'type':o.TypeId} for o in d.Objects if o.TypeId.endswith('Python')]
    R.check('native_no_custom_geometry_proxy',not custom,custom)
    sk=[{'name':o.Name,'fully_constrained':o.FullyConstrained} for o in d.Objects if o.TypeId=='Sketcher::SketchObject']
    R.check('native_sketch_constraints',all(x['fully_constrained'] for x in sk),sk)
    R.data['parameters']=sheetvalues(d.Parameters);R.data['principal_measurements']=principal(d,parts);m=R.data['principal_measurements']
    if d.Parameters.getCellFromAlias('Scale'):R.check('scale_metadata_1_to_76_2',abs(num(d.Parameters,'Scale')-76.2)<1e-8,num(d.Parameters,'Scale'))
    else:R.add('global_scale_driver','NOT APPLICABLE','Scale is informational metadata rather than a global scaling control. Actual11250mm/6320mm prototype dimensions are independently checked below at1:76.2.')
    if 'buffer_front_span_mm' in m:R.check('measured_length_over_buffers',abs(m['buffer_front_span_mm']-11250/76.2)<LINEAR_TOL,{'actual_mm':m['buffer_front_span_mm'],'primary_target_mm':11250/76.2},'OT002A issue1:11250mm /76.2; assembly buffer front extrema')
    if 'wheelbase_between_cup_axes_mm' in m:R.check('measured_wheelbase',abs(m['wheelbase_between_cup_axes_mm']-6320/76.2)<LINEAR_TOL,{'actual_mm':m['wheelbase_between_cup_axes_mm'],'primary_target_mm':6320/76.2},'Actual cylindrical bearing-seat axes, not spreadsheet alone')
    dimensional_targets=[('maximum_printable_assembly_width_mm',2692,'measured_overall_width'),('headstock_front_spacing_mm',10210,'measured_headstock_spacing'),('buffer_head_spacing_mm',1740,'measured_buffer_spacing'),('buffer_axis_height_mm',1041,'measured_buffer_height')]
    for measure,prototype_mm,name in dimensional_targets:
        value=m.get(measure);R.check(name,value is not None and abs(value-prototype_mm/76.2)<LINEAR_TOL,{'actual_mm':value,'primary_target_mm':prototype_mm/76.2,'prototype_mm':prototype_mm,'scale_denominator':76.2},'Actual final native geometry compared with OT002A issue1. Overall width includes all printable vehicle fittings, not only nominal fascia dimensions.')
    analytic={}
    for ident,obj in parts.items():
        if ident.startswith('Retained_End_') or 'Buffer' in ident:
            types={}
            for face in getshape(obj).Faces:
                kind=type(face.Surface).__name__;types[kind]=types.get(kind,0)+1
            analytic[ident]=types
    curve_ok=bool(analytic) and all(v.get('Cylinder',0)>0 for k,v in analytic.items() if k.startswith('Retained_End_')) and all(v.get('Sphere',0)>0 for k,v in analytic.items() if 'Buffer' in k)
    R.check('underlying_curved_surfaces',curve_ok,analytic,'Retained-end crowns contain native cylindrical surfaces and buffer heads contain native spherical caps; distinct from display/export tessellation')
    lr=link_report(d,parts);R.check('assembled_exploded_link_agreement',not lr['failures'],lr)
    if not args.skip_collisions:
        fp=ROOT/'verification/intended_interferences.json';decl=json.loads(fp.read_text()) if fp.exists() else []
        if isinstance(decl,dict):decl=decl.get('pairs',[])
        cr=collisions(parts,decl)
        R.check('all_print_component_interferences',not cr['unexpected_overlaps'] and not cr['calculation_errors'],cr)
    else:R.add('all_print_component_interferences','NOT RUN','Requested --skip-collisions')
    wheels={o.Name:o for o in d.Objects if re.match(r'Bought(?:Axle|Wheel|Flange)',o.Name)}
    wr=[]
    for name,o in wheels.items():
        s=getshape(o);b=bb(s)
        for ident,p in parts.items():
            ps=getshape(p)
            if not bounds_overlap(b,bb(ps)):continue
            vol=s.common(ps).Volume
            if vol>VOLUME_TOL:wr.append({'reference':name,'part':ident,'intersection_mm3':vol})
    if wheels:R.check('assumed_wheelset_envelope_clearance',not wr,{'references':list(wheels),'intersections':wr,'qualification':'Only modelled nominal envelopes; actual tread, flange, back-to-back, pinpoint and motion not physically confirmed.'})
    else:R.add('assumed_wheelset_envelope_clearance','NOT RUN','No recognised BoughtAxle/Wheel/Flange reference geometry')
    bought=bought_interface_checks(d,parts)
    R.check('nominal_coupling_and_air_wire_envelopes',len(bought['reference_shapes'])==3 and all(s['valid'] for s in bought['reference_shapes'].values()) and not bought['intersections'] and not bought['calculation_errors'],bought,'Both approximate bought screw-coupling envelopes and inferred air-wire route have no positive-volume intersection with any printable vehicle component')
    measured_slots=bought['coupling_pilot_slots']
    R.check('actual_coupling_pilot_openings',len(measured_slots)==2 and all(abs(s['measurements'].get('y',{}).get('opening_mm',0)-1.2)<LINEAR_TOL and abs(s['measurements'].get('z',{}).get('opening_mm',0)-2.2)<LINEAR_TOL for s in measured_slots),measured_slots,'Actual final headstock planar faces define1.20mm width by2.20mm height at both pilot openings; no purchased-coupling fit certification')
    distances=bought['air_wire_minimum_distances_mm']
    R.check('air_wire_radial_clearance',len(distances)==6 and all(v>=.1-LINEAR_TOL for v in distances.values()),distances,'Native minimum surface distance from0.55mm nominal wire to final floor, both headstocks, both disc-pack supports and distributor at least0.10mm; specified clearance is radial')
    probes=pocket_probes(d,parts);R.data['baseline_pocket_sections']=probes
    gap_errors=[]
    for probe in probes:
        for axis,alias in [('x','StanchionSection'),('y','StanchionDepth')]:
            expected=num(d.Parameters,alias)+2*num(d.Parameters,'PocketClearance')
            measured=probe['measured'].get(axis,{}).get('gap_mm')
            if measured is None or abs(measured-expected)>LINEAR_TOL:gap_errors.append({'tool':probe['tool'],'axis':axis,'measured_mm':measured,'expected_mm':expected})
    R.check('actual_stanchion_socket_openings',len(probes)==16 and not gap_errors,{'pocket_count':len(probes),'failures':gap_errors,'measurements':probes},'Actual final rail pocket walls atfloor+1.0mm:16pockets,2.10mm longitudinal and1.60mm transverse full openings at0.15mm per-side clearance')
    sections=local_sections(d,parts);R.data['local_wall_sections']=sections
    dp=sections['deck_planes'];R.check('actual_deck_rail_datum',bool(dp) and all(abs(v['top_z']-1199/76.2)<LINEAR_TOL for v in dp.values()),dp,'Both removable deck top planes at1199/76.2mm above rail')
    if 'clear_inner_end_panel_spacing' in sections:
        en=sections['clear_inner_end_panel_spacing'];R.check('actual_end_panel_inner_spacing',abs(en['gap_mm']-10157/76.2)<LINEAR_TOL,en,'Selected panel section equals10157/76.2mm')
    sw=sections['reinforced_stanchion_wall_sections'];R.check('sampled_stanchion_bore_walls',bool(sw) and all(len(ax['sampled_walls_mm'])==2 and min(ax['sampled_walls_mm'])>=0.29 and all(abs(w-ax['expected_each_wall_mm'])<LINEAR_TOL for w in ax['sampled_walls_mm']) for v in sw for ax in v['axes'].values()),sw,'Both principal sections through each reinforcement bore: expected0.55mm longitudinal and0.30mm transverse walls for1.80x1.30mm post around0.70mm bore; sample coverage only, physical strength untested')
    widths=sections['stanchion_inner_plane_widths'];R.check('actual_inside_width_between_posts',len(widths)==8 and all(abs(v['width_mm']-2366/76.2)<LINEAR_TOL for v in widths),widths,'Actual opposing stanchion inner faces at10mm above deck equal2366/76.2mm. Low pocket projections and deck assembly gaps are separate geometry.')
    heads=carrier_head_checks(d,parts);hs=heads['seats']
    head_ok=len(hs)==4 and all(abs(h['countersink_depth_mm']-.65)<LINEAR_TOL and abs(h['included_angle_degrees']-90)<LINEAR_TOL and len(h['actual_throat_cylinders'])==1 and abs(h['actual_throat_cylinders'][0]['web_mm']-.20)<LINEAR_TOL and len(h['actual_deck_reliefs'])==1 and abs(h['actual_deck_reliefs'][0]['depth_mm']-.15)<LINEAR_TOL and abs(h['actual_deck_reliefs'][0]['diameter_mm']-3.5)<LINEAR_TOL and h['idealised_head_floor_overlap_mm3']<VOLUME_TOL and all(v<VOLUME_TOL for v in h['idealised_head_deck_overlaps_mm3'].values()) for h in hs)
    R.check('carrier_countersinks_and_deck_relief',head_ok,heads,'Four measured3.20/1.90mm90-degree floor seats0.65mm deep,0.20mm residual throat web;3.50mm deck underside reliefs0.15mm deep; idealised3.0mm head envelope has no positive-volume floor/deck intersection')
    R.add('global_minimum_wall_thickness','NOT RUN','No global thickness algorithm claimed. Local socket section measurements are recorded separately.')
    R.add('physical_axle_endplay','NOT RUN','Bearing cup effective tip depth and actual wheelset points are unmeasured; nominal CAD mouth spacing alone cannot prove endplay.')
    close(d);R.save()

def edits(args,R):
    args.work.mkdir(parents=True,exist_ok=True);trial=args.work/'OTA_ExVDA_parameter_trial.FCStd';shutil.copyfile(args.model,trial)
    d=App.openDocument(str(trial));d.recompute();parts=components(d);base=snapshot(parts);p=d.Parameters
    native_initial=errors(d);R.check('edit_start_valid',not native_initial,native_initial)
    tests=[('FrameLength',2.),('Wheelbase',2.),('StanchionHeight',1.),('PocketClearance',.05)]
    for alias,delta in tests:
        cell=p.getCellFromAlias(alias)
        if not cell:
            R.add(alias+'_ordinary_recompute','FAIL','Required driving alias missing');continue
        old_raw=p.getContents(cell);old=num(p,alias);before=principal(d,parts);p_before=pocket_probes(d,parts) if alias=='PocketClearance' else []
        print('BEGIN_EDIT',alias,flush=True)
        try:
            p.set(cell,str(old+delta)+' mm');p.recompute();d.recompute()
            after=principal(d,parts);now=snapshot(parts);changed=differences(base,now);err=errors(d)
            shapes_ok=all(x['valid'] and x['solids']==1 for x in now.values())
            ev={'before_parameter_mm':old,'after_parameter_mm':num(p,alias),'changed_components':changed,'native_errors':err,'all_final_shapes_valid':shapes_ok}
            measured=False
            if alias=='FrameLength' and 'buffer_front_span_mm' in before and 'buffer_front_span_mm' in after:
                result=after['buffer_front_span_mm']-before['buffer_front_span_mm'];measured=abs(result-delta)<LINEAR_TOL;ev['measured_over_buffer_span_change_mm']=result
            elif alias=='Wheelbase' and 'wheelbase_between_cup_axes_mm' in before and 'wheelbase_between_cup_axes_mm' in after:
                result=after['wheelbase_between_cup_axes_mm']-before['wheelbase_between_cup_axes_mm'];measured=abs(result-delta)<LINEAR_TOL;ev['measured_cup_axes_wheelbase_change_mm']=result
            elif alias=='StanchionHeight':
                zs=[]
                for k,v in before.get('stanchions',{}).items():
                    if k in after.get('stanchions',{}):zs.append({'id':k,'top_change_mm':after['stanchions'][k]['z_max']-v['z_max'],'bottom_change_mm':after['stanchions'][k]['z_min']-v['z_min']})
                measured=bool(zs) and all(abs(v['top_change_mm']-delta)<LINEAR_TOL and abs(v['bottom_change_mm'])<LINEAR_TOL for v in zs);ev['measured_stanchions']=zs
            elif alias=='PocketClearance':
                p_after=pocket_probes(d,parts);records=[]
                for oldprobe in p_before:
                    match=next((q for q in p_after if q['tool']==oldprobe['tool'] and q['part']==oldprobe['part']),None)
                    if not match:continue
                    for axis,oldgap in oldprobe['measured'].items():
                        if axis in match['measured']:
                            dv=match['measured'][axis]['gap_mm']-oldgap['gap_mm']
                            records.append({'tool':match['tool'],'part':match['part'],'axis':axis,'before_gap_mm':oldgap['gap_mm'],'after_gap_mm':match['measured'][axis]['gap_mm'],'gap_change_mm':dv,'expected_change_mm':2*delta})
                measured=bool(records) and all(abs(x['gap_change_mm']-2*delta)<LINEAR_TOL for x in records);ev['actual_socket_gap_measurements']=records
                ev['definition']='Clearance is per side: +0.05mm must enlarge each measured full opening by0.10mm.'
            lr=link_report(d,parts);ev['link_failures']=lr['failures']
            R.check(alias+'_ordinary_recompute',bool(changed) and not err and shapes_ok and measured and not lr['failures'],ev,'Expected dimensional change measured in native final geometry and propagated to both linked arrangements')
        except Exception as ex:R.add(alias+'_ordinary_recompute','FAIL',{'error':repr(ex),'traceback':traceback.format_exc()})
        finally:
            p.set(cell,old_raw);p.recompute();d.recompute()
            restored=snapshot(parts);diff=differences(base,restored);R.check(alias+'_restoration',not diff and not errors(d),{'differences':diff,'native_errors':errors(d),'restored_value':p.get(cell)})
    exp_cell=p.getCellFromAlias('Explode')
    if exp_cell:
        raw=p.getContents(exp_cell);n=num(p,'Explode');old_links={o.Name:list(o.LinkPlacement.Base) for o in d.Objects if o.TypeId=='App::Link' and o.Name.startswith('Exploded_')}
        p.set(exp_cell,str(n+1));p.recompute();d.recompute();diff=differences(base,snapshot(parts));new_links={o.Name:list(o.LinkPlacement.Base) for o in d.Objects if o.TypeId=='App::Link' and o.Name.startswith('Exploded_')}
        moved=[k for k,v in old_links.items() if max(abs(a-b) for a,b in zip(v,new_links[k]))>LINEAR_TOL]
        R.check('explosion_changes_placements_only',not diff and bool(moved),{'source_shape_differences':diff,'moved_link_count':len(moved)})
        p.set(exp_cell,raw);p.recompute();d.recompute()
    d.saveAs(str(trial));name=d.Name;close(d);d=App.openDocument(str(trial));d.recompute();parts=components(d);diff=differences(base,snapshot(parts));lr=link_report(d,parts)
    R.check('restored_saved_file_reopening',not diff and not errors(d) and not lr['failures'],{'path':str(trial),'shape_differences':diff,'native_errors':errors(d),'link_failures':lr['failures']})
    close(d);R.save()

def reuse(args,R):
    if args.donor is None or not args.donor.is_file():R.add('donor_shape_comparison','NOT RUN','Provide --donor with the preserved actual VDA_R01.FCStd');return
    h0=digest(args.donor);d=App.openDocument(str(args.model));donor=App.openDocument(str(args.donor));parts=components(d);old=components(donor);results=[]
    # The retained bearing-fit coupon is a reuse claim too, even though it is
    # intentionally excluded from vehicle assembly collision checks.
    parts.update(components(d,'TrialCoupons'));old.update(components(donor,'TrialCoupons'))
    for ident in sorted(set(parts)&set(old)):
        a=getshape(old[ident]);b=getshape(parts[ident]);boxes=max(abs(x-y) for x,y in zip(bb(a),bb(b)))
        av=a.cut(b).Volume;bv=b.cut(a).Volume
        same=av<VOLUME_TOL and bv<VOLUME_TOL and boxes<LINEAR_TOL
        results.append({'id':ident,'donor_object':old[ident].Name,'new_object':parts[ident].Name,'donor_volume_mm3':a.Volume,'new_volume_mm3':b.Volume,'donor_only_mm3':av,'new_only_mm3':bv,'bbox_max_delta_mm':boxes,'declared_reuse':str(getattr(parts[ident],'ReuseDecision','not specified')),'classification':'matches unchanged at assembly datums' if same else 'modified geometry or placement','scope':'Geometric equality does not alone prove selected-wagon equipment compatibility.'})
    R.check('donor_shape_comparison_executed',bool(results),{'donor':str(args.donor),'compared':results,'new_part_ids':sorted(set(parts)-set(old)),'absent_donor_ids':sorted(set(old)-set(parts))},'Bidirectional Boolean difference at actual assembly datums; modified components reported without falsely failing intended changes')
    claimed=[x for x in results if x['declared_reuse']=='reused unchanged'];mismatches=[x for x in claimed if x['classification']!='matches unchanged at assembly datums']
    missing=[k for k,o in parts.items() if str(getattr(o,'ReuseDecision',''))=='reused unchanged' and k not in old]
    R.check('declared_unchanged_components_verified',bool(claimed) and not mismatches and not missing,{'claimed_count':len(claimed),'mismatches':mismatches,'claimed_but_absent_from_donor':missing,'scope':'Vehicle definitions and separate trial coupons'})
    close(d);close(donor);R.check('donor_file_preserved',h0==digest(args.donor),{'sha256_before':h0,'sha256_after':digest(args.donor)})

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--model',type=Path,default=ROOT/'OTA_ExVDA_R01.FCStd');ap.add_argument('--phase',choices=['baseline','edits','reuse','all'],default='baseline');ap.add_argument('--out',type=Path);ap.add_argument('--work',type=Path,default=ROOT.parent/'ota_exvda_verification_work');ap.add_argument('--donor',type=Path);ap.add_argument('--skip-collisions',action='store_true');args=ap.parse_args()
    if args.out is None:args.out=ROOT/'verification'/('independent_'+args.phase+'.json')
    if not args.model.is_file():print('MODEL_NOT_READY',args.model);return 2
    h0=digest(args.model);R=Record(args);R.data['master']={'path':str(args.model),'sha256_before':h0}
    try:
        if args.phase in ['baseline','all']:baseline(args,R)
        if args.phase in ['edits','all']:edits(args,R)
        if args.phase in ['reuse','all']:reuse(args,R)
    except Exception as e:R.add('verifier_runtime','FAIL',{'error':repr(e),'traceback':traceback.format_exc()})
    finally:
        R.data['master']['sha256_after']=digest(args.model);R.check('delivered_master_preserved',h0==digest(args.model),R.data['master']);R.finish()
    return 1 if R.data['status']=='FAIL' else 0
if __name__=='__main__':raise SystemExit(main())
