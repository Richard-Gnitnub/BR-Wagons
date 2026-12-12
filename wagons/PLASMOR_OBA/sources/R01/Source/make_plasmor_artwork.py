#!/usr/bin/env python3
"""Create measured Plasmor OBA R01 artwork and manufacturing records.

Run with Python 3 and fontTools. Stock FreeCAD is not needed. Fonts are converted
to paths in the decal sheet; the editable guides retain ordinary SVG text.
Dimensions are model millimetres, not full-size millimetres. No historic photo
is embedded and no unreadable wagon text is reconstructed.
"""
from __future__ import annotations
import argparse, csv, hashlib, json, math, subprocess
from pathlib import Path
import xml.etree.ElementTree as ET
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.boundsPen import BoundsPen

ROOT = Path(__file__).resolve().parents[1]
SVG = 'http://www.w3.org/2000/svg'
INK = 'http://www.inkscape.org/namespaces/inkscape'
ET.register_namespace('', SVG)
ET.register_namespace('inkscape', INK)
PALETTE = dict(orange='#C86127', olive='#596044', cream='#E9E5C9', blue='#003B63',
               grey='#D9DDDF', ink='#20272B', red='#B43B32')
SOURCE = 'https://www.ltsv.com/rd/photo_view.php?id=52'

def el(parent, tag, **attrs):
    return ET.SubElement(parent, '{'+SVG+'}'+tag,
                         {k.replace('_','-'):str(v) for k,v in attrs.items()})

def doc(w, h, title, transparent=False):
    r=ET.Element('{'+SVG+'}svg',width=f'{w}mm',height=f'{h}mm',viewBox=f'0 0 {w} {h}',version='1.1')
    el(r,'title').text=title
    el(r,'desc').text=('BR Plasmor OBA R01, 110535 at Cricklewood on15April1989. '
       'One user unit equals one model millimetre at1:76.2. Photograph supports '
       'visible colour divisions and end flash; dimensions and symbol drawing are '
       'provisional approximations. No exact tare, capacity or unreadable text supplied.')
    if not transparent:el(r,'rect',x=0,y=0,width=w,height=h,fill='white')
    return r

def layer(root, ident, label):
    g=el(root,'g',id=ident)
    g.set('{'+INK+'}groupmode','layer');g.set('{'+INK+'}label',label)
    return g

def text(g,x,y,s,size=3,weight='normal',colour=None):
    t=el(g,'text',x=x,y=y,font_family='Nimbus Sans, Arial, sans-serif',font_size=size,
         font_weight=weight,fill=colour or PALETTE['ink']);t.text=s;return t

def line(g,points,width=.15,colour=None):
    return el(g,'polyline',points=' '.join(f'{x:.6f},{y:.6f}' for x,y in points),
              fill='none',stroke=colour or PALETTE['ink'],stroke_width=width)

def scale_check(g,x,y):
    line(g,[(x,y),(x+50,y)],.2)
    for xx in (x,x+50):line(g,[(xx,y-1.5),(xx,y+1.5)],.2)
    for xx in (x+10,x+20,x+30,x+40):line(g,[(xx,y-.6),(xx,y+.6)],.1)
    text(g,x,y+5,'50.00 mm | print at 100%; disable fit to page',2.7)

class PathFont:
    def __init__(self,filename):
        self.path=Path(filename);self.font=TTFont(str(filename));self.glyphs=self.font.getGlyphSet();self.cmap=self.font.getBestCmap()
    def text(self,parent,s,x,y,w,h,colour='white',ident=None):
        rows=[];cursor=0;bounds=None
        for ch in s:
            name=self.cmap[ord(ch)];glyph=self.glyphs[name]
            pen=SVGPathPen(self.glyphs);glyph.draw(pen)
            bp=BoundsPen(self.glyphs);glyph.draw(bp)
            if bp.bounds:
                a,b,c,d=bp.bounds
                v=(a+cursor,b,c+cursor,d)
                bounds=v if bounds is None else (min(bounds[0],v[0]),min(bounds[1],v[1]),max(bounds[2],v[2]),max(bounds[3],v[3]))
                rows.append((cursor,pen.getCommands()))
            cursor+=self.font['hmtx'].metrics[name][0]
        a,b,c,d=bounds;sx=sy=min(w/(c-a),h/(d-b))
        g=el(parent,'g',fill=colour,transform=f'translate({x-a*sx:.9f},{y+d*sy:.9f}) scale({sx:.9f},{-sy:.9f})')
        if ident:g.set('id',ident)
        el(g,'title').text=s
        for dx,path in rows:el(g,'path',d=path,transform=f'translate({dx:.7f},0)')
        return g

