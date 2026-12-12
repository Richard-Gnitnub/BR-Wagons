#!/usr/bin/env python3
"""Rebuild VAA R01 livery PDF, vector SVG and evidence records.

Python 3; dependencies: reportlab, fonttools. The branding uses outlined
Nimbus Sans, with an explicit approximation label. No prototype photograph
is embedded or redistributed. Geometry is an explanatory paint diagram,
not a CAD export. Root-relative output paths keep the pack reproducible.
"""
from pathlib import Path
import argparse
import hashlib
import json
import math
import re
import xml.etree.ElementTree as ET
from reportlab.graphics.shapes import Drawing, Group, Rect, Line, String, Polygon, Circle, Path as RLPath
from reportlab.graphics import renderPDF, renderSVG
from reportlab.lib.colors import HexColor, Color, white
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont as RLTTFont
from fontTools.ttLib import TTFont
from fontTools.pens.reportLabPen import ReportLabPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.svgPathPen import SVGPathPen

ROOT = Path(__file__).resolve().parents[1]
MM = 72 / 25.4
PAGE_W, PAGE_H = 297., 210.
DOC_FONTS={
 'VAA Sans':Path('/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf'),
 'VAA Sans Bold':Path('/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf'),
}
for name,path in DOC_FONTS.items():
    if not path.exists():
        path=Path('/usr/share/fonts/truetype/dejavu/DejaVuSans'+('-Bold' if name.endswith('Bold') else '')+'.ttf')
        DOC_FONTS[name]=path
    pdfmetrics.registerFont(RLTTFont(name,str(path)))
C = {"ink": "#253336", "muted": "#566469", "red": "#ac403b",
     "grey": "#b5bdb9", "roof": "#c7cac6", "line": "#cbd3d2",
     "panel": "#f2f4f2", "open": "#a16b20", "paper": "#ffffff"}
P = {"Headstock":134.0026,"DoorSpan":128.1627,"BodyWidth":34.2,
     "Floor":15.6693,"DoorHeight":26.168,"RoofCrown":49.1601,
     "RoofRise":5.8,"RedGreyBoundary":34.38,"Scale":76.2}
P["DoorTop"] = P["Floor"] + P["DoorHeight"]
P["Eaves"] = P["RoofCrown"] - P["RoofRise"]
ART={
 'arrow':{'x_mm':.024*P['DoorSpan'],'top_z_mm':P['DoorTop']-1.83,'width_mm':8.0,'height_mm':3.0},
 'word':{'x_mm':.10*P['DoorSpan'],'top_z_mm':P['DoorTop']-2.62,'width_mm':20.0,'height_mm':2.62},
}
for item in ART.values():
    item['centred_x_mm']=-P['DoorSpan']/2+item['x_mm']
ARROW = [
 [203.1,289.5],[203.1,306.04],[154.68,306.04],[107.44,329.66],
 [203.11,329.66],[203.11,346.2],[107.44,346.2],[170.04,372.18],
 [127.52,372.18],[72.01,346.2],[23.59,346.2],[23.59,329.66],
 [72.01,329.66],[119.25,306.04],[23.58,306.04],[23.58,289.5],
 [119.25,289.5],[56.65,263.52],[99.17,263.52],[154.68,289.5]]
SOURCES = [
 {"id":"P01", "title":"Paul Bartlett: VAA 200116, Tees Yard, 25 September 1988", "url":"https://paulbartlett.zenfolio.com/brventilatedvaa/h8e52492#h8e52492", "access":"Original photo page unavailable; 150 x 83 pixel reproduction in LTSV actually inspected."},
 {"id":"P01-thumb", "title":"LTSV reproduction of P01", "url":"https://www.ltsv.com/rd/photos_other/P1031S.jpg", "context":"https://www.ltsv.com/rd/profile_detail.php?id=27", "redistribution":"No photograph included; observations and geometric trace only."},
 {"id":"D01", "title":"BR Vehicle Diagram Book 320 Part 4: VA001D, Issue 1, ex diagram 1/267", "url":"http://www.barrowmoremrg.co.uk/BRBDocuments/Book320part4Issue.pdf", "page":35, "purpose":"Principal dimensional calibration. Not a livery drawing."},
 {"id":"S01", "title":"LTSV diagrams and design codes", "url":"https://www.ltsv.com/w_ref_codes_design.php", "purpose":"200116 identity/design history; not a source of paint dimensions."},
]

