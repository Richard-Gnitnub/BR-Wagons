"""Deterministic CPU z-buffer render of actual exported geometry; no invented detail."""
from pathlib import Path
import struct,json,math,sys,ctypes,subprocess,tempfile
import numpy as np
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[1]
EDGE_CACHE={}

def raster_kernel():
    """Optional compiled version of the identical CPU barycentric raster loop."""
    source=Path(__file__).with_name('raster_kernel.cpp')
    binary=Path(tempfile.gettempdir())/'vbb_r02_raster_kernel.so'
    try:
        if not binary.exists() or binary.stat().st_mtime<source.stat().st_mtime:
            subprocess.run(['g++','-O3','-std=c++17','-shared','-fPIC',str(source),'-o',str(binary)],check=True,capture_output=True)
        lib=ctypes.CDLL(str(binary));fn=lib.raster_triangles
        ptr=ctypes.POINTER(ctypes.c_double)
        fn.argtypes=[ptr,ptr,ctypes.c_size_t,ctypes.c_int,ctypes.c_int,ptr,ptr]
        fn.restype=None
        def draw(tri,col,w,h,z,canvas):
            tri=np.ascontiguousarray(tri,dtype=np.float64);col=np.ascontiguousarray(col,dtype=np.float64)
            fn(tri.ctypes.data_as(ptr),col.ctypes.data_as(ptr),len(tri),w,h,z.ctypes.data_as(ptr),canvas.ctypes.data_as(ptr))
        return draw
    except (OSError,subprocess.SubprocessError):
        return None

FAST_RASTER=raster_kernel()

def feature_edges(tri):
    key=id(tri)
    if key in EDGE_CACHE:return EDGE_CACHE[key]
    vertices,idx=np.unique(np.round(tri.reshape(-1,3),6),axis=0,return_inverse=True);f=idx.reshape(-1,3)
    e=np.concatenate((f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]));e=np.sort(e,axis=1)
    order=np.lexsort((e[:,1],e[:,0]));e=e[order];owners=np.tile(np.arange(len(f)),3)[order]
    start=np.r_[0,np.flatnonzero(np.any(e[1:]!=e[:-1],axis=1))+1];count=np.diff(np.r_[start,len(e)])
    normals=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]);l=np.linalg.norm(normals,axis=1);l[l<1e-15]=1;normals/=l[:,None]
    edges=[]
    for pos,n in zip(start,count):
        if n!=2 or np.dot(normals[owners[pos]],normals[owners[pos+1]])<math.cos(math.radians(28)):
            edges.append(vertices[e[pos]])
    out=np.array(edges);EDGE_CACHE[key]=out;return out

def stl(path):
    data=Path(path).read_bytes();n=struct.unpack_from('<I',data,80)[0]
    dtype=np.dtype([('n','<f4',(3,)),('v','<f4',(3,3)),('a','<u2')])
    return np.frombuffer(data,dtype=dtype,count=n,offset=84)['v'].astype(float).copy()

def render(items,camera,w=1800,h=1000,crop=None):
    cam=np.array(camera,dtype=float);cam/=np.linalg.norm(cam)
    right=np.cross([0.,0.,1.],cam)
    if np.linalg.norm(right)<.01:right=np.array([1.,0.,0.])
    right/=np.linalg.norm(right);up=np.cross(cam,right)
    basis=np.array([right,up,cam]).T
    pts=np.concatenate([v.reshape(-1,3) for v,c in items])@basis
    lo=pts[:,:2].min(0);hi=pts[:,:2].max(0)
    if crop is not None:lo=np.array(crop[:2]);hi=np.array(crop[2:])
    scale=min((w-90)/(hi[0]-lo[0]),(h-70)/(hi[1]-lo[1]));ctr=(lo+hi)/2
    canvas=np.ones((h,w,3))*np.array([245,245,241])/255.;zbuf=np.full((h,w),-np.inf)
    light=cam*.52+np.array([-.25,-.2,.9]);light/=np.linalg.norm(light)
    for verts,col in items:
        normals=np.cross(verts[:,1]-verts[:,0],verts[:,2]-verts[:,0]);lens=np.linalg.norm(normals,axis=1);lens[lens<1e-20]=1
        normals/=lens[:,None]
        # Closed, consistently wound meshes: rear-facing facets cannot be seen.
        # Culling changes only raster cost, never the exported geometry.
        facing=normals@cam>1e-10
        shown=verts[facing];normals=normals[facing]
        diffuse=np.maximum(normals@light,0)
        # A controlled broad key light and fill keep submillimetre relief legible.
        colours=np.array(col)[None,:]*(.40+.60*diffuse)[:,None]
        # Surface cavities receive a modest ambient occlusion treatment. This
        # uses actual recessed triangle positions; it adds no geometric detail.
        if col==(.67,.49,.35):
            centres=shown.mean(axis=1)
            cavity=(np.abs(centres[:,1])<16.99)&(np.abs(normals[:,1])>.95)
            colours[cavity]*=.64
        proj=shown@basis;proj[:,:,0]=(proj[:,:,0]-ctr[0])*scale+w/2;proj[:,:,1]=h/2-(proj[:,:,1]-ctr[1])*scale
        in_frame=(proj[:,:,0].max(axis=1)>=0)&(proj[:,:,0].min(axis=1)<w)&(proj[:,:,1].max(axis=1)>=0)&(proj[:,:,1].min(axis=1)<h)
        proj=proj[in_frame];colours=colours[in_frame]
        if FAST_RASTER is not None:
            FAST_RASTER(proj,colours,w,h,zbuf,canvas)
            continue
        for tri,colour in zip(proj,colours):
            x0=max(0,int(math.floor(tri[:,0].min())));x1=min(w-1,int(math.ceil(tri[:,0].max())))
            y0=max(0,int(math.floor(tri[:,1].min())));y1=min(h-1,int(math.ceil(tri[:,1].max())))
            if x1<x0 or y1<y0:continue
            a,b,c=tri;den=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
            if abs(den)<1e-12:continue
            xx,yy=np.meshgrid(np.arange(x0,x1+1)+.5,np.arange(y0,y1+1)+.5)
            u=((b[1]-c[1])*(xx-c[0])+(c[0]-b[0])*(yy-c[1]))/den
            v=((c[1]-a[1])*(xx-c[0])+(a[0]-c[0])*(yy-c[1]))/den
            t=1-u-v;depth=u*a[2]+v*b[2]+t*c[2];patch=zbuf[y0:y1+1,x0:x1+1]
            mask=(u>=-1e-8)&(v>=-1e-8)&(t>=-1e-8)&(depth>patch)
            patch[mask]=depth[mask];canvas[y0:y1+1,x0:x1+1][mask]=colour
    # Visible hard edges show actual panel divisions in true orthographic views,
    # like FreeCAD's flat-lines display. Smooth tessellation edges stay hidden.
    for verts,col in items:
        edges=feature_edges(verts)@basis
        edges[:,:,0]=(edges[:,:,0]-ctr[0])*scale+w/2;edges[:,:,1]=h/2-(edges[:,:,1]-ctr[1])*scale
        for edge in edges:
            a,b=edge;n=max(2,int(np.max(np.abs(b[:2]-a[:2])))+1)
            if n>w+h:continue
            p=a+(b-a)*np.linspace(0,1,n)[:,None];x=np.rint(p[:,0]).astype(int);y=np.rint(p[:,1]).astype(int)
            good=(x>=0)&(x<w)&(y>=0)&(y<h);x=x[good];y=y[good];zz=p[good,2]
            vis=zz>=zbuf[y,x]-.035;x=x[vis];y=y[vis]
            canvas[y,x]=canvas[y,x]*.56+np.array(col)[None,:]*.22
    return Image.fromarray(np.uint8(np.clip(canvas,0,1)*255))

