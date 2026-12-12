#!/usr/bin/env python3
"""Independent native verifier for BR Plasmor OBA R01.

Adapted from the independently inspected OBA R01 verification methods.
This verifier imports no builder, exporter or project geometry helpers.

Does not import the builder. Baseline opens the delivered document; editing
uses isolated temporary copies and records geometric responses. Source files
and accepted donor files are never saved by this verifier.
"""
import argparse,hashlib,itertools,json,math,os,re,sys,tempfile,time,traceback
from collections import Counter
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
sys.path.insert(0,'/usr/lib/freecad-python3/lib');sys.path.append('/usr/share/freecad/Mod')
import FreeCAD as App,Part,Sketcher,PartDesign
ROOT=Path(__file__).resolve().parents[1]
VOL_TOL=1e-6
LIN_TOL=1e-5
VERIFIER_SHA=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(p,d):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(d,indent=2)+'\n')
def val(v):return float(v.Value if hasattr(v,'Value') else v)
def bounds(s):
 b=s.optimalBoundingBox(False);return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]
def centre(s):
 b=s.optimalBoundingBox(False);return [(b.XMin+b.XMax)/2,(b.YMin+b.YMax)/2,(b.ZMin+b.ZMax)/2]
def flatpoint(p):return [float(p.x),float(p.y),float(p.z)]
def quantity(d,key):
 p=d.getObject('Parameters')
 if hasattr(p,key):return val(getattr(p,key))
 if key=='OverallWidth' and d.getObject('Metadata') and hasattr(d.Metadata,'PublishedOverallWidth'):return val(d.Metadata.PublishedOverallWidth)
 raise AttributeError('Missing expected numerical field '+key)
def state_errors(d):return [{'name':o.Name,'type':o.TypeId,'state':list(o.State),'status':o.getStatusString()} for o in d.Objects if any(k in o.State for k in ('Invalid','Error'))]
def part_shape(d,row):
 o=d.getObject(row['object_name'])
 if o is None:raise ValueError('Missing actual native object '+row['object_name'])
 return o.Shape

def near(a,b,tol=LIN_TOL):return abs(a-b)<=tol

def material_interval(shape,axis,point,halfspan,void=False):
    # Intersect a bounded straight probe with the actual final solid. This
    # measures geometry rather than reading the authoring cutter dimensions.
    a=list(point);b=list(point);a[axis]-=halfspan;b[axis]+=halfspan
    line=Part.makeLine(App.Vector(*a),App.Vector(*b))
    section=line.cut(shape) if void else shape.common(line)
    intervals=[]
    for edge in section.Edges:
        bb=edge.BoundBox;lo=(bb.XMin,bb.YMin,bb.ZMin)[axis];hi=(bb.XMax,bb.YMax,bb.ZMax)[axis]
        if hi-lo>1e-7:intervals.append([lo,hi])
    if not intervals:raise ValueError('Geometric line probe found no requested interval')
    if void:
        centred=[v for v in intervals if v[0]-1e-6<=point[axis]<=v[1]+1e-6]
        if len(centred)!=1:raise ValueError('Expected one central interface gap, got '+repr(intervals))
        return centred[0]
    return [min(v[0] for v in intervals),max(v[1] for v in intervals)]

def symmetric_difference(a,b):
 if a.isSame(b):return 0.0
 return max(0.0,a.cut(b).Volume)+max(0.0,b.cut(a).Volume)

def inspect_links(d,rows,do_brep=True):
 checks=[];fail=[];scale=quantity(d,'Explode')
 for row in rows:
  if row.get('coupon') or row.get('optional') or row.get('option'):continue
  s=part_shape(d,row)
  for prefix in ('A_','E_'):
   name=prefix+row['id'];o=d.getObject(name)
   if not o:
    c={'name':name,'status':'FAIL','reason':'missing link'};checks.append(c);fail.append(c);continue
   target=o.LinkedObject;expected=[v*scale for v in row.get('explode',[0,0,0])] if prefix=='E_' else [0,0,0]
   sh=o.Shape.copy();sh.translate(App.Vector(*[-v for v in expected]))
   b1,b2=bounds(s),bounds(sh)
   delta=max(abs(x-y) for x,y in zip(b1,b2))
   diff=symmetric_difference(s,sh) if do_brep else None
   okay=target is d.getObject(row['object_name']) and delta<LIN_TOL and abs(sh.Volume-s.Volume)<VOL_TOL and (not do_brep or diff<VOL_TOL)
   c={'name':name,'source':target.Name if target else None,'expected_source':row['object_name'],'translation_mm':expected,'bounds_delta_mm':delta,'volume_delta_mm3':sh.Volume-s.Volume,'symmetric_difference_mm3':diff,'status':'PASS' if okay else 'FAIL'}
   checks.append(c)
   if not okay:fail.append(c)
 return {'status':'FAIL' if fail else 'PASS','method':'Undo expected explosion translation; compare actual linked source identity, bounds, volume and exact BRep symmetric difference.','checks':checks}

def overlap_rows(d,rows,include_refs=False,reference_pairs=False):
 selected=[r for r in rows if not r.get('coupon') and not r.get('optional') and not r.get('option') and (include_refs or not r.get('reference'))]
 candidates=[];overlaps=[];contacts=[];errors=[];screened=0
 cache={r['id']:(part_shape(d,r),bounds(part_shape(d,r))) for r in selected}
 for a,b in itertools.combinations(selected,2):
  if reference_pairs:
   if not(a.get('reference') and b.get('reference')):continue
  elif include_refs and a.get('reference',False)==b.get('reference',False):continue
  sa,ba=cache[a['id']];sb,bb=cache[b['id']];screened+=1
  ext=[min(ba[k+3],bb[k+3])-max(ba[k],bb[k]) for k in range(3)]
  if min(ext)<-LIN_TOL:continue
  rec={'part_a':a['id'],'part_b':b['id'],'bbox_intersection_mm':ext}
  try:
   c=sa.common(sb);rec['intersection_mm3']=c.Volume
   if c.Volume>VOL_TOL:
    rec['actual_intersection_bbox_mm']=bounds(c);rec['classification']='positive material interference';overlaps.append(rec)
   else:
    gap=sa.distToShape(sb)[0];rec['nearest_gap_mm']=gap
    if gap<=LIN_TOL:
     rec['classification']='zero-volume mating contact';contacts.append(rec)
    else:rec['classification']='separated'
  except Exception as e:rec['error']=repr(e);errors.append(rec)
  candidates.append(rec)
 return {'status':'FAIL' if overlaps or errors else 'PASS','method':'All selected pairs screened by exact-surface bounding boxes. Near/overlapping candidates use exact OpenCASCADE common and distance. Positive-volume interference is never reclassified as an intentional touch. Zero-volume contacts are counted separately; their mechanical purpose needs the assembly/interface record.','volume_threshold_mm3':VOL_TOL,'linear_contact_tolerance_mm':LIN_TOL,'screened_pairs':screened,'exact_pairs':len(candidates),'positive_volume_overlap_count':len(overlaps),'zero_volume_contact_count':len(contacts),'overlaps':overlaps,'contacts':contacts,'errors':errors,'checked_candidates':candidates}

