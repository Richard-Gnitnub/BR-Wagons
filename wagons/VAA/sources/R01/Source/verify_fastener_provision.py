"""Read-only nominal screw-shank and nut provision checks for VAA R01.

These supplement the main verifier's head and driver-access envelopes.
All hardware is a labelled trial envelope; no measured product or thread fit
is asserted. Only the intended carrier thread engagement is excluded from
collision rejection; every other physical component is checked.
"""
from pathlib import Path
import sys,json,hashlib,math,os,time
sys.path.insert(0,'/usr/lib/freecad/lib')
import FreeCAD as App,Part
V=App.Vector
ROOT=Path(__file__).resolve().parents[1]
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def value(p,n):
 q=getattr(p,n);return float(q.Value if hasattr(q,'Value') else q)
def main():
 master=ROOT/'VAA_R01.FCStd';before=digest(master);d=App.openDocument(str(master));p=d.Parameters
 m=json.loads((ROOT/'records/build_manifest.json').read_text());rows=[r for r in m['parts'] if not r.get('coupon')]
 parts={r['id']:d.getObject(r['object_name']).Shape for r in rows}
 def hits(shape,excluded=()):
  result=[]
  for name,other in parts.items():
   if name in excluded:continue
   if not shape.BoundBox.intersect(other.BoundBox):continue
   vol=shape.common(other).Volume
   if vol>1e-5:result.append({'part':name,'overlap_mm3':vol})
  return result
 floor=value(p,'FloorHeight');bottom=floor-value(p,'FloorThickness');body=[];carrier=[];nuts=[]
 # Body screw head seats at the measured counterbore roof (0.65 mm above
 # floor underside). Four-millimetre nominal under-head shafts rise into nuts.
 floor_shape=parts['Structural_Floor'];counterbores={}
 for f in floor_shape.Faces:
  s=f.Surface
  if isinstance(s,Part.Cylinder) and abs(abs(s.Axis.z)-1)<1e-6 and abs(s.Radius-value(p,'BodyMountHeadDiameter')/2)<1e-6:
   xy=(round(s.Center.x,6),round(s.Center.y,6));counterbores[xy]=max(counterbores.get(xy,-1e6),f.BoundBox.ZMax)
 for xy,seat in sorted(counterbores.items()):
  x,y=xy;shaft=Part.makeCylinder(.8,4,V(x,y,seat));bore_hits=hits(shaft)
  # This is an assumed DIN-size-style envelope only, not a catalogue claim.
  nut_bottom=floor+value(p,'BodyMountBossHeight')-1.45
  af=3.2;r=af/math.sqrt(3);pts=[V(x+r*math.cos(i*math.pi/3),y+r*math.sin(i*math.pi/3),nut_bottom) for i in range(6)]
  pts.append(pts[0]);nut=Part.Face(Part.makePolygon(pts)).extrude(V(0,0,1.3))
  # A nominal threaded bore is represented as an open 1.6 mm cylinder.
  nut=nut.cut(Part.makeCylinder(.8,1.5,V(x,y,nut_bottom-.1)))
  nut_hits=hits(nut)
  engagement=max(0,min(seat+4,nut_bottom+1.3)-max(seat,nut_bottom))
  body.append({'centre_xy_mm':[x,y],'under_head_seat_z_mm':seat,'nominal_length_mm':4,'shank_diameter_mm':1.6,
               'nut_overlap_engagement_mm':engagement,'tip_above_body_foot_mm':seat+4-(floor+value(p,'BodyMountBossHeight')),
               'intersections':bore_hits,'status':'PASS' if not bore_hits and engagement>=1.3-1e-6 else 'FAIL'})
  nuts.append({'centre_xy_mm':[x,y],'af_mm':3.2,'height_mm':1.3,'base_z_mm':nut_bottom,'intersections':nut_hits,
               'status':'PASS' if not nut_hits else 'FAIL'})
 # Carrier screws enter from above. Their threaded portion intentionally
 # overlaps the selected bearing block, which must be hand tapped after print.
 for tag in ['AL','AR','BL','BR']:
  ax=-1 if tag[0]=='A' else 1;side=-1 if tag[-1]=='L' else 1
  x=ax*value(p,'Wheelbase')/2+value(p,'BearingMountOffset')
  y=side*(value(p,'BearingMouthSpacing')/2+(value(p,'BearingDepth')+value(p,'BearingBackWall'))/2)
  shaft=Part.makeCylinder(.8,4,V(x,y,floor),V(0,0,-1));intended='Bearing_Block_'+tag
  c_hits=hits(shaft,[intended]);engagement=4-value(p,'FloorThickness')
  pilot_radii=[]
  for f in parts[intended].Faces:
   s=f.Surface
   if isinstance(s,Part.Cylinder) and abs(abs(s.Axis.z)-1)<1e-6 and abs(s.Center.x-x)<1e-5 and abs(s.Center.y-y)<1e-5:
    pilot_radii.append(s.Radius)
  carrier.append({'carrier':tag,'centre_xy_mm':[x,y],'nominal_length_mm':4,'shank_diameter_mm':1.6,
    'intended_thread_engagement_mm':engagement,'actual_pilot_diameter_mm':2*min(pilot_radii),
    'intended_interference_exclusion':intended,'intersections_with_other_parts':c_hits,
    'status':'PASS' if not c_hits and engagement>=2.5-1e-6 else 'FAIL'})
 App.closeDocument(d.Name);after=digest(master)
 result={'schema':'VAA-nominal-fastener-provision-1','master':str(master),'sha256_before':before,'sha256_after':after,
  'source_sha256':digest(Path(__file__)),'scope':'Read-only final native nominal geometric provision. Supplements main native head/driver tests; no model modification.',
  'body_screws':body,'body_nuts':nuts,'carrier_screws':carrier,
  'assumptions':{'screw_outer_diameter_mm':1.6,'under_head_length_mm':4,'nut_af_mm':3.2,'nut_height_mm':1.3,'source':'Trial envelopes only; actual bought hardware unmeasured.'},
  'limitations':['Threads are not modelled. Carrier1.25mm pilots need hand tapping; actual thread engagement and strength NOT RUN.',
                 'Nut/screw tolerances, thread runout, screw lead, printed shrinkage and cured fit NOT RUN.',
                 'Main verifier separately checks3mm-dia x1.6mm heads and2mm driver shafts.'],
  'status':'PASS' if before==after and len(body)==4 and len(nuts)==4 and len(carrier)==4 and all(r['status']=='PASS' for r in body+nuts+carrier) else 'FAIL'}
 (ROOT/'records/fastener_provision.json').write_text(json.dumps(result,indent=2));print(result['status'],flush=True)
 return 0 if result['status']=='PASS' else 1
if __name__=='__main__':
 rc=main();sys.stdout.flush();sys.stderr.flush();os._exit(rc)
