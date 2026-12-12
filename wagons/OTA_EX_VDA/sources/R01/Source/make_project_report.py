#!/usr/bin/env python3
"""Build the illustrated project report from final evidence and actual mesh views.
Requires ReportLab and Pillow. It does not alter CAD or repair exports.
"""
from pathlib import Path
import csv, hashlib, json, math, re
from collections import Counter
from xml.sax.saxutils import escape
from reportlab.pdfgen import canvas
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak, KeepTogether
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from PIL import Image as PILImage

ROOT=Path(__file__).resolve().parents[1]
def read(name):return json.loads((ROOT/name).read_text())
def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
BLUE=colors.HexColor('#315b78');INK=colors.HexColor('#253139');GREY=colors.HexColor('#edf0ef');AMBER=colors.HexColor('#fff1d9')
FONT='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
pdfmetrics.registerFont(TTFont('Body',FONT));pdfmetrics.registerFont(TTFont('BodyBold',FONT.replace('.ttf','-Bold.ttf')))
pdfmetrics.registerFontFamily('Body',normal='Body',bold='BodyBold',italic='Body',boldItalic='BodyBold')
styles=getSampleStyleSheet()
styles.add(ParagraphStyle(name='P',fontName='Body',fontSize=9.25,leading=13.0,textColor=INK,spaceAfter=6))
styles.add(ParagraphStyle(name='SmallP',parent=styles['P'],fontSize=7.6,leading=10.3,spaceAfter=4))
styles.add(ParagraphStyle(name='Cell',parent=styles['P'],fontSize=8.1,leading=10.7,spaceAfter=0))
styles.add(ParagraphStyle(name='H',fontName='BodyBold',fontSize=18,leading=23,textColor=BLUE,spaceAfter=12))
styles.add(ParagraphStyle(name='Sub',fontName='BodyBold',fontSize=11.1,leading=15,textColor=BLUE,spaceBefore=8,spaceAfter=6))
styles.add(ParagraphStyle(name='TitleP',fontName='BodyBold',fontSize=28,leading=33,textColor=BLUE,spaceAfter=9))
story=[]
def p(text,small=False):story.append(Paragraph(text,styles['SmallP' if small else 'P']))
def h(text):story.append(Paragraph(text,styles['H']))
def sub(text):story.append(Paragraph(text,styles['Sub']))
def page(title):
    if story:story.append(PageBreak())
    h(title)
def table(rows,widths=None):
    data=[[Paragraph(('<font color="white"><b>'+escape(str(v))+'</b></font>') if i==0 else escape(str(v)),styles['Cell']) for v in row] for i,row in enumerate(rows)]
    t=Table(data,colWidths=[v*mm for v in widths] if widths else None,hAlign='LEFT',repeatRows=1)
    t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),BLUE),('TEXTCOLOR',(0,0),(-1,0),colors.white),
      ('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,GREY]),('VALIGN',(0,0),(-1,-1),'TOP'),
      ('LEFTPADDING',(0,0),(-1,-1),6),('RIGHTPADDING',(0,0),(-1,-1),6),('TOPPADDING',(0,0),(-1,-1),5),('BOTTOMPADDING',(0,0),(-1,-1),5),
      ('LINEBELOW',(0,0),(-1,0),.5,BLUE)]))
    # Paragraph colours are explicit, so colour the header paragraphs themselves.
    for v in data[0]:v.style=ParagraphStyle(name='HeadCell',parent=styles['Cell'],fontName='BodyBold',textColor=colors.white)
    story.append(t);story.append(Spacer(1,6*mm))
def fig(file,width=180,maxheight=120,caption=None):
    path=ROOT/file;im=PILImage.open(path);w,h0=im.size;s=min(width*mm/w,maxheight*mm/h0)
    story.append(Image(str(path),width=w*s,height=h0*s,hAlign='CENTER'))
    if caption:p(caption,True)
def note(text):
    t=Table([[Paragraph(text,styles['P'])]],colWidths=[180*mm]);t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),AMBER),('BOX',(0,0),(-1,-1),.5,colors.HexColor('#d7ad61')),('LEFTPADDING',(0,0),(-1,-1),9),('RIGHTPADDING',(0,0),(-1,-1),9),('TOPPADDING',(0,0),(-1,-1),8),('BOTTOMPADDING',(0,0),(-1,-1),6)]));story.append(t);story.append(Spacer(1,5*mm))