def configurations(d,manifest):
 byid={r['id']:r for r in manifest['parts']};results=[]
 for config in manifest.get('configurations',[]):
  checks=[];placed=[]
  for row in config['items']:
   source=byid[row['source_id']];obj=d.getObject(row['link']);check={'id':row['id'],'source_id':row['source_id'],'link':row['link']}
   if obj is None:
    check.update(status='FAIL',reason='Configuration link missing');checks.append(check);continue
   m=App.Matrix()
   for i in range(4):
    for j in range(4):setattr(m,'A'+str(i+1)+str(j+1),row['matrix_row_major'][4*i+j])
   expected=part_shape(d,source).copy();expected.transformShape(m)
   actual=obj.Shape
   difference=symmetric_difference(expected,actual);bd=max(abs(a-b) for a,b in zip(bounds(expected),bounds(actual)))
   recorded=row['matrix_row_major'];matrix=obj.LinkPlacement.toMatrix();values=[getattr(matrix,'A'+str(i)+str(j)) for i in range(1,5) for j in range(1,5)]
   placement_delta=max(abs(a-b) for a,b in zip(recorded,values))
   intended=[1.,0.,0.,0.,0.,1.,0.,0.,0.,0.,1.,0.,0.,0.,0.,1.]
   if config['name']=='RaisedStanchions' and row['id'].startswith(('Post_Inner_','Wire_Lifting_Loop_')):intended[11]=quantity(d,'RaisedPostExtension')
   if config['name']=='StaticLoading' and row['id']=='Door_L2':
    angle=math.radians(quantity(d,'LoadingDoorAngle'));c,s=math.cos(angle),math.sin(angle);hy=-quantity(d,'BodyWidth')/2-.03;hz=quantity(d,'DeckHeight')+quantity(d,'JointClearance')+.12
    intended=[1.,0.,0.,0.,0.,c,-s,hy*(1-c)+hz*s,0.,s,c,hz*(1-c)-hy*s,0.,0.,0.,1.]
   intended_delta=max(abs(a-b) for a,b in zip(intended,values)) if config['name'] in ('RaisedStanchions','StaticLoading') else None
   orthogonal=max(abs(sum(recorded[i*4+k]*recorded[j*4+k] for k in range(3))-(1 if i==j else 0)) for i in range(3) for j in range(3))
   check.update(bounds_delta_mm=bd,symmetric_difference_mm3=difference,placement_matrix_delta=placement_delta,intended_parameter_driven_pose_delta=intended_delta,orthonormal_error=orthogonal,source_identity=obj.LinkedObject is d.getObject(source['object_name']))
   check['status']='PASS' if check['source_identity'] and actual.isValid() and len(actual.Solids)==1 and bd<LIN_TOL and difference<VOL_TOL and placement_delta<1e-8 and (intended_delta is None or intended_delta<1e-8) and orthogonal<1e-8 else 'FAIL';checks.append(check)
   placed.append({'id':row['id'],'object_name':row['link'],'reference':source.get('reference',False)})
  report={'name':config['name'],'checks':checks,'interference':overlap_rows(d,placed),'reference_interference':overlap_rows(d,placed,True),'reference_pair_interference':overlap_rows(d,placed,True,True),'scope':'Static alternative linked arrangement. Native digital tests do not establish working hinges, locks, retention or physical manufacture.'}
  report['status']='PASS' if all(c['status']=='PASS' for c in checks) and all(report[k]['status']=='PASS' for k in ('interference','reference_interference','reference_pair_interference')) else 'FAIL';results.append(report)
 return {'status':'NOT APPLICABLE' if not results else ('PASS' if all(c['status']=='PASS' for c in results) else 'FAIL'),'configurations':results}

