import trimesh,numpy as np,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
root=ROOT/'validation/source_baseline';root.mkdir(exist_ok=True)
m=trimesh.load(ROOT/'originals/VGA_Wagon_v0_1.stl');v=m.vertices
# planar section path bounds for bearing and buffer holes
for axis,plane in [(1,57.5),(1,58),(1,58.8),(1,59),(1,59.2),(1,59.4),(1,59.6),(1,60),(0,-16),(0,-17.5),(0,-19),(0,150),(0,151.4),(0,66.9),(0,50)]:
 s=m.section(plane_origin=np.eye(3)[axis]*plane,plane_normal=np.eye(3)[axis])
 if s is None:continue
 print('SECTION',axis,plane)
 for p in s.discrete:
  bb=np.stack([p.min(axis=0),p.max(axis=0)])
  if np.max(bb[1]-bb[0])<8:print('small',len(p),bb.round(5).tolist(), 'center',bb.mean(axis=0).round(5).tolist())
# ring vertices in expected bore
for side in [False,True]:
 vv=v[(v[:,0]>5)&(v[:,0]<11)&(v[:,2]>24)&(v[:,2]<29)&(v[:,1]>(70 if side else 0))&(v[:,1]<(100 if side else 70))]
 print('AXLE ring rows')
 for y in np.unique(vv[:,1].round(4)):
  xy=vv[np.abs(vv[:,1]-y)<.0001][:,[0,2]]
  if len(xy)>5:print(y,len(xy),xy.min(axis=0).round(4),xy.max(axis=0).round(4),xy.mean(axis=0).round(4))
