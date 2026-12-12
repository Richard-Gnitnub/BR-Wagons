"""Render the delivered VDA meshes, without changing their geometry.

Usage: python3 source/render_vda.py [--quick | --detail | --mode NAME]
Requires numpy, Pillow and a C++ compiler for the CPU z-buffer kernel.  All
assembled/exploded images use the same exported component meshes.  Paint and
flat livery lettering exist only in these previews, not in printable geometry.
The dated 210283 photo controls the photographed side; reverse markings remain
an explicitly inferred arrangement. No textures, fonts or photos are bundled.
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
    bool end=std::abs(X)>length/2-1.65;
    const double red[3]={.68,.29,.23},grey[3]={.55,.58,.54};
    auto base=(Z>=band || end)?red:grey;
    for(int j=0;j<3;++j)col[j]=base[j]*shades[k];
    // Gentle depth cue uses only the genuine recessed well surface.
    if(std::abs(Y)<bodywidth/2-.22 && std::abs(Y)>bodywidth/2-.65)
      for(int j=0;j<3;++j)col[j]*=.80;
    double localU=Y<0?X:-X;
    double wells[4]={-central/2-divider-cupboard/2+3.25,-central/2+9.2,central/2-9.2,central/2+divider+cupboard/2+3.25};
    // White is paint on actual latch geometry, not new detail on a flat wall.
    if(std::abs(Y)>bodywidth/2-.27 && std::abs(Y)<bodywidth/2-.04 && Z>floorheight+3.85 && Z<floorheight+8.8) {
      for(int q=0;q<4;++q)if(std::abs(localU-wells[q])<(q==0||q==3?2.03:2.73))
        for(int j=0;j<3;++j)col[j]=.94*shades[k];
    }
    if(std::abs(Y)>bodywidth/2-.06 && std::abs(Y)<bodywidth/2+.50 && !end) {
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
    if(uu>37.2 && Z>10.75)for(int j=0;j<3;++j)col[j]=.94*shades[k];
   } else if(material==3) {
    double X=u*wa[0]+v*wb[0]+t*wc[0],Y=u*wa[1]+v*wb[1]+t*wc[1],Z=u*wa[2]+v*wb[2]+t*wc[2];
    double dx=std::abs(X)-wheelbase/2,dz=Z-axleheight;
    if(std::abs(Y)>=capy-.02 && std::abs(Y)<=capy+caprise+.01 && dx*dx+dz*dz<1.55*1.55+.01) {
     const double yellow[3]={.80,.65,.15};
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
    folder=Path(tempfile.gettempdir())/'vda_cpu_render';folder.mkdir(exist_ok=True)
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
    candidates=[os.environ.get('VDA_RENDER_FONT',''),'/usr/share/fonts/opentype/urw-base35/NimbusSans'+('-Bold' if bold else '-Regular')+'.otf',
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


def decal_texture(length):
    # Coordinates were estimated from the dated selected-wagon photograph.
    # Only legible major branding/identity is depicted; unresolved fine stencil
    # wording is deliberately omitted. Typeface is an approximation.
    width,height=4096,920
    im=Image.new('L',(width,height),0);d=ImageDraw.Draw(im)
    def xy(u,z):return ((u+length/2)/length*width,(44-z)/30*height)
    def box(x0,z0,x1,z1,t=.10):
        a,b=xy(x0,z1),xy(x1,z0)
        d.rectangle((a,b),outline=255,width=max(1,round(t*width/length)))
    def textfit(text,x0,z0,x1,z1,bold=False):
        f=font(160,bold);bb=f.getbbox(text)
        tmp=Image.new('L',(bb[2]-bb[0]+8,bb[3]-bb[1]+8),0)
        ImageDraw.Draw(tmp).text((4-bb[0],4-bb[1]),text,font=f,fill=255)
        bb2=tmp.getbbox();tmp=tmp.crop(bb2)
        a,b=xy(x0,z1),xy(x1,z0)
        tmp=tmp.resize((max(1,round(b[0]-a[0])),max(1,round(b[1]-a[1]))),Image.Resampling.LANCZOS)
        im.paste(tmp,(round(a[0]),round(a[1])))
    box(-64.6,35.7,-56.6,40.5,.10)
    arr=BR_ARROW.copy();extent=arr.max(0)-arr.min(0);arrow_height=6.8*extent[1]/extent[0]
    arr=(arr-arr.min(0))/extent
    points=[xy(-64.0+u*6.8,40.0-v*arrow_height) for u,v in arr]
    d.polygon(points,fill=255)
    box(-55.7,35.7,-33.8,40.5,.10)
    textfit('Railfreight',-55.0,36.2,-34.5,40.0)
    box(-15.0,18.8,-6.2,24.0,.10)
    a,b=xy(-15,21.3),xy(-6.2,21.3);d.line((a,b),fill=255,width=2)
    textfit('VDA',-14.4,21.8,-10.1,23.5)
    textfit('210283',-14.5,19.3,-6.8,20.8)
    return np.ascontiguousarray(np.asarray(im),dtype=np.uint8)


def write_livery_guide(params):
    """Write a 1:1 model-size paint placement study, not certified decal art."""
    length,width,band,floor,central,cupboard,divider=params[:7]
    out=ROOT/'livery';out.mkdir(exist_ok=True)
    px=lambda u:90+u
    py=lambda z:62-z
    eave=49.1469816273-6.15-1.10
    elements=['<?xml version="1.0" encoding="UTF-8"?>',
        '<svg xmlns="http://www.w3.org/2000/svg" width="180mm" height="103mm" viewBox="0 0 180 103">',
        '<title>VDA 210283 — OO livery placement study</title>',
        '<desc>One SVG unit equals one model millimetre. Major markings traced from Gavin Judd’s photograph at Bridgend, 1 December 1988. Reverse side arrangement is inferred. Nimbus Sans approximates the lettering; this is not certified decal artwork.</desc>',
        '<rect width="180" height="103" fill="#f6f6f2"/>',
        '<rect width="180" height="1" fill="#9d3d32"/>',
        '<g font-family="Nimbus Sans, Arial, sans-serif" fill="#232d32">',
        '<text x="8" y="7.5" font-size="4.1" font-weight="bold">VDA 210283 | livery placement, OO 1:76.2</text>',
        '<text x="8" y="12" font-size="2.5">Photographed side L · Bridgend, 1 December 1988 · analytical finishing reference</text>',
        f'<rect x="{px(-length/2):.6f}" y="{py(eave):.6f}" width="{length:.6f}" height="{eave-floor:.6f}" fill="#8c948a" stroke="#303936" stroke-width="0.12"/>',
        f'<rect x="{px(-length/2):.6f}" y="{py(eave):.6f}" width="{length:.6f}" height="{eave-band:.6f}" fill="#ad4a3b"/>']
    # Light schematic door outlines provide placement landmarks only.
    joints=[0,-central/2,central/2,-central/2-divider-cupboard/2,central/2+divider+cupboard/2]
    for u in joints:
        elements.append(f'<path d="M {px(u):.6f},{py(floor):.6f} V {py(eave):.6f}" stroke="#303936" stroke-opacity="0.6" stroke-width="0.10"/>')
    def box(x0,z0,x1,z1):
        elements.append(f'<rect x="{px(x0):.4f}" y="{py(z1):.4f}" width="{x1-x0:.4f}" height="{z1-z0:.4f}" fill="none" stroke="#fafaf5" stroke-width="0.10"/>')
    box(-64.6,35.7,-56.6,40.5)
    arr=BR_ARROW.copy();extent=arr.max(0)-arr.min(0);arrow_height=6.8*extent[1]/extent[0]
    arr=(arr-arr.min(0))/extent
    points=' '.join(f'{px(-64.0+u*6.8):.5f},{py(40.0-v*arrow_height):.5f}' for u,v in arr)
    elements.append(f'<polygon points="{points}" fill="#fafaf5"/>')
    box(-55.7,35.7,-33.8,40.5)
    elements.append(f'<text x="{px(-55):.4f}" y="{py(36.2):.4f}" font-size="5.15" fill="#fafaf5" textLength="20.5" lengthAdjust="spacingAndGlyphs">Railfreight</text>')
    box(-15.0,18.8,-6.2,24.0)
    elements.append(f'<path d="M {px(-15):.4f},{py(21.3):.4f} H {px(-6.2):.4f}" stroke="#fafaf5" stroke-width="0.07"/>')
    elements.append(f'<text x="{px(-14.4):.4f}" y="{py(21.8):.4f}" font-size="2.33" fill="#fafaf5" textLength="4.3" lengthAdjust="spacingAndGlyphs">VDA</text>')
    elements.append(f'<text x="{px(-14.5):.4f}" y="{py(19.3):.4f}" font-size="2.05" fill="#fafaf5" textLength="7.7" lengthAdjust="spacingAndGlyphs">210283</text>')
    x0,x1=px(-length/2),px(length/2)
    elements.append(f'<path d="M {x0:.6f},50 V 56 M {x1:.6f},50 V 56 M {x0:.6f},54 H {x1:.6f}" fill="none" stroke="#48545b" stroke-width="0.15"/>')
    elements.append(f'<text x="90" y="58" text-anchor="middle" font-size="2.7">Over headstocks {length:.3f} mm · model dimensions in millimetres</text>')
    elements.extend([
        '<text x="8" y="65" font-size="2.7" font-weight="bold">Placement coordinates: local U along the outside view; Z above rail.</text>',
        '<text x="8" y="69" font-size="2.5">U = X on side L (Y negative); U = −X on side R. Red/grey boundary: Z = 34.20.</text>',
        '<text x="8" y="73" font-size="2.5">Ends/headstocks: red. Roof: grey. Other underframe: black. Grips: white. Axlebox cap faces: yellow.</text>',
        '<text x="8" y="79" font-size="2.5">Major markings follow the photographed side. Reverse layout is inferred; fine illegible stencils are omitted.</text>',
        '<text x="8" y="83" font-size="2.5">Nimbus Sans is a font approximation, not Rail Alphabet. Door outlines are schematic placement landmarks.</text>',
        '<text x="8" y="87" font-size="2.5">Colour swatches interpret an aged colour photograph; they are not measured paint or colour-standard matches.</text>',
        '<text x="8" y="93" font-size="2.5" font-weight="bold">Not certified decal artwork. No raised lettering is included in the printable CAD.</text>',
        '<path d="M 8,98 H 18 M 8,97 V 99 M 18,97 V 99" stroke="#232d32" stroke-width="0.18"/>',
        '<text x="21" y="99" font-size="2.5">10 mm scale check when printed at 100% / actual size</text>',
        '</g></svg>'])
    (out/'VDA_210283_Livery_Placement.svg').write_text('\n'.join(elements),encoding='utf-8')
    notes='''VDA 210283 — LIVERY PLACEMENT STUDY
OO 1:76.2. The SVG uses one unit per model millimetre and has a 10 mm scale check.
It is an analytical finishing reference, not certified decal artwork.

CONTROLLING SOURCE
Gavin Judd: VDA 210283, Bridgend, 1 December 1988.
https://ukrailwaypics.smugmug.com/UKRailRollingstock/V-Tops-codes/VDA-vans/i-7Vt5HSC
Major branding, livery division, number and TOPS panel are photographically estimated.
The reverse-side layout is inferred because a same-date full reverse-side view was
not found. Small unreadable maintenance, loading and equipment stencils are omitted.
Do not read their omission as evidence that the prototype lacked those markings.
End/headstock colour and end fittings use supplementary VDA family evidence;
the precise condition of both 210283 ends on the selected date remains unconfirmed.

COORDINATE SYSTEM
U is horizontal in an outside side elevation: U=X for side L (Y negative), U=-X
for side R (Y positive). Z is height above rail. Values below are model mm.
The SVG and CPU-render paint use the same coordinate rectangles. They do not modify
or add to any native, STEP, STL or 3MF geometry. SVG door outlines are schematic.
The decimal coordinates provide repeatable placement, not a claim of measurement
accuracy from the photograph.

FEATURE                         U MIN     U MAX      Z MIN     Z MAX
Double-arrow white box          -64.60    -56.60      35.70     40.50
Double-arrow symbol             -64.00    -57.20      35.88     40.00
Railfreight white box           -55.70    -33.80      35.70     40.50
Railfreight lettering           -55.00    -34.50      36.20     40.00
TOPS/number panel               -15.00     -6.20      18.80     24.00
VDA lettering                   -14.40    -10.10      21.80     23.50
210283 lettering                -14.50     -6.80      19.30     20.80
TOPS/number panel divider       -15.00     -6.20      21.30     21.30
Red/grey division                                    34.20

PAINT AND LETTERING LIMITATIONS
Red upper side band, ends and headstocks; grey lower sides/roof; other underframe black; white
visible operating grips and yellow axlebox cap faces. Display colours interpret an aged colour photograph; no
spectral measurement, paint-standard match or precise weathering match is claimed.
The existing VBB R02 vector double arrow supplies the symbol's proportions.
Nimbus Sans approximates the text. It is not Rail Alphabet and is not supplied as
a font file. Render fallback is DejaVu Sans, then Liberation Sans if unavailable;
VDA_RENDER_FONT may name a locally installed alternative. SVG font substitution
can vary between viewers. The study does not establish white-ink print capability,
transfer-film suitability, adhesion or final decal dimensions after manufacture.
Check paint, lettering and transfer fit on a test piece before finishing the body.
'''
    (out/'LIVERY_README.txt').write_text(notes,encoding='utf-8')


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
    decal=decal_texture(params[0]);raster=get_kernel()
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


def load():
    mf=ROOT/'evidence/build_manifest.json';data=json.loads(mf.read_text())
    if data.get('exports_pending'):raise RuntimeError('Native build exists, but mesh exports are not ready.')
    p={row[0]:row[1] for row in data['rows'] if isinstance(row[1],(float,int))}
    values=[p.get('FrameLength',10210/76.2),p.get('BodyWidth',34.2),p.get('RailfreightBandBottom',34.2),p.get('FloorHeight',1199/76.2),p.get('CentralOpening',4978/76.2),p.get('CupboardOpening',2486/76.2)]
    values.append((values[0]-2*p.get('CornerPostWidth',1)-values[4]-2*values[5])/2)
    values.extend([p.get('Wheelbase',6320/76.2),p.get('WheelDiameter',11.5)/2,
        p.get('BearingMouthSpacing',20.5)/2+p.get('BearingDepth',2.8)+p.get('BearingBackWall',.6)+p.get('SuspensionClearance',.15)+1.78,
        p.get('AxleboxDomeRise',.35)])
    items=[]
    for part in data['parts']+data.get('references',[]):
        if part.get('coupon'):continue
        name=part['id'];material=0
        if name.startswith('01_'):col=GREY;material=1
        elif name.startswith('02_'):col=(.43,.45,.43)
        elif name.startswith('Handbrake_'):col=(.22,.24,.23);material=2
        elif name.startswith('Suspension_'):col=(.23,.25,.25);material=3
        elif name.startswith('Headstock_'):col=RED
        elif 'buffer' in name.lower():col=(.29,.31,.30)
        elif part.get('process','').lower()=='fdm':col=(.26,.29,.30)
        else:col=(.23,.25,.25)
        path=ROOT/part['assembly_stl'];blob=path.read_bytes()
        items.append(dict(id=name,v=stl(path,blob),sha256=hashlib.sha256(blob).hexdigest(),col=col,material=material,offset=np.array(part.get('explode',[0,0,0]),float),path=str(path.relative_to(ROOT))))
    for file in sorted((ROOT/'exports').glob('bought_envelope_*.stl')):
        blob=file.read_bytes()
        items.append(dict(id=file.stem,v=stl(file,blob),sha256=hashlib.sha256(blob).hexdigest(),col=(.25,.27,.27),material=0,offset=np.zeros(3),path=str(file.relative_to(ROOT))))
    return data,items,values


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--quick',action='store_true');ap.add_argument('--detail',action='store_true');ap.add_argument('--mode');args=ap.parse_args()
    data,items,params=load();out=ROOT/'previews';out.mkdir(exist_ok=True)
    write_livery_guide(params)
    studies=[
        ('assembled',(-1.45,-3,1.38),None,False,'VDA 210283 | assembled, 1:76.2','Railfreight paint study, Bridgend, 1 December 1988. Actual CAD meshes; bought wheels shown as envelopes.'),
        ('exploded',(-1.45,-3,1.38),None,True,'VDA R01 | exploded assembly','Same meshes and native offsets. Reference wheels, metal couplings and wire are bought or formed parts, not printed.'),
        ('side_a',(0,-1,0),None,False,'Side L | photographed side','Six leaves, four operating wells and seven horizontal intermediate strips. Fine stencil wording unresolved.'),
        ('side_b',(0,1,0),None,False,'Side R | inferred counterpart','Opposite-side fittings and marking positions remain an inference; no full same-wagon reverse photograph found.'),
        ('end_a',(-1,0,0),None,False,'End A | X negative','External end framing and hydraulic buffers. Same-design detail evidence; individual 210283 end condition open.'),
        ('end_b',(1,0,0),None,False,'End B | X positive','Same-design framing; fittings inferred for this end. Air-only hose and bought screw-coupling envelope.'),
        ('roof',(0,0,1),None,False,'Roof | plan','True cylindrical roof surface, separate component. Crown and width follow BR VD001A; local arc is an estimate.'),
        ('underframe',(0,0,-1),None,False,'Underframe | plan from below','Neutral inspection colours. Removable floor and bearing holders; hidden brake arrangement remains an inference.'),
        ('underside',(-1.2,-3,-1.9),None,False,'Underframe | oblique inspection','Neutral inspection colours. Slotted cosmetic disc carriers; schematic bought-wheel envelopes. Physical fit remains outstanding.'),
        ('door_detail',(0,-1,.025),(-33.6,-17.6,15.5,33.6,-16.5,42.8),False,'Central doors | runners, joints and operating wells','Actual supported resin geometry. Paint is flat; neither branding nor lettering is raised in the printable body.'),
        ('cupboard_detail',(0,-1,.025),(-66.5,-17.6,15.5,-32.7,-16.5,42.8),False,'Cupboard pair | hinges and locking recess','Correct paired cupboard opening beside the central sliders. Fine fixing locations are regularised estimates.'),
        ('end_detail',(-1,-.18,.15),(-68,-18,9,-62,18,49.7),False,'End framing | enlarged study','Roof seating, intermediate posts, headstock continuation and separate buffers shown from the delivered meshes.'),
        ('suspension_detail',(-.12,-1,.20),(28,-18,0,55,-9,16.2),False,'Running gear | long-link suspension and disc detail','11.5 mm PS34 wheel candidate. Flange, bearing, post-cure fit and running checks require physical parts.'),
    ]
    if args.quick:studies=studies[:1]
    if args.detail:studies=studies[-4:]
    if args.mode:studies=[s for s in studies if s[0]==args.mode]
    sizes={'assembled':(2000,1000),'exploded':(2000,1000),
        'side_a':(2000,820),'side_b':(2000,820),
        'end_a':(1200,1100),'end_b':(1200,1100),
        'roof':(2000,760),'underframe':(2000,760),'underside':(2000,1000),
        'door_detail':(2000,940),'cupboard_detail':(1300,1000),
        'end_detail':(1300,1100),'suspension_detail':(1500,1000)}
    for name,cam,crop,exp,title,caption in studies:
        w,h=sizes[name]
        im=render(items,cam,params,w,h,crop,exp,inspection=name in ('underframe','underside'))
        labelled(im,title,caption,out/(name+'.png'));print(name,flush=True)
    if not (args.quick or args.detail or args.mode):
        contact_sheet([out/(s+'.png') for s in ['side_a','side_b','end_a','end_b','roof','underframe']],out/'six_views.png','VDA 210283 | geometry and livery studies',2,(1100,650))
        contact_sheet([out/(s+'.png') for s in ['assembled','exploded']],out/'preview.png','VDA R01 | multipart OO model',1,(2000,1135))
    # Record exact geometry inputs to establish preview provenance.
    provenance={'model':data['name'],'source_manifest':'evidence/build_manifest.json','geometry':[{'path':i['path'],'sha256':i['sha256']} for i in items],
        'method':'CPU orthographic z-buffer of delivered STL triangles. Native mesh geometry unchanged. Flat paint/decal mapping only; approximate typeface and selected-wagon marking trace.',
        'renderer_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'tessellation':'Delivered assembly STLs are consumed directly; no additional tessellation or geometry smoothing is performed.',
        'paint_only':True,'font':'Nimbus Sans approximation; DejaVu Sans/Liberation Sans fallback; no font redistributed','livery_source':'Gavin Judd, VDA210283 at Bridgend, 1 December 1988; https://ukrailwaypics.smugmug.com/UKRailRollingstock/V-Tops-codes/VDA-vans/i-7Vt5HSC',
        'font_used':list(font(12).getname()),'reverse_side_markings':'inferred','small_stencil_text':'omitted; unresolved',
        'view_definitions':[{'filename':s[0]+'.png','camera_direction':s[1],'crop_world_mm':s[2],'exploded':s[3],'viewport_pixels':sizes[s[0]],'neutral_inspection_colours':s[0] in ('underframe','underside')} for s in studies],
        'outputs':[s[0]+'.png' for s in studies]}
    (out/'render_provenance.json').write_text(json.dumps(provenance,indent=2))
    (out/'VIEW_README.txt').write_text('''VDA R01 — MODEL VIEWS

assembled.png: Railfreight 210283 paint study on the actual assembled meshes.
exploded.png: the same meshes, translated by native manifest exploded offsets.
side_a.png / side_b.png: photographed side L and inferred counterpart side R.
end_a.png / end_b.png: the two ends, with same-design framing and inferred fittings.
roof.png / underframe.png: orthographic plan views from above and below.
underside.png: oblique inspection of the removable floor, running gear and brakes.
door_detail.png: central sliding pair, joints, runners and operating recesses.
cupboard_detail.png: adjacent hinged pair, hinge straps and operating recess.
end_detail.png: roof/end-framing relationship and headstock continuation.
suspension_detail.png: long links, leaf pack, roller-box cap and cosmetic disc.
six_views.png: both sides, both ends, roof and underframe together.
preview.png: assembled and exploded views together.

REPRODUCIBILITY
Run python3 source/render_vda.py from any working directory. Requires NumPy,
Pillow and a C++17 compiler named g++. The temporary CPU raster library is built
locally; no Blender, online rendering or image-generation service is used.
--quick renders the assembled view, --detail the four detail views, and --mode
NAME renders one named view. A complete run updates both montages.

render_provenance.json records source mesh SHA-256 values as loaded, the renderer
hash, camera directions, crop boxes, native offset usage and viewport sizes.
Mesh vertices are unchanged. Edge lines follow actual triangle adjacencies and
surface angles; the renderer adds no geometric detail or smoothing. The assembly
STLs already carry the tessellation set by the model build. Downward inspection
views use neutral inspection colours and a light below the wagon to expose the
underframe detail. Their pale floor/grey equipment do not prescribe paint colours;
assembled, exploded, side, end and detail livery views retain the black underframe.

PAINT AND REFERENCE PARTS
Branding and identity are flat paint overlays. They are absent from the printable
geometry. Nimbus Sans approximates the lettering; no font file is redistributed.
The dated photograph establishes side L's major markings. The reverse arrangement
and exact dated end condition remain unconfirmed. Unreadable fine stencils are
omitted, not invented. See livery/LIVERY_README.txt and the evidence record.

Native FreeCAD display colours are assigned per face and therefore approximate
the red/grey division on faces spanning that boundary. These preview images use
an analytic paint mask at Parameters.RailfreightBandBottom (Z = 34.20 mm by
default), evaluated on each visible surface sample. Its boundary follows that
parameter within raster resolution. This distinction changes no CAD geometry.

Bought-wheel envelopes, metal screw-coupling references and wire pipework appear
in assembly views. These are not supplied as printed running components. Wheels
are schematic envelopes for the nominated PS34 candidate, not a measured supplier
model. Pictures do not certify bearing fit, post-cure dimensions or running.
The model's coupon parts are deliberately absent from assembly views.
''',encoding='utf-8')


if __name__=='__main__':main()
