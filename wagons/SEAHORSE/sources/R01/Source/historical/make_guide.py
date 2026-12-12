#!/usr/bin/env python3
"""Publish the model's illustrated guide from its verified final artefacts."""
from pathlib import Path
import json,html,math
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor,Color,white
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph,Table,TableStyle
from reportlab.lib.styles import ParagraphStyle
from PIL import Image,ImageDraw,ImageFont
R=Path(__file__).resolve().parent
NAME='Seahorse_DC112040_R01'
FONT='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
BOLD='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
pdfmetrics.registerFont(TTFont('DVS',FONT));pdfmetrics.registerFont(TTFont('DVS-Bold',BOLD))
W,H=A4;M=38;CW=W-2*M
INK=HexColor('#18303C');MUTED=HexColor('#52646E');ACC=HexColor('#B79C4E');PALE=HexColor('#EDF2F3')
c=canvas.Canvas(str(R/(NAME+'_Guide.pdf')),pagesize=A4)
c.setTitle('Seahorse DC112040 R01 - Construction, editing and verification')
c.setAuthor('BR 3D Models')
style=ParagraphStyle('body',fontName='DVS',fontSize=9.3,leading=13.4,textColor=INK,spaceAfter=0)
small=ParagraphStyle('small',parent=style,fontSize=8,leading=11.3)
tablebody=ParagraphStyle('table',parent=style,fontSize=8.2,leading=11.3)
PAGE=0
def para(text,x,y,w=CW,sty=style):
    p=Paragraph(text,sty);_,h=p.wrap(w,1000)
    if y-h<42:raise RuntimeError(f'Page {PAGE} text overflow: {text[:65]}')
    p.drawOn(c,x,y-h);return y-h
def line(y):c.setStrokeColor(HexColor('#CBD6DA'));c.setLineWidth(.6);c.line(M,y,W-M,y)
def start(title,sub=''):
    global PAGE
    if PAGE:c.showPage()
    PAGE+=1
    c.setFillColor(INK);c.setFont('DVS-Bold',8.5);c.drawString(M,H-31,'BR 3D MODELS  /  SEAHORSE  /  R01')
    c.setFillColor(MUTED);c.setFont('DVS',8);c.drawRightString(W-M,H-31,'24 NOVEMBER 2026')
    line(H-40)
    c.setFillColor(INK);c.setFont('DVS-Bold',22);c.drawString(M,H-73,title)
    if sub:para(sub,M,H-84,CW,small)
    c.setFont('DVS',7.4);c.setFillColor(MUTED);c.drawString(M,25,'OO 1:76.2  |  Model dimensions in millimetres')
    c.drawRightString(W-M,25,f'{PAGE} / 7')
    return H-112
def heading(text,y):
    c.setFillColor(INK);c.setFont('DVS-Bold',11);c.drawString(M,y,text);return y-12
def pic(path,x,y,w,h):
    im=Image.open(path);iw,ih=im.size
    scale=min(w/iw,h/ih);dw,dh=iw*scale,ih*scale
    c.drawImage(str(path),x+(w-dw)/2,y-dh,width=dw,height=dh,mask='auto')
    return y-dh