def col(name): return HexColor(C.get(name,name))

def text(d,x,y,s,size=8.5,bold=False,colour="ink",anchor="start"):
    d.add(String(x*MM,(PAGE_H-y)*MM,s,fontName="VAA Sans Bold" if bold else "VAA Sans",fontSize=size,fillColor=col(colour),textAnchor=anchor))

def lines(d,x,y,items,size=8.4,leading=4.0,colour="muted",bold=False):
    for i,s in enumerate(items): text(d,x,y+i*leading,s,size,bold,colour)

def rect(d,x,y,w,h,fill=None,stroke=None,sw=.3):
    d.add(Rect(x*MM,(PAGE_H-y-h)*MM,w*MM,h*MM,fillColor=col(fill) if fill else None,strokeColor=col(stroke) if stroke else None,strokeWidth=sw*MM))

def line(d,x1,y1,x2,y2,colour="line",sw=.25,dash=None):
    obj=Line(x1*MM,(PAGE_H-y1)*MM,x2*MM,(PAGE_H-y2)*MM,strokeColor=col(colour),strokeWidth=sw*MM)
    if dash: obj.strokeDashArray=[v*MM for v in dash]
    d.add(obj)

def polygon(d,points,fill="ink",stroke=None,sw=.25):
    d.add(Polygon([v for x,y in points for v in (x*MM,(PAGE_H-y)*MM)],fillColor=col(fill) if fill else None,strokeColor=col(stroke) if stroke else None,strokeWidth=sw*MM))

def double_arrow(d,x,y,width,height=None,fill="#ffffff"):
    lowx=min(p[0] for p in ARROW);highx=max(p[0] for p in ARROW)
    lowy=min(p[1] for p in ARROW);highy=max(p[1] for p in ARROW)
    height=height if height is not None else width*(highy-lowy)/(highx-lowx)
    polygon(d,[(x+(px-lowx)/(highx-lowx)*width,y+(py-lowy)/(highy-lowy)*height) for px,py in ARROW],fill)
    return height

def word_outline(font_path):
    f=TTFont(font_path);gs=f.getGlyphSet();cmap=f.getBestCmap();advance=0
    pen=ReportLabPen(gs);bp=BoundsPen(gs)
    for ch in "Railfreight":
        glyph=cmap[ord(ch)]
        gs[glyph].draw(TransformPen(pen,(1,0,0,1,advance,0)))
        gs[glyph].draw(TransformPen(bp,(1,0,0,1,advance,0)))
        advance+=f["hmtx"][glyph][0]
    return pen.path,bp.bounds

def word(d,x,y,width,height,font_path,fill="#ffffff"):
    path,bounds=word_outline(font_path);x0,y0,x1,y1=bounds
    path.fillColor=col(fill);path.strokeColor=None
    g=Group(path);sx=width*MM/(x1-x0);sy=height*MM/(y1-y0)
    g.transform=(sx,0,0,sy,x*MM-x0*sx,(PAGE_H-y-height)*MM-y0*sy)
    d.add(g)

def dimension(d,x1,x2,y,label):
    line(d,x1,y,x2,y,"muted",.22)
    for x in [x1,x2]:line(d,x,y-1.5,x,y+1.5,"muted",.22)
    text(d,(x1+x2)/2,y-1.4,label,7.8,False,"muted","middle")