def sampled_sections(d,rows):
 byid={r['id']:r for r in rows};checks=[]
 def measure(ident,label,axis,point,span,expected,minimum=None):
  try:
   section=material_interval(part_shape(d,byid[ident]),axis,point,span)
   value=section[1]-section[0]
   checks.append({'id':ident,'section':label,'probe_axis':'XYZ'[axis],'probe_centre_mm':point,'material_interval_mm':section,'measured_mm':value,'expected_mm':expected,'minimum_required_mm':minimum,'status':'PASS' if near(value,expected) and (minimum is None or value>=minimum-LIN_TOL) else 'FAIL'})
  except Exception as exc:checks.append({'id':ident,'section':label,'status':'FAIL','error':repr(exc)})
 for ident in byid:
  if ident.startswith('Door_'):
   side=-1 if ident.startswith('Door_L') else 1;k=int(ident[-1]);point=[(k-2.5)*quantity(d,'DoorPitch')+.13*quantity(d,'DoorPanelWidth'),side*quantity(d,'BodyWidth')/2,quantity(d,'DeckHeight')+quantity(d,'JointClearance')+.5*quantity(d,'DoorHeight')]
   measure(ident,'plain door panel web',1,point,2.0,quantity(d,'DoorThickness'))
  elif ident in ('End_A','End_B'):
   side=-1 if ident.endswith('_A') else 1;point=[side*quantity(d,'EndPosition'),0,quantity(d,'DeckHeight')+quantity(d,'EndHeight')/2]
   measure(ident,'plain end skin between external ribs',0,point,2.0,quantity(d,'EndThickness'))
  elif ident.startswith('RG_Carrier_'):
   side=-1 if ident.endswith('L') else 1;axle=-1 if ident[-2]=='A' else 1
   mid=quantity(d,'BearingMouthSpacing')/2+quantity(d,'BearingFlangeDepth')+quantity(d,'BearingBodyDepth')+quantity(d,'BearingBlindWall')/2
   measure(ident,'blind bearing-seat back wall',1,[axle*quantity(d,'Wheelbase')/2,side*mid,quantity(d,'AxleHeight')],quantity(d,'BearingBlindWall'),quantity(d,'BearingBlindWall'))
  elif ident.startswith('Post_Inner_') and hasattr(d.getObject('Parameters'),'StanchionCapWidth'):
   side=-1 if '_L' in ident else 1;k=int(ident[-1]);x=(k-2)*quantity(d,'DoorPitch');y=side*(quantity(d,'BetweenStanchions')/2+quantity(d,'StanchionDepth')/2)
   z=bounds(part_shape(d,byid[ident]))[5]-.30;cw=quantity(d,'StanchionCapWidth');cd=quantity(d,'StanchionCapDepth');hole=quantity(d,'WireHoleDiameter')
   xmargin=(cw-1.0-hole)/2;ymargin=(cd-hole)/2
   measure(ident,'cap outer X wall beside lifting-loop hole',0,[x+cw/2-xmargin/2,y,z],.4,xmargin,.30)
   measure(ident,'cap outer Y wall beside lifting-loop hole',1,[x+.5,y+cd/2-ymargin/2,z],.4,ymargin,.30)
   try:
    interval=material_interval(part_shape(d,byid[ident]),1,[x+.5,y,z],.4,True);diameter=interval[1]-interval[0]
    checks.append({'id':ident,'section':'actual lifting-loop vertical bore diameter at cap mid-height','measured_mm':diameter,'expected_mm':hole,'status':'PASS' if near(diameter,hole) else 'FAIL'})
   except Exception as exc:checks.append({'id':ident,'section':'actual lifting-loop bore','status':'FAIL','error':repr(exc)})
 if 'Interior_Deck' in byid and all('Bolster_'+str(k) in byid for k in (1,3,6)):
  for k in (1,3,6):
   point=[(k-3.5)*quantity(d,'BolsterPitch'),0,quantity(d,'DeckHeight')-quantity(d,'DeckThickness')/2]
   measure('Interior_Deck','web below bolster recess '+str(k),2,point,2.0,quantity(d,'DeckThickness')-quantity(d,'BolsterThickness'))
 return {'status':'FAIL' if any(x['status']=='FAIL' for x in checks) else 'PASS','scope':'Selected exact straight-line material cross-sections of final native parts. This is not a whole-model minimum-wall certification.','checks':checks}

def native_contract(d):
 issues=[];types=Counter();external=[]
 for o in d.Objects:
  types[o.TypeId]+=1
  if hasattr(o,'Proxy'):issues.append({'object':o.Name,'reason':'Custom Python proxy is assigned'})
  if o.TypeId in ('Part::Feature','Part::FeaturePython','PartDesign::Feature','PartDesign::FeaturePython') and hasattr(o,'Shape') and not o.Shape.isNull():issues.append({'object':o.Name,'reason':'Stored shape feature without a stock modelling operation; native editability requires separate assessment'})
  if o.TypeId=='App::Link' and o.LinkedObject is not None and o.LinkedObject.Document is not d:external.append(o.Name)
  for prop in o.PropertiesList:
   kind=o.getTypeIdOfProperty(prop)
   if 'Link' not in kind:continue
   try:
    value=getattr(o,prop);todo=[value]
    while todo:
     v=todo.pop()
     if isinstance(v,(list,tuple)):todo.extend(v)
     elif hasattr(v,'Document') and hasattr(v,'Name') and v.Document is not None and v.Document is not d:
      external.append({'object':o.Name,'property':prop,'target':v.Name,'document':v.Document.Name})
   except Exception as exc:issues.append({'object':o.Name,'property':prop,'reason':'Could not inspect native link property','error':repr(exc)})
 return {'status':'FAIL' if issues or external else 'PASS','object_types':dict(types),'issues':issues,'external_document_links':external,'scope':'Stock operation types, no assigned custom proxy and no external linked document. Parameter response is tested separately.'}

def parameter_usage(d,aliases):
 names=set(aliases);direct={a:[] for a in names};dependencies={a:set() for a in names}
 for o in d.Objects:
  if o.Name=='Parameters':continue
  for prop,expr in getattr(o,'ExpressionEngine',[]):
   for alias in set(re.findall(r'Parameters\.([A-Za-z_][A-Za-z0-9_]*)',str(expr))) & names:
    direct[alias].append({'object':o.Name,'property':prop,'type':o.TypeId})
 for alias,record in aliases.items():
  if record['expression'].startswith('='):dependencies[alias]=set(re.findall(r'\b[A-Za-z_][A-Za-z0-9_]*\b',record['expression'])) & names
 used={a for a in names if direct[a]}
 while True:
  expanded=used|set().union(*(dependencies[a] for a in used)) if used else set()
  if expanded==used:break
  used=expanded
 return [{'alias':a,'role':'driving or derived driver' if a in used else 'informational or presently unused','direct_expression_consumers':direct[a],'sheet_dependencies':sorted(dependencies[a]),'reaches_native_or_presentation_expression':a in used} for a in sorted(names)]

