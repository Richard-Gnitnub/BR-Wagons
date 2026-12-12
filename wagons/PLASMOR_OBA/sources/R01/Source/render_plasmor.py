"""Render actual BR Plasmor OBA R01 export meshes with a CPU orthographic z-buffer.

No geometry repair, smoothing, generated illustration or invented weathering.
Colours, the pale stripe and near-end warning motif are approximate presentation.
Scalable SVG artwork is supplied separately.
Native configuration matrices drive the optional static poses. Requires Python3,
numpy, Pillow, g++ and Inkscape. No OpenGL or Blender is required.
"""
from pathlib import Path
import argparse,ast,ctypes,hashlib,json,math,os,struct,subprocess,tempfile
import xml.etree.ElementTree as ET
import numpy as np
from PIL import Image,ImageDraw,ImageFont
PROJECT_ROOT=Path(__file__).resolve().parents[1]
ROOT=PROJECT_ROOT
ARTWORK_ROOT=PROJECT_ROOT
ARTWORK_REPORT={}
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
 const unsigned char* decal,int tw,int th,double threshold,
 double bodyhalf,double bufferfront,double floorheight,double doorheight,
 double doorwidth,double doorcentre,double gripx,double gripz) {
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
   if(material==1 || material==2) {
    const double red[3]={.76,.27,.065},grey[3]={.28,.32,.19},pale[3]={.89,.87,.75};
    const double* paint=std::abs(Z-threshold)<.20 ? pale : (Z>=threshold ? red : grey);
    for(int j=0;j<3;++j)col[j]=paint[j]*shades[k];
   } else if(false && material==4 && std::hypot(X-gripx,Z-gripz)<=.47) {
    const double white[3]={.87,.86,.79};for(int j=0;j<3;++j)col[j]=white[j]*shades[k];
   } else if(material==3 && std::abs(X)>=bufferfront-.65) {
    const double steel[3]={.62,.64,.65};for(int j=0;j<3;++j)col[j]=steel[j]*shades[k];
   }
   if(material==5 && X<=doorcentre+.05) {
    if(std::abs(Z-threshold)<.20 && std::abs(Y)>bodyhalf-2.3) {
     const double pale[3]={.89,.87,.75};for(int j=0;j<3;++j)col[j]=pale[j]*shades[k];
    }
    if(std::abs(Y)<.70 && Z>31.6 && Z<33.65) {
     const double pale[3]={.86,.85,.72};for(int j=0;j<3;++j)col[j]=pale[j]*shades[k];
     double yy=Y,zz=Z-31.8;
     bool flash=(zz>.85 && zz<1.65 && std::abs(yy-(zz-1.2)*.35)<.11) ||
                (zz>.65 && zz<.90 && yy>-.23 && yy<.30) ||
                (zz>.20 && zz<.80 && std::abs(yy-(zz-.55)*.55)<.10);
     if(flash){const double ink[3]={.50,.12,.045};for(int j=0;j<3;++j)col[j]=ink[j]*shades[k];}
    }
   }
   if((material==6 || material==7) && Z>doorcentre-.70) {
    const double pale[3]={.77,.78,.73};for(int j=0;j<3;++j)col[j]=pale[j]*shades[k];
   }
   for(int j=0;j<3;++j)canvas[3*i+j]=col[j];
  }
 }
}
"""

def get_kernel():
    tag=hashlib.sha256(KERNEL.encode()).hexdigest()[:14]
    folder=Path(tempfile.gettempdir())/'oba_cpu_render';folder.mkdir(exist_ok=True)
    cpp=folder/(tag+'.cpp');so=folder/(tag+'.so')
    if not so.exists():
        cpp.write_text(KERNEL)
        subprocess.run(['g++','-O3','-std=c++17','-shared','-fPIC',str(cpp),'-o',str(so)],check=True,capture_output=True)
    fn=ctypes.CDLL(str(so)).raster
    D=ctypes.POINTER(ctypes.c_double);U=ctypes.POINTER(ctypes.c_ubyte)
    fn.argtypes=[D,D,D,D,ctypes.c_size_t,ctypes.c_int,ctypes.c_int,D,D,ctypes.c_int,U,ctypes.c_int,ctypes.c_int]+[ctypes.c_double]*9
    fn.restype=None
    def draw(tri,world,col,shade,w,h,z,canvas,material,decal,params):
        values=[np.ascontiguousarray(x,dtype=np.float64) for x in (tri,world,col,shade)]
        fn(*(x.ctypes.data_as(D) for x in values),len(tri),w,h,z.ctypes.data_as(D),canvas.ctypes.data_as(D),material,
           decal.ctypes.data_as(U),decal.shape[1],decal.shape[0],*params)
    return draw

def font(size,bold=False):
    candidates=[os.environ.get('OBA_RENDER_FONT',''),'/usr/share/fonts/opentype/urw-base35/NimbusSans'+('-Bold' if bold else '-Regular')+'.otf',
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

def transformed_vertices(item,explode=False):
    v=item['v']
    if item.get('matrix') is not None:
        m=item['matrix'];v=v@m[:3,:3].T+m[:3,3]
    if explode:v=v+item['offset']
    return v

def render(items,camera,params,w=1800,h=950,crop=None,explode=False,paint=True,edges=True,inspection=False):
    basis=basis_for(camera);cam=basis[:,2]
    bound=np.concatenate([transformed_vertices(i,explode).reshape(-1,3) for i in items])@basis
    lo=bound[:,:2].min(0);hi=bound[:,:2].max(0)
    if crop is not None:
        box=np.array([[x,y,z] for x in (crop[0],crop[3]) for y in (crop[1],crop[4]) for z in (crop[2],crop[5])])@basis
        lo=box[:,:2].min(0);hi=box[:,:2].max(0)
    scale=min((w-110)/max(.01,hi[0]-lo[0]),(h-80)/max(.01,hi[1]-lo[1]));ctr=(lo+hi)/2
    canvas=np.ones((h,w,3),np.float64)*(np.array(BG)/255);zbuf=np.full((h,w),-np.inf,np.float64)
    light=cam*.9+basis[:,1]*.4-basis[:,0]*.2 if cam[2]<-.1 else cam*.68+np.array([-.2,-.3,.9])
    light/=np.linalg.norm(light)
    decal=decal_texture();raster=get_kernel()
    for item in items:
        original=item['v'];verts=transformed_vertices(item,explode)
        normals=np.cross(verts[:,1]-verts[:,0],verts[:,2]-verts[:,0]);lens=np.linalg.norm(normals,axis=1);lens[lens<1e-15]=1;normals/=lens[:,None]
        facing=normals@cam>1e-10;shown=verts[facing];normals=normals[facing];source=original[facing]
        shades=.60+.40*np.maximum(normals@light,0)
        colour=item['col']
        if inspection:
            name=item['id']
            if name=='Primary_Chassis':colour=(.70,.72,.73)
            elif name.startswith('RG_Carrier_'):colour=(.52,.59,.63)
            elif name.startswith('RG_Suspension_'):colour=(.56,.59,.60)
            elif name.startswith('HW_'):colour=(.46,.49,.51)
            elif name.startswith('RG_DiscBrake_'):colour=(.42,.46,.49)
            elif name.startswith('Wire_'):colour=(.53,.49,.36)
            else:colour=(.35,.38,.40)
        colours=np.array(colour)[None,:]*shades[:,None]
        proj=shown@basis
        proj[:,:,0]=(proj[:,:,0]-ctr[0])*scale+w/2;proj[:,:,1]=h/2-(proj[:,:,1]-ctr[1])*scale
        inside=(proj[:,:,0].max(1)>=0)&(proj[:,:,0].min(1)<w)&(proj[:,:,1].max(1)>=0)&(proj[:,:,1].min(1)<h)
        spec=[params['PaintThreshold'],params['BodyWidth']/2,params['FrameLength']/2+params['BufferProjection'],
              params['DeckHeight']+params['JointClearance'],params['DoorHeight'],params['DoorPanelWidth'],item['door_centre'],
              params['HandbrakeBPivotX']-(params['HandbrakeBLength']-.7)*math.cos(math.radians(params['HandbrakeSlope'])),
              params['HandbrakeBZ']-(params['HandbrakeBLength']-.7)*math.sin(math.radians(params['HandbrakeSlope']))]
        raster(proj[inside],source[inside],colours[inside],shades[inside],w,h,zbuf,canvas,
               item['material'] if paint and not inspection else 0,decal,spec)
    if edges:
        for item in items:
            ee=feature_edges(item['v'])
            if item.get('matrix') is not None:
                m=item['matrix'];ee=ee@m[:3,:3].T+m[:3,3]
            if explode:ee=ee+item['offset']
            ee=ee@basis
            ee[:,:,0]=(ee[:,:,0]-ctr[0])*scale+w/2;ee[:,:,1]=h/2-(ee[:,:,1]-ctr[1])*scale
            inside=(ee[:,:,0].max(1)>=0)&(ee[:,:,0].min(1)<w)&(ee[:,:,1].max(1)>=0)&(ee[:,:,1].min(1)<h)
            for edge in ee[inside]:
                a,b=edge;n=max(2,int(np.max(np.abs(b[:2]-a[:2])))+1)
                if n>w+h:continue
                p=a+(b-a)*np.linspace(0,1,n)[:,None];x=np.rint(p[:,0]).astype(int);y=np.rint(p[:,1]).astype(int)
                good=(x>=0)&(x<w)&(y>=0)&(y<h);x=x[good];y=y[good];zz=p[good,2]
                vis=zz>=zbuf[y,x]-.018;x=x[vis];y=y[vis];canvas[y,x]*=.79
    return Image.fromarray(np.uint8(np.clip(canvas,0,1)*255))

def labelled(im,title,subtitle,path):
    out=Image.new('RGB',(im.width,im.height+126),BG);out.paste(im,(0,82));d=ImageDraw.Draw(out)
    d.rectangle((0,0,out.width,9),fill='#004667');d.text((36,28),title,font=font(28,True),fill='#232d32')
    d.text((36,out.height-31),subtitle,font=font(15),fill='#4a5458');out.save(path)
    return out

def contact_sheet(paths,out_path,title,cols=2,cell=(1000,600)):
    rows=math.ceil(len(paths)/cols);out=Image.new('RGB',(cols*cell[0],rows*cell[1]+82),BG);d=ImageDraw.Draw(out)
    d.rectangle((0,0,out.width,9),fill='#004667');d.text((35,28),title,font=font(30,True),fill='#232d32')
    for k,p in enumerate(paths):
        im=Image.open(p);im.thumbnail((cell[0]-16,cell[1]-14),Image.Resampling.LANCZOS)
        x=(k%cols)*cell[0]+(cell[0]-im.width)//2;y=82+(k//cols)*cell[1]+(cell[1]-im.height)//2
        out.paste(im,(x,y))
    out.save(out_path)
def decal_texture():
    global ATLAS,ARTWORK_REPORT
    if ATLAS is None:ATLAS=np.zeros((1,1),dtype=np.uint8)
    ARTWORK_REPORT={'scope':'No unassigned number or unreadable text painted onto model. Near-end warning plate and pale stripe rendered as approximate observed motifs; scalable artwork supplied separately.'}
    return ATLAS

def numeric_parameters(manifest,resolved):
    p=dict(resolved)
    pending={r[0]:r[1] for r in manifest.get('parameters',manifest.get('rows',[])) if r[0] not in p}
    def expression(node):
        if isinstance(node,ast.Expression):return expression(node.body)
        if isinstance(node,ast.Constant) and isinstance(node.value,(int,float)):return float(node.value)
        if isinstance(node,ast.Name):return p[node.id]
        if isinstance(node,ast.UnaryOp) and isinstance(node.op,(ast.UAdd,ast.USub)):
            v=expression(node.operand);return -v if isinstance(node.op,ast.USub) else v
        if isinstance(node,ast.BinOp):
            a,b=expression(node.left),expression(node.right)
            if isinstance(node.op,ast.Add):return a+b
            if isinstance(node.op,ast.Sub):return a-b
            if isinstance(node.op,ast.Mult):return a*b
            if isinstance(node.op,ast.Div):return a/b
            if isinstance(node.op,ast.Pow):return a**b
        raise ValueError('Unsupported parameter expression')
    for _ in range(len(pending)+1):
        changed=False
        for key,value in list(pending.items()):
            try:
                if isinstance(value,(int,float)):p[key]=float(value)
                else:p[key]=expression(ast.parse(str(value).lstrip('=').replace(' mm','').replace(' deg',''),mode='eval'))
                pending.pop(key);changed=True
            except (KeyError,ValueError,SyntaxError,TypeError):pass
        if not changed:break
    p['PaintThreshold']=p['DeckHeight']+p['JointClearance']+.6*p['DoorHeight']
    return p

def load_items(build_path):
    manifest_path=ROOT/'exports/assembled_mesh/render_manifest.json';mf=json.loads(manifest_path.read_text())
    bm=json.loads(build_path.read_text());params=numeric_parameters(bm,mf.get('parameters_mm_or_declared_unit',{}))
    entries=mf.get('parts',mf.get('items',[]));out=[]
    for c in entries:
        ident=c['id']
        if c.get('coupon'):continue
        path=Path(c.get('assembled_stl',c.get('path')))
        if not path.is_absolute():path=ROOT/path
        raw=path.read_bytes();paint_id=ident.replace('Optional_','').replace('_Loading','');mat=0;door_centre=0.0
        if paint_id.startswith('Door_'):
            mat=1 if paint_id.startswith('Door_L') else 2
            door_centre=(int(paint_id[-1])-2.5)*params['DoorPitch']
        elif ident.startswith('RG_Buffer_'):mat=3
        elif ident=='End_A':mat=5;door_centre=-params['EndPosition']
        elif ident.startswith('Load_Bank_'):mat=6;door_centre=params['DeckHeight']+2*params['LoadPackHeight']
        elif ident.startswith('Load_Low_Bank_'):mat=7;door_centre=params['DeckHeight']+params['LoadPackHeight']
        out.append(dict(id=ident,v=stl(path,raw),col=tuple(c.get('color',[.3,.3,.3])),material=mat,
            door_centre=door_centre,offset=np.array(c.get('explode',[0,0,0]),float),
            path=str(path.relative_to(ROOT)),sha256=hashlib.sha256(raw).hexdigest(),
            optional=bool(c.get('optional') or c.get('option')),reference=bool(c.get('reference')),matrix=None))
    configs=mf.get('configurations') or bm.get('configurations',[])
    return out,params,configs,{'mesh_manifest':str(manifest_path),'mesh_manifest_sha256':hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
                            'build_manifest':str(build_path),'build_manifest_sha256':hashlib.sha256(build_path.read_bytes()).hexdigest()}

def configuration_items(items,configurations,name):
    cfg=next((c for c in configurations if c['name']==name),None)
    if cfg is None:raise ValueError('Native configuration manifest missing: '+name)
    lookup={item['id']:item for item in items};out=[]
    for row in cfg['items']:
        source=row['source_id']
        if source not in lookup:raise ValueError('Actual mesh missing for native configuration source: '+source)
        item=dict(lookup[source]);item['id']=row['id'];item['source_id']=source
        item['matrix']=np.array(row['matrix_row_major'],float).reshape(4,4)
        out.append(item)
    return out,cfg

def main():
    global ROOT,ARTWORK_ROOT
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root',type=Path,default=PROJECT_ROOT,help='Root containing actual assembled_mesh exports')
    ap.add_argument('--project-root',type=Path,default=PROJECT_ROOT,help='Artwork and default build-record root')
    ap.add_argument('--build-manifest',type=Path)
    ap.add_argument('--output',type=Path)
    ap.add_argument('--mode',help='Render one named view, without .png')
    ap.add_argument('--quick',action='store_true',help='Render assembled view only')
    args=ap.parse_args();ROOT=args.root.resolve();ARTWORK_ROOT=args.project_root.resolve()
    build_path=(args.build_manifest or (ROOT/'records/build_manifest.json' if (ROOT/'records/build_manifest.json').exists() else ARTWORK_ROOT/'records/build_manifest.json')).resolve()
    items,params,configs,source_records=load_items(build_path);out=(args.output or ROOT/'views').resolve();out.mkdir(parents=True,exist_ok=True)
    wb=params['Wheelbase'];normal=[i for i in items if not i['optional']]
    studies=[
      ('assembled',(-1.35,-3,1.55),None,False,None,False,'Plasmor OBA 110535 | empty wagon','15 April 1989 exterior interpretation. Actual CAD geometry; interior and unobserved details remain qualified.',(2100,1050)),
      ('exploded',(-1.35,-3,1.55),None,True,None,False,'Multipart construction | shared native definitions','Separate original ends, conversion extensions, doors, posts, deck, bolsters and serviceable running gear.',(2100,1300)),
      ('side_L',(0,-1,0),None,False,None,False,'Photographed side | orange and olive green','Thin pale separator. Colours approximate; unreadable inscriptions and unassigned identity artwork omitted.',(2100,780)),
      ('side_R',(0,1,0),None,False,None,False,'Opposite side | qualified completion','Same-type structural inference. No claim that the unphotographed lettering or small fittings matched.',(2100,780)),
      ('end_A',(-1,0,0),None,False,None,False,'Near end | retained rounded shoulders and four-channel extension','Actual native model; 5.4 mm rise and 28.0 mm width are adjustable photographic estimates.',(1350,1150)),
      ('end_B',(1,0,0),None,False,None,False,'Far end | common conversion interpretation','Matching structural form inferred. No unobserved warning or data markings copied from the near end.',(1350,1150)),
      ('interior',(-1.1,-1.7,2.8),None,False,None,False,'Empty interior | independently usable and replaceable','Six stowed bolsters retained provisionally. Eight Spanset loop positions are inferred; BR drawing specifies loops, not stations.',(2100,1150)),
      ('deck_plan',(0,0,1),None,False,None,False,'Deck plan | provisional retained internal equipment','Actual removable deck, stowed turnover bolsters, independent wire loops and discreet model load sockets.',(2100,780)),
      ('underframe',(-1.2,-3,-2.1),None,False,None,True,'Underframe | actual CAD inspection','Independent chassis, removable carriers, disc-brake equipment and asymmetric pipe layout. Bought fits remain unmeasured.',(2100,1100)),
      ('underframe_plan',(0,0,-1),None,False,None,True,'Underframe plan | serviceable OBA foundation','Original donor geometry retained where compatible; conversion receives separate verification.',(2100,780)),
      ('suspension_detail',(-.12,-1,.22),(-wb/2-14,-18.5,0,-wb/2+14,-9,17),False,None,True,'Suspension and removable bearing carrier','Four-leaf Bruninghaus-family interpretation and catalogue 12 mm wheel envelope. Fine sections and bought fits remain qualified.',(1600,1100)),
      ('extension_detail',(-3,-1,1.4),(-72,-18,27,-64,18,42),False,None,False,'Extension detail | panel, channels and overlap','Four upper channels have two overlap depths. Local sections, fastening and weld details remain inferred.',(1700,1200)),
      ('extension_inner',(3,1,1.6),(-72,-18,28,-64,18,42),False,None,False,'Extension inner face | concealed removable joint','Twin locating pegs and mating seats are manufacturing provisions. Exact prototype inner-face construction is unresolved.',(1700,1200)),
      ('raised_stanchions',(-1.35,-3,1.55),None,False,'RaisedStanchions',False,'Raised stanchions | static geometry study','Native linked definitions; no working miniature telescope or observed 110535 raised state claimed.',(2100,1050)),
      ('loading',(-1.35,-3,2.2),None,False,'StaticLoading',False,'Static unloading study | separate supported door','Unobserved 110535 pose. Tongue-free alternative door, separate trestle and soft packing; physical operation NOT RUN.',(2100,1150)),
      ('loaded',(-1.35,-3,1.55),None,False,'ExhibitionLoad',False,'Exhibition load | observed silhouette, inferred packing','Two raised groups visible in the dated photograph. Exact block sizes, hidden layers, pallets and straps remain provisional.',(2100,1150)),
      ('lower_load',(-1.35,-3,2.0),None,False,'RepresentativeLowLoad',False,'Lower block load | removable representative option','General Plasmor traffic interpretation. This is not a documented consignment on 110535.',(2100,1150)),
    ]
    if args.quick:studies=studies[:1]
    if args.mode:studies=[r for r in studies if r[0]==args.mode]
    if not studies:raise ValueError('No matching view requested')
    view_records=[]
    for name,cam,crop,exp,cfg_name,inspection,title,caption,size in studies:
        selected,cfg=configuration_items(items,configs,cfg_name) if cfg_name else (normal,None)
        im=render(selected,cam,params,*size,crop=crop,explode=exp,inspection=inspection)
        path=out/(name+'.png');labelled(im,title,caption,path);print('RENDER',name,flush=True)
        view_records.append({'name':path.name,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'camera':cam,'crop':crop,
                             'exploded':exp,'configuration':cfg,'pixels':list(Image.open(path).size),'inspection_colours':inspection})
    if not args.mode and not args.quick:
        path=out/'orthographic.png'
        contact_sheet([out/(s+'.png') for s in ['side_L','side_R','end_A','end_B','deck_plan','underframe_plan']],path,'BR Plasmor OBA R01 | six orthographic model views',2,(1100,700))
        view_records.append({'name':path.name,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'composition':'Six labelled orthographic source views'})
    renderer_hash=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    for record in view_records:record['renderer_sha256']=renderer_hash
    prior_path=out/'render_provenance.json'
    if args.mode and prior_path.exists():
        previous=json.loads(prior_path.read_text())
        if previous.get('source_records')==source_records:
            new_by_name={r['name']:r for r in view_records}
            merged=[]
            for record in previous.get('views',[]):
                record.setdefault('renderer_sha256',previous.get('renderer_sha256'))
                merged.append(new_by_name.pop(record['name'],record))
            view_records=merged+list(new_by_name.values())
    provenance={'method':'CPU orthographic z-buffer consuming actual delivered STL vertices. No mesh repair, geometry smoothing or image generation.',
        'scope':'Actual exported model geometry; colours, pale stripe and near-end warning motif are approximate presentation. Scalable SVG artwork is supplied separately. Local prototype detail and unseen faces remain qualified. Physical manufacture NOT RUN.',
        'source_records':source_records,'parameters':params,'artwork':ARTWORK_REPORT,
        'source_meshes':[{'id':i['id'],'path':i['path'],'sha256':i['sha256'],'triangles':len(i['v']),'reference':i['reference'],'optional':i['optional']} for i in items],
        'renderer_sha256':renderer_hash,'views':view_records,'status':'PASS',
        'visual_review':'NOT RUN by the script; inspect the emitted images separately.'}
    (out/'render_provenance.json').write_text(json.dumps(provenance,indent=2)+'\n')
if __name__=='__main__':main()