def draw_side(d,font_path):
    k=1.25; x=19.; base=120.
    xx=lambda u:x+u*k
    yy=lambda z:base-z*k
    body0=(P["Headstock"]-P["DoorSpan"])/2
    # Paint diagram; running gear and ribs are deliberately omitted.
    line(d,14,base,193,base,"muted",.35)
    rect(d,x,yy(P["Eaves"]),P["Headstock"]*k,(P["Eaves"]-P["Floor"])*k,"red","ink",.35)
    rect(d,xx(body0),yy(P["DoorTop"]),P["DoorSpan"]*k,P["DoorHeight"]*k,"red",None)
    rect(d,xx(body0),yy(P["RedGreyBoundary"]),P["DoorSpan"]*k,(P["RedGreyBoundary"]-P["Floor"])*k,"grey",None)
    rect(d,x,yy(P["RoofCrown"]),P["Headstock"]*k,P["RoofRise"]*k,"roof","ink",.25)
    # A narrow side eaves shadow is a diagram convention, not a measured seam.
    line(d,x,yy(P["Eaves"]),xx(P["Headstock"]),yy(P["Eaves"]),"ink",.65)
    line(d,xx(body0+P["DoorSpan"]/2),yy(P["DoorTop"]),xx(body0+P["DoorSpan"]/2),yy(P["Floor"]),"muted",.35)
    rect(d,x,yy(P["Floor"]),P["Headstock"]*k,2.6*k,"ink",None)
    axle_z=952/76.2/2
    for u in [(P["Headstock"]-6325/76.2)/2,(P["Headstock"]+6325/76.2)/2]:
        d.add(Circle(xx(u)*MM,(PAGE_H-yy(axle_z))*MM,axle_z*k*MM,fillColor=col("ink"),strokeColor=None))
    # Only the photographed side receives observed branding.
    a,t=ART['arrow'],ART['word']
    double_arrow(d,xx(body0+a['x_mm']),yy(a['top_z_mm']),a['width_mm']*k,a['height_mm']*k)
    word(d,xx(body0+t['x_mm']),yy(t['top_z_mm']),t['width_mm']*k,t['height_mm']*k,font_path)
    # Paint boundary and datum leaders use negative space beside the outline.
    line(d,xx(P["Headstock"]),yy(P["RedGreyBoundary"]),198,yy(P["RedGreyBoundary"]),"red",.3)
    text(d,199,yy(P["RedGreyBoundary"])+.8,"34.38",8.1,True,"red")
    text(d,199,yy(P["RedGreyBoundary"])+4.4,"mm above rail",6.8,False,"muted")
    dimension(d,xx(body0),xx(body0+P["DoorSpan"]),52.0,"128.163 mm nominal door span")
    # Datum x=0 applies at the left edge of the door span, not the buffer.
    line(d,xx(body0),yy(P["Floor"])+1,xx(body0),126,"muted",.2,[1,1])
    text(d,xx(body0),130,"x = 0",7.5,True,"muted","middle")
    text(d,104,127,"Diagram at 125% of OO model size; use stated dimensions.",7.1,False,"muted","middle")

def draw_end(d):
    k=1.25;cx=254.;base=120.;width=P["BodyWidth"]*k
    x0=cx-width/2; x1=cx+width/2
    yy=lambda z:base-z*k
    # Roof arc is a schematic curve that preserves the supplied crown/eaves.
    p=RLPath(fillColor=col("red"),strokeColor=col("ink"),strokeWidth=.3*MM)
    p.moveTo(x0*MM,(PAGE_H-yy(P["Floor"]))*MM)
    p.lineTo(x0*MM,(PAGE_H-yy(P["Eaves"]))*MM)
    control_z=P["RoofCrown"]+P["RoofRise"]/3
    p.curveTo((cx-width*.28)*MM,(PAGE_H-yy(control_z))*MM,(cx+width*.28)*MM,(PAGE_H-yy(control_z))*MM,x1*MM,(PAGE_H-yy(P["Eaves"]))*MM)
    p.lineTo(x1*MM,(PAGE_H-yy(P["Floor"]))*MM);p.closePath();d.add(p)
    # Observed colour only: fittings are not reconstructed on this paint sheet.
    text(d,cx,79,"RED END",8.1,True,"#ffffff","middle")
    text(d,cx,84,"visible end only",7.4,False,"#ffffff","middle")
    line(d,226,base,282,base,"muted",.35)
    text(d,cx,108,"Fittings omitted from this",7.4,False,"muted","middle")
    text(d,cx,112,"paint diagram.",7.4,False,"muted","middle")
    text(d,cx,127,"Far-end finish remains open.",7.1,False,"muted","middle")