def provenance(mf):
    rows=[]
    for c in mf['parts']:
        ident=c['id'];raw_decision=c.get('reuse','new')
        decision='reused unchanged' if raw_decision=='reused unchanged' else 'modified' if raw_decision.startswith('modified') else 'new'
        src='VDA R01 native component and source/donor_vda/vda_chassis.py' if decision=='reused unchanged' or ident.startswith(('Headstock_','Structural_Floor','Disc_Brakes_','Handbrake_')) else 'New OTA Ex-VDA construction; VDA profile/construction method' if ident.startswith('Retained_End_') else 'New OTA Ex-VDA construction'
        if c.get('reference'):src='VDA R01 non-printing hardware envelope / proposed wire route'
        evidence='OT002A / VD001A principal dimensions and equipment type; local and hidden selected-wagon detail remains inferred.'
        reason=c['description']
        if ident.startswith(('Stanchion_','Socket_Rail_','Strap_Reel_')):evidence='T200945 photograph and calibrated station trace; near-side form observed, far-side structure inferred; local sections and fittings approximate.'
        if ident.startswith('Deck_Panel_'):evidence='Retained floor/type evidence; selected loaded photograph conceals board pattern. Manufacturing core/deck split is deliberate.'
        if ident.startswith('Retained_End_'):evidence='Retained van-end form photographed; End A one visible intermediate rib with occlusion uncertainty, End B two-rib type inference; local inner seams approximate.'
        if ident=='Handbrake_L':evidence='Selected photo trace: pivot -12.4, guide 22.5, grip 27.0 mm, approximately +/-1.5 mm; donor pose changed.'
        if c.get('coupon'):evidence='Manufacturing trial, not prototype equipment. Same native interfaces or explicit allowance alternatives.'
        if c.get('option'):evidence='Representative modelling option; not the photographed timber load.'
        rows.append({'part_id':ident,'decision':decision,'source':src,'compatibility_evidence':evidence,'reason':reason,
          'physical_or_historical_fit_status':'PROVISIONAL where inferred; physical fit NOT RUN','process':c['process'],'native_object':c['object_name'],
          'reference_only':bool(c.get('reference')),'coupon':bool(c.get('coupon')),'load_option':bool(c.get('option'))})
    path=ROOT/'reports/component_provenance_and_compatibility.csv'
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    (ROOT/'reports/component_provenance_and_compatibility.json').write_text(json.dumps(rows,indent=2))
    return rows

def header(c,d):
    c.setFillColor(BLUE);c.rect(0,A4[1]-5*mm,A4[0],5*mm,fill=1,stroke=0)
    c.setFont('Body',7);c.setFillColor(INK);c.drawString(15*mm,9*mm,'BR 3D MODELS  /  OTA EX-VDA R01  /  26 NOVEMBER 2026')
    c.drawRightString(195*mm,9*mm,str(d.page))

