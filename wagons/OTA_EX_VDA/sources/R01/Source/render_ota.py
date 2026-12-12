"""Render actual OTA export meshes with a CPU z-buffer.
No geometry repair, image generation or invented weathering is used. Flat paint
and supported vector lettering are presentation only. Exact photographed date,
unseen faces and far-side arrangement remain unverified. Views are orthographic;
the comparison camera is approximate, not a calibrated photographic overlay.
Based on the preserved VDA R01 CPU raster method, adapted for this separate model.
Requires Python3, numpy, Pillow, g++, and Inkscape for SVG alpha rasterisation.
"""
from pathlib import Path
import argparse,ctypes,hashlib,json,math,os,struct,subprocess,tempfile
import numpy as np
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[1]
BG=(244,245,241)
EDGE_CACHE={}
ATLAS=None

KERNEL=r"""
#include <cmath>
#include <algorithm>
#include <cstddef>
extern "C" void raster(const double* triangles,const double* world,
 const double* colors,const double* shades,std::size_t count,
 int width,int height,double* depth,double* canvas,int material,
 const unsigned char* decal,int tw,int th,double floorheight,
 double overallwidth,double framelength,double numberx,double numberheight,
 double numberwidth,double endfront,double logoy,double logoheight,
 double logowidth,double wheelbase) {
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
   if(u< -1e-8||v< -1e-8||t< -1e-8)continue;
   double zz=u*a[2]+v*b[2]+t*c[2];auto i=std::size_t(y)*width+x;
   if(zz<=depth[i])continue;
   depth[i]=zz;double col[3]={colors[3*k],colors[3*k+1],colors[3*k+2]};
   double X=u*wa[0]+v*wb[0]+t*wc[0],Y=u*wa[1]+v*wb[1]+t*wc[1],Z=u*wa[2]+v*wb[2]+t*wc[2];
   int ix=-1,iy=-1;
   if(material==1 && Z<floorheight+5.5) {
    const double yellow[3]={.82,.66,.18};
    for(int j=0;j<3;++j)col[j]=yellow[j]*shades[k];
   } else if(material==2 && Y< -overallwidth/2+.005) {
    double tu=(X-numberx+numberwidth/2)/numberwidth;
    double tv=(floorheight+.4+numberheight/2-Z)/numberheight;
    if(tu>=0 && tu<1 && tv>=0 && tv<1) {ix=int(tu*2000);iy=int(tv*225);}
   } else if(material==3 && X<endfront+.012) {
    double tu=((Y<0?-logoy:logoy)+logowidth/2-Y)/logowidth;
    double tv=(27.+logoheight/2-Z)/logoheight;
    if(tu>=0 && tu<1 && tv>=0 && tv<1) {ix=2010+int(tu*64);iy=int(tv*864);}
   } else if(material==4) {
    double dx=std::abs(X)-wheelbase/2,dz=Z-5.75;
    if(std::abs(Y)>15.57 && dx*dx+dz*dz<1.55*1.55) {
     const double yellow[3]={.78,.63,.17};for(int j=0;j<3;++j)col[j]=yellow[j]*shades[k];
    }
   }
   if(ix>=0 && ix<tw && iy>=0 && iy<th) {
    double alpha=decal[std::size_t(iy)*tw+ix]/255.;
    for(int j=0;j<3;++j)col[j]=col[j]*(1-alpha)+.96*shades[k]*alpha;
   }
   for(int j=0;j<3;++j)canvas[3*i+j]=col[j];
  }
 }
}
"""
def get_kernel():
    tag=hashlib.sha256(KERNEL.encode()).hexdigest()[:14]
    folder=Path(tempfile.gettempdir())/'ota_cpu_render';folder.mkdir(exist_ok=True)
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
    candidates=[os.environ.get('OTA_RENDER_FONT',''),'/usr/share/fonts/opentype/urw-base35/NimbusSans'+('-Bold' if bold else '-Regular')+'.otf',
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
    d.rectangle((0,0,out.width,9),fill='#315b78');d.text((36,28),title,font=font(28,True),fill='#232d32')
    d.text((36,out.height-31),subtitle,font=font(15),fill='#4a5458');out.save(path)
    return out

def contact_sheet(paths,out_path,title,cols=2,cell=(1000,600)):
    rows=math.ceil(len(paths)/cols);out=Image.new('RGB',(cols*cell[0],rows*cell[1]+82),BG);d=ImageDraw.Draw(out)
    d.rectangle((0,0,out.width,9),fill='#315b78');d.text((35,28),title,font=font(30,True),fill='#232d32')
    for k,p in enumerate(paths):
        im=Image.open(p);im.thumbnail((cell[0]-16,cell[1]-14),Image.Resampling.LANCZOS)
        x=(k%cols)*cell[0]+(cell[0]-im.width)//2;y=82+(k//cols)*cell[1]+(cell[1]-im.height)//2
        out.paste(im,(x,y))
    out.save(out_path)
def decal_texture(_unused):
    global ATLAS
    if ATLAS is not None:return ATLAS
    tmp=Path(tempfile.gettempdir())/'ota_cpu_render';tmp.mkdir(exist_ok=True)
    atlas=Image.new('L',(2080,900),0)
    for fn,w,h,x in [('OTA_T200945_SideL_NumberPanel.svg',2000,225,0),('OTA_T200945_EndA_Kronospan.svg',64,864,2010)]:
        out=tmp/(fn+'.png')
        subprocess.run(['inkscape',str(ROOT/'artwork'/fn),'--export-type=png','--export-filename='+str(out),'--export-width='+str(w),'--export-height='+str(h)],check=True,capture_output=True)
        im=Image.open(out).convert('RGBA').getchannel('A');atlas.paste(im,(x,0))
    ATLAS=np.ascontiguousarray(np.array(atlas),dtype=np.uint8);return ATLAS

def load_items():
    mf=json.loads((ROOT/'exports/assembled_mesh/render_manifest.json').read_text())
    entries=mf if isinstance(mf,list) else mf.get('items',mf.get('parts',mf.get('meshes',[])))
    out=[]
    for c in entries:
        ident=c.get('id',c.get('object_name',''))
        if c.get('coupon') or ident.startswith(('Coupon_','Bearing_Fit_Coupon')):continue
        path=c.get('path',c.get('file',c.get('assembly_stl',c.get('mesh_path'))))
        path=Path(path)
        if not path.is_absolute():path=ROOT/path
        if not path.exists():path=ROOT/'exports/assembled_mesh'/path.name
        raw=path.read_bytes();mat=0
        if ident.startswith('Stanchion_'):col=(.62,.65,.65);mat=1
        elif ident.startswith('Socket_Rail_'):col=(.25,.40,.53);mat=2 if ident.endswith('L') else 0
        elif ident.startswith('Retained_End_'):col=(.40,.53,.62);mat=3 if ident.endswith('A') else 0
        elif ident.startswith('Deck_Panel_'):col=(.50,.43,.33)
        elif ident.startswith('Suspension_'):col=(.25,.27,.27);mat=4
        elif ident.startswith('TimberReference'):
            k=sum(ord(v) for v in ident)%5;col=(.47+k*.025,.36+k*.022,.23+k*.018)
        elif ident.startswith('Load_Tray_'):col=(.42,.36,.26)
        elif ident.startswith(('BoughtWheel','BoughtFlange','Hydraulic_Buffer_')):col=(.42,.44,.43)
        elif 'REFERENCE' in ident or ident.startswith('BoughtAxle'):col=(.32,.34,.33)
        elif c.get('process','').lower()=='fdm':col=(.31,.33,.34)
        else:col=(.26,.28,.28)
        out.append(dict(id=ident,v=stl(path,raw),col=col,material=mat,offset=np.array(c.get('explode',[0,0,0]),float),path=str(path.relative_to(ROOT)),sha256=hashlib.sha256(raw).hexdigest(),load=ident.startswith(('TimberReference','Load_Tray_','LoadStrapReference'))))
    bm=json.loads((ROOT/'verification/build_manifest.json').read_text());p={r[0]:r[1] for r in bm['rows'] if isinstance(r[1],(float,int))}
    params=[p['FloorHeight'],p['OverallWidth'],p['FrameLength'],-32.2,p['NumberPanelHeight'],p['NumberPanelLength'],-((p['FrameLength']-53/76.2)/2+p['EndPanelThickness']+p['EndRibProjection']),16.65,10.8,.8,p['Wheelbase']]
    return out,params

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--mode');ap.add_argument('--quick',action='store_true');args=ap.parse_args()
    items,params=load_items();out=ROOT/'views';out.mkdir(exist_ok=True)
    studies=[
      ('01_empty_assembled',(-1.35,-3,1.55),None,False,False,'OTA Ex-VDA R01 | empty wagon, OO 1:76.2','T200945, undated Mossend condition. Actual CAD export meshes; colours and hidden details are qualified reconstructions.',(2100,1050)),
      ('02_exploded',(-1.35,-3,1.55),None,True,False,'Multipart assembly | linked presentation offsets','Same component definitions and export meshes. Brass cores, couplings, wheelsets and wire are bought or formed parts.',(2100,1250)),
      ('03_side_L',(0,-1,0),None,False,False,'Side L | photographed side','Eight independently positioned stanchions; eight reel assemblies in four pairs. Number panel follows the readable source.',(2100,830)),
      ('04_side_R',(0,1,0),None,False,False,'Side R | inferred structural completion','Eight positions are an editable assumption. Unobserved reels, logos, numbers and weathering have not been copied.',(2100,830)),
      ('05_end_A',(-1,0,0),None,False,False,'End A | retained van end, observed exterior','Curved cut-down top, retained framing, hydraulic buffers and two observed KRONOSPAN positions. Local details approximate.',(1250,1150)),
      ('06_end_B',(1,0,0),None,False,False,'End B | unobserved exterior','Type-based structure, independently labelled inference. No mirrored lettering or damage.',(1250,1150)),
      ('07_deck_plan',(0,0,1),None,False,False,'Empty deck | orthographic plan','Removable two-part resin deck. Board pattern and repair-free condition are inferences: the source load hides the floor.',(2100,780)),
      ('08_underframe_plan',(0,0,-1),None,False,False,'Underframe | orthographic inspection','VDA-derived long links, bearing carriers, air-disc details and inferred pneumatics. Actual hardware dimensions remain unmeasured.',(2100,780)),
      ('09_underframe_oblique',(-1.2,-3,-2.1),None,False,False,'Underframe | servicing and attachment study','Neutral inspection colours show the native interfaces. Physical wheel removal, screw fitting and running remain NOT RUN.',(2100,1100)),
      ('10_end_inner',(1,-.15,.35),(-69,-18,14,-60,18,49),False,False,'Retained end | inner face and model fixing feet','Exposed inner seams are inferred. Two screw-secured feet carry the end without assistance from a timber load.',(1300,1150)),
      ('11_stanchion_reels',(0,-1,.20),(-63,-19,14,-38,-12,45),False,False,'Stanchion foot, sockets and restraint reels','0.60 mm brass core proposal; 0.70 mm through bore. Socket allowance 0.15 mm PER SIDE. Actual print fit remains untested.',(1500,1150)),
      ('12_suspension',(-.15,-1,.2),(28,-18,0,55,-9,16.5),False,False,'Long-link running gear | native detail','11.5 mm PS34 candidate wheels. Cosmetic fixed discs and provisional flange/bearing envelopes; no working suspension claim.',(1500,1050)),
      ('13_load_option',(-1.35,-3,1.0),None,False,True,'Representative removable timber option','Longitudinal log envelopes on two lift-out trays. Not the exact photographed load; make lightweight logs and separate thin straps.',(2100,1050)),
      ('14_photo_comparison',(-1.45,-3,.80),None,False,False,'Approximate comparison angle | empty configuration','Shows the observed Side L and End A. Camera angle is approximate; no calibrated photographic overlay is claimed.',(2100,960)),
    ]
    if args.quick:studies=studies[:1]
    if args.mode:studies=[r for r in studies if r[0]==args.mode]
    for name,cam,crop,exp,loaded,title,caption,size in studies:
        selected=[i for i in items if loaded or not i['load']]
        im=render(selected,cam,params,*size,crop=crop,explode=exp,inspection=name.startswith(('08','09')))
        labelled(im,title,caption,out/(name+'.png'));print('RENDER',name,flush=True)
    if not args.mode and not args.quick:
        contact_sheet([out/(s+'.png') for s in ['03_side_L','04_side_R','05_end_A','06_end_B','07_deck_plan','08_underframe_plan']],out/'15_six_views.png','OTA Ex-VDA R01 | six orthographic studies',2,(1100,700))
    provenance={'method':'CPU orthographic z-buffer consuming actual delivered STL vertices; no mesh repair or geometry smoothing. Paint and vector masks are presentation only.','scope':'Approximate camera comparison; no calibrated overlay. Representative log envelopes not exact photographed load.','source_meshes':[{'id':i['id'],'path':i['path'],'sha256':i['sha256']} for i in items],'renderer_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'views':[{'name':s[0]+'.png','camera':s[1],'crop':s[2],'exploded':s[3],'load_option':s[4],'pixels':s[7]} for s in studies]}
    (out/'render_provenance.json').write_text(json.dumps(provenance,indent=2))
if __name__=='__main__':main()
