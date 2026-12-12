#!/usr/bin/env python3
"""Trace-derived end diagram and comparison with the ACTUAL saved FreeCAD model.

1. Before CAD exists (ordinary Python, creates only the trace figure):
   python3 source/make_end_comparison.py --trace-only
2. Extract actual geometry, using the Python interpreter compatible with FreeCAD:
   QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/make_end_comparison.py --extract-cad
3. Render original SVG/PNG comparison (ordinary Python):
   python3 source/make_end_comparison.py

The extraction reads the saved FCStd and authoritative component definitions in
records/build_manifest.json. It never builds or edits CAD. A changed FCStd hash
invalidates the old extraction. No reference photograph is reproduced. Projected
triangles provide the actual CAD silhouette; BRep edges show local framing. The
trace comparison assesses fidelity to a chosen photographic interpretation,
NOT independent historical or physical acceptance.
"""
from pathlib import Path
import argparse,datetime,hashlib,html,json,math,os,sys
R=Path(__file__).resolve().parents[1]

def sha(path):
 h=hashlib.sha256()
 with Path(path).open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()

def write_json(path,data):
 path.parent.mkdir(parents=True,exist_ok=True)
 path.write_text(json.dumps(data,indent=2)+'\n')

def extract(root,explicit):
 os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
 for folder in ['/usr/lib/freecad-python3/lib','/usr/lib/freecad/lib','/usr/share/freecad/Mod']:
  if Path(folder).exists():sys.path.insert(0,folder)
 import FreeCAD as App
 import datetime as trace_datetime
 manifest_path=root/'records/build_manifest.json'
 manifest=json.loads(manifest_path.read_text())
 native=root/manifest['native_file']
 if not native.exists():raise FileNotFoundError(native)
 chosen=[]
 for row in manifest['parts']:
  ident=row['id']
  if explicit:
   wanted=ident in explicit
  else:
   wanted=(ident=='End_A' or ('Extension' in ident and ident.endswith('_A')))
  if wanted:chosen.append(row)
 if len(chosen)<2:raise RuntimeError('Need original End_A and a separate Extension A definition. Pass --parts with actual IDs if naming differs.')
 if explicit and set(explicit)!={p['id'] for p in chosen}:raise RuntimeError('One or more explicit part IDs missing from actual build manifest')
 doc=App.openDocument(str(native))
 try:
  params=doc.getObject('Parameters')
  if params is None:raise RuntimeError('Saved model has no Parameters sheet')
  def val(alias):
   q=params.evalExpression('Parameters.'+alias)
   return float(q.Value if hasattr(q,'Value') else q)
  values={n:val(n) for n in ['BodyWidth','DeckHeight','OverallHeight','EndCornerRadius']}
  for n in ['ExtensionWidth','ExtensionRise','ExtendedEndHeight']:
   try:values[n]=val(n)
   except Exception:pass
  parts=[]
  for row in chosen:
   obj=doc.getObject(row['object_name'])
   if obj is None:raise RuntimeError('Manifest object absent: '+row['object_name'])
   shape=obj.Shape
   if shape.isNull():raise RuntimeError('Null shape: '+row['id'])
   v,faces=shape.tessellate(0.02)
   verts=[[float(p.y),float(p.z)] for p in v]
   triangles=[]
   for a,b,c in faces:
    p,q,r=[verts[i] for i in (a,b,c)]
    area=abs((q[0]-p[0])*(r[1]-p[1])-(q[1]-p[1])*(r[0]-p[0]))
    if area>1e-8:triangles.append([p,q,r])
   edges=[]
   for e in shape.Edges:
    try:points=e.discretize(Deflection=0.015)
    except Exception:points=e.discretize(Number=24)
    proj=[[float(p.y),float(p.z)] for p in points]
    if len(proj)>=2 and max(math.dist(proj[0],p) for p in proj)>1e-6:edges.append(proj)
   b=shape.BoundBox
   parts.append({'id':row['id'],'object_name':row['object_name'],'valid':shape.isValid(),
                 'bbox_mm':[b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax],
                 'triangles_yz':triangles,'edges_yz':edges})
  record={'status':'PASS' if all(p['valid'] for p in parts) else 'FAIL',
          'purpose':'Actual saved CAD front projection; historical accuracy is not established by extraction.',
          'time_utc':trace_datetime.datetime.now(trace_datetime.timezone.utc).isoformat(),
          'native_file':str(native.relative_to(root)),'native_sha256':sha(native),
          'manifest_sha256':sha(manifest_path),'runtime':App.Version(),
          'coordinate_view':'Looking along +X; transverse Y to right; rail datum Z=0',
          'tessellation_deflection_mm':0.02,'edge_discretisation_deflection_mm':0.015,
          'parameters_mm':values,'parts':parts}
  write_json(root/'records/end_actual_geometry.json',record)
  print(json.dumps({'status':record['status'],'parts':[p['id'] for p in parts],'native_sha256':record['native_sha256']}))
 finally:App.closeDocument(doc.Name)

