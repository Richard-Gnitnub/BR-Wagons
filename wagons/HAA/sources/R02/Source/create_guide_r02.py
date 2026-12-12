"""Create the R02 guide only after actual R02 records and mesh previews exist.

Preserves the R01 construction/printing content, adds photograph-led detail
changes, and explicitly distinguishes retained historical wall/coupon evidence.
"""
from pathlib import Path
import json, math, hashlib, os
from xml.sax.saxutils import escape
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph, Table, TableStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import ImageReader

ROOT=Path(__file__).resolve().parent.parent
OUT=Path(os.environ.get('HAA_OUTPUT_DIR',str(ROOT/'output'/'HAA_Hopper_R02'))).resolve()
EVIDENCE=ROOT/'evidence' if (ROOT/'evidence').exists() else ROOT/'research'
VAL=OUT/'validation'
def load_json(path):
    if not path.exists():
        raise RuntimeError('R02 publication input not ready: '+str(path))
    return json.loads(path.read_text())

native=load_json(VAL/'master_validation.json')
exports=load_json(OUT/'export_validation.json')
component_manifest=load_json(OUT/'components.json')
components=component_manifest['components'] if isinstance(component_manifest,dict) else component_manifest
parameters=load_json(OUT/'parameter_inventory.json')
param={v['alias']:v['value'] for v in parameters}
coupon=load_json(ROOT/'coupon'/'coupon_validation.json')
wall_path=VAL/'wall_samples.json'
wall_is_r02=wall_path.exists()
if not wall_is_r02:
    wall_path=ROOT/'output'/'HAA_Hopper_R01'/'validation'/'wall_samples.json'
    if not wall_path.exists():wall_path=ROOT/'baseline'/'validation'/'wall_samples.json'
walls=load_json(wall_path)
display=load_json(VAL/'native_display.json')
assert native.get('status')=='PASS', 'Actual R02 native validation must finish before publication'
assert exports['summary']['CAD_and_export_status']=='PASS'
assert coupon['CAD_and_STL']=='PASS', 'The unchanged R01 coupon must retain its original evidence'
assert Path(native['source_master']).name=='HAA_Hopper_R02.FCStd', 'Do not relabel R01 native validation as R02'
assert Path(exports['source_fcstd']).name=='HAA_Hopper_R02.FCStd', 'Do not relabel R01 exports as R02'
master=OUT/'HAA_Hopper_R02.FCStd'
master_sha=hashlib.sha256(master.read_bytes()).hexdigest()
assert native['source_sha256']==master_sha, 'R02 master changed after native validation'
if wall_is_r02:
    assert Path(walls['source']).name=='HAA_Hopper_R02.FCStd', 'R02 wall record must identify the actual R02 source'
assert native['phases']['preservation']['status']=='PASS'
assert native.get('r01_master_unchanged') is True
physical_count=sum(bool(v.get('print',True)) for v in components)
reference_count=len(components)-physical_count
assert (physical_count,reference_count)==(21,2)
links_count=len(native['phases']['baseline']['links']['links'])
edit_results=native['phases']['edits']
assert 'status' not in edit_results, 'R02 representative edit checks must have measured entries'
edit_count=len(edit_results)
assert all(v['status']=='PASS' for v in edit_results.values())
interference=native['phases']['interference']
preservation=native['phases']['preservation']
protected_count=len(preservation['checks'])
changed_count=len(preservation['changed_sources'])
wall_values=[v for sample in walls['samples'] for v in sample['material_intervals_mm']]
wall_range=f"{min(wall_values):.3f}-{max(wall_values):.3f} mm"
wall_scope='R02 normal-line probes' if wall_is_r02 else 'Retained R01 probes on the protected shell'
for view in ['assembled','side','end','underside','exploded','brake_comparison']:
    if not (OUT/'previews'/('HAA_R02_'+view+'.png')).exists():
        raise RuntimeError('R02 publication image not ready: '+view)
for name,file in [('OpenSans','OpenSans-Regular.ttf'),('OpenSans-Bold','OpenSans-Bold.ttf'),('OpenSans-Italic','OpenSans-Italic.ttf')]:
    pdfmetrics.registerFont(TTFont(name,'/usr/share/fonts/truetype/open-sans/'+file))