def read_params():
    p=dict(FrameLength=10450/76.2,Wheelbase=6320/76.2,DeckHeight=1288/76.2,
           DoorHeight=11.55,DoorPanelWidth=32.55,BodyWidth=2540/76.2,
           JointClearance=.15,StanchionWidth=1.5,EndThickness=.75,
           OverallHeight=34.330709,ExtendedEndHeight=39.730709,
           ExtensionWidth=28.0,WheelDiameter=12.,WireDiameter=.35,
           LiftingLoopWidth=1.,LiftingLoopRise=.875,EndHandholdHeight=3.,
           AirPipeDiameter=.55,AnchorWireDiameter=.25,
           AnchorLoopSpacing=1.75,AnchorLoopRise=.35,AnchorInsertion=.45,
           AnchorLoopY=13.6,FloorLoopQuantity=8)
    sources=['Documented source/details.py, source/body.py and root construction datums']
    for name in ('build_manifest.json','plasmor_build_manifest.json'):
        f=ROOT/'records'/name
        if f.exists():
            obj=json.loads(f.read_text())
            rows=obj.get('parameters',[])
            if isinstance(rows,dict):rows=list(rows.items())
            for row in rows:
                if isinstance(row,(list,tuple)) and len(row)>1:
                    try:p[row[0]]=float(row[1])
                    except (ValueError,TypeError):pass
            sources.append('records/'+name)
    p['DoorBaseZ']=p['DeckHeight']+p['JointClearance']
    p['DoorPitch']=p['DoorPanelWidth']+p['StanchionWidth']+2*p['JointClearance']
    p['StripeCentreZ']=p['DoorBaseZ']+.6*p['DoorHeight']
    p['StripeHeight']=.40
    p['EndPosition']=(p['FrameLength']-60/76.2)/2+p['EndThickness']
    p['FlashCentreZ']=32.7;p['FlashWidth']=1.8;p['FlashHeight']=2.6
    p['CornerReturnWidth']=2.3
    p['FloorLoopWireDiameter']=p['AnchorWireDiameter']
    p['FloorLoopOuterWidth']=p['AnchorLoopSpacing']+p['AnchorWireDiameter']
    p['FloorLoopRise']=p['AnchorLoopRise']
    p['FloorLoopInsertion']=p['AnchorInsertion']
    return p,sources

def flash(g,x,y,w=1.8,h=2.6,ident=None):
    a=el(g,'g',transform=f'translate({x},{y}) scale({w/1.8},{h/2.6})')
    if ident:a.set('id',ident)
    el(a,'title').text='Observed near-end electrification flash: approximate symbol and panel; no unreadable words'
    el(a,'rect',x=0,y=0,width=1.8,height=2.6,fill=PALETTE['cream'])
    el(a,'path',d='M1.18 .29 L.55 1.35 L1.00 1.25 L.61 2.26 L1.43 1.04 L.98 1.12 Z',fill=PALETTE['red'])
    return a

def make_decals(p,font):
    r=doc(190,105,'BR Plasmor OBA R01 | transparent decal sheet | 1:1 model dimensions',True)
    reg=layer(r,'REGISTRATION_AND_NOTES','REGISTRATION AND NOTES / not wagon artwork')
    # Notes are paths too, so the printable sheet has no font dependency.
    font.text(reg,'110535 | 15 APRIL 1989 | OBSERVED FLASH / PROVISIONAL STRIPE DIMENSIONS',5,3,165,1.4,PALETTE['ink'])
    font.text(reg,'Colour symbol is approximate. Small words, tare, capacity and company lettering are omitted.',5,6,170,1.2,PALETTE['ink'])
    obs=layer(r,'OBSERVED_NEAR_END_FLASH','OBSERVED NEAR END FLASH / one assigned, three unassigned spares')
    for i,x in enumerate((6,22,38,54)):
        flash(obs,x,12,p['FlashWidth'],p['FlashHeight'],f'flash_{i+1}')
        font.text(reg,'END A' if i==0 else 'SPARE',x,17,8,1.0,PALETTE['ink'])
    stripe=layer(r,'PROVISIONAL_PALE_STRIPES','PALE STRIPES / 0.40 mm candidate; cut around fittings')
    font.text(reg,'SIDE L: FOUR DOOR STRIPS / FOUR UNASSIGNED SPARES',5,25,125,1.2,PALETTE['ink'])
    for row,y in enumerate((29,34)):
        for col,x in enumerate((6,47,88,129)):
            el(stripe,'rect',id=f'door_stripe_{row}_{col}',x=x,y=y,width=p['DoorPanelWidth'],height=p['StripeHeight'],fill=PALETTE['cream'])
    font.text(reg,'NEAR-END CORNER RETURNS: 2.30 x 0.40 mm / four spares',5,42,127,1.15,PALETTE['ink'])
    for i in range(6):el(stripe,'rect',id=f'corner_return_{i}',x=6+i*10,y=46,width=p['CornerReturnWidth'],height=p['StripeHeight'],fill=PALETTE['cream'])
    ids=layer(r,'UNASSIGNED_IDENTITY_SPARES','OPTIONAL IDENTITY ONLY / positions, type size and painted suffix not established')
    font.text(reg,'OPTIONAL IDENTITY SPARES: PHOTOGRAPHIC PLACEMENT NOT ESTABLISHED',5,55,166,1.25,PALETTE['ink'])
    for i,x in enumerate((6,44,82,120)):
        font.text(ids,'110535',x,61,7.2,1.3,'white',f'number_unassigned_{i}')
        font.text(ids,'OBA',x+11,61,2.8,1.3,'white',f'class_unassigned_{i}')
    font.text(reg,'Identity is sourced from the record; this is not a transcription of a readable TOPS panel.',5,68,170,1.15,PALETTE['ink'])
    font.text(reg,'White lettering needs white printing or an opaque white decal base.',5,73,140,1.2,PALETTE['ink'])
    # Path-based calibration labels maintain a font-free production SVG.
    line(reg,[(5,86),(55,86)],.15)
    for x in (5,55):line(reg,[(x,84.5),(x,87.5)],.15)
    for x in (15,25,35,45):line(reg,[(x,85.4),(x,86.6)],.1)
    font.text(reg,'50.00 mm / PRINT AT 100% / NO FIT TO PAGE',5,90,105,1.3,PALETTE['ink'])
    font.text(reg,'Transparent background. Registration text is not wagon artwork. Transfer application: NOT RUN.',5,97,178,1.1,PALETTE['ink'])
    return r

