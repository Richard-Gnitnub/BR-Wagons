"""Geometry-only CPU renderer adapted from the inspected VBA R01 method.

Used by render_holdall.py, which supplies its own kernel and comparative paint.
No donor wagon geometry, livery or markings are used. Requires numpy, Pillow
and a C++ compiler. Native geometry is read from the actual delivered STLs.
"""
from pathlib import Path
import argparse, ctypes, hashlib, json, math, os, struct, subprocess, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
BG = (244, 244, 240)
RED = np.array([0.68, 0.29, 0.23])
GREY = np.array([0.55, 0.58, 0.54])
EDGE_CACHE = {}

# The project-specific raster kernel is supplied by render_holdall.py.
KERNEL = ""


def get_kernel():
    tag=hashlib.sha256(KERNEL.encode()).hexdigest()[:14]
    folder=Path(tempfile.gettempdir())/'holdall_cpu_render';folder.mkdir(exist_ok=True)
    cpp=folder/(tag+'.cpp');so=folder/(tag+'.so')
    if not so.exists():
        cpp.write_text(KERNEL)
        subprocess.run(['g++','-O3','-std=c++17','-shared','-fPIC',str(cpp),'-o',str(so)],check=True,capture_output=True)
    fn=ctypes.CDLL(str(so)).raster
    D=ctypes.POINTER(ctypes.c_double);U=ctypes.POINTER(ctypes.c_ubyte)
    fn.argtypes=[D,D,D,D,ctypes.c_size_t,ctypes.c_int,ctypes.c_int,D,D,ctypes.c_int,U,ctypes.c_int,ctypes.c_int]+[ctypes.c_double]*11
    fn.restype=None
    def draw(tri,world,col,shade,w,h,z,canvas,material,decal,params):
        values=[np.ascontiguousarray(x,dtype=np.float64) for x in (tri,world,col,shade)]
        fn(*(x.ctypes.data_as(D) for x in values),len(tri),w,h,z.ctypes.data_as(D),canvas.ctypes.data_as(D),material,
           decal.ctypes.data_as(U),decal.shape[1],decal.shape[0],*params)
    return draw


def font(size,bold=False):
    candidates=[os.environ.get('HOLDALL_RENDER_FONT',''),'/usr/share/fonts/opentype/urw-base35/NimbusSans'+('-Bold' if bold else '-Regular')+'.otf',
                '/usr/share/fonts/truetype/dejavu/DejaVuSans'+('-Bold' if bold else '')+'.ttf',
                '/usr/share/fonts/truetype/liberation2/LiberationSans'+('-Bold' if bold else '-Regular')+'.ttf']
    for path in candidates:
        if path and Path(path).exists():return ImageFont.truetype(path,size)
    return ImageFont.load_default(size=size)


def stl(path,raw=None):
    data=Path(path).read_bytes() if raw is None else raw;n=struct.unpack_from('<I',data,80)[0]
    if len(data)!=84+n*50:raise ValueError('Expected binary STL: '+str(path))
    dtype=np.dtype([('n','<f4',(3,)),('v','<f4',(3,3)),('a','<u2')])
    return np.frombuffer(data,dtype=dtype,count=n,offset=84)['v'].astype(np.float64).copy()


def feature_edges(tri):
    key=id(tri)
    if key in EDGE_CACHE:return EDGE_CACHE[key]
    vertices,idx=np.unique(np.round(tri.reshape(-1,3),6),axis=0,return_inverse=True);f=idx.reshape(-1,3)
    e=np.concatenate((f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]));e=np.sort(e,axis=1)
    order=np.lexsort((e[:,1],e[:,0]));e=e[order];owners=np.tile(np.arange(len(f)),3)[order]
    start=np.r_[0,np.flatnonzero(np.any(e[1:]!=e[:-1],axis=1))+1];count=np.diff(np.r_[start,len(e)])
    normals=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]);lens=np.linalg.norm(normals,axis=1);lens[lens<1e-15]=1;normals/=lens[:,None]
    keep=count!=2;paired=np.flatnonzero(count==2);s=start[paired]
    keep[paired]=np.einsum('ij,ij->i',normals[owners[s]],normals[owners[s+1]])<math.cos(math.radians(35))
    out=vertices[e[start[keep]]];EDGE_CACHE[key]=out;return out


def basis_for(camera):
    cam=np.array(camera,dtype=float);cam/=np.linalg.norm(cam)
    right=np.cross([0.,0.,1.],cam)
    if np.linalg.norm(right)<.01:right=np.array([1.,0.,0.])
    right/=np.linalg.norm(right);up=np.cross(cam,right)
    return np.array([right,up,cam]).T


def decal_texture(length,panel_top):
    # render_holdall installs the correctly attributed comparative RGBA artwork.
    return np.zeros((1,1,4),dtype=np.uint8)