def make_sheet(font_path):
    d=Drawing(PAGE_W*MM,PAGE_H*MM)
    rect(d,0,0,PAGE_W,PAGE_H,"paper")
    rect(d,12,11,2.4,19,"red")
    text(d,19,18,"VAA 200116",20,True)
    text(d,19,25,"Railfreight red and grey | livery placement",11.5)
    text(d,285,15,"BR 3D MODELS / R01",9,True,"red","end")
    text(d,285,21,"OO 1:76.2 | 25 September 1988",8.5,False,"muted","end")
    text(d,285,27,"Evidence-limited placement artwork",8,True,"open","end")
    line(d,12,33,285,33,"red",.6)
    text(d,12,40,"PHOTOGRAPHED SIDE",8.8,True)
    text(d,226,40,"VISIBLE END",8.8,True)
    draw_side(d,font_path);draw_end(d)
    # Dimensional placement table.
    x=[12,53,110,151,194]; top=138.; rh=8.8
    rect(d,x[0],top,x[-1]-x[0],rh,"ink")
    for i,label in enumerate(["Item","Placement / datum","Approximate size","Evidence status"]):text(d,x[i]+2,top+5.7,label,7.8,True,"#ffffff")
    rows=[
      ["BR double-arrow","x = 3.1 +/- 3.2; top z = 40.0","8 +/- 3 mm wide","Observed; outline adapted"],
      ["Railfreight wording","x = 12.8 +/- 3.2; top z = 39.2","20 +/- 4 mm wide","Observed; font approximate"],
      ["Red / grey division","z = 34.38 +/- 1.1 above rail","Across door face","Photographic estimate"],
      ["Number / TOPS / stencils","Positions and text OPEN","Omitted from artwork","Not legible in source"],
    ]
    for j,row in enumerate(rows):
        y=top+rh*(j+1)
        rect(d,x[0],y,x[-1]-x[0],rh,"panel" if j%2==0 else "paper")
        for i,s in enumerate(row):text(d,x[i]+2,y+5.4,s,7.15,False,"open" if j==3 else "ink")
        line(d,x[0],y+rh,x[-1],y+rh,"line",.2)
    text(d,201,143.5,"READ BEFORE PAINTING",8.5,True,"red")
    lines(d,201,149,[
        "Only one dated 150 x 83 px image was",
        "available. Bounds are estimates, not a",
        "works livery drawing or approved decal.",
        "",
        "Opposite-side lettering is NOT VERIFIED.",
        "No literal Speedlink wording is evidenced.",
        "Colours are illustrative; paint codes OPEN.",
        "Nimbus Sans substitutes for Rail Alphabet.",
    ],7.55,4.0)
    text(d,12,187,"Model mm: x from left door-span datum; z above rail. Wording height 2.62 +/- 1 mm; arrow height 3.0 +/- 1 mm. Exact renderer positions are in JSON.",7.1,False,"muted")
    line(d,12,191,285,191,"line",.3)
    text(d,12,196,"P01: Paul Bartlett, Tees Yard, 25 Sep 1988; inspected via LTSV thumbnail. Original: paulbartlett.zenfolio.com/brventilatedvaa/h8e52492",7.2)
    text(d,12,201,"D01: BR Book 320 Part 4, VA001D (ex 1/267), page 35. Trace, access limits and full source URLs accompany this sheet in JSON.",7.2,False,"muted")
    text(d,285,206,"VAA R01 / LIVERY / 1",6.8,True,"muted","end")
    return d