def baseline(path,manifest,report,do_links=True):
 start=time.time();h0=sha(path);d=App.openDocument(str(path));d.recompute();rows=manifest['parts']
 measured=[]
 for row in rows:
  o=d.getObject(row['object_name']);s=o.Shape
  measured.append({'id':row['id'],'object':o.Name,'type':o.TypeId,'coupon':row.get('coupon',False),'reference':row.get('reference',False),'valid':s.isValid(),'solids':len(s.Solids),'shells':len(s.Shells),'volume_mm3':s.Volume,'bbox_mm':bounds(s),'status':'PASS' if s.isValid() and len(s.Solids)==1 else 'FAIL'})
 sketches=[{'name':o.Name,'fully_constrained':o.FullyConstrained,'geometry_count':o.GeometryCount,'constraint_count':o.ConstraintCount,'status':'PASS' if o.FullyConstrained else 'FAIL'} for o in d.Objects if o.TypeId=='Sketcher::SketchObject']
 aliases={}
 p=d.getObject('Parameters')
 for cell in p.getNonEmptyCells():
  alias=p.getAlias(cell)
  if alias:aliases[alias]={'value':val(getattr(p,alias)),'cell':cell,'expression':p.getContents(cell)}
 claims=[]
 for alias,expected in [('FrameLength',10450/76.2),('Wheelbase',6320/76.2),('DeckHeight',1288/76.2),('OverallHeight',2616/76.2),('OverallWidth',2674/76.2),('BetweenStanchions',2284/76.2),('InsideLength',10390/76.2)]:
  actual=quantity(d,alias);claims.append({'name':'source dimension '+alias,'actual_mm':actual,'expected_mm':expected,'status':'PASS' if near(actual,expected) else 'FAIL','scope':'Input value compared independently to original OB001C numerical dimension; geometry checks follow separately.'})
 byid={r['id']:r for r in rows}
 if 'Headstock_A' in byid and 'Headstock_B' in byid:
  length=part_shape(d,byid['Headstock_B']).optimalBoundingBox(False).XMax-part_shape(d,byid['Headstock_A']).optimalBoundingBox(False).XMin
  claims.append({'name':'actual over-headstock exterior length','actual_mm':length,'expected_mm':10450/76.2,'status':'PASS' if near(length,10450/76.2) else 'FAIL'})
 if 'End_A' in byid:
  top=max(part_shape(d,byid['End_A']).optimalBoundingBox(False).ZMax,part_shape(d,byid['End_B']).optimalBoundingBox(False).ZMax)
  claims.append({'name':'actual fixed-end top above rail','actual_mm':top,'expected_mm':2616/76.2,'status':'PASS' if near(top,2616/76.2) else 'FAIL'})
  panel_faces=[]
  for ident,side in [('End_A',-1),('End_B',1)]:
   interval=material_interval(part_shape(d,byid[ident]),0,[side*quantity(d,'EndPosition'),0,quantity(d,'DeckHeight')+quantity(d,'EndHeight')/2],2.0)
   panel_faces.append(interval[1] if side<0 else interval[0])
  clear_length=panel_faces[1]-panel_faces[0]
  claims.append({'name':'actual plain inner-end-panel clearance at mid-height','actual_mm':clear_length,'inner_face_x_mm':panel_faces,'expected_mm':10390/76.2,'status':'PASS' if near(clear_length,10390/76.2) else 'FAIL'})
 if 'Interior_Deck' in byid:
  top=part_shape(d,byid['Interior_Deck']).optimalBoundingBox(False).ZMax
  claims.append({'name':'actual deck top above rail','actual_mm':top,'expected_mm':1288/76.2,'status':'PASS' if near(top,1288/76.2) else 'FAIL'})
 if 'HW_Wheelset_A' in byid and 'HW_Wheelset_B' in byid:
  wb=centre(part_shape(d,byid['HW_Wheelset_B']))[0]-centre(part_shape(d,byid['HW_Wheelset_A']))[0]
  claims.append({'name':'actual bought-wheelset envelope axle separation','actual_mm':wb,'expected_mm':6320/76.2,'status':'PASS' if near(wb,6320/76.2) else 'FAIL'})
 if 'RG_Buffer_AL' in byid:
  av=part_shape(d,byid['RG_Buffer_AL']);ar=part_shape(d,byid['RG_Buffer_AR']);bv=part_shape(d,byid['RG_Buffer_BL'])
  for name,actual,expected in [('actual outer buffer-face planes length',bounds(bv)[3]-bounds(av)[0],11490/76.2),('actual buffer centre height above rail',centre(av)[2],1050/76.2),('actual buffer lateral centre separation',centre(ar)[1]-centre(av)[1],1714/76.2)]:
   claims.append({'name':name,'actual_mm':actual,'expected_mm':expected,'status':'PASS' if near(actual,expected) else 'FAIL'})
 if 'Post_Outer_L2' in byid:
  faces=[]
  for ident,side in [('Post_Outer_L2',-1),('Post_Outer_R2',1)]:
   interval=material_interval(part_shape(d,byid[ident]),1,[0,side*(quantity(d,'BetweenStanchions')/2+quantity(d,'StanchionDepth')/2),quantity(d,'DeckHeight')+quantity(d,'DoorHeight')/2],3.0)
   faces.append(interval[1] if side<0 else interval[0])
  width=faces[1]-faces[0];claims.append({'name':'actual distance between opposing outer-stanchion inner faces','actual_mm':width,'expected_mm':2284/76.2,'status':'PASS' if near(width,2284/76.2) else 'FAIL'})
 vehicle=[r for r in rows if not r.get('coupon') and not r.get('optional') and not r.get('option')]
 actual_width=max(bounds(part_shape(d,r))[4] for r in vehicle)-min(bounds(part_shape(d,r))[1] for r in vehicle)
 claims.append({'name':'actual complete-model width inside published maximum envelope','actual_mm':actual_width,'maximum_envelope_mm':2674/76.2,'difference_from_published_maximum_mm':actual_width-2674/76.2,'status':'PASS' if actual_width<=2674/76.2+LIN_TOL else 'FAIL','scope':'Envelope containment only; inferred small details do not reproduce the published maximum width exactly.'})
 # Conversion envelope is separate from the preserved original OBA end height.
 for ident in ('Extension_A','Extension_B'):
  if ident in byid:
   bb=bounds(part_shape(d,byid[ident]))
   expected=quantity(d,'ExtendedEndHeight') if hasattr(p,'ExtendedEndHeight') else None
   claims.append({'name':ident+' actual extended-end top above rail','actual_mm':bb[5],'expected_mm':expected,'status':'PASS' if expected is not None and near(bb[5],expected) else 'FAIL','scope':'Checks the editable inferred design datum, not independent prototype height authority.'})
   if hasattr(p,'ExtensionWidth'):
    claims.append({'name':ident+' transverse outer width','actual_mm':bb[4]-bb[1],'expected_mm':quantity(d,'ExtensionWidth'),'status':'PASS' if near(bb[4]-bb[1],quantity(d,'ExtensionWidth')) else 'FAIL','scope':'Checks the design width; corner posts/capping must be included in this parameter or documented separately.'})
 errs=state_errors(d)
 record={'input_file':str(path),'native_sha256':h0,'runtime':App.Version(),'occ':Part.OCC_VERSION,'mode':'body-only' if manifest.get('body_only') else 'full','units':'mm','method':'Independent actual native open/recompute, no builder import. Bounds use exact surfaces with useTriangulation=False, not saved display meshes.','native_errors':errs,'object_count':len(d.Objects),'parts':measured,'sketches':sketches,'parameters':aliases,'datums':claims,'links':inspect_links(d,rows,do_links),'interference':overlap_rows(d,rows),'reference_interference':overlap_rows(d,rows,True),'reference_pair_interference':overlap_rows(d,rows,True,True),'sampled_wall_sections':sampled_sections(d,rows),'alternative_configurations':configurations(d,manifest),'physical_acceptance':'NOT RUN','historical_acceptance':'Partial reference coverage; this script does not independently certify all prototype details.'}
 record['native_contract']=native_contract(d);record['parameter_usage']=parameter_usage(d,aliases)
 record['status']='FAIL' if errs or any(x['status']=='FAIL' for x in measured+sketches+claims) or any(record[x]['status']=='FAIL' for x in ('links','interference','reference_interference','reference_pair_interference','sampled_wall_sections','alternative_configurations','native_contract')) else 'PASS'
 App.closeDocument(d.Name);record['native_preserved']=sha(path)==h0;record['seconds']=time.time()-start;record['validator_sha256']=VERIFIER_SHA
 if not record['native_preserved']:record['status']='FAIL'
 write(report,record);print(json.dumps({'phase':'baseline','status':record['status'],'parts':len(measured),'overlaps':len(record['interference']['overlaps']),'reference_overlaps':len(record['reference_interference']['overlaps']),'seconds':record['seconds']}),flush=True)
 return record