def render(items,camera,params,w=1800,h=950,crop=None,explode=False,paint=True,edges=True,inspection=False):
    basis=basis_for(camera);cam=basis[:,2]
    bound=np.concatenate([(i['v']+ (i['offset'] if explode else 0)).reshape(-1,3) for i in items])@basis
    lo=bound[:,:2].min(0);hi=bound[:,:2].max(0)
    if crop is not None:
        box=np.array([[x,y,z] for x in (crop[0],crop[3]) for y in (crop[1],crop[4]) for z in (crop[2],crop[5])])@basis
        lo=box[:,:2].min(0);hi=box[:,:2].max(0)
    scale=min((w-110)/max(.01,hi[0]-lo[0]),(h-80)/max(.01,hi[1]-lo[1]));ctr=(lo+hi)/2
    canvas=np.ones((h,w,3),np.float64)*(np.array(BG)/255);zbuf=np.full((h,w),-np.inf,np.float64)
    # Inspection views from below need a light on the inspected side; using
    # the overhead light there would hide the genuine underframe features.
    light=cam*.9+basis[:,1]*.4-basis[:,0]*.2 if cam[2]<-.1 else cam*.68+np.array([-.2,-.3,.9])
    light/=np.linalg.norm(light)
    decal=decal_texture(params[0],params[5]);raster=get_kernel()
    for item in items:
        verts=item['v'];normals=np.cross(verts[:,1]-verts[:,0],verts[:,2]-verts[:,0]);lens=np.linalg.norm(normals,axis=1);lens[lens<1e-15]=1;normals/=lens[:,None]
        facing=normals@cam>1e-10;shown=verts[facing];normals=normals[facing]
        shades=.57+.43*np.maximum(normals@light,0)
        colour=item['col']
        if inspection:
            name=item['id']
            if name=='Structural_Floor':colour=(.74,.76,.76)
            elif name.startswith('Bearing_Block_'):colour=(.56,.61,.64)
            elif name.startswith(('01_','02_')):colour=(.68,.70,.70)
            elif name.startswith('bought_envelope_'):colour=(.48,.50,.50)
            elif 'REFERENCE' in name:colour=(.64,.65,.66)
            else:colour=(.40,.43,.45)
        if 'face_colours' in item and not inspection:
            colours=np.asarray(item['face_colours'])[facing]*shades[:,None]
        else:
            colours=np.array(colour)[None,:]*shades[:,None]
        shifted=shown+(item['offset'] if explode else 0);proj=shifted@basis
        proj[:,:,0]=(proj[:,:,0]-ctr[0])*scale+w/2;proj[:,:,1]=h/2-(proj[:,:,1]-ctr[1])*scale
        inside=(proj[:,:,0].max(1)>=0)&(proj[:,:,0].min(1)<w)&(proj[:,:,1].max(1)>=0)&(proj[:,:,1].min(1)<h)
        raster(proj[inside],shown[inside],colours[inside],shades[inside],w,h,zbuf,canvas,item['material'] if paint and not inspection else 0,decal,params)
    if edges:
        for item in items:
            ee=(feature_edges(item['v'])+(item['offset'] if explode else 0))@basis
            ee[:,:,0]=(ee[:,:,0]-ctr[0])*scale+w/2;ee[:,:,1]=h/2-(ee[:,:,1]-ctr[1])*scale
            inside=(ee[:,:,0].max(1)>=0)&(ee[:,:,0].min(1)<w)&(ee[:,:,1].max(1)>=0)&(ee[:,:,1].min(1)<h)
            for edge in ee[inside]:
                a,b=edge;n=max(2,int(np.max(np.abs(b[:2]-a[:2])))+1)
                if n>w+h:continue
                p=a+(b-a)*np.linspace(0,1,n)[:,None];x=np.rint(p[:,0]).astype(int);y=np.rint(p[:,1]).astype(int)
                good=(x>=0)&(x<w)&(y>=0)&(y<h);x=x[good];y=y[good];zz=p[good,2]
                vis=zz>=zbuf[y,x]-.022;x=x[vis];y=y[vis]
                canvas[y,x]*=.78
    return Image.fromarray(np.uint8(np.clip(canvas,0,1)*255))


def labelled(im,title,subtitle,path):
    out=Image.new('RGB',(im.width,im.height+126),BG);out.paste(im,(0,82));d=ImageDraw.Draw(out)
    d.rectangle((0,0,out.width,9),fill='#9d3d32');d.text((36,28),title,font=font(28,True),fill='#232d32')
    d.text((36,out.height-31),subtitle,font=font(15),fill='#4a5458');out.save(path)
    return out


def contact_sheet(paths,out_path,title,cols=2,cell=(1000,600)):
    rows=math.ceil(len(paths)/cols);out=Image.new('RGB',(cols*cell[0],rows*cell[1]+82),BG);d=ImageDraw.Draw(out)
    d.rectangle((0,0,out.width,9),fill='#9d3d32');d.text((35,28),title,font=font(30,True),fill='#232d32')
    for k,p in enumerate(paths):
        im=Image.open(p);im.thumbnail((cell[0]-16,cell[1]-14),Image.Resampling.LANCZOS)
        x=(k%cols)*cell[0]+(cell[0]-im.width)//2;y=82+(k//cols)*cell[1]+(cell[1]-im.height)//2
        out.paste(im,(x,y))
    out.save(out_path)


