"""Create the illustrated VCA guide, parts list and printable livery sheet.

Requires Python 3, ReportLab, Pillow, PyMuPDF and pypdf. The guide reads the
delivered model manifest and verification records; it does not invent passes.
"""
from pathlib import Path
import csv, json, hashlib, shutil, subprocess
from xml.sax.saxutils import escape
from PIL import Image as PILImage
import fitz
from reportlab.pdfgen import canvas
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle, PageBreak, KeepTogether
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'reports';OUT.mkdir(exist_ok=True)
FONT=Path('/usr/share/fonts/truetype/dejavu')
for n,f in [('BRText','DejaVuSans.ttf'),('BRBold','DejaVuSans-Bold.ttf')]:
    pdfmetrics.registerFont(TTFont(n,str(FONT/f)))
pdfmetrics.registerFontFamily('BRText',normal='BRText',bold='BRBold',italic='BRText',boldItalic='BRBold')
RED=colors.HexColor('#a63e30');INK=colors.HexColor('#263034');MUTED=colors.HexColor('#566064');PALE=colors.HexColor('#f0f1ef')
S=getSampleStyleSheet()
S.add(ParagraphStyle(name='TitleBR',fontName='BRBold',fontSize=23,leading=27,textColor=INK,spaceAfter=10))
S.add(ParagraphStyle(name='HeadingBR',fontName='BRBold',fontSize=15,leading=18,textColor=INK,spaceAfter=8))
S.add(ParagraphStyle(name='SubBR',fontName='BRBold',fontSize=10,leading=13,textColor=RED,spaceBefore=7,spaceAfter=4))
S.add(ParagraphStyle(name='BodyBR',fontName='BRText',fontSize=8.7,leading=12.4,textColor=INK,spaceAfter=6))
S.add(ParagraphStyle(name='SmallBR',fontName='BRText',fontSize=7.2,leading=9.8,textColor=MUTED,spaceAfter=4))
S.add(ParagraphStyle(name='CellBR',fontName='BRText',fontSize=7.7,leading=10.4,textColor=INK,spaceAfter=0))
S.add(ParagraphStyle(name='HeaderBR',fontName='BRBold',fontSize=7.7,leading=10.4,textColor=colors.white,spaceAfter=0))


def load(name,default=None):
    p=ROOT/name
    return json.loads(p.read_text()) if p.exists() else default


def p(text,style='BodyBR'):
    return Paragraph(text,S[style])


def table(rows,widths,header=True):
    data=[[p(escape(str(c)).replace('\n','<br/>'),'HeaderBR' if header and i==0 else 'CellBR') for c in row] for i,row in enumerate(rows)]
    t=Table(data,colWidths=[w*mm for w in widths],hAlign='LEFT',repeatRows=1 if header else 0)
    commands=[('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),6),('RIGHTPADDING',(0,0),(-1,-1),6),('TOPPADDING',(0,0),(-1,-1),5),('BOTTOMPADDING',(0,0),(-1,-1),5),('LINEBELOW',(0,0),(-1,-1),.3,colors.HexColor('#d9dddb'))]
    if header:commands += [('BACKGROUND',(0,0),(-1,0),INK),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,PALE])]
    t.setStyle(TableStyle(commands));return t


def picture(name,width=176,maxheight=None):
    path=ROOT/name
    if not path.exists():return p('Image not yet generated: '+escape(name),'SmallBR')
    w,h=PILImage.open(path).size
    scale=width*mm/w
    if maxheight:scale=min(scale,maxheight*mm/h)
    return Image(str(path),width=w*scale,height=h*scale,hAlign='CENTER')


def footer(c,d):
    c.saveState();w,h=A4
    c.setFillColor(RED);c.rect(0,h-7*mm,w,7*mm,fill=1,stroke=0)
    c.setFont('BRBold',7.2);c.setFillColor(MUTED)
    c.drawString(17*mm,12*mm,'BR 3D MODELS  /  VCA R01  /  25 NOVEMBER 2026')
    c.drawRightString(w-17*mm,12*mm,str(d.page))
    c.setStrokeColor(colors.HexColor('#cbd0cc'));c.line(17*mm,17*mm,w-17*mm,17*mm)
    c.restoreState()