def font(size,bold=False):
    path='/usr/share/fonts/truetype/dejavu/DejaVuSans'+('-Bold' if bold else '')+'.ttf'
    return ImageFont.truetype(path,size)

def labelled(im,title,subtitle,path):
    out=Image.new('RGB',(im.width,im.height+120),'#f5f5f1');out.paste(im,(0,86));d=ImageDraw.Draw(out)
    d.rectangle((0,0,out.width,11),fill='#005b7f');d.text((38,27),title,font=font(30,True),fill='#183445')
    d.text((38,out.height-30),subtitle,font=font(15),fill='#425665');out.save(path)

def main():
    mf=ROOT/'evidence'/'build_manifest.json'
    data=json.loads(mf.read_text()) if mf.exists() else {'parts':[{'id':'01_BodyShell','assembly_stl':'exports/01_BodyShell_assembly.stl','explode':[0,0,17]},{'id':'02_Roof','assembly_stl':'exports/02_Roof_assembly.stl','explode':[0,0,40]}]}
    items=[];expl=[]
    for p in data['parts']:
        if p.get('coupon'):continue
        v=stl(ROOT/p['assembly_stl'])
        if p['id'].startswith('01_'):col=(.67,.49,.35)
        elif p['id'].startswith('02_'):col=(.64,.66,.66)
        elif p.get('process')=='fdm':col=(.28,.31,.33)
        elif 'buffer' in p['id'].lower():col=(.35,.37,.38)
        else:col=(.25,.28,.29)
        items.append((v,col));expl.append((v+np.array(p.get('explode',[0,0,0])),col))
    for p in data.get('references',[]):
        v=stl(ROOT/p['assembly_stl']);items.append((v,(.3,.32,.34)));expl.append((v+np.array(p.get('explode',[0,0,0])),(.3,.32,.34)))
    wheel_dir=ROOT/'evidence'/'render_meshes'
    if not wheel_dir.exists():wheel_dir=ROOT/'exports'
    for p in sorted(wheel_dir.glob('bought_envelope_*.stl')):
        v=stl(p);items.append((v,(.2,.22,.23)));expl.append((v,(.2,.22,.23)))
    out=ROOT/'previews';out.mkdir(exist_ok=True)
    modes=[('assembled',(-1.5,-3,1.45),items,'VBB R02 | assembled'),('exploded',(-1.5,-3,1.45),expl,'VBB R02 | linked exploded arrangement'),('side_a',(0,-1,.001),items,'VBB R02 | side A'),('side_b',(0,1,.001),items,'VBB R02 | side B'),('end_a',(-1,0,.001),items,'VBB R02 | end A'),('end_b',(1,0,.001),items,'VBB R02 | end B'),('underside',(-1.1,-2,-1.6),items,'VBB R02 | underside')]
    body_items=[item for item in items if item[1]==(.67,.49,.35)]
    modes.append(('latch_detail',(-.35,-1,.20),body_items,'VBB R02 | fixing rows and recessed latches',[-53,12,-15,39]))
    if '--quick' in sys.argv:modes=modes[:1]
    if '--detail' in sys.argv:modes=modes[-1:]
    for name,cam,it,title,*options in modes:
        im=render(it,cam,1800,950,crop=options[0] if options else None)
        labelled(im,title,'Rendered from delivered mesh geometry. Schematic bought wheels shown; colours distinguish parts.',out/(name+'.png'))
        print(name,flush=True)

if __name__=='__main__':main()