def sheet_cell(sheet,alias):
 for c in sheet.getNonEmptyCells():
  if sheet.getAlias(c)==alias:return c
 raise KeyError(alias)

def snapshot(d,rows):return {r['id']:{'shape':part_shape(d,r).copy(),'bbox':bounds(part_shape(d,r)),'volume':part_shape(d,r).Volume,'centre':centre(part_shape(d,r))} for r in rows}

def compare_snapshots(before,after):
 checks=[]
 for ident,pre in before.items():
  post=after[ident];diff=symmetric_difference(pre['shape'],post['shape']);bd=max(abs(x-y) for x,y in zip(pre['bbox'],post['bbox']));vd=abs(pre['volume']-post['volume'])
  checks.append({'id':ident,'bounds_delta_mm':bd,'volume_delta_mm3':vd,'symmetric_difference_mm3':diff,'status':'PASS' if bd<LIN_TOL and vd<VOL_TOL and diff<VOL_TOL else 'FAIL'})
 return checks

def edits(path,manifest,report,work,tests):
 # Each independent change starts from the authoritative untouched baseline.
 start=time.time();h0=sha(path);work=Path(work);work.mkdir(parents=True,exist_ok=True);results=[];rows=manifest['parts']
 default_tests={'Wheelbase':1.0,'FrameLength':0.6,'DoorThickness':0.1,'JointClearance':0.03,'EndCornerRadius':0.2,'ExtendedEndHeight':0.7,'ExtensionWidth':0.4,'ExtensionJointClearance':0.025,'LoadPackHeight':0.5,'LoadLocationClearance':0.025}
 selected=[t for t in (tests or default_tests) if t in default_tests]
 for alias in selected:
  import shutil
  trialcopy=work/(alias+'_working.FCStd');shutil.copy2(path,trialcopy)
  d=App.openDocument(str(trialcopy));d.recompute();p=d.getObject('Parameters')
  if not hasattr(p,alias):
   results.append({'parameter':alias,'status':'NOT RUN','reason':'Driving alias absent from delivered model'});App.closeDocument(d.Name);continue
  cell=sheet_cell(p,alias);old=p.getContents(cell);v0=quantity(d,alias);delta=default_tests[alias];base=snapshot(d,rows)
  trial={'parameter':alias,'from':v0,'to':v0+delta,'increment':delta,'checks':[]}
  measured_before={}
  if alias=='JointClearance' and 'Interior_Deck' in base:
   measured_before['floor_x_span']=base['Interior_Deck']['bbox'][3]-base['Interior_Deck']['bbox'][0]
  if alias=='DoorThickness':
   for ident in [i for i in base if i.startswith('Door_')]:
    side=-1 if ident.startswith('Door_L') else 1;k=int(ident[-1]);point=[(k-2.5)*quantity(d,'DoorPitch')+.13*quantity(d,'DoorPanelWidth'),side*quantity(d,'BodyWidth')/2,quantity(d,'DeckHeight')+quantity(d,'JointClearance')+.5*quantity(d,'DoorHeight')]
    measured_before[ident]=material_interval(base[ident]['shape'],1,point,2.0)
  trial['measured_before']=measured_before
  p.set(cell,repr(v0+delta)+' mm');d.recompute()
  errors=state_errors(d);trial['edit_errors']=errors
  trial['invalid_edited_parts']=[r['id'] for r in rows if not part_shape(d,r).isValid() or len(part_shape(d,r).Solids)!=1]
  current=snapshot(d,rows);changed=[]
  for ident,pre in base.items():
   post=current[ident];bd=max(abs(a-b) for a,b in zip(pre['bbox'],post['bbox']));vd=post['volume']-pre['volume']
   if bd>LIN_TOL or abs(vd)>VOL_TOL:changed.append({'id':ident,'bbox_delta_max_mm':bd,'volume_delta_mm3':vd,'centre_delta_mm':[b-a for a,b in zip(pre['centre'],post['centre'])]})
  trial['changed_components']=changed
  def add(name,actual,expected,tol=LIN_TOL):trial['checks'].append({'name':name,'actual':actual,'expected':expected,'status':'PASS' if near(actual,expected,tol) else 'FAIL'})
  def shift(ident,axis):return current[ident]['centre'][axis]-base[ident]['centre'][axis]
  if alias=='Wheelbase':
   candidates=[i for i in base if any(x in i for x in ('Bearing_','Suspension_','Wheelset_','RG_Carrier_','RG_DiscBrake_')) and not i.startswith('Coupon')]
   for ident in candidates:
    sign=-1 if base[ident]['centre'][0]<0 else 1;add(ident+' longitudinal translation',shift(ident,0),sign*delta/2)
   if not candidates:trial['checks'].append({'name':'running gear absent','status':'NOT APPLICABLE','reason':'Body-only input has no axle/carrier/suspension definitions.'})
  elif alias=='FrameLength':
   for ident in ('Headstock_A','Headstock_B','End_A','End_B'):
    add(ident+' longitudinal translation',shift(ident,0),(-1 if ident.endswith('_A') else 1)*delta/2)
  elif alias=='DoorThickness':
   doors=[i for i in base if i.startswith('Door_')]
   for ident in doors:
    vd=current[ident]['volume']-base[ident]['volume'];trial['checks'].append({'name':ident+' inward thickening increases solid volume','actual_delta_mm3':vd,'status':'PASS' if vd>VOL_TOL else 'FAIL'})
    side=-1 if ident.startswith('Door_L') else 1;k=int(ident[-1]);point=[(k-2.5)*quantity(d,'DoorPitch')+.13*quantity(d,'DoorPanelWidth'),side*quantity(d,'BodyWidth')/2,quantity(d,'DeckHeight')+quantity(d,'JointClearance')+.5*quantity(d,'DoorHeight')]
    interval=material_interval(current[ident]['shape'],1,point,2.0)
    outside=0 if side<0 else 1;inside=1-outside
    add(ident+' exterior face fixed',interval[outside]-measured_before[ident][outside],0)
    add(ident+' interior face moves inward',interval[inside]-measured_before[ident][inside],-side*delta)
  elif alias=='JointClearance':
   changed_ids={x['id'] for x in changed}
   if 'Interior_Deck' in current:
    span=current['Interior_Deck']['bbox'][3]-current['Interior_Deck']['bbox'][0]
    add('actual floor length responds to two end clearances',span-measured_before['floor_x_span'],-2*delta)
   for ident in ('Primary_Chassis','Interior_Deck'):
    trial['checks'].append({'name':ident+' actual joint-dependent geometry changes','status':'PASS' if ident in changed_ids else 'FAIL'})
  elif alias=='BolsterPitch':
   for k in range(1,7):add('Bolster_'+str(k)+' centre translation',shift('Bolster_'+str(k),0),(k-3.5)*delta)
  elif alias=='EndCornerRadius':
   for ident in ('End_A','End_B'):
    actual=part_shape(d,next(r for r in rows if r['id']==ident));radii=[]
    for edge in actual.Edges:
     c=edge.Curve
     if hasattr(c,'Radius') and 'Circle' in str(type(c)):radii.append(float(c.Radius))
    ok=any(near(r,v0+delta) for r in radii)
    trial['checks'].append({'name':ident+' changed analytic circular corner','expected_radius_mm':v0+delta,'circular_radii_mm':sorted(set(round(r,7) for r in radii)),'status':'PASS' if ok else 'FAIL'})
  elif alias=='StanchionExtension':
   for ident in [i for i in base if i.startswith(('Post_Inner_','Wire_Lifting_Loop_'))]:add(ident+' vertical translation',shift(ident,2),delta)
  elif alias=='ExtendedEndHeight':
   for ident in ('Extension_A','Extension_B'):
    if ident in current:add(ident+' actual upper envelope change',current[ident]['bbox'][5]-base[ident]['bbox'][5],delta)
    else:trial['checks'].append({'name':ident+' final definition exists','status':'FAIL'})
  elif alias=='ExtensionWidth':
   for ident in ('Extension_A','Extension_B'):
    if ident in current:
     a0=base[ident]['bbox'];a1=current[ident]['bbox'];add(ident+' actual transverse envelope change',(a1[4]-a1[1])-(a0[4]-a0[1]),delta)
    else:trial['checks'].append({'name':ident+' final definition exists','status':'FAIL'})
  elif alias=='LoadPackHeight':
   targets=[i for i in current if re.search(r'Load|Pack',i,re.I) and not i.startswith('Coupon')]
   measured=[]
   for ident in targets:
    a0=base[ident]['bbox'];a1=current[ident]['bbox'];dz=(a1[5]-a1[2])-(a0[5]-a0[2])
    if abs(dz)>LIN_TOL:measured.append({'id':ident,'actual_z_span_delta_mm':dz,'expected_pack_delta_mm':delta})
   trial['checks'].append({'name':'actual removable pack height responds','measured':measured,'status':'PASS' if any(near(r['actual_z_span_delta_mm'],delta) for r in measured) else 'FAIL'})
  elif alias in ('ExtensionJointClearance','LoadLocationClearance'):
   # Socket/peg allowances often leave outer envelopes unchanged. Compare the
   # actual final solid volumes and exact added/removed material independently.
   pattern=r'Extension|End_' if alias=='ExtensionJointClearance' else r'Load|Pack|Deck'
   actual=[]
   for ident in base:
    if not re.search(pattern,ident,re.I) or ident.startswith('Coupon'):continue
    diff=symmetric_difference(base[ident]['shape'],current[ident]['shape'])
    if diff>VOL_TOL:actual.append({'id':ident,'symmetric_difference_mm3':diff,'signed_volume_delta_mm3':current[ident]['volume']-base[ident]['volume']})
   trial['checks'].append({'name':'actual mating component material changes with clearance','affected_final_components':actual,'status':'PASS' if actual else 'FAIL'})
  trial['checks'].append({'name':'ordinary recompute changes downstream final geometry','changed_count':len(changed),'status':'PASS' if changed else 'FAIL'})
  trial['links_after_edit']=inspect_links(d,rows,False)
  # Save, close, reopen the actual changed file before restoration.
  candidate=work/(alias+'_edited.FCStd');d.saveAs(str(candidate));App.closeDocument(d.Name)
  d=App.openDocument(str(candidate));d.recompute();trial['edited_reopen_errors']=state_errors(d)
  trial['edited_reopen_value']=quantity(d,alias)
  trial['edited_reopen_geometry']=compare_snapshots(current,snapshot(d,rows))
  p=d.getObject('Parameters');p.set(sheet_cell(p,alias),old);d.recompute();trial['restore_errors']=state_errors(d)
  trial['invalid_restored_parts']=[r['id'] for r in rows if not part_shape(d,r).isValid() or len(part_shape(d,r).Solids)!=1]
  restored=snapshot(d,rows);restores=compare_snapshots(base,restored)
  trial['restoration']=restores;restore_path=work/(alias+'_restored.FCStd');d.saveAs(str(restore_path));App.closeDocument(d.Name)
  d=App.openDocument(str(restore_path));d.recompute();trial['restored_reopen_errors']=state_errors(d);trial['restored_reopen_value']=quantity(d,alias);trial['restored_reopen_geometry']=compare_snapshots(base,snapshot(d,rows));App.closeDocument(d.Name)
  trial['status']='FAIL' if any(trial[k] for k in ('edit_errors','edited_reopen_errors','restore_errors','restored_reopen_errors','invalid_edited_parts','invalid_restored_parts')) or any(c['status']=='FAIL' for c in trial['checks']+restores+trial['edited_reopen_geometry']+trial['restored_reopen_geometry']) or trial['links_after_edit']['status']=='FAIL' or not near(trial['edited_reopen_value'],v0+delta) or not near(trial['restored_reopen_value'],v0) else 'PASS'
  results.append(trial);print('EDIT',alias,trial['status'],'changed',len(changed),flush=True)
  write(report,{'input_file':str(path),'native_sha256':h0,'runtime':App.Version(),'validator_sha256':VERIFIER_SHA,'method':'Independent ordinary spreadsheet edits, measured downstream component changes, save/close/reopen, reverse recompute/restoration and saved reopen. No builder imported.','tests':results,'status':'FAIL' if any(t['status']=='FAIL' for t in results) or sha(path)!=h0 else 'PASS','source_preserved':sha(path)==h0,'seconds':time.time()-start})
 final={'input_file':str(path),'native_sha256':h0,'runtime':App.Version(),'validator_sha256':VERIFIER_SHA,'method':'Independent ordinary spreadsheet edits, measured downstream component changes, save/close/reopen, reverse recompute/restoration and saved reopen. No builder imported.','tests':results,'source_preserved':sha(path)==h0,'seconds':time.time()-start}
 final['status']='FAIL' if any(t['status']=='FAIL' for t in results) or not final['source_preserved'] else 'NOT RUN' if not results or any(t['status']=='NOT RUN' for t in results) else 'PASS'
 write(report,final)
 return results