def esc(s):return html.escape(str(s),quote=True)
class SVG:
 def __init__(self,title,subtitle,width=1280,height=900):
  self.s=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
   f'<rect width="{width}" height="{height}" fill="#faf9f4"/>',
   '<rect x="0" y="0" width="1280" height="12" fill="#b34323"/>',
   '<style>text{font-family:DejaVu Sans,Arial,sans-serif;fill:#1c292d} .mono{font-family:DejaVu Sans Mono,monospace}</style>']
  self.text(42,56,title,27,weight='bold');self.text(42,85,subtitle,16)
 def text(self,x,y,s,size=16,fill=None,weight=None,anchor=None):
  att=(f' fill="{fill}"' if fill else '')+(f' font-weight="{weight}"' if weight else '')+(f' text-anchor="{anchor}"' if anchor else '')
  self.s.append(f'<text x="{x}" y="{y}" font-size="{size}"{att}>{esc(s)}</text>')
 def line(self,x1,y1,x2,y2,color='#c3c9c9',width=1,dash=None):
  self.s.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{width}"'+(f' stroke-dasharray="{dash}"' if dash else '')+'/>')
 def poly(self,pts,stroke='#b34323',fill='none',width=2,closed=False,dash=None,opacity=None):
  p=' '.join(f'{x:.3f},{y:.3f}' for x,y in pts)
  self.s.append(f'<{"polygon" if closed else "polyline"} points="{p}" stroke="{stroke}" fill="{fill}" stroke-width="{width}"'+(f' stroke-dasharray="{dash}"' if dash else '')+(f' opacity="{opacity}"' if opacity else '')+'/>')
 def rect(self,x,y,w,h,fill,stroke=None):self.s.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}"'+(f' stroke="{stroke}"' if stroke else '')+'/>')
 def circle(self,x,y,r,fill):self.s.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}"/>')
 def finish(self,path):
  self.s.append('</svg>');path.write_text('\n'.join(self.s)+'\n')
  try:
   import cairosvg
   cairosvg.svg2png(url=str(path),write_to=str(path.with_suffix('.png')))
   return True
  except ImportError:
   return render_simple_svg(path)

def render_simple_svg(path):
 """Render this script's small, explicit SVG subset with Pillow for QA.
 No external resources or copyrighted images are loaded.
 """
 try:
  from PIL import Image,ImageDraw,ImageFont
  import xml.etree.ElementTree as ET
 except ImportError:return False
 tree=ET.parse(path);dims=tuple(int(float(tree.getroot().attrib.get(a,b))) for a,b in [('width',1280),('height',900)]);canvas=Image.new('RGBA',dims,'white')
 fonts={}
 def font(size,bold=False):
  k=(size,bold)
  if k not in fonts:fonts[k]=ImageFont.truetype('DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf',size)
  return fonts[k]
 def colour(value,opacity=1):
  if not value or value=='none':return None
  from PIL import ImageColor
  rgb=ImageColor.getrgb(value);return (*rgb[:3],int(opacity*255))
 def dashline(draw,points,fill,width,dash):
  pattern=[float(x) for x in dash.split(',')];idx=0;remain=pattern[0];on=True
  for a,b in zip(points,points[1:]):
   length=math.dist(a,b)
   if length<1e-8:continue
   ux,uy=(b[0]-a[0])/length,(b[1]-a[1])/length;pos=0
   while pos<length-1e-8:
    take=min(remain,length-pos)
    if on:draw.line((a[0]+ux*pos,a[1]+uy*pos,a[0]+ux*(pos+take),a[1]+uy*(pos+take)),fill=fill,width=width)
    pos+=take;remain-=take
    if remain<1e-8:idx=(idx+1)%len(pattern);remain=pattern[idx];on=(idx%2==0)
 for e in tree.getroot():
  tag=e.tag.split('}')[-1];a=e.attrib
  if tag=='style':continue
  opacity=float(a.get('opacity',1));layer=Image.new('RGBA',canvas.size,(0,0,0,0)) if opacity<1 else None
  d=ImageDraw.Draw(layer if layer is not None else canvas)
  fill=colour(a.get('fill'),opacity);stroke=colour(a.get('stroke'),opacity);width=max(1,round(float(a.get('stroke-width',1))))
  if tag=='rect':
   x,y,w,h=[float(a.get(n,0)) for n in ('x','y','width','height')];d.rectangle((x,y,x+w,y+h),fill=fill,outline=stroke,width=width)
  elif tag=='line':
   pts=[(float(a['x1']),float(a['y1'])),(float(a['x2']),float(a['y2']))]
   if a.get('stroke-dasharray'):dashline(d,pts,stroke,width,a['stroke-dasharray'])
   else:d.line(pts,fill=stroke,width=width)
  elif tag in ('polyline','polygon'):
   pts=[tuple(map(float,p.split(','))) for p in a['points'].split()]
   if tag=='polygon' and fill:d.polygon(pts,fill=fill)
   if stroke:
    if tag=='polygon':pts.append(pts[0])
    if a.get('stroke-dasharray'):dashline(d,pts,stroke,width,a['stroke-dasharray'])
    else:d.line(pts,fill=stroke,width=width,joint='curve')
  elif tag=='circle':
   x,y,r=[float(a[n]) for n in ('cx','cy','r')];d.ellipse((x-r,y-r,x+r,y+r),fill=fill)
  elif tag=='text':
   x,y=float(a['x']),float(a['y']);sz=round(float(a.get('font-size',16)))
   anch={'middle':'ms','end':'rs'}.get(a.get('text-anchor'),'ls')
   d.text((x,y),e.text or '',font=font(sz,a.get('font-weight')=='bold'),fill=fill or (28,41,45,255),anchor=anch)
  if layer is not None:canvas=Image.alpha_composite(canvas,layer)
 canvas.convert('RGB').save(path.with_suffix('.png'))
 return True

