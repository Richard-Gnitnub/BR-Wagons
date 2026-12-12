#!/usr/bin/env python3
"""Build the illustrated Bass guide from the delivered evidence and results."""
from pathlib import Path
import json, math
from xml.sax.saxutils import escape
from reportlab.pdfgen import canvas
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak, Flowable, KeepTogether
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from PIL import Image as PILImage
ROOT=Path(__file__).resolve().parent
for n,f in [('DVS','NimbusSans-Regular'),('DVS-Bold','NimbusSans-Bold')]:
    face=pdfmetrics.EmbeddedType1Face('/usr/share/fonts/type1/urw-base35/'+f+'.afm','/usr/share/fonts/X11/Type1/'+f+'.pfb')
    pdfmetrics.registerTypeFace(face);pdfmetrics.registerFont(pdfmetrics.Font(n,face.name,'WinAnsiEncoding'))
pdfmetrics.registerFontFamily('DVS',normal='DVS',bold='DVS-Bold',italic='DVS',boldItalic='DVS-Bold')
BLUE=colors.HexColor('#143348');RED=colors.HexColor('#C3312F');GREY=colors.HexColor('#51616B');PALE=colors.HexColor('#EDF1F3');YELLOW=colors.HexColor('#F0C72B')
styles=getSampleStyleSheet()
styles.add(ParagraphStyle(name='TitleB',fontName='DVS-Bold',fontSize=28,leading=32,textColor=BLUE,spaceAfter=10))
styles.add(ParagraphStyle(name='SubB',fontName='DVS',fontSize=12,leading=16,textColor=GREY,spaceAfter=12))
styles.add(ParagraphStyle(name='HeadB',fontName='DVS-Bold',fontSize=17,leading=21,textColor=BLUE,spaceAfter=10))
styles.add(ParagraphStyle(name='MiniB',fontName='DVS-Bold',fontSize=10,leading=14,textColor=BLUE,spaceBefore=9,spaceAfter=5))
styles.add(ParagraphStyle(name='TextB',fontName='DVS',fontSize=9.5,leading=13.5,textColor=BLUE,spaceAfter=7))
styles.add(ParagraphStyle(name='SmallB',fontName='DVS',fontSize=7.5,leading=10.5,textColor=GREY,spaceAfter=5))
styles.add(ParagraphStyle(name='CellB',fontName='DVS',fontSize=8.5,leading=11.5,textColor=BLUE))
styles.add(ParagraphStyle(name='CellHeadB',fontName='DVS-Bold',fontSize=8.5,leading=11.5,textColor=colors.white))
W,H=210*mm,297*mm;CW=174*mm
story=[]
def p(t,style='TextB'):return Paragraph(t,styles[style])
def add(t,style='TextB'):story.append(p(t,style))
def table(rows,widths=None,header=True):
    data=[[p(escape(str(x)),'CellHeadB' if header and i==0 else 'CellB') for x in row] for i,row in enumerate(rows)]
    t=Table(data,colWidths=widths or [CW/len(rows[0])]*len(rows[0]),hAlign='LEFT',repeatRows=1 if header else 0)
    ts=[('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),7),('RIGHTPADDING',(0,0),(-1,-1),7),('TOPPADDING',(0,0),(-1,-1),5),('BOTTOMPADDING',(0,0),(-1,-1),5),('LINEBELOW',(0,-1),(-1,-1),.5,colors.HexColor('#BFCBD1'))]
    if header:ts += [('BACKGROUND',(0,0),(-1,0),BLUE)]
    for i in range(1 if header else 0,len(rows)):
        if i%2==1:ts.append(('BACKGROUND',(0,i),(-1,i),PALE))
    t.setStyle(TableStyle(ts));story.append(t);story.append(Spacer(1,7));return t
def picture(rel,width=CW,maxheight=None):
    path=ROOT/rel
    im=PILImage.open(path);h=width*im.height/im.width
    if maxheight and h>maxheight:width*=maxheight/h;h=maxheight
    img=Image(str(path),width=width,height=h);img.hAlign='CENTER';story.append(img);story.append(Spacer(1,5))
def new(title):story.append(PageBreak());add(title,'HeadB')
def footer(c,doc):
    c.saveState();c.setFillColor(RED);c.rect(18*mm,H-16*mm,12*mm,1.4*mm,fill=1,stroke=0)
    c.setFont('DVS-Bold',7.4);c.setFillColor(BLUE);c.drawString(33*mm,H-15.1*mm,'BR 3D MODELS  /  BASS DC112006  /  R02')
    c.setStrokeColor(colors.HexColor('#CAD2D7'));c.line(18*mm,16*mm,192*mm,16*mm)
    c.setFont('DVS',7);c.setFillColor(GREY);c.drawString(18*mm,11*mm,'24 November 2026  |  Digital design and verification record')
    c.drawRightString(192*mm,11*mm,str(doc.page));c.restoreState()
manifest=json.loads((ROOT/'build_manifest.json').read_text())
vr=json.loads((ROOT/'verification_native_independent.json').read_text())
mesh=json.loads((ROOT/'mesh_and_3mf_verification.json').read_text())
views=json.loads((ROOT/'export_view_verification.json').read_text())
tri=sum(x['triangles'] for x in manifest['parts']);pc=len(manifest['parts']);links=2*(pc+len(manifest['reference_parts']))
# Page 1
add('Bass','TitleB');add('DC112006 at Mossend\n<br/>OO 1:76.2 | Resin detail model | Revision R02','SubB')
picture('renders/render_isometric.png',maxheight=88*mm)
add('The OCA-derived departmental wagon, with its original steel drop-door body and a photograph-led set of fittings. R02 corrects the doors, lower post receivers and handbrakes following a fresh photographic review. The functional underframe remains intact. The removable floor is 0.80 mm narrower so it clears the reinforced walls during lifting. The editable master contains both assembled and exploded arrangements.','TextB')
table([['Delivered model','Result'],['Physical print components',str(pc)+' separate parts; four additional optional wire references'],['Native construction','Standard FreeCAD sketches/features and '+str(links)+' shared component links'],['Main body dimensions','150.79 mm over buffer heads; 33.73 mm body width; 28.91 mm body top above rail'],['Intended visible-part process','Form Studio 1 / Alpha Model Resin V1; 50 or 30 micrometre trial profile']],[59*mm,115*mm])
add('<b>Release status:</b> native geometry, behaviour and export checks are recorded in this guide. Resin support preparation, physical printing, cured fit and running are not yet qualified. The pack contains geometry files, not a ready-to-send printer job.','TextB')
add('The opening image renders the exported geometry. Paint colours are illustrative; no smoothing, bevels or subdivision have been added to the mesh.','SmallB')
# Corrective review page: facts and uncertainty are carried separately.
new('Why the side needed correction')
add('The user questioned the R01 side detail. A fresh comparison confirmed underlying geometry errors. The earlier visual review accepted the broad body arrangement too readily; native validity and preservation did not establish accurate prototype detail. R01 remains archived. This R02 record supersedes its detailed-side judgement.')
table([['Feature','R01 problem','R02 correction'],['Door ribs','Only 0.386 mm outward projection; square upper tips','0.786 mm projection, open channels and shaped upper ends'],['Top rails','Filled rectangular section','Folded section within the retained outer envelope'],['Door hinges','Flat square tails','Shaped straps and visible rounded eyes/pins'],['Post feet','Plain thin lower blade','Visible receiver/clamp relief on retained post roots'],['Catches and chains','Flat circular links; weak anchors','Elongated supported relief with distinct pin/anchor detail'],['Handbrake','Extra bars and approximately 40 mm free tail','Two lower bars, separate upper grip and short rounded-pivot crank'],['Floor access','Inward walls would trap the original-width insert','Floor narrowed 0.80 mm; complete vertical removal path checked']],[32*mm,67*mm,75*mm])
add('<b>The U-chain position was broadly right.</b> RAIB Figure 4 confirms a chain from each corner securing pin to an anchor at the edge rib on the door face. R02 retains that arrangement. It corrects the relief and attachments rather than moving the chain to the central post. [R1]')
add('<b>Separate exterior geometry from print thickness.</b> The drawing allows 0.886 mm per side between its nominal inner-door plane and maximum width. R01 consumed 0.500 mm of that allowance with outward print thickness. R02 uses an estimated 0.100 mm exterior sheet allowance and places most reinforcement inward, leaving 0.786 mm for ribs. The local rebate retains the seat datum. The insert is narrowed 0.80 mm to 30.955 mm so it can lift straight through the 31.155 mm upper opening, retaining 0.10 mm clearance to the walls and existing post notches.')
add('<b>Evidence strength.</b> Open rib form, hinge/pivot character, chain topology, two lower brake bars and a short crank are visible in the photographs. Sheet gauge, hinge/pin diameters, small relief stock and exact crank contour are model estimates. A 0.100 mm sheet allowance is not a claim that the wagon used 7.62 mm steel. P3 is later OCA-family evidence, not proof of every Bass-period fitting. [P1; P3; R1]')
add('The reconstructed side is a non-working representation. The short crank includes a visible round boss, but its inboard pivot shaft/support and operating linkage are omitted; it does not represent a complete pivot mechanism. Opposite-side brake handedness remains inferred. The existing running gear and screws remain model engineering provisions.','SmallB')
# Page 2
new('Prototype and dimensional basis')
add('The selected condition is <b>ZDA Bass DC112006 at Mossend</b>, photographed by Tom Smith and hosted with permission by Martyn Read. The capture date is unknown. The photograph shows grey sheets and ends, yellow top rails and axlebox caps, a dark underframe, and white handbrake guard/grips. [P1]')
add('The original OCA arrangement has three steel drop doors and two intermediate removable posts on each side. The accepted OCA body is therefore the correct starting point for this Bass. The owning heritage railway account supports the family construction and departmental transfer. [H1]')
table([['Datum and endpoints','Prototype mm','OO model mm'],['Wheelbase, axle centres','6,320','82.940'],['Length over headstocks','10,450','137.139'],['Length over hydraulic buffer heads','11,490','150.787'],['Inside length, end inner faces','10,438','136.982'],['Maximum body width','2,570','33.727'],['Prototype inner door plane / nominal datum','2,435','31.955'],['Finished floor above rail','1,298','17.034'],['Body top above rail','2,203','28.911'],['Buffer centres above rail','1,060','13.911'],['Buffer centre spacing','1,714','22.493'],['Hydraulic buffer head diameter','457','5.997']],[97*mm,36*mm,41*mm])
add('<b>Resin wall allowance:</b> the upper interior width is 31.155 mm after inward reinforcement. The nominal inner-door datum remains 31.955 mm at the rebated seat; the removable floor is 30.955 mm wide. This 0.800 mm total loss of upper interior width is an explicit manufacturing adaptation, not a change to the prototype drawing.','SmallB')
add('These are BR OC001A family dimensions carried from the retained T03/T04 datum record and corrected T05 drawing audit. The 457 mm buffer head comes from the earlier datum table. They are not new measurements from the Mossend photograph. The 1,298 mm floor height retains the earlier correction; the old 1,288 mm transcription has not been reintroduced. [D1]')
add('<b>Coordinates:</b> X runs along the wagon, Y across it, and Z upwards. The origin is at the wagon centre at rail level. End A is negative X; the photographed side is negative Y. The added handbrake reaches 17.25 mm from the centreline, giving a 34.50 mm overall fitting envelope.','TextB')
add('The model retains established OO running geometry. Finescale here describes the detail and manufacturing intent; no EM/P4 conversion is implied.','SmallB')
# Page 3
new('Photographic reconstruction')
picture('evidence/Bass_DC112006_Photo_Geometry.png',maxheight=127*mm)
add('Four known body/end/post stations anchor an approximate projective fit. Its largest anchor residual is 2.13 image pixels. Because those anchors come from the existing design, the fit supports relative fitting positions; it does not independently verify the drawing dimensions. [P1; analytical JSON]')
table([['Photo-derived feature','Adopted model value','Limit'],['Near-side white brake guard','X +8.7 mm; Z 4.9 to 14.9 mm','Approximately +/-1.2 mm'],['Grip assembly','Two lower bars and separate upper grip','Shape confirmed; dimensions estimated'],['Short pivoted crank','Pivot about X -3.0, Z9.6 mm','Approximately +/-1.5 mm; small sections estimated'],['Hose drape','Downwards and inwards from air cock','Exact path/diameter unmeasured'],['Far-side and opposite-end fittings','Mirrored/diagonal arrangement','Explicit modelling inference']],[56*mm,70*mm,48*mm])
add('<b>Requested source access:</b> Paul Bartlett\'s OCA/OTA/Bass/Seahorse gallery description was read. Individual photographs could not be retrieved, so no geometry is claimed as traced from unseen Bartlett images. The new fitting work uses the inspected Tom Smith and Martyn Read photographs. [B1; P1-P5]')
add('Photographer images are not reproduced in the pack. Original analytical linework, landmark coordinates and the source links allow the study to be reviewed.','SmallB')
# Page 4
new('Editing the native model')
add('Open <b>Bass_ZDA_R02.FCStd</b>. Edit the yellow values in <b>Bass</b> for the new fittings or <b>Parameters</b> for the OCA controls and revised side detail, then recompute. The native file contains the geometry history; neither external builder code nor a custom Python geometry proxy is needed for ordinary edits.')
table([['Control','Baseline / tested use','Effect'],['Parameters.DoorWallThickness','0.50 mm; tested at 0.55 mm','Wall thickens inward; exterior stays fixed; floor width follows for clearance'],['Parameters.BodySheetAllowance','0.10 mm; estimated exterior sheet allowance','Sets external skin/rib depth independently of the print wall'],['Parameters.FloorEdgeClearance','0.10 mm per edge; tested at 0.15 mm','Floor becomes 0.10 mm shorter and narrower'],['Bass.BufferHeadDiameter','5.997 mm; tested +0.30 mm','All four buffer heads and both arrangements follow'],['Bass.HandbrakeX / Low / Height','8.7 /4.9 /10.0 mm','Local photograph-led position and guard size'],['Bass.HandbrakePivotOffsetX / Z','-11.7 /+4.7 mm from guard','Short crank pivot and rounded boss; locally tested'],['Bass.ExplodeBody','24 mm; tested +6 mm','Exploded presentation moves; source geometry stays fixed'],['Bass.ExplodeFloor','38 mm','Presentation offset for lift-out floor']],[62*mm,53*mm,59*mm])
picture('renders/render_detail.png',maxheight=70*mm)
add('The corrected side has deeper open ribs, shaped tips, folded rail sections, hinge pivots and revised brake geometry. Elongated chain relief remains connected to the skin; it is not a working chain.','SmallB')
add('Useful local edit ranges: door skin 0.50-0.55 mm and floor edge gap 0.10-0.15 mm are exercised in validation. Buffer head diameter was tested through a +0.30 mm change. Other controls remain editable but have no broad-range qualification. Use the retained source before trying a different wagon variant.')
add('The master has shared definitions and two linked views. The separate exploded FCStd is an opening-view copy, not an external live link to the master. Make design changes in the master, then refresh exports and the companion.','SmallB')
# Page 5
new('Parts and assembly')
picture('renders/render_exploded.png',maxheight=97*mm)
table([['Component group','Count','Assembly purpose'],['Retained underframe and running gear','9','Deck/frame, cassettes, four holders, two sideframes'],['Body and lift-out floor','13','Six doors, four posts, two end/headstock modules, one floor'],['Buffers and dummy drawhooks','6','Static separate appearance parts'],['Handbrakes and pneumatic fittings','6','Two brakes, reservoir, distributor, two hoses'],['Optional end wire references','4','Display/bending reference only; excluded from STL/STEP']],[83*mm,20*mm,71*mm])
add('<b>Assembly order.</b> Fit the existing bearings/holders and cassettes, followed by the removable sideframes and integrated end/headstock parts. Dry-fit the six door leaves and four posts. Add the buffer, brake and pneumatic modules, then place the timber floor loosely over the fasteners.')
add('<b>Access matters.</b> Lift out the floor before undoing the recessed deck screws. Remove the sideframes before extracting the axle cassettes. The floor has 0.10 mm clearance through the upper wall opening and at each post notch; it must not be glued over the access screws.')
add('The buffer locating pins are 0.80 mm in the retained 1.00 mm pilots: 0.20 mm diametral clearance. New fittings use concealed glue faces; adhesive behaviour and cured fits remain untested. The 0.08 mm door seams are static assembly gaps, not working hinge clearances.')
add('Hardware_and_Fit_Notes.txt lists wheelsets, bearings, eight M1.6 x 5 and two M2 x 6 countersunk screws, their nuts and the 2 x 22 mm rocker pin. Use bought metal couplings for operating loads. Printed drawhooks and buffers are appearance parts. The retained future fixing provisions do not establish a new NEM interface or a minimum running radius.','SmallB')
# Page 6
new('Resin preparation and local detail limits')
add('Formlabs lists a <b>200 x 125 x 235 mm</b> Form Studio 1 build volume and <b>30 /50 micrometre</b> Alpha Model Resin V1 profiles. Individual components fit that nominal envelope. These are manufacturer capabilities, not evidence that this wagon has printed successfully. [F1-F2]')
layout='Bass_Parts_Layout.png'
if not (ROOT/layout).exists():layout='Bass_Parts_Layout_01.png'
picture(layout,maxheight=72*mm)
add('Geometry-only packing overview. The supplied 3MF files include no supports, resin settings or shrinkage compensation. Reorient and support the parts in PreForm.','SmallB')
table([['Local feature','Model section','Preparation implication'],['Door skin /end sheet','0.50 /0.60 mm','Door wall reinforced inward; floor resized for removal'],['Long timber insert','0.60 mm; 0.48 mm below grooves','Check flatness after wash/cure'],['Door hinge tails','About 0.18 mm','Fragile inherited detail; support/removal trial needed'],['Lower post / receiver wing','0.214 /0.184 mm','Retains the narrow outside-solebar clearance'],['Chain relief','0.12 mm supported oval-link borders','Relief reproduction depends on resin and paint'],['Handbrake stock /hose','0.38 /0.65 mm','Exposed parts; wire replacement remains possible']],[60*mm,48*mm,66*mm])
add('Keep fine supports away from outer door sheets, yellow rail faces, axlebox covers and buffer heads. Trial the smaller fittings at the chosen profile before committing the long panels. Broad wall thicknesses have not been reduced simply because resin can reproduce smaller features.')
add('The functional chassis and two cassettes retain an FDM option. Parts combining springs with bearing/screw interfaces need a material decision based on actual fit and handling. No Bambu or Formlabs production job is included. PreForm slicing and layer review remain NOT RUN.','SmallB')
# Page 7
new('Verification and release limits')
np=sum(c['status']=='PASS' for c in vr['checks']);nf=sum(c['status']=='FAIL' for c in vr['checks'])
add('The native model was checked using <b>FreeCAD 1.0.0 /Python 3.13.5 /OCCT 7.8.1</b>. Blender 4.3.2 renders the actual exported mesh files. The 20 original native behaviour checks use an initial R02 snapshot. Separate hinge and floor corrections, final continuity, focused side, hinge-parameter and floor-access records connect that evidence to the delivered master. No earlier test is silently relabelled as a test of later bytes.')
table([['Check','Outcome and scope'],['R01 geometry preserved','21 of 34 print parts unchanged; six doors, four posts, two brakes and floor intentionally revised'],['Native solids',str(pc)+' valid single-solid manufactured components'],['Native editing and links',str(np)+' initial behaviour checks passed; final corrected geometry/links/reopen and hinge edit separately verified'],['Changed-side mating checks','535 pairs considered; 44 exact intersections; no positive-volume clash'],['Focused side sections','Wall/rebate, rail cavity, open ribs, hinge connections and receiver clearances checked'],['Floor removal','Complete footprint swept above body; minimum 0.10 mm to doors/posts/ends'],['Reopening','Restored work copy saved, closed, reopened and recomputed'],['STL readback',f'{pc} individual parts; {tri:,} triangles; connectivity, winding, bounds and volume checked'],['STEP readback','34 physical solids matched geometrically; source history remains in FCStd'],['3MF readback','Every geometry plate read back; all manufactured parts present once'],['Saved FreeCAD presentation','Colours, per-face paint, visibility, camera and tessellation persisted'],['Visual review','New side/detail renders compared with P1/P3 and RAIB Figure 4; evidence limits retained'],['Slicing /physical trials','NOT RUN: PreForm supports/layers, printing, cure, fit and running']],[64*mm,110*mm])
add('The exported STL files were read back and checked as meshes. Exact-degenerate cleanup and bounded top-rail seam correction are recorded separately in stl_rounding_cleanup.json and stl_boundary_seam_cleanup.json. The three tiny enclosed hinge-clearance voids in the first R02 build were removed by correcting the native non-working joint, not by deleting mesh surfaces. No external hinge dimensions changed.','SmallB')
add('<b>Export resolution.</b> Unchanged inherited parts use 0.01 mm absolute linear deflection and 5 degrees. Revised doors, posts and floor, plus Bass fittings, use 0.005 mm and 2 degrees. Relative meshing is disabled. FreeCAD display uses 0.01% deviation and 2 degrees. These settings are targets, not an independently measured global surface-error bound.')
add('<b>Remaining uncertainty.</b> The photograph does not establish hidden brake-disc count/position, exact plumbing, buffer make/stroke or the full opposite-side arrangement. The inboard shaft/support behind the visible crank boss is omitted. The model includes bounded reservoir/distributor appearance envelopes. Its underside retains the functional chassis plate and model running hardware; no full prototype brake rig or turnover-bolster system is asserted. Interior paint is illustrative. Optional end-wire positions and the taller fitting\'s identification remain uncertain.')
add('Wall checking samples selected skin/floor sections; it is not a global minimum-thickness survey. No triangle self-intersection test or FreeCAD OpenGL visual session is claimed. Saved GUI properties and independent mesh renders provide separate evidence. Native face colours approximate the paint line on spanning faces; render shaders place it at the exact model height.','SmallB')
# Page 8
new('Paint, lettering and optional wire details')
add('Use grey for the steel sheets and ribs, yellow for the top rails and circular axlebox caps, dark paint for the chassis, buffers and body fittings below the finished-floor line, and white for the photographed handbrake guard/grips. The native display and renders provide colour positions; no exact historical paint shade is asserted. [P1]')
add('Clear lettering in the photograph includes <b>ZDA</b>, <b>DC112006</b>, <b>31T</b> and <b>tare 14,450 kg</b>. Two restriction stencils read TO WORK /BETWEEN /PERTH CARLISLE /[03128] [09181] /ONLY. The two numeric location codes need confirmation before final transfer artwork. The renders show the unlettered paint stage. Lettering is a paint/transfer task; it is not raised in the print geometry.')
class WirePattern(Flowable):
    def __init__(self):Flowable.__init__(self);self.width=CW;self.height=62*mm
    def draw(self):
        c=self.canv;c.setFillColor(PALE);c.roundRect(0,0,self.width,self.height,5,fill=1,stroke=0)
        c.setFillColor(BLUE);c.setFont('DVS-Bold',9);c.drawString(10, self.height-17,'OPTIONAL END-A FITTINGS - 1:1 PILOT CENTRE PATTERN')
        cx,base=54*mm,16*mm
        c.setStrokeColor(BLUE);c.setLineWidth(.5)
        # End outline is actual model scale; front view Y positive to left.
        c.rect(cx-16.8635*mm,base,33.7270*mm,18.3108*mm,stroke=1,fill=0)
        for y,z in [(0.5,19.2),(3.5,19.2),(8.4,17.4),(8.4,20.8)]:
            x=cx-y*mm;zz=base+(z-10.6)*mm
            c.line(x-1.2,zz,x+1.2,zz);c.line(x,zz-1.2,x,zz+1.2);c.circle(x,zz,.35*mm/2,stroke=1,fill=0)
        c.setFont('DVS',7.5);c.drawString(96*mm,38*mm,'Horizontal pitch: 3.0 mm')
        c.drawString(96*mm,32*mm,'Vertical pitch: 3.4 mm')
        c.drawString(96*mm,26*mm,'Wire: 0.30 mm; stand-off: 0.45 mm')
        c.drawString(96*mm,20*mm,'Suggested hand-drilled pilot: 0.35 mm')
        c.drawString(12,6*mm,'Print at 100%. Verify the 20 mm scale bar before marking any part.')
        x=132*mm;yy=11*mm;c.line(x,yy,x+20*mm,yy);c.line(x,yy-2,x,yy+2);c.line(x+20*mm,yy-2,x+20*mm,yy+2);c.drawString(x+5*mm,yy+4,'20 mm')
story.append(WirePattern());story.append(Spacer(1,8))
add('Horizontal centres are Y +0.5/+3.5 mm at Z19.2 mm. The vertical centres are Y+8.4 mm at Z17.4/20.8 mm. Allow approximately +/-1 mm photographic uncertainty. The taller white fitting may include a tab and is not conclusively identified as a U-shaped grab. End B is an inferred repeat. The accepted ends remain uncut; compare and dry-fit before drilling.','SmallB')
add('Primary references','MiniB')
refs=[
('D1','BR OC001A Issue 1 /Lot 4014; retained T03/T04 datums and corrected T05 audit/crops.','http://www.barrowmoremrg.co.uk/BRBDocuments/Book320Part03Dugdale01_Issue.pdf'),
('P1','Tom Smith: ZDA DC112006, Mossend, date unknown; via Martyn Read.','https://ukrailwaypics.smugmug.com/UKRailRollingstock/O/OCA-dropside-open-wagon/i-2h8rHzj'),
('P2-P5','Martyn Read: OCA-family detail and interior views; P3 OCA112052b provides close side-detail evidence.','https://ukrailwaypics.smugmug.com/UKRailRollingstock/O/OCA-dropside-open-wagon'),
('H1','Didcot Railway Centre: OCA construction and transfer to ZDA Bass.','https://didcotrailwaycentre.org.uk/article.php/687/no-112306-oca-open-wagon'),
('B1','Paul Bartlett: OCA, OTA, Bass and Seahorse gallery; individual image access limited.','https://paulbartlett.zenfolio.com/oca'),
('R1','RAIB Bulletin 05/2009, Figure 4: corner spigot, pin and U-shaped retaining chain.','https://assets.publishing.service.gov.uk/media/5a747a6b40f0b646cbc40217/090320_B052009_Maidenhead.pdf'),
('F1','Formlabs: nominal Form Studio 1 build volume.','https://formlabs.com/uk/support/What-is-the-largest-part-I-can-print-on-a-Formlabs-printer/'),
('F2','Formlabs: Alpha Model Resin V1 supported 30/50 micrometre layers.','https://formlabs.com/support/Choosing-the-Right-Material/')]
for key,title,url in refs:add(f'<b>[{key}]</b> {escape(title)} <a href="{escape(url)}" color="#244F70">Open source</a>.','SmallB')
add('Photographer imagery is not redistributed. Original analytical linework and private-use source provenance accompany the model. Read README.txt and the JSON verification records for reproduction commands and exact scope.','SmallB')
add('Report design: Corporate Modern Image-inspired working palette; Nimbus Sans Regular/Bold embedded. Rail Alphabet was unavailable. No Double Arrow asset was used. Source text and evidence notes remain editable in make_guide.py; the separate review text records substantive corrections.','SmallB')
doc=SimpleDocTemplate(str(ROOT/'Bass_ZDA_R02_Guide.pdf'),pagesize=(W,H),leftMargin=18*mm,rightMargin=18*mm,topMargin=23*mm,bottomMargin=22*mm,title='Bass DC112006 R02 - construction and verification guide',author='BR 3D Models')
doc.build(story,onFirstPage=footer,onLaterPages=footer)
print(ROOT/'Bass_ZDA_R02_Guide.pdf')
