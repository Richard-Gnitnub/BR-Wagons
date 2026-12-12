"""Orthographic CPU z-buffer preview of the delivered STL files (not a slicer view)."""
from pathlib import Path
import struct
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parent
def read_stl(path):
    b=path.read_bytes();count=struct.unpack_from('<I',b,80)[0]
    dtype=np.dtype([('normal','<f4',(3,)),('vertices','<f4',(3,3)),('attr','<u2')])
    return np.frombuffer(b,dtype=dtype,count=count,offset=84)['vertices'].astype(float).copy()

def render(meshes,w=1350,h=900):
    az,el=np.radians([-65,45]);camera=np.array([np.cos(az)*np.cos(el),np.sin(az)*np.cos(el),np.sin(el)])
    right=np.cross([0,0,1],camera);right/=np.linalg.norm(right);up=np.cross(camera,right)
    basis=np.array([right,up,camera]).T
    allp=np.concatenate([v.reshape(-1,3) for v,col in meshes])@basis
    lower=allp[:,:2].min(0);upper=allp[:,:2].max(0)
    scale=min((w-90)/(upper[0]-lower[0]),(h-100)/(upper[1]-lower[1]))
    centre=(upper+lower)/2
    canvas=np.ones((h,w,3))*np.array([243,244,246])/255
    zbuf=np.full((h,w),-np.inf)
    light=np.array([-0.25,0.30,0.92]);light/=np.linalg.norm(light)
    for verts,colour in meshes:
        normals=np.cross(verts[:,1]-verts[:,0],verts[:,2]-verts[:,0]);normals/=np.linalg.norm(normals,axis=1)[:,None]
        colours=np.array(matplotlib.colors.to_rgb(colour))[None,:]*(.32+.68*np.maximum(normals@light,0))[:,None]
        projected=verts@basis
        projected[:,:,0]=(projected[:,:,0]-centre[0])*scale+w/2
        projected[:,:,1]=h/2-(projected[:,:,1]-centre[1])*scale
        for tri,colour in zip(projected,colours):
            x0=max(0,int(np.floor(tri[:,0].min())));x1=min(w-1,int(np.ceil(tri[:,0].max())))
            y0=max(0,int(np.floor(tri[:,1].min())));y1=min(h-1,int(np.ceil(tri[:,1].max())))
            if x1<x0 or y1<y0:continue
            a,b,c=tri
            den=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
            if abs(den)<1e-10:continue
            xx,yy=np.meshgrid(np.arange(x0,x1+1)+.5,np.arange(y0,y1+1)+.5)
            u=((b[1]-c[1])*(xx-c[0])+(c[0]-b[0])*(yy-c[1]))/den
            v=((c[1]-a[1])*(xx-c[0])+(a[0]-c[0])*(yy-c[1]))/den
            t=1-u-v;depth=u*a[2]+v*b[2]+t*c[2]
            patch=zbuf[y0:y1+1,x0:x1+1]
            mask=(u>=-1e-8)&(v>=-1e-8)&(t>=-1e-8)&(depth>patch)
            patch[mask]=depth[mask];canvas[y0:y1+1,x0:x1+1][mask]=colour
    return np.clip(canvas,0,1)


receiver=read_stl(ROOT/'Coupon_Receiver.stl')
male=read_stl(ROOT/'Coupon_Male_Gauge.stl')+np.array([39,0,1.2])
fig,ax=plt.subplots(figsize=(11,5.5),facecolor='#f3f4f6')
ax.imshow(render([(receiver,'#6e91ac'),(male,'#bd5b32')],w=1500,h=650));ax.set_axis_off()
fig.suptitle('HAA resin coupon | actual exported geometry',fontsize=17,color='#172b3a',y=.96)
fig.text(.5,.035,'Receiver 36 x 20 mm  |  Male gauge 3 x 2 mm tab  |  Not print-tested',ha='center',fontsize=11,color='#415463')
fig.subplots_adjust(top=.88,bottom=.08,left=.02,right=.98)
fig.savefig(ROOT/'coupon_preview.png',dpi=160,facecolor=fig.get_facecolor())