def draw_axes(v):
 # The plot area is separate from all annotation bands.
 v.rect(64,117,654,538,'#ffffff','#d7dcd9')
 def xy(y,z):return 390+y*14.8,584-z*14.8
 for y in [-20,-10,0,10,20]:
  a=xy(y,-3);b=xy(y,27);v.line(*a,*b,'#e3e6e3',.8);v.text(a[0],644,str(y),14,anchor='middle')
 for z in [0,5,10,15,20,25]:
  a=xy(-21,z);b=xy(21,z);v.line(*a,*b,'#e3e6e3',.8);v.text(58,a[1]+5,str(z),14,anchor='end')
 v.text(390,680,'Transverse position Y (model mm)',15,anchor='middle')
 v.text(70,109,'Height above deck (mm)',14)
 return xy

def rounded_original(w,h,r):
 p=[(-w/2,0),(w/2,0),(w/2,h-r)]
 for i in range(17):
  a=i/16*math.pi/2;p.append((w/2-r+r*math.cos(a),h-r+r*math.sin(a)))
 p.append((-w/2+r,h))
 for i in range(17):
  a=math.pi/2+i/16*math.pi/2;p.append((-w/2+r+r*math.cos(a),h-r+r*math.sin(a)))
 p.append((-w/2,0));return p

def sidebar(v,heading,lines,start=148):
 v.text(758,start,heading,19,weight='bold')
 y=start+29
 for s in lines:
  if not s:y+=12
  else:v.text(758,y,s,15);y+=24
 return y

def source_footer(v):
 v.line(42,717,1238,717,'#bcc4c3')
 v.text(42,746,'SOURCE  Thomas Young · 110535 · Cricklewood Depot · 15 April 1989',16,weight='bold')
 v.text(42,772,'https://www.ltsv.com/rd/photo_view.php?id=52',15)
 v.text(42,802,'Original vector analysis. The photograph is not reproduced. All image coordinates are retained in research/end_trace_pixel_points.csv.',14)
 v.text(42,828,'Datum: 2,540 mm inferred face width, not the 2,674 mm published maximum envelope. Original top-to-deck height: 1,328 mm.',14)
 v.text(42,854,'Interpretation uncertainty: about ±1 mm rise and ±1.5 mm width/feature position at OO scale. No surveyed extension dimensions.',14)
 v.text(42,880,'BR_Plasmor_OBA_R01  |  Geometry and historical evidence are assessed separately.',13)

