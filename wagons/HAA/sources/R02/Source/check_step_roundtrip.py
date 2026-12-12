"""Boundary-based STEP/native comparison; called by verify_exports.py.

Compares valid individual solids, associates by centroid, uses optimal BRep
bounds and samples trimmed face interiors and edge positions in both
directions. Samples are measured to matched faces, never to solid interiors.
This is a sampled comparison, not a certified global Hausdorff bound.
"""
import math,sys
sys.path.append('/usr/lib/freecad-python3/lib')
import FreeCAD as App,Part

def xyz(v):return (float(v.x),float(v.y),float(v.z))
def distance(a,b):return math.sqrt(sum((x-y)**2 for x,y in zip(a,b)))
def optimal_bounds(shape):
 b=shape.optimalBoundingBox(False,False)
 return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]

def face_signature(face):return xyz(face.CenterOfMass),float(face.Area)

def match_faces(left,right,max_faces=64):
 ls=[face_signature(f) for f in left];rs=[face_signature(f) for f in right]
 if len(left)>max_faces:
  selected=set(sorted(range(len(left)),key=lambda i:ls[i][1],reverse=True)[:max_faces//2])
  selected.update(round(i*(len(left)-1)/(max_faces//2-1)) for i in range(max_faces//2))
 else:selected=set(range(len(left)))
 available=set(range(len(right)));pairs=[]
 for i in sorted(selected):
  centre,area=ls[i]
  def cost(j):
   c,a=rs[j]
   return sum((x-y)**2 for x,y in zip(centre,c)) + (abs(area-a)/max(area,a,1e-9))**2
  if i in available and cost(i)<1e-10:j=i
  else:j=min(available,key=cost)
  available.remove(j);pairs.append((i,j,distance(centre,rs[j][0]),abs(area-rs[j][1])))
 return pairs

def samples_on_face(face):
 """Trim-aware UV grid plus boundary samples, including non-circular edges."""
 points=[];u0,u1,v0,v1=face.ParameterRange
 if all(math.isfinite(v) for v in (u0,u1,v0,v1)):
  for fu,fv in [(.5,.5),(.2,.2),(.2,.8),(.8,.2),(.8,.8)]:
   p=face.valueAt(u0+fu*(u1-u0),v0+fv*(v1-v0))
   # An untrimmed-surface point can lie outside this face's wire.
   if Part.Vertex(p).distToShape(face)[0]<1e-7:points.append(p)
 edges=face.Edges
 indices=sorted({round(i*(len(edges)-1)/3) for i in range(4)}) if len(edges)>4 else range(len(edges))
 for i in indices:
  edge=edges[i]
  p0,p1=edge.ParameterRange
  points.append(edge.valueAt((p0+p1)/2))
 # Avoid repeated edge endpoints within the face.
 unique={tuple(round(v,9) for v in xyz(p)):p for p in points}
 return list(unique.values())

def sample_faces(left,right,pairs):
 count=0;maximum=0.;worst=None;sum_sq=0.
 for i,j,centre_error,area_error in pairs:
  for source,target,direction in [(left[i],right[j],'native_to_STEP'),(right[j],left[i],'STEP_to_native')]:
   for p in samples_on_face(source):
    d=float(Part.Vertex(p).distToShape(target)[0]);count+=1;sum_sq+=d*d
    if d>maximum:maximum=d;worst={'direction':direction,'native_face':i+1,'STEP_face':j+1,'point_mm':xyz(p)}
 return {'samples':count,'maximum_distance_mm':maximum,'RMS_distance_mm':math.sqrt(sum_sq/max(count,1)),
  'worst_sample':worst,'method':'Bidirectional five-point trimmed-face UV grid and up to four edge midpoints; distances to associated faces, not solid interiors.',
  'scope':'Sampled boundary comparison; no global maximum-deviation proof.'}

def compare_step(physical,step_shape):
 expected=[(o.Name,o.Shape.Solids[0]) for o in physical]
 actual=list(step_shape.Solids);unused=set(range(len(actual)));comparisons=[]
 result={'expected_solid_count':len(expected),'reimport_solid_count':len(actual),'reimport_valid':step_shape.isValid(),
  'bounds_method':'optimalBoundingBox(useTriangulation=False,useShapeTolerance=False)',
  'acceptance':{'maximum_optimal_bound_error_mm':0.00001,'maximum_relative_volume_error':0.0001,
   'minimum_absolute_volume_tolerance_mm3':0.00001,'maximum_centroid_distance_mm':0.005,
   'maximum_sampled_boundary_distance_mm':0.005},'components':comparisons}
 if len(expected)!=len(actual):result['status']='FAIL';return result
 for name,source in expected:
  centre=xyz(source.CenterOfMass)
  index=min(unused,key=lambda j:distance(centre,xyz(actual[j].CenterOfMass)))
  unused.remove(index);target=actual[index]
  centroid_error=distance(centre,xyz(target.CenterOfMass));sv=source.Volume;tv=target.Volume
  absolute_volume_error=abs(sv-tv);relative_volume_error=absolute_volume_error/max(abs(sv),1e-12)
  sb=optimal_bounds(source);tb=optimal_bounds(target);bound_error=max(abs(a-b) for a,b in zip(sb,tb))
  c={'name':name,'STEP_solid_index':index+1,'native_volume_mm3':sv,'STEP_volume_mm3':tv,
   'absolute_volume_error_mm3':absolute_volume_error,'relative_volume_error':relative_volume_error,
   'native_centroid_mm':centre,'STEP_centroid_mm':xyz(target.CenterOfMass),'centroid_distance_mm':centroid_error,
   'native_optimal_bounds_mm':sb,'STEP_optimal_bounds_mm':tb,'maximum_optimal_bound_error_mm':bound_error,
   'native_faces':len(source.Faces),'STEP_faces':len(target.Faces),'valid':target.isValid()}
  if len(source.Faces)==len(target.Faces):
   pairs=match_faces(source.Faces,target.Faces)
   c['faces_sampled']=len(pairs)
   c['face_selection']='All faces if <=64; otherwise largest32 faces by area plus32 uniformly distributed face indices (duplicates removed).'
   c['face_matching_max_centroid_distance_mm']=max(p[2] for p in pairs)
   c['boundary_comparison']=sample_faces(source.Faces,target.Faces,pairs)
  else:c['boundary_comparison']={'status':'NOT RUN','reason':'Face topology changed; one-to-one face association unavailable.'}
  boundary=c['boundary_comparison']
  good=(target.isValid() and bound_error<=1e-5 and centroid_error<=.005 and
   absolute_volume_error<=max(1e-5,abs(sv)*1e-4) and boundary.get('samples',0)>0 and
   boundary.get('maximum_distance_mm',math.inf)<=.005)
  c['status']='PASS' if good else 'FAIL';comparisons.append(c)
  print('STEP_COMPONENT',name,c['status'],'volume_relative',relative_volume_error,'sample_max_mm',boundary.get('maximum_distance_mm'),'samples',boundary.get('samples'),flush=True)
 result['maximum_sampled_boundary_distance_mm']=max(c['boundary_comparison'].get('maximum_distance_mm',math.inf) for c in comparisons)
 result['sample_count']=sum(c['boundary_comparison'].get('samples',0) for c in comparisons)
 result['maximum_relative_volume_error']=max(c['relative_volume_error'] for c in comparisons)
 result['expected_volume_mm3']=sum(s.Volume for n,s in expected)
 result['reimport_volume_mm3']=sum(s.Volume for s in actual)
 result['absolute_volume_error_mm3']=abs(result['reimport_volume_mm3']-result['expected_volume_mm3'])
 result['status']='PASS' if result['reimport_valid'] and all(c['status']=='PASS' for c in comparisons) else 'FAIL'
 return result