pdfmetrics.registerFontFamily('OpenSans',normal='OpenSans',bold='OpenSans-Bold',italic='OpenSans-Italic')
W,H=A4;M=40;CW=W-2*M
NAVY=colors.HexColor('#163C52');RED=colors.HexColor('#BB3832');INK=colors.HexColor('#243239');GREY=colors.HexColor('#53656E');PALE=colors.HexColor('#EAF0F3')
DEST=OUT/'HAA_Hopper_R02_Build_Guide.pdf'
c=canvas.Canvas(str(DEST),pagesize=A4,pageCompression=1)
c.setTitle('HAA Hopper R02 - OO resin construction and verification guide')
c.setAuthor('BR 3D Models')
c.setSubject('Native FreeCAD construction, traced HAA evidence, resin interfaces and measured verification')
page=0

def para(text,x,y,w,size=10,leading=None,colour=INK,bold=False):
    style=ParagraphStyle('p',fontName='OpenSans-Bold' if bold else 'OpenSans',fontSize=size,leading=leading or size*1.43,textColor=colour,spaceAfter=0)
    p=Paragraph(text,style);_,height=p.wrap(w,H)
    if y-height<43:raise RuntimeError(f'Page {page} text overflows footer: {text[:70]} bottom={y-height}')
    p.drawOn(c,x,y-height);return y-height

def head(title,section):
    global page
    page+=1
    c.setFillColor(NAVY);c.setFont('OpenSans-Bold',10);c.drawString(M,H-35,'BR 3D MODELS')
    c.setFont('OpenSans',9);c.drawRightString(W-M,H-35,'HAA / R02 / 24 November 2026')
    c.setStrokeColor(RED);c.setLineWidth(2);c.line(M,H-47,W-M,H-47)
    c.setFillColor(GREY);c.setFont('OpenSans-Bold',8.5);c.drawString(M,H-70,section.upper())
    c.setFillColor(NAVY);c.setFont('OpenSans-Bold',25);c.drawString(M,H-103,title)
    return H-124

def finish():
    c.setStrokeColor(colors.HexColor('#C9D4DA'));c.setLineWidth(.5);c.line(M,35,W-M,35)
    c.setFillColor(GREY);c.setFont('OpenSans',7.8);c.drawString(M,22,'OO 1:76.2  •  Dimensions in model millimetres  •  Physical print trial outstanding')
    c.drawRightString(W-M,22,str(page));c.showPage()

def figure(path,x,y,w,h,caption=None):
    im=ImageReader(str(path));iw,ih=im.getSize();k=min(w/iw,h/ih);dw,dh=iw*k,ih*k
    c.drawImage(im,x+(w-dw)/2,y-dh,width=dw,height=dh,mask='auto')
    y-=dh
    if caption:y=para(caption,x,y-7,w,8.3,11.4,GREY)
    return y

def side_detail(path,x,y,w,caption):
    from PIL import Image
    im=Image.open(path)
    iw,ih=im.size
    # Identical fractional crop keeps matching render cameras at the same scale.
    crop=im.crop((round(iw*.04),round(ih*.39),round(iw*.96),round(ih*.80)))
    dh=w*crop.height/crop.width
    c.drawImage(ImageReader(crop),x,y-dh,width=w,height=dh,mask='auto')
    return para(caption,x,y-dh-5,w,8.1,11.0,GREY)

def table(headers,rows,widths,y,size=9.1):
    style=ParagraphStyle('cell',fontName='OpenSans',fontSize=size,leading=size*1.38,textColor=INK)
    hs=ParagraphStyle('header',parent=style,fontName='OpenSans-Bold',textColor=colors.white)
    data=[[Paragraph(escape(str(a)),hs) for a in headers]]
    for row in rows:data.append([Paragraph(str(a),style) for a in row])
    t=Table(data,colWidths=widths,hAlign='LEFT')
    t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),NAVY),('VALIGN',(0,0),(-1,-1),'TOP'),
        ('LEFTPADDING',(0,0),(-1,-1),7),('RIGHTPADDING',(0,0),(-1,-1),7),
        ('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6),
        ('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,PALE]),
        ('LINEBELOW',(0,-1),(-1,-1),.5,colors.HexColor('#B4C4CC'))]))
    _,th=t.wrap(CW,H)
    if y-th<43:raise RuntimeError(f'Page {page} table overflows: {y-th}')
    t.drawOn(c,M,y-th);return y-th

def sub(title,y):return para(title,M,y,CW,13,18,NAVY,True)-7