def table(rows,widths,y,header=True):
    data=[[Paragraph(html.escape(str(cell)).replace('\n','<br/>'),tablebody) for cell in row] for row in rows]
    t=Table(data,colWidths=widths,hAlign='LEFT')
    commands=[('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),7),('RIGHTPADDING',(0,0),(-1,-1),7),('TOPPADDING',(0,0),(-1,-1),5),('BOTTOMPADDING',(0,0),(-1,-1),5),('LINEBELOW',(0,0),(-1,0),.6,INK),('ROWBACKGROUNDS',(0,1),(-1,-1),[white,PALE])]
    if header:commands += [('BACKGROUND',(0,0),(-1,0),HexColor('#DCE6E9'))]
    t.setStyle(TableStyle(commands));_,ht=t.wrap(CW,1000)
    if y-ht<42:raise RuntimeError(f'Page {PAGE} table overflow {y-ht}')
    t.drawOn(c,M,y-ht);return y-ht

def trace_figure(y):
    """Original vector trace, typeset at its actual PDF size."""
    scale=CW/160.0;cx=W/2;z0=y-155
    xx=lambda v:cx+v*scale
    zz=lambda v:z0+v*scale
    c.setFont('DVS-Bold',9.2);c.setFillColor(INK)
    c.drawString(M,y-12,'TEN INTERMEDIATE POSTS / ELEVEN BAYS')
    c.setFont('DVS',8.5);c.setFillColor(MUTED)
    c.drawString(M,y-28,'Photographic reconstruction; post stations estimated to +/-1.5 mm.')
    c.setStrokeColor(HexColor('#385B6B'));c.setLineWidth(.65)
    c.setFillColor(HexColor('#D6DFE2'));c.rect(xx(-68.49),zz(11.5),136.98*scale,4.9*scale,fill=1,stroke=1)
    c.setFillColor(HexColor('#E4ECEF'))
    c.rect(xx(-68.49),zz(16.43),136.98*scale,(23.534-16.43)*scale,fill=1,stroke=1)
    for x in [-68.49,68.49]:c.rect(xx(x-.45),zz(10.6),.9*scale,(28.911-10.6)*scale,fill=1,stroke=1)
    for x in [-60.1,-47.4,-31.7,-17.0,-3.6,10.1,22.6,36.,49.6,61.1]:
        c.setFillColor(HexColor('#BDD0D9'));c.rect(xx(x-.5),zz(14.93),scale,(23.534-14.93)*scale,fill=1,stroke=1)
    c.setDash(3,2)
    for x in [-41.4698,41.4698]:c.circle(xx(x),zz(6),6*scale,fill=0,stroke=1)
    c.setDash();c.line(M,zz(0),W-M,zz(0))
    c.setFillColor(INK);c.setFont('DVS',9)
    c.drawString(M,y-186,'End top 28.91 mm  |  Fixed-side top 23.53 +/-0.8 mm  |  Floor 17.03 mm')
    c.setFont('DVS',8.5);c.setFillColor(MUTED)
    c.drawString(M,y-203,'Wheel and underframe outlines provide schematic context; this is not a works drawing.')
    return y-215

def layout_figure(y):
    """True 3MF bounding-box placements with legible PDF-sized annotations."""
    data=json.loads((R/'mesh_and_3mf_verification.json').read_text())['three_mf']['layout']
    sc=1.88;x0=M;bot=y-247
    c.setFillColor(HexColor('#F7F9F9'));c.setStrokeColor(HexColor('#8AA0AC'));c.setLineWidth(.6)
    c.rect(x0,bot,200*sc,125*sc,fill=1,stroke=1)
    palette={'Frame':'#294651','Body panels':'#B4CFD8','Running gear':'#758E9A','Fittings':'#C9B26C'}
    def group(n):
        if n=='MainFrame':return 'Frame'
        if n.startswith(('FixedSide','BodyEnd','SmoothFloor')):return 'Body panels'
        if n.startswith(('Solebar','FixedCarrier','RockingCarrier')) or 'BearingHolder' in n:return 'Running gear'
        return 'Fittings'
    for n,p in data.items():
        c.setFillColor(HexColor(palette[group(n)]));c.setStrokeColor(HexColor('#45616C'))
        c.rect(x0+p['x']*sc,bot+p['y']*sc,p['width']*sc,p['depth']*sc,fill=1,stroke=1)
        if n in ['MainFrame','SmoothFloorInsert']:
            c.setFont('DVS-Bold',9);c.setFillColor(white if n=='MainFrame' else INK)
            c.drawCentredString(x0+(p['x']+p['width']/2)*sc,bot+(p['y']+p['depth']/2)*sc-3,'MAIN FRAME' if n=='MainFrame' else 'REMOVABLE FLOOR')
    c.setFillColor(MUTED);c.setFont('DVS',8.5);c.drawCentredString(x0+100*sc,bot-15,'200 x 125 mm build-area outline')
    lx=M+397;ly=y-26
    c.setFillColor(INK);c.setFont('DVS-Bold',10);c.drawString(lx,ly,'23 parts')
    c.setFont('DVS',8.5);c.setFillColor(MUTED);c.drawString(lx,ly-17,'Bounding rectangles')
    for i,(name,col) in enumerate(palette.items()):
        yy=ly-49-i*30;c.setFillColor(HexColor(col));c.rect(lx,yy-2,10,10,fill=1,stroke=0)
        c.setFont('DVS',8.5);c.setFillColor(INK);c.drawString(lx+16,yy,name)
    c.setFillColor(MUTED);c.setFont('DVS',8.5)
    c.drawString(lx,ly-187,'Inventory layout')
    c.drawString(lx,ly-202,'No supports or tilt')
    return y-270

# 1. Delivered result and scale anchors.
y=start('Seahorse DC112040','Fine-detail native FreeCAD model on the accepted OCA underframe.')
y=pic(R/'renders/render_isometric.png',M,y,CW,310)-7
y=para('Digital render of the delivered meshes. Neutral colours aid geometry inspection; the principal view shows the inferred opposite side.',M,y,CW,small)-16
y=para('R01 replaces the OCA drop sides with low fixed sides, ten external ribs per side and a plain lift-out floor. It retains the accepted high ends, suspension, bearing holders and fixed/rocking running-gear arrangement. Hydraulic buffers, handbrake lever/guide assemblies, dummy drawhooks and a central reservoir envelope complete this revision\'s added fittings.',M,y)-17
rows=[['Datum','Model mm','Basis'],['Wheelbase','82.940','BR OC001A / retained T05'],['Length over buffer heads','150.787','BR OC001A endpoints'],['Body maximum width','33.727','Retained OCA body envelope'],['High-end top above rail','28.911','Retained original high ends'],['Fixed-side top above rail','23.534','Photographic estimate, +/-0.8'],['Finished floor above rail','17.034','Corrected 1298 mm OCA datum']]
y=table(rows,[206,85,CW-291],y)-15
para('<b>Delivery status:</b> native construction and mesh checks passed within the recorded scope. PreForm supports/slicing, curing, physical fit and running remain untested. The complete concealed prototype brake system is not reproduced.',M,y,CW,small)

# 2. Prototype evidence and photographic reconstruction.
y=start('How the shape was established','The construction method comes from R01. The wagon geometry comes from this prototype\'s evidence.')
y=trace_figure(y)-14
y=heading('Evidence used',y)
y=table([['Source','Role and limit'],['BR OC001A, Issue 1 [D1]','Wheelbase, headstocks, original high ends, floor and buffer datums. It is an OCA schematic; it does not dimension the Seahorse low sides.'],['Paul Bartlett [P1]','Seahorse album description and credited DC112042 thumbnail, Hoo Junction, 1 October 1989. Class configuration and caption only; full-size image access was unavailable.'],['Martyn Read [P2]','DC112040 at Bristol East, 24 July 2007: overall image and three close-ups used for the detailed side/end interpretation.'],['Cambrian C16 [K1]','Independent corroboration of conversion form, side-post count and handbrake interpretation. Kit information is not a full-size dimensional survey.']],[129,CW-129],y)-16
y=para('The ten post stations are individually editable. Their estimated longitudinal uncertainty is +/-1.5 mm. Rib widths, rail sections, small fittings and the 6.5 mm side height are photographic estimates. The white side fitting is a <b>handbrake lever/guide</b>. It is not modelled as an access ladder.',M,y)-10
para('The plain floor, opposite-side arrangement and reservoir detail remain declared inferences. Detailed Seahorse drawings are listed in published references, but their actual pages were not obtained. No claim is made that those drawings do not exist.',M,y,CW,small)

# 3. Physical parts and assembly.
y=start('Parts and assembly','23 physical print components. Purchased wheelsets and hardware appear only as reference envelopes.')
y=pic(R/'renders/render_exploded.png',M,y,CW,280)-6
y=para('Body-exploded view: the sides, high ends, fittings and lift-out floor separate from the retained running gear. The raised floor partly obscures the far side.',M,y,CW,small)-14
y=table([['Component group','Qty','Assembly purpose'],['Main frame; fixed and rocking carriers','3','Retained functional structure and axle support'],['Spring/axlebox bearing holders','4','Retained bought-bearing and fastening interfaces'],['Solebars and high ends','4','Accepted visible frame, horns and original end geometry'],['Fixed sides and smooth floor','3','New Seahorse body; leave the floor removable'],['Hydraulic buffers','4','Static printed appearance parts with locating pins'],['Handbrake assemblies; dummy drawhooks','4','Non-working fittings; use metal drawgear for train loads'],['Air reservoir assembly','1','Inferred visible envelope and concealed mounting straps']],[235,35,CW-270],y)-15
y=heading('Suggested assembly sequence',y)
y=para('1. Assemble the accepted frame, axle carriers, bought bearings, wheelsets and rocker pin using the retained fasteners. Check free movement.<br/>2. Fit the solebars and high ends. Dry-fit the fixed sides on the recessed deck, checking the fine rib tails clear the solebar edges.<br/>3. Fit the buffers, handbrake assemblies and reservoir. Add suitable bought metal operational drawgear.<br/>4. Place the smooth floor last. Leave it loose so the fixing heads remain accessible.',M,y)

# 4. Editing and interfaces.
y=start('Editing the native model','Edit the yellow Seahorse spreadsheet cells and recompute. Ordinary edits need no external builder or Python proxy.')
y=table([['Control','Baseline / useful range','Expected effect'],['LowSideHeight','6.5 mm / 5.8-7.2','Moves both low-side tops. Original high ends stay fixed.'],['SideWall','0.50 mm / 0.45-0.65','Thickens inward. Floor width follows; outside envelope stays fixed.'],['Rib01X ... Rib10X','Ten listed stations / +/-1.5 mm','Moves each rib independently along the body.'],['RibFaceWidth','1.0 mm / 0.8-1.2','Changes visible rib face width.'],['SideEndGap','0.15 mm at EACH end','Changes side-to-end assembly allowance.'],['FloorEdgeGap','0.10 mm at EACH edge','Changes removable floor clearance; total width allowance is 0.20 mm.'],['FloorThickness','0.60 mm nominal','Underside remains on the deck. Increasing it raises the floor; recheck the datum before changing.'],['ExplodeBody / ExplodeFloor','24 / 38 mm','Moves presentation links only. Part geometry and fits remain unchanged.']],[124,151,CW-275],y)-18
y=heading('Controls and views',y)
y=para('The <b>Parameters</b> sheet retains the original OCA controls, including some historical door fields that no longer control a Seahorse side. The <b>Seahorse</b> sheet controls this conversion. Component Definitions contain the native history; AssembledView and ExplodedView use the same sources. Toggle the two arrangement groups to change view. The separate exploded FCStd opens in the alternate arrangement and contains the same complete native definitions.',M,y)-15
y=heading('Interface definitions',y)
y=para('The side skins are 0.50 mm, the retained end skins 0.60 mm and the floor 0.60 mm at baseline. Buffer pins are 0.80 mm in retained 1.00 mm pilot holes: <b>0.20 mm diametral clearance</b>. The buffer base seats against the retained end apron; its concealed length is shortened to keep the diagram\'s head-front position. Very fine rib-tail clearance and painted joints still need a physical trial.',M,y)-12
para('The native master was tested in FreeCAD 1.0.0, Python 3.13.5 and OCCT 7.8.1. The final document has 210 fully constrained sketches and no frozen geometry or custom Python geometry proxies. Reopening in your installed FreeCAD 1.1.4 has not been tested here.',M,y,CW,small)

# 5. Manufacturing.
y=start('Manufacturing for Form Studio 1','Separate detailed resin parts from the retained functional components as your material choice requires.')
y=layout_figure(y)-10
y=para('Actual 3MF bounding-rectangle placements: all 23 parts, millimetre units, at least 3 mm separation. The full mesh layout and part legend are supplied separately.',M,y,CW,small)-15
y=table([['Item','Recorded starting point'],['Printer envelope [F1]','200 x 125 x 235 mm. All individual parts fit.'],['Fine-detail material/profile [F2]','Proposed Alpha Model at 50 micrometre layers; use the actual available validated material profile.'],['Body manufacturing allowances','0.50 mm side skins; 0.60 mm floor/end skins; 0.22 mm short rib-face flanges; 0.38 mm handbrake stock.'],['Mesh export','0.005 mm absolute linear deflection; 2 degrees angular; Relative=False.'],['Functional parts','Main frame and axle carriers remain separate, retaining the option to use FDM.'],['Print preparation','Choose orientations/supports in PreForm. Protect visible faces and retain access for support removal.']],[151,CW-151],y)-16
y=para('The tightly packed 3MF is an inventory layout, not a ready-to-print supported plate. Tilting and supports can require a different arrangement or separate jobs. Check thin rib tails, the perforated handbrake guide, floor flatness and buffer-pin fits before printing a batch. The large thin floor needs particular care during support removal and curing.',M,y)-11
para('Bought-part basis carried forward: two nominal 12 mm disc wheelsets on 26 mm pinpoint axles; four matched bearings; eight M1.6 x 5 countersunk screws and nuts for holders/solebars; two M2 x 6 countersunk fixed-carrier screws; one 2 mm rocker pin, nominally 22 mm long. Measure actual bearing and hardware fits. Prototype wheels are 952 mm (12.493 mm at scale); the 12 mm model wheels remain an accepted running-gear adaptation.',M,y,CW,small)

# 6. Verification and open checks.
y=start('Verification and remaining limits','PASS means the stated digital check ran. It does not stand for a physical printing or running result.')
y=table([['Check','Result and scope'],['Native geometry','PASS - 23 valid single solids; no native errors; 210/210 sketches fully constrained.'],['Accepted work','PASS - all 11 retained physical components geometrically unchanged.'],['Linked views','PASS - 88 source/arrangement link checks.'],['Representative edits','PASS - side height +0.5 mm; wall +0.1 mm; body/floor explosion +6 mm. Expected geometry and clearances measured; all changes restored.'],['New-part clashes','PASS - 450 candidate pairs screened, 31 exact Boolean checks; no positive-volume interference with retained parts or bought envelopes.'],['Thickness coverage','PASS - 11 selected skin/end/floor samples. This is not a global minimum-wall analysis.'],['Saved file reopen','PASS - restored native copy reopened and recomputed. Saved views checked separately.'],['STL / 3MF','PASS - 23 closed, oriented, single-component STLs; 449,596 triangles. 3MF strict readback: 23 valid resources, no warnings.'],['STEP / saved display','PASS - 23 STEP solids matched. Colours, visibility, 0.01% / 2-degree display and saved cameras verified.'],['Visual review','PASS for the declared reconstruction scope; six actual mesh renders inspected.'],['PreForm and physical trial','NOT RUN - supports, layer previews, cure distortion, fits, running and curve negotiation.'],['FreeCAD OpenGL view','NOT RUN - saved camera/properties checked; visual geometry review uses the delivered mesh renders.']],[137,CW-137],y)-17
y=heading('Consequential limitations',y)
y=para('The underside retains a practical structural deck and removable running mechanism. It is not a scale copy of the prototype\'s open underframe. Full air/disc-brake calipers, actuators, rods and pipework are not reproduced. Printed buffers and drawhooks are static appearance parts; operational coupling links and hoses are separate finishing work.',M,y)-10
para('The floor finish, unseen opposite-side detail and small fitting dimensions remain inferred. Low-side height is approximately +/-0.8 mm and rib stations +/-1.5 mm. Display colours do not certify paint shades, numbering, graffiti or weathering. The named verification files record these boundaries independently of the CAD and exports.',M,y,CW,small)

# 7. File map, reproducibility and source links.
y=start('Files, reproduction and references','The native FCStd is the editable master. Exchange geometry and meshes serve different purposes.')
y=table([['File / folder','Use'],[NAME+'.FCStd','Editable model with both linked arrangements.'],[NAME+'_Exploded.FCStd','Complete native companion opening body-exploded.'],[NAME+'.step','Interchange geometry; native feature history is not retained.'],[NAME+'_Parts.3mf and STL/','Geometry-only manufacturing representations; no supports/settings.'],['Parameters_Seahorse.csv','Named values, spreadsheet cells, meanings and useful ranges.'],['evidence/ and verification records','Source-linked trace, retained-baseline audit and actual checks.'],['build_seahorse.py and source/','Rebuild conversion from the supplied native OCA source.'],['renders/ and render_seahorse.py','Six exact-mesh views plus a separate mesh presentation Blender file.']],[235,CW-235],y)-16
y=heading('Reproduce',y)
y=para('Keep the folder intact. Run build_seahorse.py with a Python runtime that can import FreeCAD, Part, Sketcher and MeshPart, or execute it with runpy from the FreeCAD Python console. The tested Linux invocation is <b>/usr/bin/python3 build_seahorse.py</b>. Then run finish_views.py in FreeCAD GUI (offscreen Qt was used here), export_3mf_and_check_meshes.py for the 3MF/audit, and render_seahorse.py with Blender. Use a copy when rebuilding to preserve the delivered checkpoint. Ordinary native editing does not require these scripts.',M,y)-15
y=heading('Sources',y)
refs=[
 ('D1','BR OC001A Issue 1, Lot 4014; physical PDF page 9, Barrowmore copy.', 'http://www.barrowmoremrg.co.uk/BRBDocuments/Book_320pt3_Issue.pdf'),
 ('P1','Paul Bartlett - Seahorse album; DC112042 credited thumbnail via LTSV.', 'https://paulbartlett.zenfolio.com/seahorse'),
 ('P2','Martyn Read / ukrailwaypics - DC112040, Bristol East, 24 July 2007.', 'https://ukrailwaypics.smugmug.com/UKRailRollingstock/Z-Tops-codes/ZCA/ZCA-Seahorse'),
 ('K1','Cambrian C16 manufacturer page and instructions.', 'https://www.cambrianmodelrail.co.uk/store/C16-BR-SEAHORSE-ZCA-BALLAST-WAGON-p93611838'),
 ('F1','Formlabs - largest printable part / Form Studio 1 build envelope.', 'https://formlabs.com/support/What-is-the-largest-part-I-can-print-on-a-Formlabs-printer/'),
 ('F2','Formlabs - Form Studio 1 and Alpha Model material information.', 'https://formlabs.com/3d-printers/form-studio-1/')]
for key,desc,url in refs:
    y=para(f'<b>[{key}]</b> {html.escape(desc)} <link href="{html.escape(url,quote=True)}" color="#20566F">Open source</link>',M,y,CW,small)-7
para('Full photo URLs and evidence limits appear in Prototype_Evidence.txt. The R01 standard and the accepted OCA source provenance remain included. No standalone photographer images are redistributed in this pack.',M,y,CW,small)
if PAGE!=7:raise RuntimeError(PAGE)
c.save()

# A labelled preview made from the actual exported CAD geometry.
im=Image.new('RGB',(1800,1320),'#F6F8F8');d=ImageDraw.Draw(im)
ft=lambda size,bold=False:ImageFont.truetype(BOLD if bold else FONT,size)
d.text((64,38),'SEAHORSE  /  DC112040',font=ft(48,True),fill='#18303C')
d.text((66,103),'R01  |  OO 1:76.2  |  Native FreeCAD + fine-detail resin parts',font=ft(23),fill='#52646E')
hero=Image.open(R/'renders/render_isometric.png').convert('RGB');hero.thumbnail((1690,1014))
im.paste(hero,((1800-hero.width)//2,158))
y=1195
for x,t,v in [(70,'OVER BUFFERS','150.787 mm'),(500,'WHEELBASE','82.940 mm'),(930,'PRINT COMPONENTS','23'),(1360,'SIDE HEIGHT','6.5 mm (estimated)')]:
    d.text((x,y),t,font=ft(18,True),fill='#52646E');d.text((x,y+32),v,font=ft(25,True),fill='#18303C')
d.text((70,1290),'Digital geometry preview. Supports, resin fits and physical running remain untested.',font=ft(16),fill='#52646E')
im.save(R/(NAME+'_Preview.png'))
print('GUIDE_AND_PREVIEW_WRITTEN')