def make_placement(p):
    r=doc(210,297,'BR Plasmor OBA R01 | colour and marking placement guide')
    g=layer(r,'PLACEMENT_GUIDE','COLOUR AND PLACEMENT GUIDE / not decal output')
    line(g,[(16,15),(194,15)],1.5,PALETTE['blue'])
    text(g,16,28,'Plasmor OBA 110535',8,'bold')
    text(g,16,36,'15 April 1989 | Cricklewood exhibition condition',4)
    text(g,16,43,'OO 1:76.2. Diagrams at actual model size; schematic fittings omitted.',3)
    xoff=105;rail=94;z=lambda zz:rail-zz
    line(g,[(22,rail),(188,rail)],.14,'#809198')
    for x in (-p['Wheelbase']/2,p['Wheelbase']/2):el(g,'circle',cx=xoff+x,cy=z(p['WheelDiameter']/2),r=p['WheelDiameter']/2,fill='#42484A')
    el(g,'rect',x=xoff-p['FrameLength']/2,y=z(p['DeckHeight']),width=p['FrameLength'],height=2.8,fill='#454D4F')
    for k in (-1.5,-.5,.5,1.5):
        xx=xoff+k*p['DoorPitch']-p['DoorPanelWidth']/2
        el(g,'rect',x=xx,y=z(p['DoorBaseZ']+p['DoorHeight']),width=p['DoorPanelWidth'],height=p['DoorHeight'],fill=PALETTE['olive'],stroke='#3B4037',stroke_width=.1)
        el(g,'rect',x=xx,y=z(p['DoorBaseZ']+p['DoorHeight']),width=p['DoorPanelWidth'],height=.4*p['DoorHeight'],fill=PALETTE['orange'])
        el(g,'rect',x=xx,y=z(p['StripeCentreZ']+.2),width=p['DoorPanelWidth'],height=.4,fill=PALETTE['cream'])
        for n in (1,2,3,4):line(g,[(xx,z(p['DoorBaseZ']+n*p['DoorHeight']/5)),(xx+p['DoorPanelWidth'],z(p['DoorBaseZ']+n*p['DoorHeight']/5))],.05,'#3F473B')
    for xx in (-p['EndPosition'],p['EndPosition']):el(g,'rect',x=xoff+xx-.45,y=z(p['ExtendedEndHeight']),width=.9,height=p['ExtendedEndHeight']-p['DeckHeight'],fill=PALETTE['orange'])
    text(g,22,101,'Side L: model convention, viewed from -Y. End A is left.',3)
    text(g,22,107,'Pale stripe centred at Z = '+f"{p['StripeCentreZ']:.3f}"+' mm; height 0.40 mm (provisional).',3)
    text(g,22,113,'Orange above / olive below; do not mirror unobserved lettering.',3)
    # End A, orthographic to the outer face; X is constant, Y across the panel.
    cx=43;ry=172;zz=lambda a:ry-a;bw=p['BodyWidth'];base=p['DeckHeight'];top=p['OverallHeight']
    xl=cx-bw/2;xr=cx+bw/2;yt=zz(top);yb=zz(base);cr=1.6
    outline=f'M{xl} {yb} V{yt+cr} Q{xl} {yt} {xl+cr} {yt} H{xr-cr} Q{xr} {yt} {xr} {yt+cr} V{yb} Z'
    el(g,'path',d=outline,fill=PALETTE['orange'],stroke='#514235',stroke_width=.10)
    el(g,'rect',x=cx-p['ExtensionWidth']/2,y=zz(p['ExtendedEndHeight']),width=p['ExtensionWidth'],height=p['ExtendedEndHeight']-top+.5,fill=PALETTE['orange'],stroke='#514235',stroke_width=.10)
    for y in (-bw/2,bw/2-p['CornerReturnWidth']):el(g,'rect',x=cx+y,y=zz(p['StripeCentreZ']+.2),width=p['CornerReturnWidth'],height=.4,fill=PALETTE['cream'])
    flash(g,cx-p['FlashWidth']/2,zz(p['FlashCentreZ']+p['FlashHeight']/2),p['FlashWidth'],p['FlashHeight'],'placed_end_a_flash')
    text(g,24,178,'End A, viewed from -X',3,'bold')
    text(g,83,133,'Near-end flash',3.8,'bold')
    for i,s in enumerate([
      'Centre Y = 0; centre Z = 32.70 mm.',
      'Panel 1.80 x 2.60 mm, approximate.',
      'End face X = -'+f"{p['EndPosition']:.3f}"+' mm before relief.',
      'Flash shape is a restrained interpretation.',
      'No small warning wording is reconstructed.',
      'End B marking positions are unassigned.'
    ]):text(g,83,141+i*5,s,3)
    text(g,16,193,'Colour working values',4,'bold')
    for i,(name,col) in enumerate((('Orange',PALETTE['orange']),('Olive green',PALETTE['olive']),('Pale stripe',PALETTE['cream']))):
        xx=16+i*61;el(g,'rect',x=xx,y=199,width=12,height=6,fill=col,stroke='#657078',stroke_width=.1)
        text(g,xx+15,203,name,3.1,'bold');text(g,xx+15,208,col,2.7)
    text(g,16,218,'Illustrative RGB approximations under indoor photographic lighting; no BS/RAL match.',3)
    text(g,16,230,'Evidence limits',4,'bold')
    for i,s in enumerate([
      'Identity number 110535 is documented; OBA-M is photograph metadata.',
      'BR design OB001E says OBA-N; the painted suffix remains unresolved.',
      'Painted font, exact number position, tare, capacity and branding are not legible.',
      'Optional identity spares have no assigned application position. No PLAS/PNA marks.',
      'Colour separation and flash exist in the photo; dimensions remain inferred.',
      'Source: LTSV photo 52, Tom Young, 15 April 1989. Painting and transfers: NOT RUN.'
    ]):text(g,16,237+i*5,s,3)
    scale_check(g,16,274)
    text(g,16,290,'Nimbus Sans. Diagram uses original vector geometry; no photograph or font file included.',2.5)
    return r