# 1 - Outcome and scope.
y=head('HAA hopper','Construction and verification guide')
y=para('OO finescale • R02 photographic detail revision • Formlabs Form Studio 1',M,y,CW,12,17,NAVY)
y=figure(OUT/'previews'/'HAA_R02_assembled.png',M,y-10,CW,310,
    'Engineering preview of actual exported geometry. The two wheelsets are bought-hardware reference envelopes and are excluded from manufacturing files. Studio shading reveals detail; it is not a physical print photograph.')
y=sub('Built and checked in CAD',y-19)
y=para('R02 refines the editable, unnumbered HAA in response to the long handbrake and clearer LTSV photographs. It preserves the accepted shell and hardware interfaces and applies the BR 3D Modelling Reference Pack R01 fine-detail railway profile, with resin manufacture replacing its FDM defaults. The adopted scale is 1:76.2.',M,y,CW)
y=table(['Master','Manufacturing parts','Exchange files'],[
    ['FreeCAD 1.0.0<br/>Native sketches, features and expressions','21 printable component definitions<br/>2 non-printing wheelset references','21 individual STLs<br/>STEP assembly and geometry-only 3MF'],
    [f'{links_count} linked assembled/exploded instances','Unchanged R01 fit/detail coupon<br/>Its original evidence retained','0.005 mm absolute mesh deflection<br/>2° angular deflection; relative disabled']
], [CW*.34,CW*.34,CW*.32],y-15,9.0)
y=para('<b>R02 release status:</b> current native validation, preservation, representative edits, interference and actual export readback passed. PreForm preparation, resin-specific feature survival, fit and running tests remain <b>NOT RUN</b>. This is a complete CAD construction pack with an explicitly unqualified manufacturing stage.',M,y-17,CW,10,14.2)
finish()

# 2 - Evidence and dimensional decisions.
y=head('Geometry from the evidence','Prototype definition')
y=para('Published dimensions control the wheelbase and principal lengths. Scaled owner photographs establish the shell proportions and folded corners. Sources [S01-S06] are listed on page 10; trace coordinates and assumptions are supplied in the evidence folder.',M,y,CW)
y=table(['Control / feature','Adopted model','Evidence and confidence'],[
    ['Wheelbase','73.000 mm','18 ft 3 in; paper extraction, corroborated by RAIB'],
    ['Over headstocks / buffers','105.000 / 118.667 mm','Paper extraction / museum and EWS'],
    ['Top sheet length / width','100.000 / 33.500 mm','Photo-derived length ±2; width estimated ±1.5'],
    ['Rim / outer cap height','42.500 / 42.800 mm','Rail datum; rim estimate ±2; cap allowance added'],
    ['Belt height / end slope','26.000 mm / 60°','Photo estimate / EWS operator comparison'],
    ['Belt length / lower folds','80.947 mm / X13, Y8 mm','Derived belt; folds partly estimated'],
    ['Discharge arrangement','Three chutes and doors','RAIB paragraph 29 and photographs']
], [CW*.31,CW*.25,CW*.44],y-14,8.7)
y=figure(EVIDENCE/'trace_compact.png',M,y-16,CW,214,
    'Derived traced linework. No source photograph is reproduced. Perspective correction is an engineering estimate, not a survey.')
y=para('The 350002 trace gives a 100.29 mm top length and a 104.73 mm headstock check. An independent 354966 trace gives 99.53 mm for the top; its lower measurements show parallax and were excluded from averaging. The method assumes a 7 mm axle-cap height, centred image calibration and a side-plane offset. The provisional model axle datum is 6.25 mm.',M,y-12,CW,9.3,13.1)
y=para('<b>Drawing limitation:</b> technical drawings are known to exist. Readable drawing pixels could not be retrieved in this session, so the pack does not claim full drawing verification. Local dimensions and the exact historical body condition remain open.',M,y-10,CW,9.3,13.1)
finish()

