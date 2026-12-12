"""Render actual exported R01 meshes with a CPU z-buffer.

The renderer is adapted from the inspected VBA R01 method. Flat logo paint
comes from the separate traced comparative artwork. It adds no CAD relief,
fabricated fasteners, smoothing, weathering or photographic detail.
"""
from pathlib import Path
import os,sys,json,math,hashlib,io,re,base64
import numpy as np
from PIL import Image,ImageDraw
import mesh_renderer as R
ROOT=Path(__file__).resolve().parents[1]

R.KERNEL=r'''
#include <cmath>
#include <algorithm>
#include <cstddef>
extern "C" void raster(const double* triangles,const double* world,
 const double* colors,const double* shades,std::size_t count,int width,int height,
 double* depth,double* canvas,int material,const unsigned char* decal,int tw,int th,
 double length,double bodywidth,double skinhalf,double floorheight,double top,
 double unused0,double unused1,double unused2,double unused3,double unused4,double unused5) {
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
   double t=1-u-v;if(u< -1e-8||v< -1e-8||t< -1e-8)continue;
   double zz=u*a[2]+v*b[2]+t*c[2];auto idx=std::size_t(y)*width+x;
   if(zz<=depth[idx])continue;depth[idx]=zz;
   double col[3]={colors[3*k],colors[3*k+1],colors[3*k+2]};
   if(material==1) {
    double X=u*wa[0]+v*wb[0]+t*wc[0],Y=u*wa[1]+v*wb[1]+t*wc[1],Z=u*wa[2]+v*wb[2]+t*wc[2];
    if(std::abs(Y+skinhalf)<.035) {
     int ix=int((X+length/2)/length*tw),iy=int((top-Z)/(top-floorheight)*th);
     if(ix>=0&&ix<tw&&iy>=0&&iy<th) {
      auto j=(std::size_t(iy)*tw+ix)*4;double alpha=decal[j+3]/255.;
      for(int p=0;p<3;++p)col[p]=col[p]*(1-alpha)+decal[j+p]/255.*shades[k]*alpha;
     }
    }
   }
   for(int p=0;p<3;++p)canvas[3*idx+p]=col[p];
  }
 }
}
'''

def svg_png(path,width_px,height_px):
    """Rasterise original vector artwork through the installed SVG/PDF engine."""
    from weasyprint import HTML
    import fitz
    svg=path.read_text();html=f'<style>@page{{size:{width_px}px {height_px}px;margin:0}}html,body{{margin:0;line-height:0}}svg{{width:{width_px}px;height:{height_px}px}}</style>'+svg
    data=HTML(string=html,base_url=str(path.parent)).write_pdf()
    pdf=fitz.open(stream=data,filetype='pdf');pix=pdf[0].get_pixmap(alpha=True,matrix=fitz.Matrix(4/3,4/3))
    im=Image.frombytes('RGBA',[pix.width,pix.height],pix.samples).resize((width_px,height_px),Image.Resampling.LANCZOS);pdf.close();return im

def texture(parameters):
    length=parameters['FrameLength'];z0=parameters['FloorHeight'];top=parameters['OverallHeight']
    w,h=8192,1400;im=Image.new('RGBA',(w,h),(0,0,0,0))
    def place(file,cx,z,width,height):
        logo=svg_png(ROOT/'artwork'/file,max(1,round(width/length*w)),max(1,round(height/(top-z0)*h)))
        xx=round((cx-width/2+length/2)/length*w);yy=round((top-z-height)/(top-z0)*h)
        im.alpha_composite(logo,(xx,yy))
    # Eight bays per half. Placements follow the comparative 010 photograph;
    # they are not asserted as independently inspected 012-4P markings.
    x0=-length/2+parameters['EndWall']+parameters['HoodEndGap'];x1=-parameters['HoodSeamGap']/2
    pitch=(x1-x0)/8
    left_hydro=x0+3.5*pitch
    rx0=parameters['HoodSeamGap']/2;rx1=length/2-parameters['EndWall']-parameters['HoodEndGap'];rp=(rx1-rx0)/8
    right_hydro=rx0+5.5*rp;isis=rx0+7.5*rp
    hydro_width=14.2/22*20
    place('HYDRO_panel_comparative.svg',left_hydro,z0+1.2,hydro_width,20.0)
    place('HYDRO_panel_comparative.svg',right_hydro,z0+1.2,hydro_width,20.0)
    place('ISIS_GROUP_symbol_comparative.svg',isis,z0+11.3,7.4,9.6)
    place('Registration_012-4P_model_12_1x8_2.svg',x0+1.5*pitch,z0+10.8,12.1,8.2)
    path=ROOT/'views/Comparative_Paint_Texture.png';im.save(path)
    (ROOT/'records/render_lettering_placement.json').write_text(json.dumps({'scope':'Flat comparative artwork on Side L only. Actual0121988 layout not verified. No load grid, TOPS or Sfins suffix invented.','body_side_plane_y_mm':-parameters['BodyWidth']/2+parameters['RibRelief'],'hydro_centres_x_mm':[left_hydro,right_hydro],'hydro_bottom_z_mm':z0+1.2,'hydro_width_mm':hydro_width,'hydro_height_mm':20.,'isis_centre_x_mm':isis,'isis_bottom_z_mm':z0+11.3,'registration_centre_x_mm':x0+1.5*pitch,'registration_bottom_z_mm':z0+10.8,'source_artwork':'artwork/Artwork_Trace_Metadata.json'},indent=2))
    return np.ascontiguousarray(np.asarray(im),dtype=np.uint8)