def csv_files(m):
    with (OUT/'VCA_R01_Component_List.csv').open('w',newline='') as f:
        writer=csv.writer(f);writer.writerow(['Part ID','Quantity','Process','Coupon','Description','STL','Volume mm3','Mesh triangles'])
        for q in m['parts']:writer.writerow([q['id'],1,q['process'],'yes' if q.get('coupon') else 'no',q['description'],q['stl'],round(q['volume_mm3'],5),q['triangles']])
    with (OUT/'VCA_R01_Parameters.csv').open('w',newline='') as f:
        writer=csv.writer(f);writer.writerow(['Alias','Value or expression','Evidence class','Meaning'])
        writer.writerows(m['rows'])
    with (OUT/'VCA_R01_Bought_In_List.csv').open('w',newline='') as f:
        writer=csv.writer(f);writer.writerow(['Item','Quantity','Nominal provision','Measurement / approval status'])
        writer.writerows([
            ['OO wheelsets',2,'12.5 mm tread; 26 mm axle; 2 mm shaft; nominal envelope only','Actual tread, flange, back-to-back and points NOT MEASURED'],
            ['Brass pinpoint bearings',4,'Trial pocket 2.15 dia x 2.8 deep; flange 3.2 dia x 0.4','Actual external dimensions and internal cone NOT MEASURED'],
            ['Body/floor M1.6 screws',4,'Trial 4 mm under-head length','Head and engagement NOT TESTED'],
            ['Body captive M1.6 nuts',4,'Nominal 3.2 mm AF; pocket adds 0.15 mm per flat','Actual nut thickness/fit NOT TESTED'],
            ['Carrier M1.6 screws',4,'Trial 4 mm under-head length; hand-tapped carrier pilot','Thread, head and engagement NOT TESTED'],
            ['Metal BR screw couplings',2,'Pilot opening 1.2 x 2.2 mm; no NEM socket','Shank and operating clearance NOT MEASURED'],
            ['Air-line wire / flexible hose','Approx. 200 mm stock','0.55 mm nominal diameter; trim and form','Full prototype routing unresolved'],
            ['Optional replacement fitting wire / thin metal','As required','About 0.3-0.4 mm wire; formed metal lamp irons','Select actual size and prepare holes after measurement']])