def compare_regeneration(path,manifest,fresh,fresh_manifest,report,log=None):
 start=time.time();h0=sha(path);h1=sha(fresh);d=App.openDocument(str(path));d.recompute();e=App.openDocument(str(fresh));e.recompute()
 a={r['id']:r for r in manifest['parts']};b={r['id']:r for r in fresh_manifest['parts']};missing=sorted(set(a)-set(b));extra=sorted(set(b)-set(a));checks=[]
 for ident in sorted(set(a)&set(b)):
  s1,s2=part_shape(d,a[ident]),part_shape(e,b[ident]);bd=max(abs(x-y) for x,y in zip(bounds(s1),bounds(s2)));vd=abs(s1.Volume-s2.Volume);sd=symmetric_difference(s1,s2)
  checks.append({'id':ident,'bounds_delta_mm':bd,'volume_delta_mm3':vd,'symmetric_difference_mm3':sd,'fresh_valid':s2.isValid(),'fresh_solids':len(s2.Solids),'status':'PASS' if bd<LIN_TOL and vd<VOL_TOL and sd<VOL_TOL and s2.isValid() and len(s2.Solids)==1 else 'FAIL'})
 errors={'delivered':state_errors(d),'fresh':state_errors(e)};parameter_checks=[]
 p1,p2=d.getObject('Parameters'),e.getObject('Parameters')
 for cell in p1.getNonEmptyCells():
  alias=p1.getAlias(cell)
  if not alias:continue
  try:
   v1,v2=quantity(d,alias),quantity(e,alias);parameter_checks.append({'alias':alias,'delivered':v1,'fresh':v2,'status':'PASS' if near(v1,v2) else 'FAIL'})
  except Exception as exc:parameter_checks.append({'alias':alias,'status':'FAIL','error':repr(exc)})
 record={'delivered_file':str(path),'delivered_sha256':h0,'fresh_file':str(fresh),'fresh_sha256':h1,'runtime':App.Version(),'occ':Part.OCC_VERSION,'method':'Independent actual saved native geometry comparison after source regeneration. No builder imported by this comparator. Exact component BRep symmetric differences supplement placed bounds/volumes; byte-identical FCStd is not expected.','missing_components':missing,'extra_components':extra,'parts':checks,'parameters':parameter_checks,'document_errors':errors,'fresh_sketches':[{'name':o.Name,'fully_constrained':o.FullyConstrained} for o in e.Objects if o.TypeId=='Sketcher::SketchObject'],'physical_acceptance':'NOT RUN'}
 if log and Path(log).exists():record['regeneration_log']={'path':str(log),'sha256':sha(log),'text':Path(log).read_text(errors='replace')}
 else:record['regeneration_log']={'status':'NOT RUN','note':'Builder execution log was not supplied to this comparison; report establishes geometry agreement of provided native files only.'}
 record['status']='FAIL' if missing or extra or any(errors.values()) or any(x['status']=='FAIL' for x in checks+parameter_checks) or not all(x['fully_constrained'] for x in record['fresh_sketches']) else 'PASS'
 App.closeDocument(d.Name);App.closeDocument(e.Name);record['files_preserved']=sha(path)==h0 and sha(fresh)==h1;record['seconds']=time.time()-start;record['validator_sha256']=VERIFIER_SHA
 if not record['files_preserved']:record['status']='FAIL'
 write(report,record);print('REGEN_COMPARE',record['status'],len(checks),'parts',flush=True)
 return record