# 3 - Visible-detail changes supported by the new photographs.
y=head('The R02 detail corrections','What the photographs changed')
before=OUT/'previews'/'HAA_R01_comparison_side.png'
if not before.exists():raise RuntimeError('Matching R01 comparison render is not ready')
y=side_detail(before,M,y,CW,'R01 baseline - selected side-view area. The source geometry and crop scale are retained for comparison.')
y=side_detail(OUT/'previews'/'HAA_R02_side.png',M,y-11,CW,'R02 - same view and crop. Colours are presentation only. The original 1991 guard pattern follows 350380 / 355613 [S10-S11].')
y=table(['Feature','R01','R02 adopted construction'],[
    ['Handbrake fulcrum / span','Fulcrum at centre; 48.5 mm X span','Offset fulcrum at |X|13.5; 38.0 mm X span, about 22% shorter'],
    ['Main V-hangers','Three repeated forms per side','Two per side, with the long central strip distinct from the handbrake'],
    ['Upper side sheet laps','Six vertical rows','Four, at X = -20.1, -6.7, +6.7, +20.1 mm'],
    ['Lower chute ribs','Four per side','Three at X = -23, 0, +23 mm; lower face flanges added'],
    ['Body fixing rows','Rim and vertical lap fixings','Additional rows at Z38.5 and Z26.6, following the visible horizontal pattern'],
    ['Guards and solebar detail','Repeated small covers; flat outer web','Rounded inboard and wider outboard guards; tapered rod relief over retained chassis web']
],[CW*.24,CW*.29,CW*.47],y-13,8.45)
y=para('Five physical source definitions change: hopper/cradle, two operating-gear assemblies and two handbrake assemblies. The printable inventory stays at 21 parts plus two wheel-reference envelopes. Current R02 preservation checks cover the remaining source definitions and selected protected shell/interface features; the original R01 file remains unchanged.',M,y-14,CW,9.3,13.1)
y=para('<b>Variant boundary:</b> 2007 rebodied HAAs corroborate the four laps and brake geometry, but show different or missing guard covers [S12-S13]. Their condition is not mixed into the selected 1991 guard pattern. Exact hidden profiles and opposite-side handing remain inferred.',M,y-10,CW,9.3,13.1)
finish()

# 4 - Brake geometry: scaled evidence, adoption and limits.
y=head('The corrected handbrake','Scaled photographic interpretation')
y=para('The long central strip had been read as the handbrake. The photographs place the handbrake fulcrum at an offset V-hanger, followed by a low dogleg and the rise to the end rack. The central strip remains a separate cosmetic piece; its hidden depth and operation are unverified.',M,y,CW,9.8,13.8)
y=figure(OUT/'previews'/'HAA_R02_brake_comparison.png',M,y-13,CW,398,
    'Derived X-Z centreline comparison and calibrated observations. Source photographs are linked in the brief and are not reproduced. Decimal values record CAD controls, not survey precision.')
y=table(['Allowance / qualification','R02 value'],[
    ['Brake blade','0.55 mm through Y; 1.0 mm visible width. Fixed cosmetic geometry.'],
    ['Coordinate uncertainty','+/-1.5 mm in X; +/-0.8 mm in Z. Opposite-side handing is inferred.'],
    ['Guard controls','Pivots |X|11.5 / 39.2, Z17.2; adopted widths 7.8 / 8.6 and heights 4.7 / 4.5 mm. Local uncertainty about +/-1 mm.']
],[CW*.31,CW*.69],y-10,8.4)
y=para('The revision shortens the longitudinal fulcrum-to-tip span from 48.5 to 38.0 mm. This is an X-span comparison, not the curved centreline length. The mechanism remains fixed cosmetic detail. Small rods, guards and the solebar facing include resin allowances; their physical survival must be tested.',M,y-10,CW,9.0,12.6)
finish()

# 3 - Construction and preservation.
y=head('The native parts','Component definition')
y=figure(OUT/'previews'/'HAA_R02_side.png',M,y,CW,210,
    'Actual R02 side geometry: four sheet laps, three lower ribs, offset brake fulcrum and separate handbrake. The accepted main envelope and suspension remain.')
