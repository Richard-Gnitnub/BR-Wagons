"""Render the delivered VBA meshes, without changing their geometry.

Usage: python3 source/render_vba.py [--quick | --detail | --mode NAME]
Requires numpy, Pillow and a C++ compiler for the CPU z-buffer kernel.  All
assembled/exploded images use the same exported component meshes.  Paint and
flat livery lettering exist only in these previews, not in printable geometry.
The dated200586 photograph controls the photographed-side coarse livery only; reverse lettering is omitted as unverified. No textures, fonts or photos are bundled.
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

# The polygon is the same proportional double-arrow geometry supplied with
# VBB R02 (BR_Double_Arrow.svg), normalised to its own bounding rectangle.
# Rendering white paint from these points adds no raised CAD geometry.
BR_ARROW = np.array([
    [203.1,289.5],[203.1,306.04],[154.68,306.04],[107.44,329.66],
    [203.11,329.66],[203.11,346.2],[107.44,346.2],[170.04,372.18],
    [127.52,372.18],[72.01,346.2],[23.59,346.2],[23.59,329.66],
    [72.01,329.66],[119.25,306.04],[23.58,306.04],[23.58,289.5],
    [119.25,289.5],[56.65,263.52],[99.17,263.52],[154.68,289.5],
])

KERNEL = r'''
#include <cmath>
#include <algorithm>
#include <cstddef>
extern "C" void raster(const double* triangles, const double* world,
 const double* colors, const double* shades, std::size_t count,
 int width, int height, double* depth, double* canvas, int material,
 const unsigned char* decal, int tw, int th, double length,
 double bodywidth, double band, double floorheight, double central,
 double cupboard, double divider, double wheelbase, double axleheight,
 double capy, double caprise) {
 for(std::size_t k=0;k<count;++k) {
  const double *a=triangles+9*k,*b=a+3,*c=a+6,*wa=world+9*k,*wb=wa+3,*wc=wa+6;
  int x0=std::max(0,int(std::floor(std::min({a[0],b[0],c[0]}))));
  int x1=std::min(width-1,int(std::ceil(std::max({a[0],b[0],c[0]}))));
  int y0=std::max(0,int(std::floor(std::min({a[1],b[1],c[1]}))));
  int y1=std::min(height-1,int(std::ceil(std::max({a[1],b[1],c[1]}))));
  double den=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1]);
  if(std::abs(den)<1e-14)continue;
  for(int y=y0;y<=y1;++y)for(int x=x0;x<=x1;++x) {
   double xx=x+.5,yy=y+.5;
   double u=((b[1]-c[1])*(xx-c[0])+(c[0]-b[0])*(yy-c[1]))/den;
   double v=((c[1]-a[1])*(xx-c[0])+(a[0]-c[0])*(yy-c[1]))/den;
   double t=1-u-v;
   if(u< -1e-8 || v< -1e-8 || t< -1e-8)continue;
   double zz=u*a[2]+v*b[2]+t*c[2]; auto i=std::size_t(y)*width+x;
   if(zz<=depth[i])continue;
   depth[i]=zz; double col[3]={colors[3*k],colors[3*k+1],colors[3*k+2]};
   if(material==1) {
    double X=u*wa[0]+v*wb[0]+t*wc[0],Y=u*wa[1]+v*wb[1]+t*wc[1],Z=u*wa[2]+v*wb[2]+t*wc[2];
    bool end=std::abs(X)>length/2-.5;
    const double red[3]={.68,.29,.23},grey[3]={.55,.58,.54};
    auto base=(Z>=band || end)?red:grey;
    for(int j=0;j<3;++j)col[j]=base[j]*shades[k];
    // Gentle depth cue uses only the genuine recessed well surface.
    if(std::abs(Y)<bodywidth/2-.22 && std::abs(Y)>bodywidth/2-.65)
      for(int j=0;j<3;++j)col[j]*=.80;
    double localU=Y<0?X:-X;
    double wells[3]={-central/2+11.12,-central/2+30.52,-central/2+49.56};
    // The photograph shows grey/dark well backs, not white rectangles.
    // Restrict modest metal highlights to the existing spindle and lever.
    if(Z>floorheight+7.3 && Z<floorheight+12.9) {
      for(int q=0;q<3;++q) {
        double du=localU-wells[q];
        bool shaft=std::abs(du-1.0)<.18 && std::abs(Y)>bodywidth/2-.19;
        bool lever=std::abs(du)<1.82 && Z<floorheight+8.6 && Z>floorheight+7.9 && std::abs(Y)>bodywidth/2-.02;
        if(shaft || lever)for(int j=0;j<3;++j)col[j]=.78*shades[k];
      }
    }
    if(Y<0 && std::abs(Y)>bodywidth/2-.06 && std::abs(Y)<bodywidth/2+.50 && !end) {
      double tu=(localU+length/2)/length;
      double tv=(44.0-Z)/30.0;
      int ix=int(tu*tw),iy=int(tv*th);
      if(ix>=0 && ix<tw && iy>=0 && iy<th) {
       double alpha=decal[std::size_t(iy)*tw+ix]/255.;
       for(int j=0;j<3;++j)col[j]=col[j]*(1-alpha)+.96*shades[k]*alpha;
      }
    }
   } else if(material==2) {
    double X=u*wa[0]+v*wb[0]+t*wc[0],Y=u*wa[1]+v*wb[1]+t*wc[1],Z=u*wa[2]+v*wb[2]+t*wc[2];
    double uu=Y<0?X:-X;
    // No selected-wagon handbrake grip paint colour is established.
   } else if(material==3) {
    double X=u*wa[0]+v*wb[0]+t*wc[0],Y=u*wa[1]+v*wb[1]+t*wc[1],Z=u*wa[2]+v*wb[2]+t*wc[2];
    double dx=std::abs(X)-wheelbase/2,dz=Z-axleheight;
    if(std::abs(Y)>=capy-.02 && std::abs(Y)<=capy+caprise+.01 && dx*dx+dz*dz<1.55*1.55+.01) {
     const double yellow[3]={.23,.25,.25};
     for(int j=0;j<3;++j)col[j]=yellow[j]*shades[k];
    }
   }
   for(int j=0;j<3;++j)canvas[3*i+j]=col[j];
  }
 }
}
'''


def get_kernel():
    tag=hashlib.sha256(KERNEL.encode()).hexdigest()[:14]
    folder=Path(tempfile.gettempdir())/'vba_cpu_render';folder.mkdir(exist_ok=True)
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
    candidates=[os.environ.get('VBA_RENDER_FONT',''),'/usr/share/fonts/opentype/urw-base35/NimbusSans'+('-Bold' if bold else '-Regular')+'.otf',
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
    # Observed Side L only; measurements from records/photo_trace_200586.json.
    # White artwork is a flat preview, never embossed manufacturing geometry.
    width,height=4096,920
    im=Image.new('L',(width,height),0);d=ImageDraw.Draw(im)
    span=9766/76.2;floor=1194/76.2
    def xy(x,z):return ((x-span/2+length/2)/length*width,(44-(z+floor))/30*height)
    ar=BR_ARROW.copy();ar=(ar-ar.min(0))/(ar.max(0)-ar.min(0))
    d.polygon([xy(.80+u*9.20,25.92-v*(9.20*108.66/179.53)) for u,v in ar],fill=255)
    def lettering(text,x,top,w,h,bold=False):
        f=font(180,bold);bb=f.getbbox(text)
        tmp=Image.new('L',(bb[2]-bb[0]+8,bb[3]-bb[1]+8),0)
        ImageDraw.Draw(tmp).text((4-bb[0],4-bb[1]),text,font=f,fill=255)
        tmp=tmp.crop(tmp.getbbox());a,b=xy(x,top),xy(x+w,top-h)
        tmp=tmp.resize((max(1,round(b[0]-a[0])),max(1,round(b[1]-a[1]))),Image.Resampling.LANCZOS)
        im.paste(tmp,(round(a[0]),round(a[1])))
    a,b=xy(13.35,25.33),xy(30.30,19.98)
    d.rectangle([a,b],outline=255,width=max(1,round(.16*width/length)))
    lettering('Railfreight',14.10,24.40,15.45,3.25,True)
    a,b=xy(13.49,9.05),xy(21.37,4.02)
    d.rectangle([a,b],outline=255,width=max(1,round(.11*width/length)))
    # The number and code are legible; tiny weight/maintenance entries are not.
    lettering('VBA',13.95,8.62,4.35,1.45)
    lettering('200586',13.95,5.95,7.05,1.38)
    d.line([xy(13.49,6.65),xy(21.37,6.65)],fill=255,width=max(1,round(.10*width/length)))
    return np.ascontiguousarray(np.asarray(im),dtype=np.uint8)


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