def draw_trace(v,xy,t,show_original=True,band_width=29.6):
 h=t['target_corners_mm'][0][1];w=t['target_corners_mm'][1][0]*2
 if show_original:v.poly([xy(*p) for p in rounded_original(w,h,1.25)],'#73858b','#f0f2ef',1.8)
 pp=t['projected_points_mm']
 ex=[pp[k] for k in ['top_left','top_right','seam_right','seam_left','top_left']]
 # Wide translucent stroke illustrates inference range, not manufacturing tolerance.
 v.poly([xy(*p) for p in ex], '#eeb3a5','none',band_width,opacity=.25)
 v.poly([xy(*p) for p in ex], '#b34323','none',2.6)
 for name in ['outer_left','inner_left','inner_right','outer_right']:
  a=pp['channel_'+name+'_top'];b=pp['channel_'+name+'_bottom']
  v.poly([xy(*a),xy(*b)],'#b34323','none',2.1,dash='6,4')
 for tag in ['top_left','top_right','seam_left','seam_right']:
  v.circle(*xy(*pp[tag]),3.2,'#b34323')
 return h,w

def trace_figure(root,t):
 v=SVG('110535 · extended-end photographic trace','OO 1:76.2 · inferred plane rectification · original shoulders retained')
 xy=draw_axes(v);h,w=draw_trace(v,xy,t)
 sidebar(v,'What the image supports',[
  'Flat-topped, narrower upper addition.',
  'Original rounded shoulders remain.',
  'Four upper vertical channel positions.',
  'Inner pair meets the main end ribs.',
  'Outer pair overlaps farther down.',
  '',
  'Rust line: rectified manual trace.',
  'Pale band: illustrative ±1 mm range.',
  'Grey: original end datum interpretation.',
  '',
  f'Trace rise: {t["approx_extension_rise_mm"]:.2f} mm',
  f'Trace width: {t["approx_extension_width_mm"]:.2f} mm',
  '',
  'This numerical precision is calculated.',
  'It is not prototype measurement accuracy.',
  'Channel sections and welds are inferred.',
  'The empty floor is concealed by the load.',
  'Opposite end detail remains unobserved.'])
 source_footer(v)
 return v.finish(root/'views/end_photo_trace.svg')

def guide_comparison(root,d,t,actualrise,actualwidth):
 """Wide original comparison for A4 placement at legible chart type sizes."""
 v=SVG('', '',width=1280,height=460)
 v.text(56,50,'110535 | Near-end comparison',30,weight='bold')
 def xy(y,z):return 296+y*12,375-z*12
 v.rect(56,75,480,340,'#ffffff','#d7dcd9')
 for y in [-20,-10,0,10,20]:
  v.line(*xy(y,-3),*xy(y,25),'#e3e6e3',1)
  v.text(xy(y,0)[0],438,str(y),23,anchor='middle')
 for z in [0,5,10,15,20,25]:
  v.line(*xy(-20,z),*xy(20,z),'#e3e6e3',1)
  v.text(48,xy(0,z)[1]+7,str(z),23,anchor='end')
 deck=d['parameters_mm']['DeckHeight']
 for row in d['parts']:
  fill='#d7e1df' if 'Extension' in row['id'] else '#ebeeeb'
  for tri in row['triangles_yz']:v.poly([xy(y,z-deck) for y,z in tri],fill,fill,.1,closed=True)
 for row in d['parts']:
  for e in row['edges_yz']:v.poly([xy(y,z-deck) for y,z in e],'#708783','none',.85)
 draw_trace(v,xy,t,show_original=False,band_width=24.0)
 lines=[
 'Grey / green: saved CAD geometry.',
 'Rust: rectified photographic trace.',
 f'CAD: rise {actualrise:.2f} mm; width {actualwidth:.2f} mm.',
 f'Trace: rise {t["approx_extension_rise_mm"]:.2f} mm; width {t["approx_extension_width_mm"]:.2f} mm.',
 'Inference: ±1 mm rise; ±1.5 mm width.',
 'Axes: model mm, height above deck.',
 'Agreement follows the adopted trace.',
 'Historical dimensions remain unresolved.'
 ]
 for i,text in enumerate(lines):v.text(580,112+i*41,text,26,weight='bold' if i==4 else None)
 return v.finish(root/'views/end_comparison_guide.svg')