def make_wires(p):
    r=doc(210,297,'BR Plasmor OBA R01 | wire-forming templates | 1:1 model dimensions')
    g=layer(r,'WIRE_TEMPLATES','WIRE TEMPLATES / black line is wire centreline unless specified')
    line(g,[(16,15),(194,15)],1.5,PALETTE['blue']);text(g,16,28,'Wire-forming templates',7.8,'bold')
    text(g,16,36,'BR Plasmor OBA R01 | wire references are bought parts, not resin exports',3.4)
    scale_check(g,16,46)
    text(g,16,64,'1  Stanchion lifting hoops',4,'bold')
    text(g,16,70,'Six, brass wire '+f"{p['WireDiameter']:.2f}"+' mm. Physical fit and springback: NOT RUN.',3)
    w=p['LiftingLoopWidth'];h=p['LiftingLoopRise']
    shp=[(-w/2,0),(-w/2,-h),(w/2,-h),(w/2,0)]
    for x in (24,36,48,60,72,84):line(g,[(x+a,80+b) for a,b in shp],.12)
    line(g,[(145+10*a,86+10*b) for a,b in shp],.2)
    text(g,130,93,'10x inspection only',2.7)
    text(g,16,92,f'1:1: leg centres {w:.3f} mm; leg-bottom to crossbar {h:.3f} mm.',3)
    text(g,16,98,'Start with 4 mm blanks. Preserve nominal 0.45 mm insertion; trim after forming.',3)
    text(g,16,112,'2  End handholds',4,'bold');text(g,16,118,'Four, 0.35 mm brass wire. Retained donor inference; not all visible on 110535.',3)
    hh=p['EndHandholdHeight'];shp=[(-.4,0),(.5,0),(.5,hh),(-.4,hh)]
    for x in (24,40,56,72):line(g,[(x+a,127+b) for a,b in shp],.12)
    line(g,[(144+5*a,122+5*b) for a,b in shp],.2);text(g,130,143,'5x inspection only',2.7)
    text(g,16,141,f'1:1: leg centres {hh:.2f} mm; projection 0.50 mm; insertion 0.40 mm.',3)
    text(g,16,147,'Start with 6 mm blanks. Match actual cured panel bores, then trim.',3)
    text(g,16,161,'3  Provisional floor strap loops',4,'bold')
    text(g,16,167,f"{int(p['FloorLoopQuantity'])} positions; 0.25 mm brass wire. No dated floor photograph establishes these.",3)
    fw=p['FloorLoopOuterWidth']-p['FloorLoopWireDiameter'];rise=p['FloorLoopRise'];ins=p['FloorLoopInsertion']
    shp=[(-fw/2,ins),(-fw/2,-rise),(fw/2,-rise),(fw/2,ins)]
    for y in (176,181):
        for x in (24,40,56,72):line(g,[(x+a,y+b) for a,b in shp],.12)
    line(g,[(145+6*a,179+6*b) for a,b in shp],.2);text(g,130,188,'6x inspection only',2.7)
    text(g,16,190,f'Outer width 2.00 mm = {fw:.2f} mm leg centres; centreline rise {rise:.2f} mm.',3)
    text(g,16,196,f'Insertion {ins:.2f} mm; nominal centreline 3.35 mm. Start 5 mm; trim after forming.',3)
    text(g,16,210,'4  Air hoses and main',4,'bold')
    hose=[(0,0),(0,3.2)]+[(1.7-1.7*math.cos(math.pi*i/40),3.2+1.7*math.sin(math.pi*i/40)) for i in range(1,41)]+[(3.4,2.6)]
    for x in (24,40):line(g,[(x+a,217+b) for a,b in hose],.12)
    text(g,60,219,'Two hoses: 0.55 mm wire; U centreline radius 1.70 mm.',3)
    text(g,60,225,'Legs 3.20/0.60 mm; start 11 mm, then trim.',3)
    text(g,16,237,f"Main centre run {p['FrameLength']-8:.3f} mm; start 150 mm of 0.55 mm wire.",3)
    text(g,16,243,'Use the native Wire_Air_Main as a jig. Hidden route remains inferred.',3)
    text(g,16,257,'Fit definitions',4,'bold')
    text(g,16,264,'0.35 mm wire / 0.45 mm hole: 0.10 mm DIAMETRAL, 0.05 mm RADIAL.',3)
    text(g,16,270,'0.55 mm hose / 0.65 mm socket: 0.10 mm DIAMETRAL, 0.05 mm RADIAL.',3)
    text(g,16,276,'Floor: 0.25 mm wire / 0.35 mm hole = 0.10 mm DIAMETRAL relief.',3)
    text(g,16,287,'Sharp drawn corners show centreline targets. Form smooth real bends and allow springback.',2.8)
    return r