y=table(['Printable group','Qty','Construction and purpose'],[
    ['Hopper and cradle','1','Hollow upper shell, folded cheeks, three open chutes, rim, ties, end stays, locator tabs, seams and fixings'],
    ['Chassis','1','Channel frame, end decks, crossmembers, body sockets and provisional hook apertures'],
    ['Discharge door cassettes','3','Closed-position removable covers; keep separate for cleaning'],
    ['Buffers','4','Fixed heads, housings, flanges and visible fasteners'],
    ['Door / brake detail assemblies','2','Slotted solebar facings, rods, original-pattern guards, two V-hangers and separate cosmetic central strip'],
    ['Handbrake lever / rack','2','Corrected offset-fulcrum levers, low doglegs, handles and perforated racks'],
    ['Air equipment / end grabs','2 + 2','Reservoir and cylinder; separate small grab assemblies'],
    ['Suspension and axleboxes','4','Native spring sweeps, links, guards, keeper and blind bearing seat'],
], [CW*.29,40,CW*.71-40],y-14,8.6)
y=sub('Preserved reconstruction and original source',y-18)
y=para('The original had a 66.197 mm bearing-centre spacing, an 82.089 mm rim and two lower outlet regions. These became 73.000 mm, 100.000 mm and three chutes. The supplied file remains unmodified and embedded as a hidden reference. Its useful visual arrangement informed the rebuild; its triangulation is not used as manufacturing geometry.',M,y,CW,9.5,13.4)
y=para('The end-stay feet lie at |X|50.0 and join the end channel at Z29.96. This follows the lower photographic attachment while retaining a sound join to the adopted 60° end plane. The local photo-to-model residual is about 2 mm. R02 refines the visible fixing pattern. Exact rivet counts, concealed mechanisms and the three top ties still include modelling judgement.',M,y-10,CW,9.2,12.8)
finish()

# 4 - Assembly.
y=head('Assembly and interfaces','Practical sequence')
y=figure(OUT/'previews'/'HAA_R02_exploded.png',M,y,CW,278,
    'Exploded display from the same authoritative component definitions. Presentation offsets do not alter part geometry. Wheelsets shown below the chassis are reference only.')
steps=[
 ('1. Prove the resin allowances.','Print the coupon using the intended resin, layer profile and wash/cure process. Default body sockets use 0.15 mm clearance per side; choose a revised value only from the actual fit result.'),
 ('2. Prepare and inspect the separate parts.','Remove supports, clear the three chute openings and confirm that the thin walls, levers, spring detail and grabs survive handling. Leave the discharge doors off during body cleaning.'),
 ('3. Fit the running gear.','Measure the chosen wheels, axles and bearings. The 2.05 mm blind seats and 12.5 mm wheel envelopes are provisional. Trial one side, wheelsets and opposing suspension units before bonding the four carriers; verify free rotation.'),
 ('4. Fit the body to the chassis.','The four 3 × 2 mm tabs enter 3.30 × 2.30 mm sockets with 1.20 mm engagement. Feet land on the end decks. Dry-fit all four simultaneously before bonding.'),
 ('5. Add external equipment.','Glue the buffer flanges to the headstocks, operating-gear lands to the outer solebars, handbrake rack lands near the ends, and air-unit mounts below the decks. Use native assembled links to confirm side and end handedness.'),
 ('6. Complete and qualify.','Fit the doors and grabs after internal access is no longer needed. Confirm the chosen coupling arrangement, vehicle mass, buffer height, wheel back-to-back, curves and clearances before running.')
]
for a,b in steps:
    y=para('<b>'+a+'</b> '+b,M,y-12,CW,9.25,13.0)
finish()

# 5 - Resin trial.
y=head('Resin process and coupon','Manufacturing basis')
y=para('Formlabs specifies a 200 × 125 × 235 mm build volume for Form Studio 1 [S07]. Individual component envelopes fit nominally; a tilted, supported layout still needs PreForm review. Alpha Model Resin at 50 µm is the proposed manufacturer-supported starting profile [S08]. The actual resin choice and the physical performance of this wagon remain unconfirmed.',M,y,CW,9.6,13.6)
y=figure(ROOT/'coupon'/'coupon_preview.png',M,y-10,CW,196,
    'The R01 two-part coupon is retained unchanged, including its native file, two STLs and original validation. It tests clearances, grabs, rivets and walls; it is not a new R02 print trial.')