def compare(root,t):
 out=root/'reports/end_comparison.json';geom=root/'records/end_actual_geometry.json'
 if not geom.exists():
  write_json(out,{'status':'NOT RUN','reason':'Actual saved CAD geometry has not been extracted. Run --extract-cad with FreeCAD, then render again.','trace_figure':'views/end_photo_trace.svg','historical_acceptance':'UNRESOLVED','physical_acceptance':'NOT RUN'})
  print('NOT RUN: actual CAD extraction absent; trace figure only.');return
 d=json.loads(geom.read_text());native=root/d['native_file']
 if not native.exists() or sha(native)!=d['native_sha256']:
  raise RuntimeError('Saved FCStd differs from extracted CAD geometry. Re-run --extract-cad; stale comparison forbidden.')
 if sha(root/'records/build_manifest.json')!=d['manifest_sha256']:
  raise RuntimeError('Build manifest changed since extraction. Re-run --extract-cad.')
 p=d['parameters_mm'];deck=p['DeckHeight'];original=p['OverallHeight'];extension=[q for q in d['parts'] if 'Extension' in q['id']]
 if not extension:raise RuntimeError('Extracted geometry lacks identifiable Extension part')
 extbox=extension[0]['bbox_mm'];actualwidth=extbox[4]-extbox[1];actualrise=max(q['bbox_mm'][5] for q in d['parts'])-original
 delta={'extension_rise_mm':actualrise-t['approx_extension_rise_mm'],'extension_width_mm':actualwidth-t['approx_extension_width_mm']}
 within=abs(delta['extension_rise_mm'])<=1.0 and abs(delta['extension_width_mm'])<=1.5
 v=SVG('110535 · actual CAD and photographic interpretation','OO 1:76.2 · saved-model projection · conditional comparison, not historical acceptance')
 xy=draw_axes(v)
 for row in d['parts']:
  fill='#d7e1df' if row in extension else '#ebeeeb'
  for tri in row['triangles_yz']:v.poly([xy(y,z-deck) for y,z in tri],fill,fill,.1,closed=True)
 for row in d['parts']:
  for e in row['edges_yz']:v.poly([xy(y,z-deck) for y,z in e],'#708783','none',.7)
 draw_trace(v,xy,t,show_original=False)
 sidebar(v,'Comparison of chosen geometry',[
  'Grey/green: actual saved CAD geometry.',
  'Rust: rectified reference interpretation.',
  '',
  f'CAD extension rise: {actualrise:.2f} mm',
  f'Trace extension rise: {t["approx_extension_rise_mm"]:.2f} mm',
  f'Difference: {delta["extension_rise_mm"]:+.2f} mm',
  '',
  f'CAD extension width: {actualwidth:.2f} mm',
  f'Trace extension width: {t["approx_extension_width_mm"]:.2f} mm',
  f'Difference: {delta["extension_width_mm"]:+.2f} mm',
  '',
  'Within stated inference range: '+('YES' if within else 'NO'),
  '',
  'Agreement checks the adopted trace.',
  'It does not independently prove its scale.',
  'Section sizes and inner faces remain open.',
  'Printing and running trials: NOT RUN.'])
 source_footer(v)
 png=v.finish(root/'views/end_comparison.svg')
 guide_png=guide_comparison(root,d,t,actualrise,actualwidth)
 report={'status':'PASS' if d['status']=='PASS' and within else 'FAIL','check':'Actual saved CAD projection lies within the declared photographic interpretation envelope.',
 'historical_acceptance':'UNRESOLVED; no surveyed extension dimensions. Same chosen trace underlies the design, so this is not an independent historical validation.',
 'physical_acceptance':'NOT RUN','native_file':d['native_file'],'native_sha256':d['native_sha256'],'geometry_record_sha256':sha(geom),'trace_sha256':sha(root/'research/end_trace.json'),
 'parts':[q['id'] for q in d['parts']],'actual_extension_rise_mm':actualrise,'actual_extension_width_mm':actualwidth,'trace_extension_rise_mm':t['approx_extension_rise_mm'],'trace_extension_width_mm':t['approx_extension_width_mm'],'difference_mm':delta,
 'declared_inference_range_mm':{'rise':1.0,'width':1.5},'source':'P01; research/sources.json','figure':'views/end_comparison.svg','png_rendered':png,'guide_figure':'views/end_comparison_guide.svg','guide_png_rendered':guide_png,
 'limitations':['Projection omits perspective; reference already rectified using inferred base rectangle.','Framing edges represent projected BRep edges, including edges hidden in a normal rendered view.','The adopted donor face-width estimate is not the published maximum overall width.']}
 write_json(out,report);print(json.dumps({k:report[k] for k in ['status','actual_extension_rise_mm','actual_extension_width_mm','difference_mm']}))

def main():
 a=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
 a.add_argument('--root',type=Path,default=R);a.add_argument('--trace-only',action='store_true');a.add_argument('--extract-cad',action='store_true');a.add_argument('--parts',nargs='+');q=a.parse_args();root=q.root.resolve()
 for name in ['views','reports','records']:(root/name).mkdir(parents=True,exist_ok=True)
 if q.extract_cad:extract(root,q.parts);return
 t=json.loads((root/'research/end_trace.json').read_text());trace_figure(root,t)
 if not q.trace_only:compare(root,t)
 else:print('Trace figure created; actual CAD comparison NOT RUN.')
if __name__=='__main__':main()