def csvwrite(path,fields,rows):
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)

def write_svg(r,path):
    ET.indent(r,space='  ');ET.ElementTree(r).write(path,encoding='utf-8',xml_declaration=True)

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--font');args=ap.parse_args()
    fontpath=args.font or subprocess.check_output(['fc-match','-f','%{file}','Nimbus Sans:style=Bold'],text=True).strip()
    font=PathFont(fontpath);p,sources=read_params()
    art=ROOT/'artwork';rep=ROOT/'reports';art.mkdir(exist_ok=True);rep.mkdir(exist_ok=True)
    outputs=[('BR_Plasmor_OBA_R01_Decals_1to1.svg',make_decals(p,font)),
             ('BR_Plasmor_OBA_R01_Livery_Placement.svg',make_placement(p)),
             ('BR_Plasmor_OBA_R01_Wire_Templates_1to1.svg',make_wires(p))]
    for name,r in outputs:write_svg(r,art/name)
    record=dict(project='BR_Plasmor_OBA_R01',subject='110535',date='1989-04-15',
       context='Railfreight 89 exhibition, Cricklewood',scale_denominator=76.2,units='model millimetres',
       source=SOURCE,parameter_sources=sources,parameters=p,working_RGB=PALETTE,
       typography={'family':'Nimbus Sans','weight':'Bold','font_filename':Path(fontpath).name,
       'font_sha256':hashlib.sha256(Path(fontpath).read_bytes()).hexdigest(),
       'policy':'Installed font converted to paths in decals; no font file distributed; not exact Rail Alphabet or exact photographed lettering.'},
       assigned=[{'item':'Electrification flash panel','end':'A','face':'negative X',
                  'X_mm':-p['EndPosition'],'Y_centre_mm':0,'Z_centre_mm':p['FlashCentreZ'],
                  'width_mm':p['FlashWidth'],'height_mm':p['FlashHeight'],'status':'Observed existence; inferred size/position/symbol'},
                 {'item':'Pale side separator','side':'L model convention','Z_centre_mm':p['StripeCentreZ'],
                  'height_mm':p['StripeHeight'],'status':'Observed existence; inferred width and datum'},
                 {'item':'Near-end corner stripe returns','end':'A','width_each_mm':p['CornerReturnWidth'],
                  'height_mm':p['StripeHeight'],'status':'Observed short returns; dimensions approximate'}],
       unassigned=['Number 110535 font, size and location','OBA identity font, size and location','Opposite side and far-end markings'],
       omitted=['Unreadable tare','Unreadable capacity','Unreadable maintenance wording','Unresolved Blockfreight branding','PLAS/PNA identity'],
       physical_print='NOT RUN',transfer_application='NOT RUN',paint_match='NOT RUN')
    (art/'livery_placement_record.json').write_text(json.dumps(record,indent=2)+'\n')
    (art/'LIVERY_GUIDE.txt').write_text(f'''BR PLASMOR OBA R01 / 110535 / 15 APRIL 1989

The source is Tom Young's Cricklewood exhibition photograph:
{SOURCE}
The selected date is evidenced. The picture does not establish the wagon's
1988 appearance or usual revenue-service load. The CAD and these drawings
do not contain a validated transcription of unreadable lettering.

PRINTING
Open BR_Plasmor_OBA_R01_Decals_1to1.svg. It has a transparent background.
Every letter in that file is an SVG path. Print at 100%, never fit to page.
Measure the 50.00 mm check bar. All dimensions are OO model millimetres.
White identity lettering requires white printing or an opaque white decal
base. Pale cream areas also need an opaque base on clear decal paper.
Registration notes and the check bar are not wagon markings.

The OBSERVED_NEAR_END_FLASH layer has one assigned End A flash and three
unassigned spares. Its presence and pale ground are visible; dimensions
and the simplified red flash shape are inferred. Small words are omitted.
The PROVISIONAL_PALE_STRIPES layer has four Side L door strips and four unassigned spares,
plus near-end corner returns and spares. The 0.40 mm height is a trial value.
Cut and settle around straps without obscuring physical details.
UNASSIGNED_IDENTITY_SPARES provides 110535 and OBA only. No application
position is assigned. The source metadata says OBA-M/OB001E; it does not
prove that '-M' was painted. No boxed TOPS panel or maintenance text is
invented. No PLAS number, PNA classification or company logo is supplied.
The inspected OB001E design sheet labels OBA-N. The model uses OBA while
recording this suffix discrepancy; neither suffix is a readable painted mark.

PLACEMENT
X longitudinal, Y transverse, Z above rail. End A negative X, Side L negative Y.
Side L is a CAD convention for the photographed side, not a compass bearing.
Door base Z = {p['DoorBaseZ']:.6f}; stripe centre Z = {p['StripeCentreZ']:.6f};
stripe height 0.40 mm. Orange lies above, olive below. Centre the flash at
Y = 0, Z = 32.70 mm on End A outer face X = {-p['EndPosition']:.6f} before relief.
Flash panel 1.80 mm wide by 2.60 mm high. Corner returns 2.30 mm by 0.40 mm.
These are provisional model positions, not dimensions measured from a
works drawing. Far-end and opposite-side markings remain unassigned.

COLOUR AND TYPOGRAPHY
Orange {PALETTE['orange']}, olive {PALETTE['olive']}, pale stripe {PALETTE['cream']}.
These are illustrative RGB values, not BS/RAL paint specifications.
Indoor lighting, film reproduction and weathering prevent exact matching.
Nimbus Sans Bold ({Path(fontpath).name}) approximates period sans-serif
lettering. It is neither Rail Alphabet nor an exact trace of the paintwork.
SVG placement and wire guides retain editable Nimbus Sans text; another
viewer may substitute the font. All dimensions remain vector geometry.

APPLICATION AND ACCEPTANCE
Test paint, primer, transfer medium and varnish on a fully cured coupon.
Check that the stripe does not fill plank joints or mask hardware.
Painting, white printing, transfer fit and durability remain NOT RUN.
These vector sheets do not certify the printed wagon or any unreadable text.

REGENERATION
python3 source/make_plasmor_artwork.py
Requires fontTools and installed Nimbus Sans Bold. --font accepts a local
OpenType replacement. Replacing the font changes the artwork and must be
recorded. SVG output contains no linked image or remote dependency.
''')
    wire_rows=[
      ['W01','Stanchion lifting hoop',6,.35,'Centreline width 1.00; rise 0.875 from leg bottom',4,'0.45 nominal insertion','NOT RUN'],
      ['W02','End handhold',4,.35,'Leg centres 3.00; projection 0.50; insertion 0.40',6,'Retained donor inference','NOT RUN'],
      ['W03','Floor strap loop',int(p['FloorLoopQuantity']),p['AnchorWireDiameter'],f"Outer width {p['FloorLoopOuterWidth']:.2f}; centreline width {p['AnchorLoopSpacing']:.2f}; rise {p['AnchorLoopRise']:.2f}; insertion {p['AnchorInsertion']:.2f}",5,'8 provisional positions: 4 per side at X = (-1.5, -0.5, 0.5, 1.5) * DoorPitch; Y = +/-AnchorLoopY; nominal 3.35 mm centreline','NOT RUN'],
      ['W04','Air hose',2,.55,'Centreline radius 1.70; leg lengths 3.20/0.60',11,'Nominal centreline 9.1407; flexible black wire','NOT RUN'],
      ['W05','Air main',1,.55,f"Main centre run {p['FrameLength']-8:.6f}",150,'Inferred routing; form against removable chassis','NOT RUN']]
    fields=['ID','Part','Quantity','Wire_diameter_mm','Geometry_mm','Starting_blank_mm','Limit','Physical_status']
    csvwrite(art/'wire_cut_list.csv',fields,[dict(zip(fields,row)) for row in wire_rows])
    (art/'wire_template_record.json').write_text(json.dumps({'parameters':p,'sources':sources,
       'units':'model millimetres','scale_check_mm':50,'print_percent':100,'physical_bending':'NOT RUN',
       'physical_fit':'NOT RUN','corner_note':'Centreline schematic; use smooth bends and allow springback.',
       'wire_hole_clearance':'0.35 mm wire / 0.45 mm hole = 0.10 mm DIAMETRAL = 0.05 mm RADIAL; 0.55 mm hose / 0.65 mm socket and 0.25 mm floor wire / 0.35 mm hole use the same relief.',
       'floor_loop_positions':'X = (-1.5, -0.5, 0.5, 1.5) * DoorPitch; Y = +/-AnchorLoopY; 8 total. Crown centre Z = DeckHeight + AnchorLoopRise.',
       'floor_loop_envelope_mm':[p['FloorLoopOuterWidth'],p['AnchorWireDiameter'],p['AnchorLoopRise']+p['AnchorInsertion']+p['AnchorWireDiameter']/2],
       'floor_loop_provenance':'Provisional design-level layout, not drawing-confirmed. Sharp CAD elbows do not claim physically bent wire.'},indent=2)+'\n')
    hardware=[
      ['HW01','Alan Gibson 4013 OO disc-braked wheelsets',2,'12 mm wheel; 26 mm pinpoint axle; 2 mm axle','https://www.alangibsonworkshop.com/catalogue.pdf','Inherited catalogue candidate; measure tread, flange, B2B and axle tips','NOT RUN'],
      ['HW02','ScaleLink WPY54 brass bearings',4,'2.00 x 2.25 mm body; 3.15 x 0.25 mm flange','https://www.scalelink.co.uk/acatalog/Locomotive_Bogie___Tender__wagon___coach_wheels.html','Cup cone and actual tolerances unmeasured','NOT RUN'],
      ['HW03','Kadee 20 NEM coupling heads',2,'11.68 mm shoulder-to-pulling-face reference','https://www.kadee.com/media/documents/NEM-362.pdf','Candidate; full head envelope, retention, height and running unproved','NOT RUN'],
      ['HW04','M1.6 fasteners',10,'4 carrier + 4 deck + 2 coupling pivot; lengths/head styles to measure','Native retained interfaces','Do not infer screw length from nominal diameter','NOT RUN'],
      ['HW05','M1.6 coupling-pivot nuts',2,'Use measured low-profile heads/nuts compatible with access','Native retained interfaces','Check rotation and service access before deck installation','NOT RUN'],
      ['MAT01','Brass wire','100 mm allowance','0.35 mm hoops and handholds','artwork/wire_cut_list.csv','Measure actual diameter and springback','NOT RUN'],
      ['MAT02','Brass wire','50 mm allowance','0.25 mm provisional floor loops','artwork/wire_cut_list.csv','Do not glue in positions that obstruct deck or load withdrawal','NOT RUN'],
      ['MAT03','Brass wire/flexible hose','200 mm allowance','0.55 mm air main/hoses','artwork/wire_cut_list.csv','Hidden prototype routing unresolved','NOT RUN'],
      ['MAT04','Steel or brass ballast strip',1,'Fit retained 50 x 18 x 0.65 mm recess','Native chassis','Secure reversibly; weigh assembled wagon; no certified target mass','NOT RUN'],
      ['MAT05','Alpha Model Resin V1','As required','50 micron initial; 30 micron coupon comparison','https://formlabs.com/products/alpha-model-resin/?fl_pdp_static=true','Form Studio 1; actual resin lot, profile and cured fits unqualified','NOT RUN'],
      ['MAT06','Unfilled PLA','As required','Concealed functional parts; recovered 0.4 mm nozzle / 0.12 mm layer trial','Donor process records','Bambu X1C; 0.2 mm / 0.08 mm is alternative reference-pack profile, not assumed fitted','NOT RUN'],
      ['MAT07','Paint, primer, adhesive, transfer media, varnish','As required','Test chemical compatibility on cured coupons','Assembly process','Keep six inner posts, deck, carriers, couplings and loads serviceable','NOT RUN'],
      ['MAT08','Clear or white decal film','As required','Transparent sheet with white-print/opaque-base requirement','artwork/LIVERY_GUIDE.txt','No physical application or colour match performed','NOT RUN']]
    fields=['ID','Item','Quantity_or_allowance','Nominal_specification','Source','Limit','Physical_status']
    csvwrite(rep/'hardware_and_materials_plasmor.csv',fields,[dict(zip(fields,row)) for row in hardware])
    physical=[
      ['P01','Measure purchased running hardware','None','Tread/flange/B2B/axle tips, cup body/flange/cone, actual coupling envelope','Recorded dimensions replace nominal references'],
      ['P02','Prepare actual PreForm coupon jobs','P01','Form Studio 1/Alpha Model V1 profile, raft, supports, islands, drainage, cleaning and curing access','Saved preparation record and complete envelope inspection'],
      ['P03','Compare 50/30 micron fine-detail coupons','P02','Fasteners, thin sections, wire holes, grooves after wash, cure and primer','Select robust legible detail; record rejected sizes'],
      ['P04','Fit end-extension joints','P03','New keyed joints, slip fit, alignment, removal and paint allowance','Positive location with no forced assembly or cracking'],
      ['P05','Fit bearing seats/carriers and wheelsets','P01,P03','Cured bores, flange depth, cone span, end float, free rotation and retention','Free rolling with repeatable removal; no permanent bearing misalignment'],
      ['P06','Fit doors, stanchions and metal loops','P03','Socket fits, fragility, bend springback, plank detail and replacement access','Parts removable without damaging visible detail'],
      ['P07','Check rigid chassis and removable deck','P04,P05,P06','Ballast security, frame straightness, deck full removal path with prescribed disassembly','Deck lifts clear after inner-post removal; no trapped fasteners'],
      ['P08','Fit coupling cassettes','P01,P07','Height gauge, retention, pivot travel, head envelope and full withdrawal','Measured coupled height and unhindered servicing'],
      ['P09','Trial removable loads','P07','Locate on rigid deck; check lifted removal, body clearance, mass and deflection','Load removal does not use doors or fragile ends as handles'],
      ['P10','Trial static display support','P06,P09','Door replacement/rotation,stanchion pose, display jig stability','Stable display only; no claim of working miniature mechanism'],
      ['P11','Paint and apply transfers','P03,P06','Primer, colour trials, white-print resolution, scale check, setting solution, varnish','Readable artwork without filled joints; record photographic colour limits'],
      ['P12','Run 505/600/900/1200 mm curves','P08,P09','Empty and loaded, both directions, mixed stock, reverse curves, turnouts, crossovers','Record derailments, buffer locking, coupler forces and overhang'],
      ['P13','Check service and durability after trials','P10,P11,P12','Repeat wheelset, carrier, deck, load and coupling removal; inspect paint and resin','No damaged joints or lost alignment; revise any failed component'],
      ['P14','Reconcile historic evidence','Independent of printing','1989 floor/bolsters, exact pack data, opposite side, unreadable markings and extension attachment','Replace provisional modules when stronger evidence appears']]
    fields=['ID','Activity','Prerequisite','Record','Acceptance_basis','Status','Date','Result_or_revision']
    csvwrite(rep/'physical_validation_schedule.csv',fields,[dict(zip(fields,row+['NOT RUN','',''])) for row in physical])
    (rep/'PHYSICAL_VALIDATION_SCHEDULE.txt').write_text('BR PLASMOR OBA R01 / PHYSICAL VALIDATION\n\nAll activities in physical_validation_schedule.csv are NOT RUN. The schedule is a proposed sequence, not a record of completed trials. Fill Date and Result_or_revision after work. Digital geometry, supplier nominal dimensions and inherited OBA acceptance do not establish printed fit or running capability. Historic-evidence review P14 remains separate from manufacture.\n\nPrint coupons before full batches. Use the actual Form Studio 1/Alpha Model V1 PreForm profile; start at 50 micron and compare 30 micron coupons. No global shrinkage correction is assumed. Record measured cured dimensions, profile version, resin lot, orientation, supports, wash/dry/cure and ambient conditions. Rerun affected digital checks after changing interfaces.\n\nDo not permanently glue the six inner stanchions: the inherited service sequence removes them before lifting the deck. Protect bearings and coupling mounts from paint. Support block modules on the rigid removable deck, never the doors. The static display pose needs its own jig and has no proven miniature operating mechanism.\n')
    checks={}
    for name,_ in outputs:
        path=art/name;root=ET.parse(path).getroot()
        checks[name]={'parsed':True,'width':root.get('width'),'height':root.get('height'),
                      'external_images':len(root.findall('.//{'+SVG+'}image')),
                      'text_objects':len(root.findall('.//{'+SVG+'}text')),
                      'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
    checks['decal_paths_only']=checks[outputs[0][0]]['text_objects']==0
    checks['status']='XML and dimensional metadata checked; raster visual inspection recorded separately'
    (art/'artwork_checks.json').write_text(json.dumps(checks,indent=2)+'\n')
    print(json.dumps({'written':[str(art/x[0]) for x in outputs],'parameters_source':sources,'checks':checks},indent=2))

if __name__=='__main__':main()