y=table(['Coupon feature','Options','What to record'],[
    ['3 × 2 mm tab and sockets','0.10 / 0.15 / 0.20 mm per side','One / two / three marker dots; slide, hold or bind after cure'],
    ['U-grab diameter','0.25 / 0.30 / 0.35 / 0.40 mm','Survival through support removal and handling'],
    ['Rivet diameter / relief','0.20 / 0.25 / 0.30 mm; 0.12 high','Distinct detail after primer and paint'],
    ['Wall thickness','0.60 / 0.80 / 1.00 mm','Straightness, cure distortion and handling']
], [CW*.29,CW*.32,CW*.39],y-13,8.7)
y=sub('Thin regions and slicer preparation',y-16)
y=para(f'The main <b>Wall = 0.8 mm</b> control offsets section profiles. {wall_scope} give <b>{wall_range}</b> at {len(walls["samples"])} selected locations; this is a spot-check range, not a global minimum. Suspension leaf sections are 0.23 mm, cosmetic relief is small, and nominal 0.35 mm grabs remain fragile until tested. Metal wire can replace the grabs. The R02 brake blade is 0.55 mm through Y and 1.0 mm wide in the side view; its handling strength remains untested.',M,y,CW,9.3,13.2)
y=para('Import individual STLs as separate parts and check millimetres. They retain assembled coordinates rather than bed-centred positions. Begin the body trial tilted, with its doors separate and all three throats open; put support contacts on hidden cradle surfaces where possible. Inspect islands, cupping, drainage and support access in PreForm. The 3MF is geometry only: it supplies no exposure, supports, orientation or printer job settings.',M,y-11,CW,9.3,13.2)
finish()

# 8 - Editing the native master, retaining the original control model.
y=head('Editing the FreeCAD master','Parametric controls')
y=para('Open <b>HAA_Hopper_R02.FCStd</b> in standard FreeCAD. Edit column B of <b>Parameters</b>, then recompute. Ordinary editing needs no build script or third-party workbench. Native_Construction holds the hidden source definitions; Assembled_View and Exploded_View use links to those same sources.',M,y,CW,9.8,13.8)
y=table(['Control group','Main aliases','Meaning'],[
    ['Prototype envelope','Wheelbase, HeadstockLength, LengthOverBuffers, BodyLength, BodyWidth, TopZ, BeltZ, EndSlope','Existing dimensions retained. Scale is descriptive: changing it alone does not rescale the model.'],
    ['Folds and interfaces','CornerFold, CornerDepth, Wall, FitClearance, TabLength, TabWidth, TabDepth','BeltLength is derived. Keep sensible fold/wall combinations; clearances are per side.'],
    ['Supports / bought hardware','BodyFootX, StayAttachFraction, AxleZ, BearingY, AxleBore','Accepted support geometry retained; measured hardware still needed.'],
    ['R02 brake path','BrakePivotX/Z, BrakeKneeX/Z, BrakeRiseX, BrakeHandleX/Z, BrakeRackX','Controls the offset fulcrum, dogleg, rise, tip and rack; both sides are linked to the same dimensions.'],
    ['R02 external details','BrakeBladeWidth, BrakeLeverThickness, BodyPanelPitch, LowerRibX, DetailRodDiameter, NearGuardX, FarGuardX, GuardPivotZ','Shape placement and resin allowances. BodyPanelPitch is 0.134 x BodyLength.'],
    ['Small details / display','RivetDiameter, RivetRelief, SpringLeaf, GrabDiameter, ExplodeGap','Retained fine-detail controls and presentation spacing.']
],[CW*.23,CW*.42,CW*.35],y-14,8.2)
y=sub('Measured R02 edit and restore checks',y-16)
edit_rows=[]
for alias,entry in edit_results.items():
    probes=[v for v in entry.get('checks',[]) if 'probe' in v]
    observations=[]
    for probe in probes[:2]:
        q=probe['probe'];observations.append(q['object']+': '+q['measure'])
    if not observations:observations=['Link movement; physical source geometry unchanged']
    edit_rows.append([alias,entry['old_text'].removeprefix(chr(39)).removeprefix('=')+' to '+entry['new_text'].removeprefix(chr(39)).removeprefix('='),entry['status']])
y=table(['R02 control tested','Actual edit','Result'],edit_rows,[CW*.36,CW*.50,CW*.14],y,8.2)
y=para('The accompanying R02 record supplies measured geometric probes, linked-view checks and restoration for these edits. Values were restored before save, close and reopen. R01 separately tested BodyLength, Wall, FitClearance, Wheelbase, RivetDiameter and ExplodeGap; those historical checks are not relabelled as new R02 tests.',M,y-12,CW,8.9,12.4)
y=para('Hide Assembled_View before showing Exploded_View, then fit the view. Source geometry is not moved by presentation offsets. Export physical source definitions, never duplicated links. Native display settings remain 0.01% deviation and 5 degrees; actual native viewport visual inspection is NOT RUN.',M,y-9,CW,8.9,12.4)
finish()