def main():
    m=load('records/build_manifest.json');assert m and not m['exports_pending']
    release=load('records/release_verification.json',{})
    assert release.get('master_sha256')==hashlib.sha256((ROOT/'VCA_R01.FCStd').read_bytes()).hexdigest(), 'A completed release record bound to this native master is required; do not reuse another build\'s passes.'
    counts={k:sum(q['process'].lower()==k and not q.get('coupon') for q in m['parts']) for k in ['resin','fdm']}
    csv_files(m)
    story=[]
    def add(*items):story.extend(items)
    def new(title):add(PageBreak(),p(title,'HeadingBR'))
    add(p('British Rail VCA','TitleBR'),p('Finescale OO, 1:76.2  |  Native FreeCAD construction and assembly guide','SubBR'))
    add(p('R01 provides a separate, editable production-form VCA model: <b>%d resin vehicle parts, %d FDM vehicle parts and four test coupons</b>. The two central sliding leaves on each side are represented closed. The roof, floor, bearing carriers and brake packs remain separate for assembly and service.'%(counts['resin'],counts['fdm'])))
    add(picture('views/assembled.png',176,84))
    add(p('Subject and finish boundary','SubBR'))
    add(p('The principal construction authority is BR diagram <b>VC010D, issue 2, lot 3832</b>, batch 200450-200549. The selected photographic reference is <b>200480 at York on 15 September 2010</b>. That photograph shows a departmental/preserved survivor with a faded <b>ADC</b> prefix. It supports surviving body details and Railfreight paint placement; it does not establish an earlier dated revenue-service finish. [S1, S3, S5]'))
    add(p('<b>Literal Speedlink markings are not substantiated.</b> The finish study uses the photographed BR double-arrow and Railfreight wording. Earlier revenue number/data lettering is left blank. Do not treat the clean render as a certified photograph-specific replica. [S3-S6]'))
    add(table([['Principal datum','Prototype','OO model'],['Over headstocks','10,211 mm','134.003 mm'],['Over buffers','11,251 mm','147.651 mm'],['Wheelbase','6,325 mm','83.005 mm'],['Roof width / crown above rail','2,692 / 3,746 mm','35.328 / 49.160 mm'],['Clear central opening','4,876 x 1,994 mm','63.990 x 26.168 mm']],[74,47,55]))
    add(p('Digital CAD/export checks and their limits appear on pages 8-9. Separate native desktop inspection succeeded. Slicing, printing, cured fit, actual bearing fit and running trials have not been performed.','SmallBR'))

    new('1  Prototype evidence and interpretation')
    add(p('Original dimensions govern the model. The BR diagram specifies long-link suspension, roller journals, air-disc brakes with a hand lever, 457 mm hydraulic buffer heads and BR screw coupling. No suitable works drawing of the door mechanism or complete hidden brake arrangement was recovered. [S1-S2]'))
    add(picture('records/photo_trace/vca200480_rectified.png',176,65))
    add(p('Perspective-corrected study of Hugh Llewelyn\'s 2010 photograph. Homography and crops are supplied in records/photo_trace/. The analytical warp is not an orthographic survey. Photograph and adaptations: CC BY-SA 2.0. [S3]','SmallBR'))
    add(table([['Evidence class','What it controls','Limits'],['D - documented','Principal dimensions, opening, buffers, wheel diameter and running-gear type.','BR diagram envelope; not a full workshop drawing.'],['P - photographic estimate','Panel pattern, eight intermediate ribs, four wells per side, spring span, visible handbrake and paint placement.','Perspective, shadow, wear and incomplete reverse/end coverage.'],['I - inferred geometry','Unseen side/end details, roof circular approximation, hidden brake route and small fitting sections.','Same-family evidence is recorded, never treated as interchangeability proof.'],['M - manufacturing adjustment','Shell thickness, supported relief, gaps, nuts, bearing seats and removable interfaces.','Trial design values; no cured or printed capability established.']],[35,73,68]))
    add(p('Reconciled conflicts','SubBR'))
    add(p('The VC010D sheet prints an earlier diagram reference of <b>1/262</b>; secondary captions cite 1/272. The original sheet takes precedence. LTSV\'s batch chronology and preservation/photo captions disagree on 1972 versus 1974; the individual wagon\'s completion date remains open. The 2010 photo caption also contains identity/type slips, so the legible wagon number and original diagram take priority. [S1, S3, S5]'))
    add(p('The roof crown and width are dimensioned. A calibrated end-elevation trace gives a 5.59 mm model arc rise and about 1.40 mm lower hem. The circle is an approximation with stated trace uncertainty; no external roof ribs or seams have been added without evidence. A dated 200359 photograph from 11 April 1980 shows original brown on another batch and does not prove the red/grey finish of 200480. [S2, S4]'))

    new('2  All-round geometry inspection')
    add(picture('views/orthographic_views.png',176,199))
    add(p('Views are orthographic CPU renders of the exported component triangles. They show both sides, both ends, roof and underside. They are not FreeCAD GUI screenshots. Separate native desktop inspection succeeded; its session-only captures are logged in gui_inspection.json. Reverse-side paint/fitting symmetry and the unseen end remain qualified. The underside uses neutral inspection colours.','SmallBR'))
    add(p('Defining inventory','SubBR'))
    add(p('Two central moving leaves and two fixed outer panels per side; four operating wells, each left of its shaft in the outside view; eight intermediate ribs plus top/bottom frames; three thin internal vertical strips per panel; plain sheet ends; curved roof/eaves; hydraulic buffers; long links and roller axleboxes; air-disc equipment and independent handbrake levers. Exact fixing counts, some small bracket types and hidden routing remain estimates. [S1-S3]'))

    new('3  Parts, divisions and donor reuse')
    add(picture('views/exploded.png',176,91))
    add(table([['Part group','Qty','Process / reason'],['Body and roof','1 + 1','Resin. Closed-door shell; separate positive-located roof.'],['Solebars, headstocks, handbrake levers','2 each','Resin. Separate visible details and accessible joints.'],['Suspension/axlebox units; buffers','4 each','Resin. Cosmetic suspension outside removable bearing carriers.'],['Disc-brake packs; reservoir; cylinder','2 + 1 + 1','Resin. Brake packs detach before wheelset removal.'],['Floor; bearing carriers','1 + 4','FDM. Hidden structure and serviceable bearing seats.'],['Bearing, detail and paired roof/body coupons','4 total','One FDM and three resin trial pieces. Not vehicle parts.']],[89,18,69]))
    add(p('Reuse decisions','SubBR'))
    add(p('Nine saved native donor solids - four bearing carriers, four hydraulic buffers and the bearing coupon - retain their VBB R02 geometry. Twenty-one retained interface values are compared in <b>chassis_interfaces.json</b>. The floor mount pattern and native construction helpers carry over as established methods. The floor, solebars, long links, disc brakes, headstocks and levers are VCA variants. The VCA body and roof are new. VDA end-post framing and VBB block-brake assumptions are excluded.'))
    add(p('All donor-derived revisions live in this VCA project. The preservation report compares every recovered donor/standard input against its original SHA-256 digest. Native assembled and exploded arrangements use App::Link objects to the same component definitions; no presentation offset changes a printable part.','SmallBR'))

    new('4  Bought-in parts and assembly')
    add(table([['Bought item','Qty','Nominal provision - measure before use'],['OO wheelsets','2','12.5 mm tread; 26 mm pinpoint axle; 2 mm shaft. Back-to-back and flange geometry are envelopes.'],['Brass pinpoint bearings','4','Trial socket 2.15 dia x 2.8 deep; flange seat 3.2 dia x 0.4 deep. Internal cone unmeasured.'],['M1.6 screws and nuts','8 screws; 4 nuts','Four body screws below into captive nuts; four carrier screws above. Trial 4 mm under-head length.'],['Fine BR screw couplings','2','Headstock pilot 1.2 x 2.2 mm. Select actual shank. No NEM socket.'],['Air line; optional replacement fittings','As needed','About 200 mm of 0.55 mm wire/hose stock; 0.3-0.4 mm wire or thin metal for vulnerable small fittings.']],[42,27,107]))
    add(p('1. Measure the bought parts and print the coupons. Record tread/flange/axle dimensions and bearing cone depth, then update the native parameters where needed. The diagram\'s 952 mm wheel becomes 12.4934 mm; the 12.5 mm envelope is a deliberate +0.0066 mm approximation. [S1, M3]'))
    add(p('2. Wash and cure the resin parts. Trial the four captive M1.6 nuts and removable roof. Keep adhesive out of threads. Clear the floor holes, finish the carrier pilot holes for hand tapping and trial the bearings without forcing them.'))
    add(p('3. Fit solebars and headstocks to the floor, then suspension tabs, reservoir, cylinder and side levers. Fit the buffers into their locating holes. Keep the disc-pack contact pads accessible and use a removable attachment for those packs.'))
    add(p('4. With brake packs detached, bring each complete wheelset with its two bearing carriers into position from below. Install the carrier screws from the top of the floor. Do not spring the resin suspension units apart. Check free rotation and end float with the actual hardware.'))
    add(p('5. Raise the disc packs from below through their open service slots. Confirm clearance around the rotating wheels. Fit bought couplings and the formed air line, then secure the body with four screws from below. Fit the roof last.'))
    add(p('Servicing','SubBR'))
    add(p('Lift off the roof. For full access remove the four body/floor screws and separate the shell. Detach the affected brake pack, undo its two carrier screws and lower the wheelset/carrier assembly. Keep carrier screws accessible from above and avoid permanently bonding the roof or disc packs.'))
    add(p('The supplied guide records a feasible nominal CAD sequence. Actual screw engagement, bearing fit, cured joints and free running still require bench trials. Full details and hardware sources are in records/assembly_and_manufacturing.md.','SmallBR'))
    add(p('Measured nominal CAD allowances','SubBR'))
    add(table([['Interface','Minimum / allowance','Scope'],['Roof to body','0.150 mm','Exact native minimum gap.'],['Wheel to caliper / flange to floor','0.300 / 1.069 mm','Assumed wheel/flange envelopes.'],['Axle-shaft entry slot','0.700 mm','Nominal shaft-to-slot allowance.'],['Body screw head to suspension','0.450 mm','Assumed cap-head envelope.'],['Wheelset + carrier removal','16 mm clear travel','Continuous downward path, brake pack removed.']],[70,41,65]))

    new('5  Manufacturing basis and useful trials')
    add(p('<b>Formlabs Form Studio 1</b> is the identified resin machine: nominal build volume 200 x 125 x 235 mm and 35 micrometre XY pixels. Pixel pitch is not a demonstrated minimum feature. The linked Formlabs design guide uses other printer/resin test conditions; its minima have not been certified for this job. [M1-M2]'))
    add(p('<b>Resin proposal:</b> Alpha Model Resin V1 at 50 micrometre layers, subject to the available Studio 1 profile. The actual resin has not been confirmed. <b>FDM proposal:</b> Bambu X1C, unfilled PLA, 0.4 mm nozzle and 0.12 mm layers for hidden functional parts. The current installed nozzle/material has not been newly verified. These proposals are engineering starting points.'))
    add(p('This job replaces the profile\'s visible-detail FDM default with resin, as requested. The proposed coarser FDM setup serves the hidden structure; its interfaces still require coupons. The profile\'s display/export settings are retained. Full application and departures are recorded in standard_application.json.','SmallBR'))
    add(table([['Feature','Nominal model allowance','Trial implication'],['Body / roof / floor','0.90 / 0.80 / 1.50 mm','Body and roof are resin; floor is FDM.'],['Roof/body joint','0.15 mm per side','Use the two actual section coupons after curing.'],['Supported fixing heads','0.22 mm dia; 0.08 mm relief','Check visibility after cure and primer.'],['Small roof hem','0.25 mm supported thickness','Protect during support removal; test before full print.'],['Solebar/suspension and disc/bearing gaps','0.15 mm nominal','Deliberate VCA-specific clearance adjustments.'],['Bearing sockets','2.05 / 2.15 / 2.25 mm coupon options','Nominal pocket series; not proof of axle end float.']],[56,56,64]))
    add(p('Four coupons','SubBR'))
    add(p('<b>Bearing_Fit_Coupon:</b> three sockets from the notched end, at 2.05, 2.15 and 2.25 mm. Print in the carrier material/orientation. <b>91/92 joint coupons:</b> actual end sections cut with a 16 mm window; resulting lengths are 14.90 mm (body) and 14.25 mm (roof). <b>90 detail coupon:</b> relief columns at 0.08/0.12/0.16/0.20 mm and wall sections at 0.25/0.35/0.45/0.55 mm; dot counts identify the columns.'))
    add(p('The FDM floor is exported with its flat upper face towards the bed; bearing mouths face upwards. Resin files sit at a non-negative Z datum but require support and orientation choices in the actual slicer. Place supports on accessible internal faces where possible. Wire, thin metal or bought components are preferable for working couplings and exposed fragile fittings.'))
    add(p('The cosmetic disc annuli are 0.20 mm thick, thinner than the coupon\'s smallest upright wall. Print one actual Disc_Brakes_A and one Suspension_AL as early geometry trials; the general detail coupon does not qualify these assemblies.'))
    add(p('Use a small headstock/buffer pair and one bearing carrier as additional actual-part fit trials for buffer pegs, coupling shank and fasteners. The roof/body section coupon is intended for the roof joint; its partly cut mounting-foot region does not qualify full nut capture.','SmallBR'))
    add(p('<b>All three 3MF files contain geometry only.</b> They provide layout and part identity, with no supports, exposure settings, filament profile or toolpaths. The 3MF filenames separate resin shells, resin details and the FDM trial layout. No shrinkage compensation has been applied globally.'))

    new('6  Detail review and unresolved construction')
    add(picture('views/door_detail.png',176,79),picture('views/suspension_detail.png',126,77))
    add(p('Door construction','SubBR'))
    add(p('The central opening is a documented 4,876 mm. The closed pair includes estimated outer overlaps, so its visible leaf span differs from the clear opening. Recesses, shafts, cranked handles, keeper features, runners and stops have native geometry. Four wells per side are translated with their leaves, rather than mirrored about the centre. Repeated fasteners are regularised from the photographs; exact head count/type and obscured items remain unresolved.'))
    add(p('Running gear and ends','SubBR'))
    add(p('The disc brake and long-link types come from the original BR sheets. Cosmetic static discs, calipers, leaf bands and axlebox detail remain dimensional interpretations. The model includes representative reservoir/cylinder geometry and a main air pipe; complete distribution pipework, valves and brake-linkage routing remain unresolved and are not reproduced as a complete system. Plain ends and roof curvature distinguish this body from the VDA donor. The unseen end/reverse side is a stated reconstruction.'))
    add(p('Open end, panel and underside detail views are supplied separately at full resolution. The 23-item defining_feature_inventory.json links each feature to its evidence class and final visual-review result.','SmallBR'))

    new('7  Native editing, reproduction and export')
    add(p('Open <b>VCA_R01.FCStd</b> in FreeCAD. The saved native document contains parameters, sketches, primitives, booleans and expressions; ordinary edits do not depend on Python proxies or rerunning the builder. Coordinates use millimetres: X along the wagon, Y across it and Z above railhead. Side L is negative Y; End A is negative X.'))
    add(table([['Tree group','Purpose'],['Parameters','Named dimension and manufacturing controls, with evidence notes.'],['Construction','Native feature history and source sketches.'],['ComponentDefinitions','Single physical part definitions. Export these, not display links.'],['Assembled / Exploded','Linked arrangements of the same definitions; Explode controls presentation only.'],['BoughtComponents','Nominal wheels, axles, couplings and wire references. Do not print.'],['TrialCoupons / ModelNotes','Fit/detail tests, scope, source and manufacturing limits.']],[54,122]))
    add(p('Edit the appropriate spreadsheet value and recompute. Tests cover meaningful body, opening, recess, roof, clearance, lever and presentation controls; the report records actual edit values, measured geometry and same-document restoration. The 23-feature inventory explains where fixed topology or inferred detail limits broad redesign. The Scale field records the job scale; it is not a single global rescale control.'))
    add(p('Saved display and absolute mesh settings','SubBR'))
    add(table([['Setting','Value','Scope'],['Display deviation / angular deflection','0.01% / 5 degrees','Saved per-view metadata; not a millimetre export tolerance.'],['Standard export mesh','0.01 mm / 5 degrees','Relative=False; body, chassis, details and coupons.'],['Selective finer export','0.005 mm / 2 degrees','Roof and convex buffer components.'],['Actual maximum surface error','Not independently measured','Requested deflection is a meshing target.']],[61,46,69]))
    add(p('Reproduce from the source folder','SubBR'))
    for line in ['QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/build_vca.py --output-dir /absolute/path/new_build',
                 'QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/configure_view.py VCA_R01.FCStd --evidence records/view_configuration.json',
                 'python3 source/make_layouts.py',
                 'python3 source/render_vca.py']:
        add(p(escape(line),'SmallBR'))
    add(p('The source was executed with FreeCAD %s and Open CASCADE %s on Linux. The build script also runs in a matching FreeCAD Python environment; adjust its Linux library path for another installation. Python 3 + NumPy/Pillow/C++17 generate renders; ReportLab/PyMuPDF generate this guide. Native editing itself needs only FreeCAD. The complete build/export/validation commands are in README.md.'%('.'.join(m['runtime'][:3]),m['occ']),'SmallBR'))

    new('8  Verification and acceptance limits')
    checks=release.get('guide_checks',[
        ['Native solids, reopen and recompute','PENDING','Independent report not yet final.'],
        ['Parameter changes and restored baseline','PENDING','Independent report not yet final.'],
        ['Fits, hardware and installation paths','PENDING','Independent report not yet final.'],
        ['Actual STEP/STL/3MF reopen','PENDING','Independent report not yet final.']])
    add(table([['Check','Status','Meaning']]+checks,[65,29,82]))
    add(p('Evidence that remains incomplete','SubBR'))
    add(p('Open prototype items include the complete door works drawings, exact fixing schedule, reverse/end coverage and full hidden brake routing. Literal Speedlink markings and an earlier red/grey revenue date remain unsubstantiated; the disputed data panel stays blank.'))
    add(p('Trial the actual material and bought hardware before a full print. Digital checks do not establish cured fit or running. Current nozzle, resin and bearing/wheelset dimensions remain unconfirmed.'))
    add(p('Release scope','SubBR'))
    add(p(escape(release.get('release_scope','Draft guide awaiting final independent CAD/export results.'))))
    add(p('Records bind native/export checks, restored edits, preservation and view evidence to file digests. SHA256SUMS.txt covers the pack contents; the ZIP has its own checksum.','SmallBR'))

    new('9  Sources, livery and pack contents')
    add(p('The separate livery PDF/SVG is an A4 landscape scale placement study. Print at actual size and check the 50 mm line. It records the photographed Railfreight panels and approximate lettering dimensions, with inferred reverse-side layout explicitly marked. The face is a lettering approximation, not certified transfer artwork.'))
    sources=[
        ('S1-S2','BR Vehicle Diagram Book 320 Part 4, VC010D issue 2 and VC010A issue 2; PDF pages 46 and 45. Original dimensions and equipment take priority.','http://www.barrowmoremrg.co.uk/BRBDocuments/Book320part4Issue.pdf'),
        ('S3','Hugh Llewelyn, VCA 200480, York, 15 September 2010. Original photograph and analytical derivatives retained with attribution and CC BY-SA 2.0 licence.','https://commons.wikimedia.org/wiki/File:VCA_No.200480.jpg'),
        ('S4','Paul Bartlett VCA collection; 200359 at Warrington, 11 April 1980, provides a dated brown revenue-service comparator.','https://paulbartlett.zenfolio.com/vca'),
        ('S5','LTSV family history and batches. Useful chronology, with original-drawing/caption conflicts recorded.','https://www.ltsv.com/rd/profile_detail.php?id=27'),
        ('S6','N Gauge Society Kit 75 VCA instructions. Supporting modelling source, not authority for exact wagon identity/markings.','https://files.ekmcdn.com/dec4p0d/resources/other/kit-75-br-vca-van.pdf'),
        ('M1','Formlabs printer technical specifications, including Form Studio 1.','https://formlabs.com/uk/3d-printers/resin/tech-specs/'),
        ('M2','Formlabs design guide, with Form 4 / Grey V5 test conditions. Not a Studio 1 process qualification.','https://formlabs.com/support/Design-specifications-for-3D-models-Form-4-generation/'),
        ('M3','Alan Gibson official catalogue; nominal axle convention, not measurement of the chosen hardware.','https://www.alangibsonworkshop.com/catalogue.pdf')]
    for key,title,url in sources:
        add(p('<b>'+key+'</b>  '+escape(title),'SmallBR'),p('<link href="'+escape(url)+'" color="#a63e30">'+escape(url)+'</link>','SmallBR'))
    add(p('Pack map','SubBR'))
    add(table([['Location','Contents'],['VCA_R01.FCStd','Editable master.'],['source/','Reproducible build, export, view, layout, render and verification scripts.'],['exports/','Assembly STEP, print STLs, assembly-position evidence meshes and three geometry-only 3MF files.'],['views/ and livery/','Actual mesh renders, all-round/detail views and qualified placement artwork.'],['reports/ and records/','This guide, component/parameter CSVs, research, reuse, manufacturing and verification evidence.'],['standard/','Recovered R01 core standard and Fine-Detail Railway Models profile.']],[51,125]))
    add(p('Photo/trace assets retain their source licence; the rest of this project does not claim to relicense the photograph. Original external diagram books are linked, not redistributed as a complete book. Donor models remain separate and unchanged.','SmallBR'))
    pdf=OUT/'VCA_R01_Engineering_Guide.pdf'
    SimpleDocTemplate(str(pdf),pagesize=A4,rightMargin=17*mm,leftMargin=17*mm,topMargin=17*mm,bottomMargin=22*mm,title='British Rail VCA R01 - engineering and assembly guide',author='BR 3D Models').build(story,onFirstPage=footer,onLaterPages=footer)
    svg=ROOT/'livery/VCA_200480_Livery_Placement.svg'
    livery=ROOT/'livery/VCA_R01_Livery_Placement.pdf'
    if shutil.which('inkscape'):
        subprocess.run(['inkscape',str(svg),'--export-type=pdf','--export-filename='+str(livery)],check=True,capture_output=True)
    else:
        # Preserve the approved font rendering in a correctly scaled fallback.
        # SVG remains the editable vector master; do not accept silent serif
        # font substitution from a different SVG reader.
        c=canvas.Canvas(str(livery),pagesize=(297*mm,210*mm))
        c.drawImage(str(svg.with_suffix('.png')),0,0,297*mm,210*mm);c.showPage();c.save()
    for path in [pdf,livery]:
        with fitz.open(path) as doc:print(path.name,len(doc),'pages',[(round(pg.rect.width,2),round(pg.rect.height,2)) for pg in doc],flush=True)


if __name__=='__main__':main()
