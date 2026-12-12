#!/usr/bin/env python3
"""Create measured vector wire-forming templates; no raster tracing is used."""
from pathlib import Path
import csv, json, math
from reportlab.pdfgen import canvas
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import EmbeddedType1Face, Font

ROOT=Path(__file__).resolve().parents[1]

def main():
    out=ROOT/'artwork';out.mkdir(exist_ok=True)
    for weight in ('Regular','Bold'):
        face=EmbeddedType1Face('/usr/share/fonts/type1/urw-base35/NimbusSans-'+weight+'.afm',
                              '/usr/share/fonts/X11/Type1/NimbusSans-'+weight+'.pfb')
        pdfmetrics.registerTypeFace(face);pdfmetrics.registerFont(Font('Wire'+weight,face.name,'WinAnsiEncoding'))
    pdf=out/'BR_OBA_R01_Wire_Templates_1to1.pdf'
    c=canvas.Canvas(str(pdf),pagesize=(210*mm,297*mm));c.setTitle('BR OBA R01 | wire forming templates')
    svg=['<svg xmlns="http://www.w3.org/2000/svg" width="210mm" height="297mm" viewBox="0 0 210 297">',
         '<rect width="210" height="297" fill="white"/>']
    def text(x,y,s,size=9,bold=False):
        c.setFont('WireBold' if bold else 'WireRegular',size);c.setFillColorRGB(.10,.12,.14)
        c.drawString(x*mm,(297-y)*mm,s)
        import html
        svg.append(f'<text x="{x}" y="{y}" font-family="Nimbus Sans,Arial,sans-serif" font-size="{size*.352778:.4f}" font-weight="{"bold" if bold else "normal"}" fill="#1a1f24">{html.escape(s)}</text>')
    def line(points,width=.12,color='#333333'):
        import reportlab.lib.colors as colors
        c.setStrokeColor(colors.HexColor(color));c.setLineWidth(width*mm)
        p=c.beginPath();p.moveTo(points[0][0]*mm,(297-points[0][1])*mm)
        for x,y in points[1:]:p.lineTo(x*mm,(297-y)*mm)
        c.drawPath(p)
        svg.append('<polyline points="'+' '.join(f'{x:.5f},{y:.5f}' for x,y in points)+f'" fill="none" stroke="{color}" stroke-width="{width}"/>')
    def shape(points,x,y,scale=1):line([(x+a*scale,y+b*scale) for a,b in points],.12 if scale==1 else .2)
    line([(16,16),(194,16)],1.6,'#003b63')
    text(16,28,'BR OBA R01',20,True);text(16,37,'Wire-forming templates | OO 1:76.2',12,True)
    text(16,45,'Print at 100%. Disable fit-to-page. Dimensions refer to wire centrelines.',9)
    line([(16,55),(66,55)],.22)
    for x in (16,66):line([(x,53),(x,57)],.22)
    text(72,56,'Calibration: exactly 50.00 mm',9,True)
    text(16,69,'1  Stanchion lifting loops',11,True)
    text(16,76,'Six pieces; nominal brass wire diameter 0.35 mm.',9)
    loop=[(-.5,0),(-.5,-.875),(.5,-.875),(.5,0)]
    for x in range(24,85,12):shape(loop,x,87)
    text(16,97,'1:1 templates. Leg centres 1.00 mm; leg bottom to crossbar 0.875 mm.',8.5)
    shape(loop,148,94,10);text(125,100,'10x inspection sketch',8)
    text(16,105,'Start with 4 mm wire. Form gently, trial-fit, then trim; retain 0.45 mm insertion.',8.5)
    text(16,119,'2  End handholds',11,True)
    text(16,126,'Four pieces; nominal brass wire diameter 0.35 mm.',9)
    grab=[(-.4,0),(.5,0),(.5,3),(-.4,3)]
    for x in (24,40,56,72):shape(grab,x,135)
    shape(grab,145,132,5);text(129,154,'5x inspection sketch',8)
    text(16,146,'1:1 templates. Leg centres 3.00 mm; projection 0.50 mm; insertion 0.40 mm.',8.5)
    text(16,154,'Start with 6 mm wire and trim after bending. Confirm the end panel bores first.',8.5)
    text(16,169,'3  Air hoses',11,True)
    text(16,176,'Two pieces; nominal black flexible wire diameter 0.55 mm.',9)
    hose=[(0,0),(0,3.2)]+[(1.7-1.7*math.cos(math.pi*i/40),3.2+1.7*math.sin(math.pi*i/40)) for i in range(1,41)]+[(3.4,2.6)]
    for x in (24,48):shape(hose,x,185)
    shape(hose,138,181,3);text(133,201,'3x inspection sketch',8)
    text(16,201,'1:1 templates. Centreline U radius 1.70 mm; first leg 3.20 mm; return 0.60 mm.',8.5)
    text(16,209,'Developed nominal centreline 9.14 mm. Cut 11 mm, form, trial-fit and trim.',8.5)
    text(16,224,'4  Underfloor air main',11,True)
    text(16,231,'One nominal 0.55 mm wire main; use the native Wire_Air_Main as a routing jig.',9)
    text(16,238,'The main is 129.139 mm between its first end bends. End routing is inferred.',8.5)
    text(16,245,'Cut about 150 mm and form against the removable chassis before trimming.',8.5)
    text(16,258,'Fit and evidence',10,True)
    text(16,265,'0.35 mm wire bores: 0.45 mm diameter, giving 0.10 mm DIAMETRAL clearance.',8.5)
    text(16,272,'0.55 mm cock sockets: 0.65 mm diameter, giving 0.10 mm DIAMETRAL clearance.',8.5)
    text(16,279,'Bend radii, springback, coating thickness, fit and durability: physical tests NOT RUN.',8.5)
    text(16,288,'Right-angle native loop elbows are schematic; use smooth real bends and trim to fit.',8)
    c.save();svg.append('</svg>');(out/'BR_OBA_R01_Wire_Templates_1to1.svg').write_text('\n'.join(svg)+'\n')
    rows=[['Lifting loop',6,.35,'1.00 mm leg centres;0.875 mm height from leg bottom',4,'Measure after forming;0.45 mm nominal insertion'],
          ['End handhold',4,.35,'3.00 mm leg centres;0.50 mm projection;0.40 mm insertion',6,'Smooth bends; trim after fit'],
          ['Air hose',2,.55,'1.70 mm centreline radius;3.20/0.60 mm legs',11,'Flexible black wire;9.1407 mm nominal centreline'],
          ['Underfloor air main',1,.55,'129.1391 mm centre run;inferred end routing',150,'Fit to native routing model and trim; do not claim original pipe plan']]
    with (out/'wire_cut_list.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['Part','Quantity','Nominal_wire_diameter_mm','Geometry','Starting_blank_mm','Qualification']);w.writerows(rows)
    (out/'wire_template_record.json').write_text(json.dumps({'units':'millimetres','print_scale':'100 percent','centreline_templates':True,
        'calibration_mm':50,'sources':'Actual native component definitions in source/details.py; small geometry is inferred or adjusted for manufacture.',
        'physical_fit':'NOT RUN','physical_bending':'NOT RUN','text_fonts':'Embedded Nimbus Sans in PDF; Nimbus Sans with local sans-serif fallback in SVG. Diagram scale is defined by page units.'},indent=2)+'\n')
    print(pdf)

if __name__=='__main__':main()