# 9 - Verification: current R02 records and explicitly retained historical evidence.
y=head('Verification record','Measured results and limits')
sketches=native['phases']['baseline']['sketches']
step=exports['STEP'];three=exports['3MF']
triangles=exports['summary']['triangles']
y=table(['Check','Actual record and scope','Status'],[
    ['R02 native sources',f'{physical_count} valid printable single solids; {reference_count} valid reference solids','PASS'],
    ['R02 native construction',f"{sketches['fully_constrained']} / {sketches['total']} fully constrained sketches; no custom Python proxies or bare frozen Part::Feature sources",'PASS'],
    ['R02 preservation',f'{changed_count} changed sources; {protected_count} source/feature preservation comparisons; R01 file hash unchanged',preservation['status']],
    ['R02 linked views / edits',f'{links_count} linked instances; {edit_count} measured edit/restore checks','PASS'],
    ['R02 interference',f"{interference['total_pairs']} pairs: {interference['physical_pairs']} physical, {interference['reference_involving_pairs']} involving references; threshold {interference['threshold_mm3']:.5f} mm3",interference['status']],
    ['R02 restore / reopen','Disposable copy saved, closed, reopened and recomputed; original R02 master hash unchanged',native['phases']['clean_reopen']['status']],
    ['R02 actual STL readback',f'{physical_count} closed, single-component meshes; consistent orientation; {triangles:,} triangles','PASS'],
    ['R02 STEP round trip',f"{step['reimport_solid_count']} valid solids; {step['sample_count']:,} boundary samples; max sampled distance {step['maximum_sampled_boundary_distance_mm']:.2g} mm",step['status']],
    ['R02 3MF readback',f'{physical_count} objects / build items; millimetres, matching mesh count and bounds',three['status']],
    ['Wall spot measurements',f'{wall_scope}: {len(walls["samples"])} locations, {wall_range}; no global minimum claim','R02' if wall_is_r02 else 'R01 retained'],
    ['Unchanged R01 coupon','Original two-part CAD/STL validation, four edits and reopen checks retained; no new physical test','R01 retained'],
    ['Native display / viewport','Display settings saved and reopened. Actual native viewport visual inspection unavailable','SET / NOT RUN'],
    ['PreForm / physical process','Supported layout, slicing, resin survival, fit, strength and running tests','NOT RUN'],
],[CW*.25,CW*.61,CW*.14],y,8.25)
y=sub('What these checks establish',y-15)
y=para(f"STEP comparison checks solid validity, optimal bounds, centroids and bidirectional trimmed-boundary samples. The largest component volume difference was {step['maximum_relative_volume_error']*100:.6f}%; maximum sampled boundary distance was {step['maximum_sampled_boundary_distance_mm']:.2g} mm, against the 0.005 mm criterion. Small integration differences are assessed with those geometric checks; sampling is not a global surface-error proof.",M,y,CW,9.1,12.7)
y=para('Restoration retains tight dimensional and mass checks, with exact lost/gained native-shape comparisons where integration drifts. Read each JSON record and its source and scope. Retained R01 wall/coupon evidence is labelled above; no historical check, unrun viewport inspection or unperformed print trial becomes a new R02 pass.',M,y-10,CW,9.1,12.7)
finish()