def write_svg(d,path,wmm=PAGE_W,hmm=PAGE_H):
    renderSVG.drawToFile(d,str(path))
    s=path.read_text()
    s=re.sub(r'<svg\b([^>]*)>',lambda m:re.sub(r'\b(width|height)="[^"]*"',lambda q:('width="%smm"'%wmm) if q.group(1)=='width' else ('height="%smm"'%hmm),m.group(0)),s,count=1)
    s=re.sub(r'viewBox="[^"]*"', 'viewBox="0 0 %.9f %.9f"'%(wmm*MM,hmm*MM),s,count=1)
    s=re.sub(r'(id="group" transform="scale\(1,-1\) translate\(0,)-[0-9.]+',lambda m:m.group(1)+str(-hmm*MM),s,count=1)
    # renderSVG rounds its text reflection translations; preserve the baselines.
    s=re.sub(r'(<text[^>]*\by="([0-9.]+)"[^>]*transform="translate\(0,)[0-9.]+',lambda m:m.group(1)+str(2*float(m.group(2))),s)
    s=s.replace('<title>...</title>','<title>'+path.stem.replace('_',' ')+'</title>')
    s=s.replace('<desc>...</desc>','<desc>VAA 200116 at Tees Yard, 25 September 1988. Provisional marking geometry; source and uncertainty records accompany this file. No opposite-side verification or approved decal claim.</desc>')
    # Outline explanatory labels as well as branding, so the SVG is portable
    # without a local font installation. The PDF retains searchable text.
    ET.register_namespace('', 'http://www.w3.org/2000/svg')
    root=ET.fromstring(s)
    for parent in root.iter():
        for old in list(parent):
            if old.tag.rsplit('}',1)[-1]!='text':continue
            styles=dict((a.strip(),b.strip()) for a,b in (v.split(':',1) for v in old.attrib.get('style','').split(';') if ':' in v))
            family=styles['font-family'];size=float(styles['font-size'].replace('px',''))
            f=TTFont(DOC_FONTS[family]);gs=f.getGlyphSet();cmap=f.getBestCmap();pen=SVGPathPen(gs);advance=0
            for ch in ''.join(old.itertext()):
                glyph=cmap[ord(ch)];gs[glyph].draw(TransformPen(pen,(1,0,0,1,advance,0)));advance+=f['hmtx'][glyph][0]
            scale=size/f['head'].unitsPerEm
            new=ET.Element('{http://www.w3.org/2000/svg}path',{'d':pen.getCommands(),'transform':'translate(%s,%s) scale(%.12f)'%(old.attrib['x'],old.attrib['y'],scale),'fill':styles.get('fill','#253336'),'stroke':'none'})
            parent.insert(list(parent).index(old),new);parent.remove(old)
    path.write_text('<?xml version="1.0" encoding="utf-8"?>\n'+ET.tostring(root,encoding='unicode'))