def compare_donor(path,manifest,donor_root,report):
 start=time.time();donor_root=Path(donor_root)
 original=donor_root/'BR_OBA_R01.FCStd';mfile=donor_root/'records/build_manifest.json'
 if not original.is_file() or not mfile.is_file():
  result={'status':'NOT RUN','reason':'Required preserved donor FCStd or manifest absent','donor_file':str(original),'manifest':str(mfile)};write(report,result);return result
 oldmanifest=json.loads(mfile.read_text());h0=sha(path);h1=sha(original)
 d=App.openDocument(str(path));d.recompute();e=App.openDocument(str(original));e.recompute()
 new={r['id']:r for r in manifest['parts']};old={r['id']:r for r in oldmanifest['parts']};checks=[]
 for ident,row in new.items():
  rec={'id':ident,'new_object':row['object_name'],'new_native_type':d.getObject(row['object_name']).TypeId}
  if ident not in old:rec.update(classification='NEW',donor_source=None)
  else:
   donor=old[ident];a,b=part_shape(d,row),part_shape(e,donor)
   bd=max(abs(x-y) for x,y in zip(bounds(a),bounds(b)));vd=abs(a.Volume-b.Volume);sd=symmetric_difference(a,b)
   same=bd<LIN_TOL and vd<VOL_TOL and sd<VOL_TOL
   rec.update(classification='REUSED UNCHANGED' if same else 'MODIFIED',donor_source=donor['object_name'],bounds_delta_mm=bd,volume_delta_mm3=vd,symmetric_difference_mm3=sd,geometry_matches=same,
    source_expression_engine=[list(q) for q in getattr(e.getObject(donor['object_name']),'ExpressionEngine',[])],new_expression_engine=[list(q) for q in getattr(d.getObject(row['object_name']),'ExpressionEngine',[])])
  rec['compatibility_scope']='Geometrical classification from actual files; historical suitability and manufacturing fit require the evidence register.'
  checks.append(rec)
 removed=sorted(set(old)-set(new));errors={'new':state_errors(d),'donor':state_errors(e)}
 App.closeDocument(d.Name);App.closeDocument(e.Name)
 preserved=sha(path)==h0 and sha(original)==h1
 result={'status':'PASS' if preserved and not any(errors.values()) else 'FAIL','method':'Independent exact placed-solid bounds, volume and BRep symmetric difference; no construction code imported. A changed component identifier is classed new unless its separately documented ancestry is reviewed.','new_file':str(path),'new_sha256':h0,'donor_file':str(original),'donor_sha256':h1,'parts':checks,'classification_counts':dict(Counter(r['classification'] for r in checks)),'donor_ids_not_in_new_manifest':removed,'document_errors':errors,'files_preserved':preserved,'seconds':time.time()-start,'validator_sha256':VERIFIER_SHA,'historical_compatibility':'NOT RUN by this numerical comparator; see the prototype compatibility register','physical_acceptance':'NOT RUN'}
 write(report,result);print('DONOR_COMPARE',result['status'],result['classification_counts'],flush=True);return result