def main():
    mf=read('verification/build_manifest.json');native=ROOT/'OTA_ExVDA_R01.FCStd';nativehash=digest(native)
    baseline=read('verification/independent_baseline.json');edits=read('verification/independent_edits.json');reuse=read('verification/independent_reuse.json')
    ex=read('verification/export_readback.json');regen=read('verification/clean_regeneration.json');inv=read('reports/parameter_dependency_inventory.json');mass=read('reports/mass_and_ballast_assessment.json')
    assert not mf['errors']
    for v in [baseline,edits,reuse]:
        assert v['status']=='PASS' and v['master']['sha256_before']==nativehash,(v.get('phase'),v.get('status'),'stale master')
    assert ex['status']=='PASS' and ex['source_hashes']['native_fcstd']==nativehash
    assert regen['status']=='PASS' and regen['sha256_before'][0]==nativehash
    assert inv['native_file_unchanged_during_audit'] and inv['native_sha256_at_open']==nativehash
    rows=provenance(mf);counts=Counter(c['reuse'] for c in mf['parts']);vehicle=[c for c in mf['parts'] if not any(c.get(x) for x in ['reference','coupon','option'])]
    partvol={p:sum(c['volume_mm3'] for c in vehicle if c['process']==p)/1000 for p in ['resin','fdm']}
    low=partvol['resin']*1.15+partvol['fdm']*1.24;high=partvol['resin']*1.25+partvol['fdm']*1.24
    parameters={r[0]:r[1] for r in mf['rows']}
    pnames={c['name']:c for c in baseline['checks']}
    print_parts=read('exports/export_manifest.json')['parts'];triangles=sum(c['print_triangles'] for c in print_parts)
    curve=read('reports/curve_geometry_assumptions.json')

    story.append(Paragraph('OTA Ex-VDA R01',styles['TitleP']))
    p('<b>Prototype, construction, manufacture and digital verification</b><br/>OO • 1:76.2 • multipart native FreeCAD model')
    fig('views/01_empty_assembled.png',maxheight=115)
    note('<b>Historical qualification.</b> This release reconstructs the undated photograph of <b>T200945 at Mossend</b>, with its blue/grey and yellow Kronospan treatment. It does not establish a 1988–89 date. The individual conversion date, full opposite-side equipment and several end details remain unresolved. The user-authorised fallback has been used; no preferred date has been invented.')
    table([['Delivery basis','Result'],['Editable construction',f"{len(vehicle)} printed vehicle components; seven coupons; two optional load trays; three non-printing hardware references."],['Digital release','Native geometry, ordinary recompute, restoration/reopening, source regeneration and actual STEP/STL/3MF readback passed the stated checks.'],['Physical release','Printing, washing, curing, hardware measurement, fit, durability, transfers, loading and track running: NOT RUN.']],[42,138])
    p('<b>Applied standard:</b> BR 3D Modelling Reference Pack R01, its Fine-Detail Railway Models profile and relevant core requirements for source evidence, native recompute, explicit interfaces, manufacture, display/export controls and verification. The resin/FDM brief adapts its process defaults. The preserved VDA R01 supplies the principal construction and type-based components; OCA-derived OTA 112380 T01 remains separate and unchanged.',True)

    page('1  Selected wagon and condition')
    fig('references/T200945_Mossend_TomSmith_reference.jpg',maxheight=111,caption='P01. T200945, Mossend, Tom Smith / Martyn Read collection. The inspected caption contains no capture date. Reference photograph used for construction analysis; photographer’s rights remain with the copyright holder.')
    table([['Item','Supported conclusion'],['Original identity','200945; batch 200650–200979; BR Ashford, lot 3855, built 1976; original VDA-E. Individual build day/month not found. [S02, S03]'],['Original design','VD001A Issue 3; original diagram 1/284 (allocated); long-link suspension, 860 mm wheels, air-disc and hand-lever brakes. The actual diagram was inspected. [P04]'],['OTA identity','Individual listing records OTA / OT002A by 1 August 1994 and OTA-D / OT002A in later records. No supported subsequent design change was established. [S02]'],['Conversion','The 1988 Cardiff Cathays programme is the relevant fleet context. Individual programme membership, exact works order and completion date remain inferred; no conversion card was recovered. [S06, S07]'],['Operating evidence','The photograph directly shows a substantial timber load at Mossend. It does not identify its date, train, consignment, destination or a particular revenue working. [P01]']],[34,146])
    p('The painted T prefix suggests a Transrail-era or later condition, rather than proving a precise date. Selection followed inspection of an actual wagon photograph and its individual record; it did not follow a commercial-model number. The early red alternative was investigated at fleet level but could not be established for this individual in a consistent dated condition.')

    page('2  Drawings, dimensions and datums')
    p('The actual BR Book 320 sheets <b>OT002A Issue 1</b> and <b>VD001A Issue 3</b> were inspected, including a second VD001A scan. The referenced detailed drawings <b>W1969</b> and <b>F-A1-7832</b> remain uninspected leads. A Book 320 diagram is not the detailed works drawing. The preserved VDA pack’s 1/264 transcription is corrected to 1/284 in this new project only. [P04, P05]')
    table([['Datum','Prototype mm','OO / result mm'],['Over buffers','11,250','147.637795'],['Headstock front spacing','10,210','133.989501'],['Axle centres / wheelbase','6,320','82.939633'],['Published overall width','2,692','35.328084; final fittings contained'],['Inside end faces','10,157','133.293963'],['Clear between stanchion inner faces','2,366','31.049869 nominal'],['Deck above rail','1,199','15.734908'],['Buffer centres above rail','1,041','13.661417'],['Transverse buffer centres','1,740','22.834646'],['Buffer projection / head diameter','520 / 457','6.824147 / 5.997375'],['New prototype wheel diameter','860','11.286089 exact; 11.500 candidate used']],[75,35,70])
    p('The exact model wheel would be 11.286 mm. PS34 supplies an 11.5 mm candidate, a deliberate +0.214 mm diameter adjustment. Floor and buffer datums remain independent of that choice. The nominal 24.5 mm axle length and 2 mm shaft come from the supplier; tread width, flange profile, back-to-back and effective pinpoint geometry remain provisional. [H03]')
    p('<b>Coordinates:</b> X runs along the wagon, Y across it, Z above the rail plane. The origin lies halfway between the axles at rail height. End A is negative X; the photographed Side L is negative Y. All native and exchange geometry uses millimetres. STEP retains these assembly coordinates; print STL files use recorded orientations and bed-relative placement.')
    p('The end-panel crown is a 3,700 ±100 mm photographic/type estimate; stanchion height is approximately 2,100 ±200 mm. The native baseline uses 27.6 mm stanchions, a 1.80 ×1.30 mm section and 0.70 mm end panels. These are qualified inferences or manufacturing dimensions, not extra dimensions recovered from the diagrams.')

    page('3  Conversion decisions and photographic tracing')
    table([['Issue','Decision and limit'],['Eight versus ten posts','The selected photo supports eight broad near-side stanchions, counted separately from the end posts. OT002A Issue 1 shows ten. Error, variation and later alteration cannot be distinguished. Sixteen is the model count, not a photographed whole-wagon count.'],['Opposite side / vacant pockets','The load conceals the full far-side arrangement. Eight independently controlled far-side stations form a working structural reconstruction. No vacant pocket is securely resolved; this does not prove zero vacant pockets.'],['Retained ends','End A shows one unambiguous intermediate rib. The visible outer posts are interpreted as corners, although the neighbouring wagon obscures the far edge. End B retains two diagram-type intermediates as an explicit independent inference. No historical alteration is claimed.'],['Suspension variants','Use ordinary OT002A long links and air discs. OT002B experimental suspension, 201070 (former VHA prototype), 200944 (Forestry Commission) and later OT003 families are not treated as interchangeable evidence.'],['Livery','Use this photographed blue/grey Kronospan finish with yellow lower posts. OCA OTA 112380’s Thames Board treatment supplies no colour or end-geometry authority.'],['Dates','Fleet histories disagree over March/April 1988. Neither establishes 200945’s conversion month. A van photograph taken before conversion cannot establish its later OTA equipment.']],[43,137])
    p('The longitudinal trace uses a one-dimensional projective fit, calibrated to the 10,210 mm headstock spacing and 6,320 mm wheelbase. Its four anchor residuals are about 3–5 pixels; they are not independent validation. The near-side post stations are <b>−59.5, −42.1, −23.4, −6.1, 12.0, 27.8, 45.2 and 61.1 mm</b>. Allow approximately ±1.2 mm per station for picking and projection uncertainty.')
    p('Eight reel stations form four pairs at <b>−53.2, −45.9, −16.2, −9.4, 18.3, 24.4, 51.0 and 57.8 mm</b>. The selected handbrake trace places the pivot at −12.4, guide at 22.5 and grip at 27.0 mm, approximately ±1.5 mm. This replaces the VDA donor’s 4/38/42 mm pose. The pivot is less clear than the guide and grip.')
    p('Known dimensions used for calibration are not reported as independently measured from the photograph. No full camera calibration, distortion solution, stereo reconstruction or statistically estimated measurement error was completed. Full trace inputs, equations, pixel picks and limits accompany the model in photo_trace_T200945.json.')

    page('4  Prototype-to-model feature inventory')
    table([['Feature','Model / evidence status'],['Observed side','Eight separately placed broad posts, heels/pockets, blue fascia, number panel and eight reels. Counts supported; local sections and retention detail inferred.'],['Far side','Separate eight-position controls. Structural completion inferred; no unseen reels or lettering copied. The retained type-based handbrake remains explicitly unverified.'],['End A exterior','Curved retained panel, one visible intermediate rib, corner interpretation, two transverse members, capping/removal edge and supported fixings. Local widths and full outline qualified.'],['End B / inner faces','Curved profile and exposed panel faces completed from type and engineering inference. Seams, fixing schedule and far-end bracket handedness not individually established.'],['Deck and floor edges','Two removable panels with transverse board joints and local attachment notches. Selected photograph hides the empty floor: board pitch, fixings and repairs are unresolved.'],['Conversion structure','New socket rails and model cross-members support the empty wagon. Removed van sides, doors and roof are not simply hidden original body parts. Exact conversion reinforcement/scars unresolved.'],['Post details','Reinforced rectangular approximation; open/closed prototype section, sockets, locking pins and exact lifting-eye pattern remain uncertain. Model replaceability is not proof of prototype removability.'],['Brakes / suspension','Long-link, roller-box and air-disc type supported by actual diagrams and visible running gear. Cosmetic rotor/caliper details and hidden pneumatic layout remain type/engineering inference.'],['Restraint routing','Photo shows bands rising from low drums over the timber. Unseen anchors and empty-wagon strap stowage remain unknown. Thin removable tape straps are a modelling option.'],['Markings / damage','Readable OTA T200945 24T and two observed outlined KRONOSPAN marks only. Small tare/warning text omitted as unreadable. No mirrored rust, damage or unobserved logos.']],[40,140])
    p('This inventory separates structural completeness from historical certainty. A feature being present in valid CAD does not make its detailed prototype interpretation verified. The empty deck and inner ends are fully modelled for manufacture, but their selected-wagon detail remains qualified.')

    page('5  Comparison views')
    fig('views/14_photo_comparison.png',maxheight=102)
    fig('views/03_side_L.png',maxheight=83)
    p('The upper view shows the observed Side L and End A from an approximate comparison direction. It is not a calibrated photographic overlay. The side elevation makes the independently positioned posts, paired reels and revised handbrake readable. Actual exported mesh vertices produce every model view; paint and transfer masks add no raised geometry.')
    p('The selected photograph is loaded, whereas the principal delivery configuration is empty. The model therefore exposes several areas that the photograph cannot verify. The separate load-option view identifies its representative status explicitly. CAD colours interpret an aged photograph and are not measured paint-standard matches.')

    page('6  Orthographic review')
    fig('views/15_six_views.png',maxheight=224)
    p('Both sides, both ends, the open deck and the underframe use the same final component definitions. The far-side and far-end limits remain the same in every view; presentation does not turn them into observed evidence.',True)

    page('7  Native model, controls and provenance')
    p(f"The saved FreeCAD document contains <b>{inv['native_object_count']} native objects</b>, including 48 fully constrained sketches. Stock Part, Sketcher, Spreadsheet and App::Link features carry the construction. No custom Python proxy or external builder is required for ordinary edits and recompute. The builder is supplied for clean regeneration.")
    table([['Document group','Purpose'],['Parameters','133 named values, with sources and edit meanings. Driving, derived, reference and presentation roles are recorded separately.'],['ComponentDefinitions','56 printable vehicle parts; native source definitions.'],['Assembled / Exploded','Links to those same source definitions and hardware references. Explosion changes placements only.'],['BoughtComponents','Wheel/axle/flange, coupling and wire envelopes; not production printed hardware.'],['TrialCoupons / LoadOptions','Seven trial pieces and two optional lift-out trays.'],['LoadReferences / ModelNotes','Representative log envelopes, source qualifications, datums and manufacturing limits.']],[49,131])
    p('The dependency audit identifies 120 driving and seven derived vehicle aliases, one tray control, two reference-only controls and one presentation control. BodyMountClearance and EndPostSpacing remain on disconnected legacy construction objects; they do not change a final OTA part. Fixed topology includes eight post stations per side and 24 board-joint cutters per deck half. Count changes require source/native feature editing.')
    table([['Ordinary edit','Measured response / restoration'],['FrameLength +2.00 mm','Actual length over buffers +2.000000 mm; valid native geometry and linked presentations; restored.'],['Wheelbase +2.00 mm','Actual bearing-cup axes +2.000000 mm; restored.'],['StanchionHeight +1.00 mm','All 16 actual post tips +1.000000 mm; restored.'],['PocketClearance +0.05 mm per side','All 16 openings enlarge +0.100000 mm in both rectangular axes; restored.']],[65,115])
    p('The actual VDA, OTA 112380, OCA T05, VBB R02 and VBA R01 native projects, source and relevant verification records were inspected. No OCA chassis, end or nine-station layout was transplanted. Every delivered component has an individual provenance row in component_provenance_and_compatibility.csv. Unchanged geometry is checked by bidirectional native subtraction against the actual VDA file; this confirms geometry identity, not otherwise hidden dated equipment.')

    page('8  Assembly overview')
    fig('views/02_exploded.png',maxheight=139)
    sub('Prepare and establish the underframe')
    p('<b>1.</b> Print the fit coupons in the intended materials and orientations. Wash and cure resin fully before measuring. Establish the actual bearing body/flange, screw head, wheel back-to-back, pinpoint and strap-detail results. Record changes in the supplied parameters before re-exporting.')
    p('<b>2.</b> Finish the structural FDM floor flat. Trial-fit the four bearing carriers with the measured bearings and two complete metal wheelsets. Use the proposed M1.6 ×4 countersunk carrier screws through the top seats. Confirm freedom and endplay before fitting cosmetic suspension.')
    p('<b>3.</b> Attach solebars, headstocks and the separate long-link/axlebox details to the structural core. Check the buffer datums and four buffer spigots. Keep glue out of bearing cups, wheel clearances and removable carrier screws.')
    p('<b>4.</b> Fit the cosmetic disc-brake packs after wheelsets, using their upward entry slots. Their attachment must remain reversible. Thread the proposed 0.55 mm air wire through the 0.75 mm channels before forming end bends; fit the reservoir, actuator and distributor as labelled inferred equipment.')
    p('The exploded view changes presentation positions only. It is not a literal order of straight-line insertion, and it does not establish physical tool access by itself. The component names in the native tree and individual export filenames identify each part.')

    page('9  Ends, deck, posts and servicing')
    fig('views/10_end_inner.png',width=100,maxheight=99)
    p('<b>5.</b> Paint chassis, timber deck, end faces and fittings separately. Bolt each end to its two feet from below. The native feet use 1.25 mm resin pilots and 1.80 mm floor clearance bores. Select/shorten M1.6 screws to the measured seat: roughly 1.7–1.8 mm under-head engagement length is a starting estimate, not a verified bought fit. Heads may project below the shallow relief.')
    p('<b>6.</b> Seat the two removable deck panels at the drawing’s floor height, around the end feet and pocket notches. Their underside reliefs clear the countersunk carrier heads. Use a reversible tack method if retention is needed; permanent bonding would defeat bearing access.')
    p('<b>7.</b> Attach socket rails to the core with the ends square. Insert approximately 0.60 mm brass rod into each 0.70 mm through bore after its washing/fit trial. Trim rods below the top detail. Seat posts individually; their concealed model joints allow replacement. These model joints do not determine the prototype retention mechanism.')
    p('<b>8.</b> Fit the eight observed-side reels into their native rebates, then lamp fittings and the selected transfers. Keep the far-side unresolved markings blank. Empty-wagon strap stowage is not photographed; any rolled/stowed tape is a labelled modelling choice.')
    p('<b>Servicing:</b> remove any load and tape straps, lift the relevant deck panel, undo the carrier screws and remove the reversible cosmetic brake pack. Withdraw the carrier and complete axle/wheelset. The sequence has nominal geometric clearance; hands-on assembly and driver access remain NOT RUN.')
    note('The empty wagon has its own core, socket rails, screwed ends and reinforced posts. A timber load does not locate or brace these parts. Digital connectivity demonstrates the intended load path; it does not certify post durability, resin-thread strength or long-term straightness.')

    page('10  Manufacturing brief and clearances')
    table([['Process / target','Baseline and status'],['Formlabs Form Studio 1','200 ×125 ×235 mm envelope. Visible resin parts; Alpha Model Resin V1 at 50 µm first trial, 30 µm detail comparison. The process is a project target; actual stocked resin, exposure, shrinkage and cured fits remain unconfirmed. [H01, H02]'],['Bambu Lab X1C','256 mm nominal cube, 0.4 mm nozzle; 0.12 mm unfilled PLA trial for structural floor, carriers, bearing/seat coupons and optional trays. Actual slicing and print settings NOT RUN. [H05]'],['Resin print orientation','Recorded candidate transforms lean ends, deck and posts to keep visible faces away from direct support contact. Supports, raft, drainage, washing and curing must be reviewed in the actual slicer.'],['Geometry-only 3MF','Five resin layouts and one FDM layout. Resin geometry reserves 10 mm each bed edge and 20 mm total between bounding boxes; 6 mm vertical support allowance. FDM uses 5 mm edge/gaps. No supports, exposure, profile, layers or toolpaths supplied.']],[46,134])
    table([['Interface','Defined allowance / dimension'],['Post into rectangular socket','0.15 mm PER SIDE; baseline opening 2.10 ×1.60 mm around a 1.80 ×1.30 mm post.'],['Brass into post','0.60 mm rod /0.70 mm bore: 0.10 mm DIAMETRAL, 0.05 mm RADIAL.'],['End toes / deck edges','0.15 mm PER SIDE. The centre deck seam is 0.15 mm TOTAL.'],['Buffer spigot','1.10 mm peg /1.40 mm hole: 0.15 mm RADIAL clearance.'],['Air wire','0.55 mm wire /0.75 mm channel: 0.10 mm RADIAL clearance.'],['Bearing trial','2.15 mm diameter ×2.8 mm pocket; 3.2 mm ×0.4 mm flange recess. Actual 4M63 dimensions are unmeasured.'],['Carrier screw seat','3.20 →1.90 mm diameter 90° countersink, 0.65 mm deep; 3.50 mm diameter ×0.15 mm deck underside relief.']],[58,122])

    page('11  Strength, fine detail and coupons')
    fig('views/11_stanchion_reels.png',maxheight=105)
    p('The post through-bore vents through the top opening as well as the foot. This supplies a possible washing route; the full-height 27 mm passage still needs a real wash/cure trial. The 8 mm foot coupon alone cannot prove drainage. Do not seal liquid resin into a bore with a brass core.')
    table([['Critical area','Digital dimension / inspection coverage'],['Reinforced posts','All 16 mid-body sections sampled: 0.55 mm material beside the bore along X, 0.30 mm along Y. Eye ligaments and every local transition were not globally thickness-analysed.'],['Deck / screw relief','0.65 mm deck, 0.50 mm above the local head relief and 0.40 mm where a 0.10 mm board groove crosses it.'],['FDM core / countersink','0.85 mm principal core; 0.20 mm below the countersink throat. Trial low-torque strength is required.'],['Ends / delicate fittings','0.70 mm panel; 0.25 mm lamp/edge features and 0.20 mm cosmetic discs are fine supported geometry, not proven durable printable walls.']],[55,125])
    p('<b>Seven coupons:</b> bearing seats (2.05/2.15/2.25 mm diameters), three rectangular post sockets (0.10/0.15/0.20 mm per side), the actual post foot, actual end joint, actual carrier countersink, matching deck relief, and thin-wall/restraint details. They are separate printable parts and are excluded from the empty assembly.')
    p('Support the long ends and rails evenly, protect their visible faces, and cure on straight jigs. Evaluate an additional concealed metal strip on an end rib only after the end coupon and full end demonstrate a need; no fitted end reinforcement is claimed. All structural strength, distortion and replacement trials remain NOT RUN.')

    page('12  Removable load and ballast')
    fig('views/13_load_option.png',maxheight=106)
    p('The model supplies two lightweight 60 mm trays and separate native log envelopes. These illustrate four longitudinal bundles, with a baseline top 17.31 mm above the deck. They are a representative modelling option, not a reconstruction of the photographed stack or a bark-textured printable load.')
    p('Build logs from dried twigs, cork or foam over a light core; use approximately 29 mm lengths as the illustrated starting point and vary diameters naturally. Place thin transverse dunnage beneath each bundle where useful. The selected photograph does not expose its dunnage, so its dimensions and positions remain a modelling choice. Keep roughly 0.65 mm per-side clearance from the posts.')
    p('Use separate thin paper, foil or fabric straps over the bundles, aligned to the photographed near-side reels. The opposite anchors and complete route are unverified. Make the tape loops removable independently of the timber, with no permanent bond to the post tops. Begin with a load no heavier than about 10 g, then assess handling and running; this is a provisional trial limit.')
    table([['Mass / provision','Calculated or untested result'],['Empty printed parts',f"Resin {partvol['resin']:.6f} cm³; FDM {partvol['fdm']:.6f} cm³. Estimated {low:.2f}–{high:.2f} g at assumed densities; excludes hardware, glue, paint and transfers."],['Concealed ballast bays','Four underfloor boxes: X −30…−0.8 and 0.8…30 mm; Y −13…−5.75 and 5.75…13 mm; 2.0 mm depth below a 0.10 mm adhesive gap. Static native clearance passed.'],['Suggested steel strips','Four 28 ×7 ×2 mm strips: approximately 12.31 g at assumed 7.85 g/cm³. Adhesive retention and actual mass NOT RUN.'],['Target mass','About 40 g empty is a first-trial engineering target, not a standard or a measured result. Weigh the complete hardware-equipped wagon before adding ballast.']],[48,132])

    page('13  Wheelsets, couplings and curves')
    p('The PS34 candidate specifies 11.5 mm wheels, 24.5 mm axle length and a 2 mm shaft. The 2 mm figure does not specify tread width. Four Alan Gibson 4M63 flanged bearings are proposed. Their body, flange and effective cup depth must be measured before accepting the 20.5 mm bearing-mouth spacing or axle endplay. [H03, H04]')
    p('Nominal wheel, flange and axle envelopes clear the native printed assembly. Their tread width (2.5 mm), back-to-back convention and flange projection are provisional. The static resin discs represent appearance rather than working rotating brake discs. This is a detailed OO construction; it is not a claimed EM/P4 wheel or track standard.')
    table([['Radius mm','Centre inward mm','Buffer station outward mm','Axle attack °','Inner-buffer approach mm'],['600','1.435','3.100','3.963','2.795'],['900','0.956','2.070','2.641','1.869'],['1,200','0.717','1.553','1.980','1.403']],[26,36,43,30,45])
    p('These are rigid-body geometric calculations for an 82.939633 mm wheelbase, 147.637795 mm length over buffers and 22.834646 mm transverse buffer spacing. Centre throw is R −√(R² −(wheelbase/2)²); end throw uses the buffer station’s radial distance. Relative yaw between adjacent equal wagons supplies an idealised inner-buffer approach. Full equations and assumptions are retained in curve_geometry_assumptions.json.')
    p('OT002A specifies 50 m close-coupled and 41 m single-wagon prototype curves, approximately 656.2 and 538.1 mm at scale. Thus 600 mm lies below the close-coupled scale datum. Fixed model buffers, actual screw coupling length/slack, reverse curves, track tolerances and wheel profiles can change practical behaviour. The calculation is not a track-running PASS. [P05]')
    p('The native headstock pilots measure 1.20 ×2.20 mm and clear the nominal bought screw-coupling envelopes. No exact commercial coupling geometry, swing envelope or working mechanism has been qualified. Measure a suitable BR screw coupling, trial its shank and service access, and confirm curves with adjacent vehicles before committing the fit.')

    page('14  Digital verification results')
    table([['Check','Result / coverage'],['Native shape quality',f"PASS — all {len(vehicle)} vehicle parts, seven coupons and two tray options valid; intended final components are single solids. Native error states clear; all 48 sketches fully constrained."],['Dimensions and connectivity','PASS — measured principal datums; source/assembled/exploded links agree. Complete printed-pair check covers 1,540 pairs with no unintended positive-volume intersection.'],['Hardware envelopes','PASS for stated nominal geometry — wheels, axles, flanges, screw couplings and air wire. Air route has 0.10 mm radial clearance through mounts. Actual bought fit remains NOT RUN.'],['Ordinary recompute','PASS — four meaningful edits, measured responses, restoration, presentation-only explosion and restored saved-copy reopening.'],['Clean regeneration','PASS — copied source tree rebuilt in an empty folder; all 68 manifest shapes compared by bidirectional subtraction; 208 reference/link results agree.'],['STEP readback','PASS — 65 individual printable files, 56-solid empty assembly and separate hardware reference file reopened; validity, solids, units/datums, bounds and volume checked.'],['STL readback',f"PASS — 65 print meshes, 65 assembled printable meshes and 93 reference meshes reopened. {triangles:,} print triangles; closedness, components, manifold edges, orientation and volume/bounds checked."],['3MF readback','PASS — six actual packages parsed for millimetre units, objects, build transforms, separation and envelope; all also imported with stock FreeCAD Mesh. Geometry only.'],['Donor preservation','PASS — all five archives and 309 inspected extracted files match their original hashes; VDA native unchanged.']],[45,135])
    p('The final mesh settings are 0.005 mm absolute /2° for resin and 0.01 mm /5° for FDM, with Relative=False and explicit degree-to-radian conversion. The worst measured STL/native volume difference is below 0.10%, and the worst bounding-coordinate difference below 0.004 mm. Actual maximum surface deviation and exhaustive mesh self-intersection search were NOT RUN; the mesher target is not a measured printer accuracy.')
    p('Display Deviation 0.01% and Angular Deflection 5° were saved and checked in the native GUI records. Analytic native cylinders, arcs and other curved surfaces were checked separately. This runtime lacked an OpenGL context: a FreeCAD viewport screenshot/visual reopen remains NOT RUN. The supplied views use the actual export meshes through a separate CPU renderer.')

    page('15  Resolved issues and remaining acceptance')
    table([['Development finding','Resolution / final boundary'],['Broken socket rail / deck overlap','Native gusset orientation, reel rebates and deck pocket notches corrected; final solids and pairwise intersections pass.'],['Carrier screw heads','Native 90° countersinks and deck underside reliefs added, plus actual-interface coupons. Idealised head clearance passed; measured hardware and preload remain untested.'],['Lamp and distributor intersections','Native mating cuts remove overlap against the actual end/floor surfaces; no mesh repair used.'],['Air wire in mounting bridges','Native 0.75 mm route relief added to cross-members, both disc mounts and distributor. Complete nominal hardware collision check passes.'],['Published overall width','Reels moved inwards and number panel made flush so the complete printable envelope meets the 2,692/76.2 mm overall datum.'],['Photo/donor discrepancies','Near-side lever pose changed to selected-wagon trace. End A rib interpretation made explicit; diagram/photo post-count conflict remains unresolved.'],['Runtime warnings','Optional UCX VFS diagnostic suppressed in later runs; no CAD fault. An unstable line-Boolean thickness probe was replaced by bounded trimmed-face/cylinder measurements. OpenGL unavailability is reported.'],['Renderer resource limit','An oversized supersampling run exceeded memory. Final standard-resolution CPU renders completed and were visually reviewed; geometry was unchanged.']],[47,133])
    note('<b>Preferred historical acceptance: FAIL / not established.</b> Strong dated 1988–89, all-round coverage was not recovered. This is an explicitly undated fallback reconstruction, not a fully verified dated prototype release. Exact conversion date/works, unseen equipment, post retention, empty-deck detail and some end construction remain inferred or unresolved.')
    p('<b>Physical checks — all NOT RUN:</b> printer preparation/supports and sliced layers; resin printing; washing and curing; distortion; bearing and screw fit; axle endplay; wheelset removal; stanchion and end durability; adhesive ballast retention; painting and transfer application; loaded stability; coupler behaviour; 600/900/1,200 mm track-running trials.')
    p('The global minimum wall thickness is NOT RUN: the recorded samples do not certify every small ligament. Physical axle endplay is NOT RUN. A universal scale-change control is NOT APPLICABLE: this document uses explicit OO millimetre dimensions, with scale metadata kept separate from driving geometry. Final canonical JSON reports identify the delivered FCStd checksum; superseded development records are clearly segregated.')

    page('16  Materials and lettering')
    table([['Item','Quantity / proposed specification'],['Printed wagon','51 resin components plus five FDM components =56 empty-wagon parts. Seven separate coupons; two optional FDM load trays.'],['Metal wheelsets','Two complete 11.5 mm /24.5 mm axle candidates, PS34 specification; measure tread, flange, back-to-back and points.'],['Bearings','Four flanged pinpoint bearings; 4M63 candidate, actual dimensions unconfirmed.'],['Carrier screws','Four M1.6 ×4 ISO 14581 countersunk candidates, Accu SHK-M1.6-4-V2-A2: max 3.0 mm head, 90° nominal, 0.96 mm published countersunk length. Actual profile fit NOT RUN. [H06]'],['End screws','Four M1.6 screws, length selected/trimmed to actual foot and seat; proposed pilots 1.25 mm. No bought end-screw fit certified.'],['Post cores / pipe','Sixteen approximately 0.60 mm brass cores; 0.55 mm formed air-wire/flexible-hose alternative. Hardware stock unconfirmed.'],['Couplings','Two suitable fine BR screw couplings; headstock slot is a pilot interface, not a qualified NEM pocket.'],['Optional ballast / load','Four 28 ×7 ×2 mm steel strips; lightweight twig/cork/foam logs, thin dunnage and removable tape straps; suitable adhesive and paints.']],[48,132])
    fig('artwork/OTA_T200945_Lettering_Review.png',maxheight=76)
    p('The self-contained SVG masters use outlined vector paths: a 16.0 ×1.8 mm observed-side number panel and two 0.8 ×10.8 mm KRONOSPAN marks on the working End A post interpretation. Exact logo geometry, font, size, reading direction and placement remain photographic reconstructions. Small tare digits and warning text are omitted. No external fonts are needed to open the masters. Print at actual size and check the calibration mark; transfer manufacture/application is NOT RUN.',True)

    page('17  References and reproduction')
    refs=[
      ('P01','Tom Smith / Martyn Read, T200945 at Mossend, undated image','https://ukrailwaypics.smugmug.com/UKRailRollingstock/O/OTA-timber-carriers/i-dqgmPhW/A'),
      ('P04','BR VD001A Issue 3, Book 320 Part 4, PDF page 47','http://www.barrowmoremrg.co.uk/BRBDocuments/Book320part4Issue.pdf'),
      ('P05','BR OT002A Issue 1, Book 320 Part 3, PDF page 26','http://www.barrowmoremrg.co.uk/BRBDocuments/Book320Part03Dugdale01_Issue.pdf'),
      ('S02','LTSV individual record 200945','http://www.ltsv.com/rd/number_detail.php?id=WA-200945'),
      ('S03','LTSV batch 200650–200979','http://www.ltsv.com/rd/batch_detail.php?id=BWA-200650'),
      ('S06','LTSV OTA fleet history','https://www.ltsv.com/w_profile_035.php'),
      ('S07','LTSV VAA/VBA/VCA/VDA family history','https://www.ltsv.com/w_profile_027.php'),
      ('S08','LTSV OTA classification/design codes','https://www.ltsv.com/w_ref_datasheet_ot.php'),
      ('H01','Formlabs Form Studio 1 product/envelope','https://formlabs.com/uk/products/form-studio-1-complete-founders-edition/'),
      ('H02','Formlabs Alpha Model Resin / compatible process','https://formlabs.com/products/alpha-model-resin/?fl_pdp_static=true'),
      ('H03','Peters Spares PS34 wheelset specification','https://www.petersspares.com/p/peters-spares-ps34-lima-replacement-115mm-wagon-coach-wheels-x1-pair-one-wheellive-to-axle'),
      ('H04','Alan Gibson catalogue / 4M63 candidate','https://www.alangibsonworkshop.com/catalogue.pdf'),
      ('H05','Bambu Lab X1 Carbon official product specification','https://public-cdn.bambulab.com/store/X1-Carbon%20tech%20specs.pdf'),
      ('H06','Accu M1.6 ×4 ISO 14581 datasheet','https://www.accu.co.uk/api/product-datasheet?id=474255'),
    ]
    for key,title,url in refs:p(f'<b>{key} — {escape(title)}</b><br/><link href="{escape(url)}" color="#315b78">{escape(url)}</link>',True)
    p('Paul Bartlett OTA and VDA archives were investigated as requested; access denial prevented inspection of their individual photographs in this session. Their inaccessible images were not promoted into evidence. The reference pack and actual donor project records provide the construction standard and project provenance. Full source/access notes and inspected drawing extracts accompany this report.',True)
    sub('Reproduce and inspect')
    p('Use README.txt and source/REGENERATION.txt. The native builder imports the supplied donor_vda helpers only at construction time; ordinary FCStd use needs stock FreeCAD, not those helpers. Rebuild in a fresh directory, configure the saved view properties, export from component definitions, run native/edit/export validators, then generate views and this guide. The supplied checksum manifest identifies every packaged file.',True)
    p('Core evidence files: independent_baseline.json; independent_edits.json; independent_reuse.json; clean_regeneration.json; export_readback.json; view_configuration.json; final_donor_preservation.json; parameter_dependency_inventory.csv; component_provenance_and_compatibility.csv; photo_trace_T200945.json. JSON records contain actual measured results, runtime and hashes rather than replacing outstanding physical tests with assertions.',True)

    dest=ROOT/'OTA_ExVDA_R01_Construction_and_Verification.pdf'
    doc=SimpleDocTemplate(str(dest),pagesize=A4,rightMargin=15*mm,leftMargin=15*mm,topMargin=14*mm,bottomMargin=17*mm,title='OTA Ex-VDA R01 — construction and verification',author='BR 3D Models',subject='Undated T200945 reconstruction; OO 1:76.2; native CAD and digital verification')
    doc.build(story,onFirstPage=header,onLaterPages=header)
    (ROOT/'reports/report_build_record.json').write_text(json.dumps({'report':dest.name,'native_sha256':nativehash,'script_sha256':digest(__file__),'checks_required':'All canonical digital reports PASS and same native hash; historical/physical limits retained.','component_count':len(vehicle),'print_triangles':triangles,'output_sha256':digest(dest)},indent=2))
    print(dest,flush=True)
if __name__=='__main__':main()