def colour(row):
    name=row['id'];proc=row.get('process','')
    if name.startswith('Hood_'):return (.73,.75,.75),1
    if 'Operating_Wheel' in name:return (.96,.71,.12),0
    if 'Yellow_' in name:return (.96,.71,.12),0
    if 'Handbrake' in name:return (.91,.91,.85),0
    if 'Buffer' in name:return (.25,.28,.29),0
    if 'Guide_Rail' in name:return (.17,.19,.20),0
    if row.get('coupon'):return (.46,.62,.68),0
    if row.get('reference'):
        return ((.56,.46,.25) if 'Bearing' in name or 'Cup' in name else (.32,.34,.35)),0
    if any(s in name.lower() for s in ['bogie','carrier','sideframe','bolster','brake','coupling','pipe']):return (.24,.27,.28),0
    return (.08,.28,.43),0

def main(root=None,body_only=False,quick=False):
    global ROOT
    if root:ROOT=Path(root).resolve()
    m=json.loads((ROOT/'records'/('body_manifest.json' if body_only else 'build_manifest.json')).read_text())
    vals={k:float(v) for k,v in json.loads((ROOT/'records/parameter_values.json').read_text()).items()} if (ROOT/'records/parameter_values.json').exists() else {r[0]:r[1] for r in m['parameter_rows'] if isinstance(r[1],(float,int))}
    if 'FrameLength' not in vals:vals['FrameLength']=vals['LengthOverBuffers']-2*vals['BufferProjection']
    # A body-only scratch render reuses the delivered separate artwork.
    if not (ROOT/'artwork/HYDRO_panel_comparative.svg').exists():
        R.decal_texture=lambda *args:np.zeros((1,1,4),dtype=np.uint8)
    else:
        rgba=texture(vals);R.decal_texture=lambda *args:rgba
    params=[vals['FrameLength'],vals['BodyWidth'],vals['BodyWidth']/2-vals['RibRelief'],vals['FloorHeight'],vals['OverallHeight'],0,0,0,0,0,0]
    items=[];coupons=[]
    for row in m['parts']:
        path=ROOT/row['assembly_stl'];col,material=colour(row)
        item=dict(id=row['id'],v=R.stl(path),col=col,material=material,offset=np.array(row.get('explode',[0,0,0]),float),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),path=str(path.relative_to(ROOT)))
        if 'Handbrake' in row['id']:
            # The photographed rim/spokes are white, but that observation does
            # not justify painting the entire inferred mounting hanger white.
            colours=np.tile(np.array((.08,.28,.43)),(len(item['v']),1))
            centres=item['v'].mean(1)
            wheel_plane=-vals['BodyWidth']/2-.92
            radial=np.hypot(centres[:,0]-vals['HandbrakeX'],centres[:,2]-vals['HandbrakeZ'])
            white=(np.abs(centres[:,1]-wheel_plane)<.17)&(radial<=vals['HandbrakeDiameter']/2+.1)
            colours[white]=(.91,.91,.85)
            item['face_colours']=colours
        (coupons if row.get('coupon') else items).append(item)
    out=ROOT/'views';out.mkdir(exist_ok=True)
    studies=[
      ('assembled',(1.1,-3,.95),False,'Norsk Hydro-Isis Holdall | R01 candidate','Actual exported geometry. Target: 012-4P in 1988; comparative production detail and livery remain qualified.',(2400,1000)),
      ('exploded',(1.1,-3,1.25),True,'Multipart construction | linked definitions','Removable hoods and ends, split frame, serviceable bogies and separate fittings. Physical fit NOT RUN.',(2400,1350)),
      ('photo_comparison',(1.8,-4.8,.45),False,'Comparative view | production-family geometry','Approximate angle only; no calibrated overlay or claim of inspecting the 012-4P photograph from 1988.',(2400,900)),
      ('side_l',(0,-1,0),False,'Side L | comparative lettering','Asymmetric HYDRO / ISIS placement from 010-8P in 1990. Registration 012-4P derives from the dated caption.',(2400,760)),
      ('side_r',(0,1,0),False,'Side R | markings unresolved','Structural family interpretation; opposite-side registration, branding and weathering have not been invented.',(2400,760)),
      ('end_a',(-1,0,0),False,'End A | separate operating equipment','Yellow wheels operate the hoods; the separate solebar handwheel is the handbrake.',(1150,1250)),
      ('end_b',(1,0,0),False,'End B | family interpretation','End construction follows comparative production views. Selected-wagon differences remain open.',(1150,1250)),
      ('roof',(0,0,1),False,'Hood roof | two removable halves','Native profile and wrap-over ribs. Exact original E690 bend radii remain unresolved.',(2400,700)),
      ('underframe',(0,0,-1),False,'Underframe | underside inspection','Actual geometry, with provisional equipment routing and bought hardware envelopes.',(2400,850)),
      ('underside',(1,-3,-1.6),False,'Service access | underframe and bogies','Pivot screws, frame splices and removable bearing carriers remain accessible in the model.',(2400,1000)),
    ]
    if quick:studies=studies[:1]
    if body_only:studies=studies[:3]
    evidence=[]
    for name,cam,ex,title,caption,(w,h) in studies:
        im=R.render(items,cam,params,w,h,explode=ex,paint=True,inspection=False)
        R.labelled(im,title,caption,out/(name+'.png'));print('RENDERED',name,flush=True)
        evidence.append({'file':name+'.png','camera':cam,'exploded':ex,'projection':'orthographic','calibrated_photo_overlay':False})
    if not quick and not body_only:
        R.contact_sheet([out/(n+'.png') for n in ['side_l','side_r','end_a','end_b','roof','underframe']],out/'orthographic_views.png','Holdall R01 | all-round geometry inspection',2,(1200,740))
        R.contact_sheet([out/'assembled.png',out/'exploded.png'],out/'Norsk_Hydro_Holdall_R01_Preview.png','Norsk Hydro Holdall | editable OO construction',1,(2400,1250))
        bogie=[i for i in items if i['id'].startswith('BogieA_')]
        if bogie:
            im=R.render(bogie,(1,-2,.7),params,1800,1100,paint=False);R.labelled(im,'Leaf-sprung bogie | separate carriers','New native geometry; exact production subtype and actual bought-bearing fit remain unresolved.',out/'bogie_detail.png')
        if coupons:
            imgs=[]
            for c in coupons:
                im=R.render([c],(1,-2,1),params,1200,850,paint=False);path=out/(c['id']+'.png');R.labelled(im,c['id'].replace('_',' '),'Actual exported trial geometry; print and measure before approving fit or detail survival.',path);imgs.append(path)
            R.contact_sheet(imgs,out/'trial_coupons.png','Manufacturing trials | separate coupons',2,(1100,820))
    (ROOT/'records/render_provenance.json').write_text(json.dumps({'method':'CPU z-buffer of actual delivered STL geometry; no generated imagery. Paint artwork remains a separate comparative interpretation.','geometry':[{'id':i['id'],'path':i['path'],'sha256':i['sha256']} for i in items+coupons],'views':evidence,'render_source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'renderer_helper_sha256':hashlib.sha256((Path(__file__).parent/'mesh_renderer.py').read_bytes()).hexdigest()},indent=2))

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path);p.add_argument('--body-only',action='store_true');p.add_argument('--quick',action='store_true');a=p.parse_args();main(a.root,a.body_only,a.quick)
