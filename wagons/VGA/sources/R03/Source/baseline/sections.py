import trimesh,numpy as np,matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
root=ROOT/'validation/source_baseline';root.mkdir(exist_ok=True)
m=trimesh.load(ROOT/'originals/VGA_Wagon_v0_1.stl')
fig,ax=plt.subplots(3,1,figsize=(15,10))
for a,dim,plane,axes,lab in [(ax[0],1,57.5,[0,2],'Inner axlebox face Y=57.5'),(ax[1],1,55.0,[0,2],'Outer axlebox face Y=55.0'),(ax[2],0,50,[1,2],'Transverse cross section X=50')]:
 n=np.eye(3)[dim];o=n*plane;s=m.section(plane_origin=o,plane_normal=n)
 seg=[]
 for path in s.discrete:
  a.plot(path[:,axes[0]],path[:,axes[1]],linewidth=.6,color='black')
 a.set_aspect('equal');a.set_title(lab);a.grid(True,alpha=.2)
fig.tight_layout();fig.savefig(root/'baseline_sections.png',dpi=160)
# close-up axle side cross section
fig,a=plt.subplots(figsize=(12,8));s=m.section(plane_origin=[0,55.0,0],plane_normal=[0,1,0])
for path in s.discrete: a.plot(path[:,0],path[:,2],linewidth=.7,color='black')
a.set_xlim(-9,25);a.set_ylim(22,39);a.set_aspect('equal');a.grid(True);fig.savefig(root/'baseline_axle_section.png',dpi=160)