def make_trial_branding(font_path,output):
    # Transparent SVG, one set for the observed side only. No white backing.
    w,h=36.,9.;d=Drawing(w*MM,h*MM)
    # Helper functions use page coordinates; shift a small page section.
    g=Drawing(PAGE_W*MM,PAGE_H*MM)
    a,t=ART['arrow'],ART['word']
    double_arrow(g,1,1,a['width_mm'],a['height_mm'])
    word(g,1+t['x_mm']-a['x_mm'],1+a['top_z_mm']-t['top_z_mm'],t['width_mm'],t['height_mm'],font_path)
    grouped=Group(*g.contents);grouped.translate(0,(h-PAGE_H)*MM);d.add(grouped)
    write_svg(d,output,w,h)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--font',default='/usr/share/fonts/opentype/urw-base35/NimbusSans-Regular.otf');args=ap.parse_args()
    font=Path(args.font)
    if not font.exists():raise FileNotFoundError('Supply --font PATH to NimbusSans-Regular.otf (or record a replacement).')
    out=ROOT/'livery';out.mkdir(parents=True,exist_ok=True)
    d=make_sheet(font)
    renderPDF.drawToFile(d,str(out/'VAA_R01_Livery_Placement.pdf'))
    write_svg(d,out/'VAA_R01_Livery_Placement.svg')
    make_trial_branding(font,out/'VAA_R01_Observed_Side_Branding_TRIAL.svg')
    data={
      'title':'VAA R01 Railfreight livery placement', 'revision':'R01', 'date':'2026-11-25',
      'prototype':{'number':'200116','date':'1988-09-25','location':'Tees Yard'},
      'model_parameters_mm':P,'source_ids':SOURCES,
      'coordinate_system':{'x':'From left edge of nominal door span, looking at photographed side. Not wagon-centred x.','z':'Above rail'},
      'branding':[{'item':'BR double-arrow',**ART['arrow'],'x_uncertainty_mm':3.2,'top_z_uncertainty_mm':1.0,'width_uncertainty_mm':3,'height_uncertainty_mm':1.0,'height_status':'Approximate photographed bounding box. Inherited outline scaled to 8 x 3 mm; not an authenticated logo master.'},
                  {'item':'Railfreight',**ART['word'],'x_uncertainty_mm':3.2,'top_z_uncertainty_mm':1.0,'width_uncertainty_mm':4,'height_uncertainty_mm':1.0,'height_status':'Photographic estimate consistent with 0.10 of nominal door height; font and letter shapes remain approximate.'}],
      'paint':{'redgrey_boundary_z_mm':34.38,'uncertainty_mm':1.1,'selected_visible_end':'red','roof':'light/weathered grey','colours':'Illustrative RGB only; no authenticated paint codes.'},
      'artwork':{'font':font.name,'font_sha256':hashlib.sha256(font.read_bytes()).hexdigest(),'font_status':'Nimbus Sans approximation; not Rail Alphabet. Glyphs outlined in SVG/PDF.','arrow_source':'Normalised points reused from VCA R01/source/mesh_renderer.py; that source records VBB R02 BR_Double_Arrow.svg provenance. Only artwork geometry reused; no donor file modified.','no_prototype_photograph_embedded':True,'trial_svg':'One transparent white marking set, observed side only; NOT APPROVED for final decal production.','sheet_scale':'Explanatory views at125% of model size; SVG/PDF A4landscape297x210mm. Use stated measurements.'},
      'open_or_omitted':['opposite-side marking positions','far-end colours and lettering','number panel and TOPS placement','maintenance stencils','paint specifications','exact Rail Alphabet font and letter spacing'],
      'not_evidenced':'Literal Speedlink lettering',
      'checks':{'pdf_generated':'PASS','svg_generated':'PASS','visual_pdf_review':'See livery_verification.json generated after rendering','print_colour_or_decal_test':'NOT RUN'},
    }
    (out/'livery_record.json').write_text(json.dumps(data,indent=2))
    trace={
      'method':'Four-corner planar homography of selected photograph thumbnail; no new source detail created by enlargement.',
      'source_pixels':[150,83],'source_quad':[[27.5,18],[140.5,27.5],[140.5,50.5],[28,56]],
      'normalised_coordinates':'x0left x1right; y0upper door face y1floor. Side plane only.',
      'calibration_note':'Nominal9766mm internal length at1:76.2 approximates traced span. Endposts and aperture differences remain within deliberately broad uncertainty.',
      'features':{'door_joint_x':[.52,.03],'handle_centres_x':[.11,.26,.40],'handle_x_uncertainty':.025,'handle_y':[.65,.07],'redgrey_y':[.285,.04],'arrow_bbox':[[.024,.07],[.087,.186]],'word_bbox':[[.10,.10],[.259,.20]],'bbox_fraction_uncertainty':.025},
      'scope':'No fixing counts, opposite side, unseen end, unreadable stencil wording or brake routing were extracted.',
      'source_urls':SOURCES,
    }
    (out/'photographic_trace_livery.json').write_text(json.dumps(trace,indent=2))
    print(json.dumps({'outputs':[str(p) for p in sorted(out.iterdir()) if p.is_file()]}))

if __name__=='__main__':main()