# 8 - Sources and consequential uncertainty.
y=head('Sources and remaining decisions','Provenance')
y=para('Accessed 24 November 2026. The completed brief retains full source URLs, original-file identity, trace assumptions and current verification records. Photograph credits: Simon Burrell / LTSV for [S10-S13].',M,y,CW,8.8,12.2)
sources=[
 ('S00','BR 3D Modelling Reference Pack R01, 22 November 2026.','Core standard and fine-detail railway profile; applied with the user’s resin override. This is the construction standard, not an HAA drawing.'),
 ('S01','Science Museum Group - prototype HAA 350000.','29 ft 8 in over buffers; overall width is not a certified shell width.','https://collection.sciencemuseumgroup.org.uk/objects/co207788/prototype-british-railways-merry-go-round-hopper-coal-wagon-1964'),
 ('S02','Polach et al. (2007) - coal-wagon kinematic excitation.','Indexed Figure 5 text: 18 ft 3 in wheelbase, 26 ft 3 in headstocks. Drawing pixels unavailable; conflicting buffer-length extraction rejected.','https://experimentalni-mechanika.cz/en/konference/konference/2007.html?download=574%3Acomputer-simulations-of-the-coal-wagon-laboratory-kinematic-excitation'),
 ('S03','RAIB Report 02/2008 - King Edward Bridge.','Page 11 paragraph 29: three chutes, welded chassis and riveted body. Repeated 5,562 mm wheelbase accepted over isolated inconsistent 5,662 mm.','https://assets.publishing.service.gov.uk/media/547c9032e5274a428d00017f/R022008_080131_King_Edward_Bridge.pdf'),
 ('S04','EWS / Stuart Boner - Making way for freight.','Slides 9 and 11: operator photograph, 9.04 m length and 60° end slope.','https://www.rcea.org.uk/ClientArea/files/Past_Seminars/MakingWayforFreightSeminar2003/Stuart_Boner.pdf'),
 ('S05','National Wagon Preservation Group - Project MGR.','Owner photographs of 350002, 354966 and 351500 supply trace and visible-detail evidence. Original/replacement body condition is not certified.','https://www.nwpg.co.uk/about-1-1'),
 ('S06','Paul Bartlett - HAA photograph galleries.','Gallery text identifies published scale drawings. Direct photographs were inaccessible and were not used for the numerical trace.','https://paulbartlett.zenfolio.com/brhaapre80'),
 ('S07-S08','Formlabs - Form Studio 1 / Alpha Model.','Official 200 x 125 x 235 mm build volume and proposed 50 micrometre material-profile basis. Actual resin choice and model-specific performance remain unconfirmed.','https://formlabs.com/uk/products/form-studio-1-professional-founders-edition/'),
 ('S09','LTSV - HAA profile supplied by the user.','Links the production history and photographic references.','https://www.ltsv.com/w_profile_007.php'),
 ('S10-S11','LTSV photos 9338 and 9352 - 355613 / 350380.','Blyth, 6 July 1991. Selected original-HAA guard pattern; corroboration for laps, ribs and solebar detail.','https://www.ltsv.com/rd/photo_view.php?id=9352&size=XL'),
 ('S12-S13','LTSV photos 9343 and 9345 - 354846 / 354698.','Cardiff, 16 April 2007. Rebodied comparison views; guard differences and missing covers are not adopted wholesale.','https://www.ltsv.com/rd/photo_view.php?id=9343&size=XL')
]
for s in sources:
    y=para('<b>['+s[0]+'] '+escape(s[1])+'</b> '+escape(s[2]),M,y-8,CW,8.25,11.2)
    if len(s)>3:
        label='Open primary source' if s[0]!='S06' else 'Open gallery and drawing references'
        y=para('<link href="'+escape(s[3],{'"':'&quot;'})+'" color="#16618A">'+label+'</link>',M,y-2,CW,7.7,10)
y=sub('Consequential uncertainties',y-13)
y=para('This unnumbered model combines available HAA evidence. The exact body batch and date, shell width and corner depth, concealed equipment, complete pipework and coupling interfaces remain unverified. Bought wheelsets, bearings and coupling choice require actual measurements. Full drawing verification, global minimum-wall analysis, resin selection, native viewport review, PreForm checks, supported layouts and physical trials remain incomplete.',M,y,CW,8.7,12.0)
y=para('Use the coupon and the editable controls to qualify the resin allowances before committing to a wagon print. The supplied dimensions document the engineering decisions; their decimal precision does not turn photo estimates into measured prototype dimensions.',M,y-8,CW,8.7,12.0)
finish()
c.save()
(VAL/'guide_build_record.json').write_text(json.dumps({'guide':DEST.name,'pages':page,'r02_source_sha256':master_sha,'native_validation_source':native['source_master'],'native_validation_sha256':hashlib.sha256((VAL/'master_validation.json').read_bytes()).hexdigest(),'export_validation_sha256':hashlib.sha256((OUT/'export_validation.json').read_bytes()).hexdigest(),'wall_record':str(wall_path),'wall_evidence_is_r02':wall_is_r02,'coupon':'Unchanged R01 artifact and historical validation','input_image_sha256':{f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted((OUT/'previews').glob('*.png'))},'visual_pdf_review':'Recorded separately in validation/guide_visual_review.json after rendering'},indent=2)+'\n')
print(str(DEST))
print('pages',page)