def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--model',type=Path,default=ROOT/'BR_Plasmor_OBA_R01.FCStd');ap.add_argument('--manifest',type=Path,default=ROOT/'records/build_manifest.json');ap.add_argument('--phase',choices=['baseline','edits','compare','donor'],default='baseline');ap.add_argument('--report',type=Path);ap.add_argument('--work',type=Path,default=ROOT.parent/'work/plasmor_independent');ap.add_argument('--tests',nargs='*');ap.add_argument('--skip-exact-links',action='store_true');ap.add_argument('--fresh-model',type=Path);ap.add_argument('--fresh-manifest',type=Path);ap.add_argument('--regeneration-log',type=Path);ap.add_argument('--root',type=Path,default=ROOT,help='Project root; defaults locate the script parent.');ap.add_argument('--donor-root',type=Path,default=ROOT/'baseline/BR_OBA_R01');args=ap.parse_args();
 if args.root!=ROOT:
  if args.model==ROOT/'BR_Plasmor_OBA_R01.FCStd':args.model=args.root/'BR_Plasmor_OBA_R01.FCStd'
  if args.manifest==ROOT/'records/build_manifest.json':args.manifest=args.root/'records/build_manifest.json'
  if args.donor_root==ROOT/'baseline/BR_OBA_R01':args.donor_root=args.root/'baseline/BR_OBA_R01'
 m=json.loads(args.manifest.read_text());report=args.report or args.root/('records/independent_'+args.phase+'.json')
 if args.phase=='baseline':result=baseline(args.model.resolve(),m,report,not args.skip_exact_links)
 elif args.phase=='edits':
  tests=edits(args.model.resolve(),m,report,args.work,args.tests);result={'status':'FAIL' if any(t['status']=='FAIL' for t in tests) else 'NOT RUN' if not tests or any(t['status']=='NOT RUN' for t in tests) else 'PASS'}
 elif args.phase=='donor':result=compare_donor(args.model.resolve(),m,args.donor_root,report)
 else:
  if not args.fresh_model or not args.fresh_manifest:raise ValueError('compare needs --fresh-model and --fresh-manifest')
  result=compare_regeneration(args.model.resolve(),m,args.fresh_model.resolve(),json.loads(args.fresh_manifest.read_text()),report,args.regeneration_log)
 return 1 if result['status']=='FAIL' else 0
if __name__=='__main__':
 try:code=main()
 except Exception as exc:
  failure={'status':'FAIL','reason':'Verifier raised an exception; check was not completed','error':repr(exc),'traceback':traceback.format_exc(),'validator_sha256':VERIFIER_SHA}
  if '--report' in sys.argv:
   try:write(Path(sys.argv[sys.argv.index('--report')+1]),failure)
   except Exception:traceback.print_exc()
  print(json.dumps(failure),file=sys.stderr,flush=True);code=1
 sys.stdout.flush();sys.stderr.flush();os._exit(code)
