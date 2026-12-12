"""Generate the VBA R01 guide, verification report and readable records.

Run with Python 3, WeasyPrint and a locally installed Nimbus Sans font.
This script reads delivered evidence; it does not generate CAD or run tests.
Any regenerated PDF requires a fresh render and visual inspection.
"""
from pathlib import Path
import csv
import hashlib
import html
import json
from weasyprint import HTML

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / 'reports'
RECORDS = ROOT / 'records'
REPORTS.mkdir(exist_ok=True)


def load(name):
    return json.loads((RECORDS / name).read_text())


def esc(s):
    return html.escape(str(s))


def table(head, rows, cls=''):
    return '<table class="' + cls + '"><thead><tr>' + ''.join('<th>' + esc(x) + '</th>' for x in head) + '</tr></thead><tbody>' + ''.join('<tr>' + ''.join('<td>' + str(x) + '</td>' for x in row) + '</tr>' for row in rows) + '</tbody></table>'


def img(name, caption='', width='100%'):
    return f'<figure style="width:{width}"><img src="../views/{name}.png" alt="{esc(caption)}"><figcaption>{caption}</figcaption></figure>'


def page(number, title, content):
    return f'<section class="page"><div class="chapter">{number}</div><h1>{title}</h1>{content}</section>'


def note(title, body):
    return f'<aside><b>{title}</b><p>{body}</p></aside>'


def pair(a, b):
    return '<div class="pair"><div>' + a + '</div><div>' + b + '</div></div>'


CSS = '''
@page { size:A4; margin:16mm 16mm 17mm; @top-left {content:"BR 3D Models  /  VBA R01"; font:8pt "Nimbus Sans",sans-serif; color:#43505a} @top-right {content:"OO  1:76.2";font:8pt "Nimbus Sans",sans-serif;color:#43505a} @bottom-left {content:"25 November 2026  ·  R01"; font:8pt "Nimbus Sans",sans-serif; color:#43505a} @bottom-right {content:counter(page);font:bold 9pt "Nimbus Sans",sans-serif;color:#16435b} }
* {box-sizing:border-box} body {font-family:"Nimbus Sans",Arial,sans-serif;color:#1c252b;font-size:10pt;line-height:1.28;margin:0} .page {break-before:page;position:relative} .page:first-child {break-before:avoid} h1 {font-size:24pt;line-height:1.08;color:#16435b;margin:0 0 6mm;border-top:1.2mm solid #a43b31;padding-top:3mm;letter-spacing:-.2pt} h2 {font-size:13pt;color:#16435b;margin:5mm 0 2mm} h3 {font-size:10.5pt;margin:3mm 0 1.5mm} p {margin:0 0 3mm} .chapter {font-size:9pt;letter-spacing:1pt;font-weight:bold;color:#68777e;margin-bottom:2mm} .lead {font-size:14pt;line-height:1.28;color:#16435b} .small {font-size:8.5pt;line-height:1.26} .tiny {font-size:7.8pt;line-height:1.2} .muted {color:#526168} .pair {display:flex;gap:5mm}.pair>div {flex:1;min-width:0} table {width:100%;border-collapse:collapse;font-size:8.6pt;line-height:1.22;margin:2mm 0 4mm;table-layout:auto} th {background:#16435b;color:white;text-align:left;padding:2mm 2mm;vertical-align:top;font-weight:bold} td {padding:1.8mm 2mm;border-bottom:.2mm solid #cad2d5;vertical-align:top} tr:nth-child(even) td {background:#f1f4f4} th,td {overflow-wrap:break-word} .tight td {padding:1.45mm 1.8mm}.tight {font-size:8.2pt} .mono {font-family:monospace;font-size:8pt;overflow-wrap:anywhere} figure {margin:3mm auto 4mm;break-inside:avoid} figure img {width:100%;display:block} figcaption {font-size:8.2pt;line-height:1.22;color:#526168;margin-top:1.7mm} aside {border-left:1.2mm solid #a43b31;background:#f3f2ef;padding:3mm 4mm;margin:4mm 0} aside p {margin:1.5mm 0 0} ol,ul {padding-left:5mm;margin:2mm 0 4mm} li {margin:0 0 2mm} a {color:#16435b;text-decoration:none} pre {white-space:pre-wrap;overflow-wrap:anywhere;background:#eef2f3;font-size:8.1pt;line-height:1.32;padding:3mm;margin:3mm 0} code {font-size:.91em}.badge {display:inline-block;background:#16435b;color:white;padding:2mm 3mm;font-weight:bold;margin:1mm 2mm 2mm 0}.stats {font-size:11pt}.stats td {padding:3mm}.cover h1 {font-size:36pt}.status {font-weight:bold;color:#16435b}.source-list {font-size:8.7pt;line-height:1.25}.source-list p {margin:0 0 3mm}.no-break {break-inside:avoid}
'''


def write_report(stem, title, pages):
    text = '<!doctype html><html lang="en-GB"><meta charset="utf-8"><title>' + esc(title) + '</title><style>' + CSS + '</style><body>' + ''.join(pages) + '</body></html>'
    path = REPORTS / (stem + '.html')
    path.write_text(text)
    HTML(filename=str(path)).write_pdf(str(REPORTS / (stem + '.pdf')))


def make_records(m, reuse, p):
    with (RECORDS / 'Component_Record.csv').open('w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['Part ID', 'Native object', 'Role', 'Process', 'Reuse classification', 'Donor / method', 'Reason and limits', 'Print STL'])
        lookup = {r['id']: r for r in m['parts']}
        for row in reuse['items']:
            w.writerow([row['id'], row['object_name'], row['assembly_role'], row['process'], row['classification'], row['donor'], row['reason_and_limits'], lookup.get(row['id'], {}).get('stl', 'REFERENCE ONLY — do not print')])
    with (RECORDS / 'Parameter_Inventory.csv').open('w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['Alias', 'Delivered value or expression', 'Evidence / function', 'Meaning and limits'])
        w.writerows(m['rows'])
    brief = {
        'project': 'VBA R01', 'revision': 'R01', 'date': '2026-11-25',
        'subject': p['selected_prototype'],
        'scale': 'OO 1:76.2', 'units': 'millimetres',
        'standard': 'BR 3D Modelling Reference Pack R01, core sections 00–08 and optional Fine-Detail Railway Models section 09',
        'profile_application': 'Native/editing/export/evidence requirements retained. Fine resin selected for visible parts; X1C retained for functional hidden parts. Resin-specific material, orientation and fit assumptions remain provisional.',
        'coordinates': {'X': 'longitudinal, zero at wagon centre; End A negative, End B positive', 'Y': 'transverse; Side L negative, Side R positive', 'Z': 'height above rail, in mm'},
        'scope': 'Separate project; accepted VBB R02, VAA R01, VDA R01 and VCA R01 left unchanged.',
        'process': {'visible_parts': '20 resin parts; Form Studio 1 target; Alpha Model Resin V1 / 50 micrometres proposed trial, actual installed material unconfirmed', 'hidden_parts': '5 FDM parts; Bambu Lab X1C, unfilled PLA, 0.4 mm nozzle / 0.12 mm layers proposed trial', 'coupons': '5 additional parts, 3 resin and 2 FDM', 'metal': 'Bought wheels/bearings/screw couplings, screws/nuts; 0.35 mm wire alternative and 0.55 mm pipe reference'},
        'physical_and_slicer_status': 'NOT RUN',
        'master_sha256': hashlib.sha256((ROOT/'VBA_R01.FCStd').read_bytes()).hexdigest(),
    }
    (RECORDS/'Completed_Brief.json').write_text(json.dumps(brief, indent=2))
    application = [
        ('00–01', 'Evidence and baseline', 'PASS for research record and preservation; missing exact build date/initial lettering explicitly OPEN', 'prototype_research.json; donor_archive_preservation.json'),
        ('02', 'Coherent geometry', 'PASS digitally; prototype details qualified individually', 'native_verification.json; prototype_fidelity_review.json'),
        ('03', 'Saved native editability', 'PASS: five meaningful edit/restoration/reopen trials', 'native_verification.json'),
        ('04', 'Manufacturing and interfaces', 'CAD checks PASS; materials/fit assumptions provisional; slicing and physical qualification NOT RUN', 'build_manifest.json; guide; native_verification.json'),
        ('05', 'Linked arrangements', 'PASS: 28 source/assembly/exploded relationships including 3 hardware references', 'native_verification.json'),
        ('06', 'Geometry/display/export distinction', 'PASS for native analytic curves, explicit metadata, actual GUI review and exchange readback', 'view_configuration.json; gui_visual_review.json; independent_exports.json'),
        ('07', 'Verification', 'Digital scope PASS; physical, slicer and unsupported-reference checks NOT RUN', 'VBA_R01_Verification_Report.pdf'),
        ('08', 'Delivery and retention', 'Native, source, separated meshes, STEP, artwork, illustrated guidance and evidence supplied', 'README.txt; SHA256SUMS.txt'),
        ('09', 'Fine-Detail Railway Models', 'Scale and display/export settings applied; resin brief overrides FDM-only starting process', 'Completed_Brief.json; build_manifest.json'),
    ]
    (RECORDS/'Standard_Application.json').write_text(json.dumps([dict(section=a, requirement=b, result=c, evidence=d) for a,b,c,d in application], indent=2))


def require_current_evidence():
    """Do not publish historical PASS claims for a regenerated/edited master."""
    master_hash = hashlib.sha256((ROOT/'VBA_R01.FCStd').read_bytes()).hexdigest()
    requirements = [
        ('native_verification.json','master_sha256'),
        ('independent_exports.json','master_sha256'),
        ('regeneration_verification.json','master_sha256'),
        ('gui_visual_review.json','source_sha256'),
        ('component_reuse_final.json','master_sha256'),
    ]
    for filename, key in requirements:
        record = load(filename)
        if record.get(key) != master_hash:
            raise RuntimeError(f'{filename}: evidence is not bound to the current master. Repeat the relevant check/review; do not edit an old result hash to bypass this guard.')
        if filename != 'component_reuse_final.json' and record.get('status') != 'PASS':
            raise RuntimeError(f'{filename}: a current PASS is required before generating this release report.')
    native = load('native_verification.json')
    exchange = load('independent_exports.json')
    if (native.get('passed_check_count'),native.get('failed_check_count')) != (97,0):
        raise RuntimeError('This R01 report text expects the recorded 97/97 check suite; review its claims for a changed suite.')
    if len(exchange['stls']) != 30 or len(exchange['three_mf']) != 3 or exchange['step']['solids'] != 25:
        raise RuntimeError('Part/export count changed; update the report content and repeat verification.')
    for item in [exchange['step']] + exchange['stls'] + exchange['three_mf']:
        if hashlib.sha256((ROOT/item['file']).read_bytes()).hexdigest() != item['sha256']:
            raise RuntimeError(f"Changed exchange file: {item['file']}. Repeat export validation.")


def main():
    require_current_evidence()
    m, n, e, reuse, p = [load(x) for x in ('build_manifest.json','native_verification.json','independent_exports.json','component_reuse_final.json','prototype_research.json')]
    make_records(m, reuse, p)
    datum_rows = [(r['name'], f"{r['expected_mm']:.3f}", f"{r['measured_mm']:.3f}", r['status']) for r in n['details']['principal_datums']]
    dims = [('Length over buffers',11251),('Length over headstocks',10211),('Wheelbase',6325),('Maximum width',2692),('Roof crown above rail',3746),('Floor above rail',1194),('Buffer centres above rail',1054),('Transverse buffer centres',1714),('Buffer projection',520),('Buffer head diameter',457),('Wheel diameter',952),('Internal length / door-run datum',9766),('Internal width (reference)',2520),('Each clear doorway width (reference)',4807),('Clear doorway height',1994)]
    dimtable=table(['Dimension [D01]','Prototype mm','OO mm'], [(a,str(b),f'{b/76.2:.3f}') for a,b in dims], 'tight')
    feature_rows = [
        ('Side L, observed', 'Two closed sliding leaves; seven horizontal ribs; three recessed operating wells and RH pull; traced red/grey boundary and observed branding.', 'Photo P01/P02. Small mechanism profiles and rib depth simplified for manufacture.'),
        ('Side R, unobserved', 'Same door construction with independent side fittings; no invented reverse-side lettering or mirrored weathering.', 'Family/diagram inference. Exact reverse-side handles, damage and markings remain unverified.'),
        ('End B, partly observed', 'Plain red sheet, curved edge treatment and lower fittings; no tall external ribs or ventilators.', 'Photo partly obscured by a person; exact lamp bracket, step and handhold dimensions inferred.'),
        ('End A, unobserved', 'Compatible plain end; distinct component orientation and fittings retained.', 'Diagram and same-lot comparison. Exact selected-wagon condition unverified.'),
        ('Roof', 'Analytic circular arc, 5.8 mm rise, 1.54 mm hem; smooth sheet and narrow red lip in painting instructions.', 'Crown dimensioned; curve traced. Seam layout and exact lip depth remain unresolved.'),
        ('Underframe', 'Raised axle-bay solebars, long-link suspension, air disc and hand lever, hydraulic buffers, air pipe only.', 'Equipment type from D01. Spring count, hidden rigging, three floor bearers and exact route inferred.'),
    ]
    component_rows=[
        ('Body / roof','1 + 1','Resin','Modified VBB R02; VBA dimensions and photo details'),
        ('Bearing carriers','4','FDM','VBB R02 unchanged; exact Boolean comparison'),
        ('Structural floor','1','FDM','Modified interface; air seats and concealed bearers'),
        ('Solebars','2','Resin','VBB/VCA method; corrected inboard flange'),
        ('Long-link suspension / axleboxes','4','Resin','VCA/VDA method at VBA datums; rigid cosmetic units'),
        ('Headstocks','2','Resin','Air-only VBA variant; no vacuum hole'),
        ('Hydraulic buffers','4','Resin','VBB R02 unchanged; exact Boolean comparison'),
        ('Disc packs','2','Resin','VDA/VCA method, VAA clearance correction'),
        ('Handbrake units','2','Resin','Separate side controls; selected pose inferred'),
        ('Reservoir / brake cylinder','1 + 1','Resin','Family construction; exact stations inferred'),
        ('Bearing / carrier-floor coupons','1 + 1','FDM','One reused; one new slice of VBA floor'),
        ('Detail / roof mating coupons','1 + 2','Resin','Modified detail trial; new actual mating slices'),
    ]
    guide=[]
    guide.append(page('CONSTRUCTION GUIDE','VBA 200586<br>Railfreight van',
        '<p class="lead">OO · 1:76.2 · VBA R01</p><p>Stewarts Lane Depot, April 1988. Native FreeCAD construction, separate print parts and a documented manufacturing trial.</p>'+
        img('assembled','Original render of the delivered geometry. Numbering is separate flat artwork; bought wheels and couplings are approximate references.')+
        table(['25 vehicle parts','5 trial coupons','Editable native master'],[['20 resin + 5 FDM','3 resin + 2 FDM','FreeCAD 1.0.0 / OCC 7.8.1']], 'stats')+
        note('Digital project complete; physical qualification remains open','Native geometry, meaningful recompute, interfaces and delivered exchange files have been checked. Printing, cured fit, assembly, transfer application and track-running trials are <b>NOT RUN</b>.')+
        '<p>The design follows the <b>BR 3D Modelling Reference Pack R01</b>, including its Fine-Detail Railway Models profile. The resin brief determines the visible-part process; the accepted donor files remain unchanged.</p>'+
        '<p class="small">Nominal condition: <b>10 April 1988</b>, following the newer LTSV photograph record. The original article captions the same image <b>12 April 1988</b>; this discrepancy is retained throughout the evidence record. [P01, P02]</p>'))
    guide.append(page('01 / PROTOTYPE','One wagon, one dated condition',
        '<p>The requested candidate <b>200586</b> is retained because its accessible dated colour photograph, dedicated design-code record and original BR diagram give a stronger combined basis than the alternatives located. It carries revenue VBA lettering at the depot open day; the photograph does not establish a particular load or train working that day. [P01, P02]</p>'+
        table(['Identity','Finding','Evidence'],[
            ('Number and location','VBA 200586, Stewarts Lane Depot','Thomas Young photograph; P02 also identifies VBA-F'),
            ('Date','10 April 1988 nominal; original caption says 12 April','Newer dedicated record and labelled image versus original family article'),
            ('Production','Lot 3840; 200550–200649; BR Shildon','D01; B01/B02'),
            ('Diagram and design','Original 1/286; VB003F issue 3','Original BR diagram, Book 320 part 4, PDF page 36'),
            ('Build period','1974–75 batch; exact individual completion open','Lot/number catalogue gives nominal 1974; published batch history and same-lot evidence span 1975'),
            ('Suspension / brakes','Long link; air disc and hand lever','Original BR diagram'),
            ('End equipment','Hydraulic buffers, 457 mm heads; BR screw coupling','Original BR diagram'),
        ])+
        '<h2>Original coding is not established</h2><p>The lot catalogue calls the batch VAA. A commercial history suggests an initial VAA misclassification later corrected to VBA, but no original delivery photograph or individual recoding record for 200586 was located. This remains <b>OPEN</b>. The project does not assert that it was built as a VBA or converted from a VBB. [B01, B02]</p>'+
        note('Through vacuum pipe versus operating brakes','Elsewhere in this family, VBB-to-VBA recoding followed removal of a <b>through vacuum pipe</b> from an already air-braked van. It did not replace operating vacuum brakes with air brakes. The selected VBA condition is modelled with air equipment and no through vacuum pipe. [P01]')+
        '<h2>Scope of the references</h2><p>Original BR dimensions govern the envelope. The exact wagon photograph governs visible details and livery. Same-lot preserved 200631 only corroborates construction; its later paint and equipment cannot establish 200586’s 1988 condition. The works GAs F-S-552 and F-S-489 were referenced by BR but not obtained. Paul Bartlett’s album metadata was consulted; inaccessible individual photographs are not claimed as inspected. [D01, C01, C02, P04]</p>'))
    guide.append(page('02 / GEOMETRY','Dimensioned envelope',
        '<p>All CAD dimensions use millimetres. The table converts the original metric dimensions by <b>76.2</b>; it does not derive length, width or wheelbase from a commercial model. [D01]</p>'+dimtable+
        '<h2>Coordinates and endpoints</h2><p>X runs along the wagon, centred at its midpoint. End A is X−; End B is X+. Side L is Y−; Side R is Y+. Z measures height above the rail plane. The dated photograph shows Side L and part of End B. Headstock length is between structural end planes; it excludes projecting fittings. STEP retains these assembly datums.</p>'+
        '<h2>Roof and deliberate model adjustments</h2><p>The roof uses a true circular native surface. Its radius follows <span class="mono">R = (W²/4 + h²)/(2h)</span>, with W = 35.328 mm and h = 5.8 mm. A 21-point trace of the undimensioned BR end outline supports about 5.89 mm rise; use ±0.4 mm as the practical inference allowance. The 0.034 mm trace residual describes the printed line, not prototype accuracy.</p>'+
        '<p class="small">The nominal bought wheel envelope is 12.5 mm, 0.0066 mm above exact scale. Body walls thicken inward to 0.9 mm; the closed shell is not a scale interior lining. The 128.163 mm closed door run uses the internal-length datum and is not an independently measured working opening. [T01, T02; native verification]</p>'))
    guide.append(page('03 / BODY DETAIL','Doors, ribs and operating fittings',
        img('photo_matched','Comparable view for the Thomas Young photograph. The camera is approximate: it is not a calibrated 3D reprojection, and shows more roof than the source.', '85%')+
        table(['Feature','VBA R01 treatment','Evidence / limitation'],[
            ('Doors and joints','Two closed full-length leaves per side; central overlap, end posts, upper/lower runners and stops','Construction read from P01/P02 and D01; doors do not slide'),
            ('Horizontal ribs','Seven ribs, centre heights 4.02 + 3.20n mm above floor; 0.18 mm relief','Photo heights regularised by up to about 0.15 mm; relief is a manufacturing choice'),
            ('Operating wells','Three common 3.55 × 5.6 mm recesses; 0.42 mm depth; bottom at 7.3 mm','Traced well estimates span 3.31–3.85 × 5.26–5.86 mm; ±0.5–0.7 mm photographic uncertainty'),
            ('Handles and locks','Three offset shafts/keepers on LH leaf; narrow RH pull','Stations traced; fine crank topology is simplified supported relief'),
            ('Fasteners','Sparse supported pin/bolt detail where construction needs it; no dense copied fixing grid','Exact selected-wagon count and diameter unresolved; coupon rivets do not establish prototype sizes'),
        ],'tight')+
        img('door_detail','The crank shafts sit about 1 mm to the right of their well centres. Inspect the supplied full-resolution detail image for the supported relief.', '48%')+
        '<p class="small">The four-corner door-plane homography corrects perspective within that plane. Calibration uses 9,766 × 1,994 mm and estimated ±3-pixel corner selection. It cannot independently prove those calibration dimensions or establish roof/underframe geometry. [T01]</p>'))
    guide.append(page('04 / ALL-ROUND REVIEW','Both sides, ends, roof and frame',
        img('orthographic_views','Orthographic model views; full-resolution files are also supplied individually. Reverse-side lettering is deliberately absent because no selected-wagon photograph establishes it.', '88%')+
        table(['Area','What is established','What remains inferred'],[
            ('Sides','Observed door layout, rib count, handle stations and principal paint division','Reverse-side specifics, wear and unreadable maintenance stencils'),
            ('Ends','Non-ventilated plain sheets; curved perimeter; BR end-equipment datums','Individual lamp brackets, steps/handholds and obscured end fittings'),
            ('Roof','Crown height, width and a traced circular approximation','Seam layout, exact curvature and red eaves-lip depth'),
            ('Underframe','Long-link suspension, disc/hand brakes, hydraulic buffers','Spring leaf count, brake linkage stations, pipe route and local cross-sections'),
        ],'tight')+
        '<p>The dashed framing in the BR end drawing represents concealed construction. It has not been turned into tall external ribs. No ventilator or speculative roof seam has been added. Both side handbrakes have independent parameters, but the hidden selected-wagon asymmetry is not fully documented. [D01, P01/P02, C01; fidelity review]</p>'))
    guide.append(page('05 / DONOR COMPATIBILITY','Reuse follows the evidence',
        '<p>The actual native files, build sources, component records and verification reports of <b>VBB R02, VAA R01, VDA R01 and VCA R01</b> were inspected before choosing components. Archive comparisons confirm all 727 donor files and all 25 reference-pack files remain unchanged. [A01]</p>'+
        table(['Donor','Compatible contribution','VBA-specific decision'],[
            ('VBB R02 — principal donor','Full-length-door construction, analytic roof method, hidden roof/floor interface, bearing carriers, hydraulic buffers and coupon method','Retain eight vehicle solids unchanged: four carriers and four buffers. Modify roof, body detail, headstocks, floor and brakes.'),
            ('VCA R01','Long-link suspension, raised axle-bay solebar method, multipart chassis service approach','Use the matching equipment type with VBA datums. Retain the VBA’s own door and operating-well arrangement.'),
            ('VAA R01','Service-clearance work, air-pipe / brake-crossbeam correction, screw access and verification approach','Carry forward useful clearances; do not use its double-link suspension as the VBA specification.'),
            ('VDA R01','Disc-brake and spring construction methods; verification lineage','Do not assume its bearing-carrier or body architecture is interchangeable.'),
        ])+
        '<h2>Exact reuse versus compatible method</h2><p>Eight vehicle parts and the bearing coupon pass <b>zero two-way Boolean difference</b> against preserved VBB R02 geometry at the same assembly datum. Twenty-seven shared parameter values also agree. The broader family relationship is not treated as proof that every body or brake detail is identical. [A02]</p>'+
        '<p>The VBA roof rise is 5.8 mm with a 1.54 mm hem, replacing VBB’s 5.4 / 1.94 mm choices after tracing VB003F. Door wells, handle stations, rib pitch and paint division follow 200586. The VBB tread-brake and through-vacuum arrangement is not copied into an air-disc VBA. Local solebar flange reach is 1.8 mm to maintain the chosen carrier clearance.</p>'+
        note('Complete component provenance','records/Component_Record.csv lists every vehicle part, coupon and hardware reference as reused unchanged, a modified variant, or new VBA trial geometry. The JSON record includes exact shape-comparison evidence. “Modified” covers a reused construction method with changed geometry; it does not claim a donor part fits unchanged.')+
        '<p class="small">Original projects stay separate. Re-running the VBA builder needs no donor files; repeating the historical donor-shape comparison does require the preserved donor pack paths. [A01, A02]</p>'))
    guide.append(page('06 / PARTS','Multipart construction',
        table(['Component group','Quantity','Process','Provenance / purpose'],component_rows,'tight')+
        '<p><b>Vehicle total: 25.</b> The five coupons are additional. Two screw-coupling references and one formed-air-pipe reference are not printable parts. Nominal wheel, axle and flange envelopes are also excluded from production STEP and print layouts.</p>'+
        img('exploded','Each exploded item links to the same source definition as its assembled counterpart. Explosion only changes presentation placement.', '100%')+
        '<p class="small">Native groups: Parameters; Construction; ComponentDefinitions; Assembled; Exploded; BoughtComponents; TrialCoupons; ModelNotes. Part IDs in the tree, CSV, STL filenames and 3MF objects correspond. Final component definitions remain authoritative; export does not duplicate the linked arrangements.</p>'))
    guide.append(page('07 / MANUFACTURING','Fine resin and functional FDM',
        '<p>The established printer context is Form Studio 1 for fine resin and Bambu Lab X1C for FDM. The actual installed resin and physical hardware were unavailable. The following are <b>trial assumptions</b>, not an approved machine job or measured fit. [M01, M02; completed brief]</p>'+
        table(['Use','Proposed process','Reason / qualification'],[
            ('Body, roof and visible fittings','Form Studio 1; Alpha Model Resin V1, 50 µm trial','30 µm may be compared on a coupon. Support location, exposure, wash/cure and warping still need an actual PreForm job and print.'),
            ('Floor and bearing carriers','X1C; unfilled PLA, 0.4 mm nozzle, 0.12 mm layers','Functional hidden sections use a different trial from the profile’s fine 0.2 / 0.08 starting setting. Coupon must establish holes and pilot threads.'),
            ('Thin handles and piping','0.35 mm wire alternative; 0.55 mm formed air-pipe reference','Metal can provide handling strength. Printed handles are supported relief; wire replacement requires hand drilling and a separate fit trial.'),
        ])+
        table(['Critical feature','Delivered mm','Meaning'],[
            ('Body wall / well backing','0.90 / 0.48','Backing follows 0.90 minus 0.42 recess'),
            ('Roof radial wall / eaves hem','0.80 / 0.25','Hem is delicate; supported resin coupon required'),
            ('Floor / solebar web / flange','1.50 / 0.55 / 0.30','FDM structure and visible resin section'),
            ('Rib relief / spring band / disc','0.18 / 0.18 / 0.20','Intentional modelling sections; not prototype plate thickness'),
            ('JointClearance','0.15 per side','0.30 total across opposing faces; not a shrink-compensation factor'),
            ('Bearing bore / depth','2.15 / 2.80','Unmeasured bought-bearing trial interface'),
            ('Bearing flange seat','3.20 diameter × 0.40 deep','Needs measurement of the actual flange'),
        ],'tight')+
        '<h2>Orientation and surface protection</h2><p>Body and roof stay separate for support access and paint. The body is open above and below; the roof underside is exposed, so neither creates a sealed resin cavity. Start support planning on hidden internal faces and the underside, with a modest tilt chosen in PreForm after checking peel forces and drainage. Keep supports off visible door ribs, recess edges, end sheets and roof crown where possible.</p>'+
        '<p>Individual STL files sit at minimum Z = 0. The floor is flipped 180° about X; bearing carriers rotate ±90° about X. Other resin positions are inspection orientations, not approved support angles. The two resin layouts fit a nominal 200 × 125 mm area with 5 mm spacing/borders; support structures and tilt can require a different layout.</p>'))
    guide.append(page('08 / FIT TRIALS','Coupons and materials',
        pair(img('trial_coupons','Five trials are separate from the 25-part vehicle.'),
        '<h2>Use the coupons first</h2><p><b>Bearing_Fit_Coupon:</b> measure the actual bearing, print the trial and establish flange seating before changing carrier bores.</p><p><b>90_ResinDetailCoupon:</b> compare raised ribs, rivet heads and thin walls after the full wash/cure process.</p><p><b>91 / 92 roof pair:</b> actual end slices test the roof wall, hem and hidden locating interface.</p><p><b>93_CarrierFloor_Coupon:</b> actual axle-station floor slice. Pair with the two real carriers, wheelset and screws to test seating, endplay and thread access.</p><p class="small">Measure after cure and, for painted joints, after the intended paint film. Change local fit parameters from those results; do not apply an unmeasured global scale factor.</p>')+
        table(['Material / bought item','Quantity','Specification or open check'],[
            ('Fine resin','20 vehicle parts + 3 coupons','Alpha Model Resin V1 is a proposed material, not confirmed installed stock'),
            ('Unfilled PLA','5 vehicle parts + 2 coupons','Floor and carrier coupon trials; final mass/consumption depends on slicing'),
            ('Metal wheelsets','2','Nominal 12.5 mm wheels, 26 mm pinpoints; exact profile, back-to-back and point geometry unmeasured'),
            ('Flanged pinpoint bearings','4','Gibson 4M63 donor candidate; measure diameter, depth, flange and seating'),
            ('M1.6 screws / nuts','8 screws / 4 nuts','M1.6 × 4 mm is a trial starting length; measure head and engagement. Four body nuts, four hand-tapped carrier pilots.'),
            ('Fine BR screw couplings','2','Bought metal; 1.2 × 2.2 mm pilot slots only; retention and buffer clearance require fit trial'),
            ('Wire / hose material','As needed','0.35 mm handles optional; 0.55 mm air-route reference and flexible end hoses'),
            ('Paint, transfers and adhesive','As needed','Red/grey scheme; dark roof/frame; white lettering. Check compatibility on spare material.'),
        ],'tight')+
        '<p class="small">No hardware purchase or fit is represented as completed. The model’s nominal 14.5 mm wheel back-to-back, 0.6 mm flange projection and 0.6 mm flange thickness are clearance envelopes, not a mandated OO wheel standard. Use the dimensions of the wheelset actually chosen.</p>'))
    guide.append(page('09 / ASSEMBLY','Build around service access',
        '<ol><li><b>Inspect and trial.</b> Print the coupons, measure hardware and adjust local allowances. Wash/cure resin fully; remove supports from the hidden faces and inspect every thin feature.</li><li><b>Dry-fit shell, roof and floor.</b> Confirm the roof’s two concealed curved locators enter freely. Fit the four M1.6 nuts into the internal open pockets; keep adhesive away from their threads.</li><li><b>Prepare the frame.</b> Dry-fit and bond the resin solebars and headstocks at their native datums. Trial the four buffer pegs in their sockets. Keep the body/floor joint removable.</li><li><b>Install running gear.</b> Fit bearings into the FDM carriers. Assemble each bought wheelset between its carrier pair, then secure the carriers from above through the floor. Align the cosmetic suspension/axleboxes around the hidden blocks without gluing the blocks in place.</li><li><b>Add brake and air detail.</b> Attach the reservoir, cylinder and independent handbrake units. Thread formed wire through the accessible seats. The two slotted cosmetic disc packs must remain detachable before wheelset servicing; qualify the chosen removable adhesive/retainer on a spare trial.</li><li><b>Paint separately.</b> Paint frame, shell, roof and small fittings. Keep paint off bearing seats, wheel treads and mating faces. Apply only the observed side’s supported lettering.</li><li><b>Final assembly.</b> Screw the floor to the four body feet from below. Fit measured metal couplings and hoses, check free wheel movement, then lower the removable roof. Do not bond the roof before completing running trials.</li></ol>'+
        pair(img('bearing_carrier_interface','Separate carrier pair and floor interface.'),img('disc_brake_component','Stationary cosmetic disc unit with upward entry slots.'))+
        note('Servicing and the disc compromise','The discs are stationary resin representations, not prototype wheel-mounted rotating discs. Lift the roof for carrier-screw access; detach the relevant disc pack; undo the two carrier screws; lower the wheelset with both carriers. CAD confirms the continuous removal path. Real screw lengths, adhesive, hose flexibility and hand access remain untested.')+
        '<p class="small">The upper carrier screws and lower body screws each passed a nominal Ø2 mm straight-driver access check. The 0.15 mm roof clearance and 12 mm upward removal sweep passed on rigid CAD parts. These checks exclude paint thickness, friction, support scars and material deformation.</p>'))
    guide.append(page('10 / FINISH AND EDITING','Paint, markings and native controls',
        '<h2>Railfreight red and grey</h2><p>Use the photograph for the red upper door band, grey lower panels, red ends and dark roof/frame. The red/grey division is approximately <b>35.64 mm above rail</b>, or 19.97 mm above the floor (±0.6 mm photographic allowance). Pick out the narrow lip immediately above the dark upper runner in body red; nominal visible depth about <b>0.9 mm</b>, approximately ±0.4 mm, remains a photographic painting inference. Exact pigment and weathering are not established by the indoor scan. [P02, T01]</p>'+
        '<p>The separate outlined SVG supplies a white BR double arrow, boxed Railfreight wordmark and VBA / 200586 panel for the observed side. <b>No literal Speedlink wording</b> is supported. Tiny unreadable data stencils and unobserved reverse-side lettering are omitted. Nimbus Sans is a disclosed substitute, not Rail Alphabet. The SVG is 128.163 × 26.168 mm at 1:1 model size; its placement PDF includes a 50 mm scale check. White artwork needs a suitable white-print transfer method or painted masks.</p>'+
        '<h2>Edit through ordinary FreeCAD recompute</h2><p>Open VBA_R01.FCStd, save a working copy and edit the yellow values in <b>Parameters</b>. Use the normal recompute command. No builder or custom Python proxy is needed for ordinary edits. Show Assembled or Exploded, not both; keep construction and coupon groups hidden unless reviewing them.</p>'+
        table(['Control','Delivery value','Useful trial scope / effect'],[
            ('RoofRise / RoofThickness','5.8 / 0.8 mm','5.5–6.1 / 0.7–1.1 mm advisory ranges; shared end profile and hidden roof joint follow'),
            ('WallThickness','0.9 mm','0.8–1.2 mm advisory; ensure recess depth leaves adequate backing'),
            ('RecessWidth / Height / Depth','3.55 / 5.6 / 0.42 mm','Width/height are photo inferences; depth 0.3–0.5 mm trial with ≥0.35 mm backing'),
            ('JointClearance','0.15 mm per side','0.20 mm tested; governs local roof/floor/nut allowances'),
            ('RibStart / RibPitch','4.02 / 3.20 mm','Seven ribs remain fixed in count; edit spacing within photo evidence'),
            ('HandleStation1/2/3','12.12 / 31.52 / 50.56 mm','Shaft stations measured from left edge of the closed door run'),
            ('Explode','1 (dimensionless)','1.35 tested; affects linked placements only'),
        ],'tight')+
        '<p class="small">The Scale cell records the job scale; it is not a global rescaling switch because converted model dimensions are stored explicitly. Large changes can invalidate topology or hardware interfaces. The guide gives advisory ranges, while the verification report identifies the actual tested edits. Native face colours are a schematic painting aid; lettering and the narrow eaves colour treatment belong to the separate artwork/previews.</p>'))
    guide.append(page('11 / REGENERATION','Reproduce and verify the project',
        '<p><b>Ordinary editing:</b> FreeCAD 1.0.0 was tested, with OpenCASCADE 7.8.1. The FCStd contains the native features and expressions. No Python add-on or source file is needed just to edit and recompute it.</p><p><b>Regeneration:</b> the scripts use FreeCAD, Part, Sketcher and MeshPart from the same installation. On this tested Linux setup they reside in /usr/lib/freecad-python3/lib and use /usr/bin/python3. Rendering/layouts need NumPy, Pillow and a C++17 compiler (g++); reports/artwork need WeasyPrint, fontTools, fontconfig and Nimbus Sans. Use a fresh copy of the project folder so the delivered evidence stays intact.</p>'+
        '<pre>cd /path/to/working-copy/VBA_R01\nQT_QPA_PLATFORM=offscreen /usr/bin/python3 source/build_vba.py --native-only\nQT_QPA_PLATFORM=offscreen /usr/bin/python3 source/configure_view.py VBA_R01.FCStd --evidence records/view_configuration.json\nQT_QPA_PLATFORM=offscreen /usr/bin/python3 source/export_vba.py\npython3 source/make_layouts.py\npython3 source/make_livery.py\npython3 source/render_vba.py</pre>'+
        '<p class="small">For another OS or packaged FreeCAD distribution, run with its matching Python environment and adjust only the module lookup path. No binary-identical archive claim is made across versions. Linux regeneration was actually tested: all 33 definitions matched the master with zero volume, placed-bound and Boolean difference. [V04]</p>'+
        '<pre>QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/validate_vba.py --phase baseline --report records/native_phases/baseline.json --work ../verification_work\nQT_QPA_PLATFORM=offscreen /usr/bin/python3 source/validate_vba.py --phase edits --report records/native_phases/edits.json --work ../verification_work\npython3 source/consolidate_native_reports.py\nQT_QPA_PLATFORM=offscreen /usr/bin/python3 source/validate_vba_exports.py\npython3 source/make_reports.py</pre>'+
        '<p class="small">Before make_reports.py, repeat the actual GUI review, clean-regeneration comparison and any affected donor audit, and record their new measured results. The report generator rejects stale master/export hashes; do not replace an old hash to bypass this check. Then render and review the new PDFs. Core geometry regeneration is self-contained; historical donor comparison needs the preserved donor pack paths.</p>'+
        table(['Folder / file','Purpose'],[
            ('VBA_R01.FCStd','Editable native master'),('source/','Reproducible builders, mesher, renderers and validators'),('exports/resin/, exports/fdm/','30 separated print STL files including coupons'),('exports/3mf/','Three named, millimetre, geometry-only layouts'),('exports/VBA_R01_Assembly.step','25 separated vehicle solids in rail coordinates'),('views/, livery/, reports/','Original CAD views, flat markings, illustrated guidance'),('records/, standard/','Evidence, measured results, component/parameter records and R01 standard extract'),
        ],'tight')+
        '<p class="tiny">Assembly-coordinate STL and bought-envelope meshes in exports/ support reproducible renders. They are review assets, not extra production parts. Use the resin/fdm folders for individual manufacturing meshes.</p>'))
    guide.append(page('12 / REFERENCES','Sources and open checks',
        '<div class="source-list">'+
        '<p><b>P01</b> LTSV, <a href="https://www.ltsv.com/w_profile_027.php">original VAA/VBA/VCA/VDA article</a>; <a href="https://www.ltsv.com/rd/profile_detail.php?id=27">updated family history</a>. Original caption gives 12 April.</p>'+
        '<p><b>P02</b> Thomas Young, <a href="https://www.ltsv.com/rd/photo_view.php?id=24">LTSV photograph 24</a>; <a href="https://www.ltsv.com/rd/photos_large/0/24L.jpg">larger labelled image</a>. Dedicated record and image give 10 April 1988 and VB003F.</p>'+
        '<p><b>P03 / P04</b> <a href="https://www.flickr.com/photos/trevs_trains/3313694969/">Stewarts Lane open-day photograph, 10 April 1988</a>, independent event-date corroboration. <a href="https://paulbartlett.zenfolio.com/brvaa">Paul Bartlett non-ventilated vans</a>: album metadata only; individual images inaccessible.</p>'+
        '<p><b>D01</b> BR, <a href="http://www.barrowmoremrg.co.uk/BRBDocuments/Book320part4Issue.pdf">Book 320 part 4</a>, PDF page 36, VB003F issue 3, ex diagram 1/286. <a href="https://www.ltsv.com/rd/design_detail.php?id=DBWN-VB003F">Design index</a>. Original scan read directly; F-S-552/F-S-489 not obtained.</p>'+
        '<p><b>B01 / B02</b> <a href="https://www.ltsv.com/rd/lot_detail.php?id=LBW-3840">Lot 3840</a>; <a href="https://www.ltsv.com/rd/number_detail.php?id=WA-200586">number 200586</a>; <a href="https://www.ltsv.com/w_ref_numbers_ab.php">air-braked numbering history</a>.</p>'+
        '<p><b>C01 / C02</b> <a href="https://www.andrewbriddonlocos.co.uk/locos/33-gone-not-forgotten/126-vba-van.html">Andrew Briddon: same-lot 200631</a>; <a href="https://www.nwpg.co.uk/about-1-2">NWPG Project Railfreight</a>. Preserved construction comparisons, not proof of 200586’s dated markings.</p>'+
        '<p><b>M01 / M02</b> Formlabs, <a href="https://formlabs.com/uk/products/form-studio-1-complete-founders-edition/">Form Studio 1</a> and <a href="https://formlabs.com/support/Choosing-the-Right-Material/">material selection</a>. Alpha Model Resin V1 supports the selected machine/layer trial; no fit or strength result is inferred from compatibility.</p>'+
        '<p><b>T01 / T02</b> records/photo_trace_200586.json and roof_profile_trace.json. Numeric tracing, calibration and explicit uncertainty; source images are linked, not redistributed.</p>'+
        '<p><b>A01 / A02</b> records/donor_archive_preservation.json, donor_audit/, component_reuse_final.json and component_reuse_geometry.json.</p>'+
        '<p><b>V01–V04</b> records/native_verification.json; independent_exports.json; gui_visual_review.json; regeneration_verification.json. Also prototype_fidelity_review.json and livery/livery_verification.json.</p></div>'+
        '<h2>What remains open</h2><p><b>Historical:</b> original painted TOPS code, exact recoding/completion date, reverse side and complete ends, hidden brake/pipe route, exact fasteners, roof seams, tiny lettering and calibrated colours. These are not silently claimed as known.</p><p><b>Manufacturing:</b> actual resin and hardware dimensions, final slicer orientations/supports, cured distortion, joint allowances after paint, screw/coupling retention, disc attachment, bearing freedom and running performance. All physical trials remain <b>NOT RUN</b>.</p>'+
        '<p class="small">This release provides a documented, editable digital construction and trial pack. It does not certify an exact unseen prototype condition or a physically proven production kit. No source photographs, diagram scans or font files are redistributed. Report typography uses installed Nimbus Sans; this is a practical Helvetica-like substitute, not Rail Alphabet.</p>'))
    write_report('VBA_R01_Construction_Guide','VBA R01 construction guide',guide)

    report=[]
    report.append(page('VERIFICATION REPORT','VBA R01 — measured results',
        '<p class="lead">Digital verification: PASS within the stated scope</p><p>The checks below were run against the delivered native master and actual exchange files. Prototype fidelity is assessed separately by evidence strength; physical manufacture remains untested.</p>'+
        table(['Area','Result','Evidence / scope'],[
            ('Native integrity and recompute','PASS — 97 / 97 checks','33 final definitions; native features, constrained sketches, restored edits and save/reopen'),
            ('Assembly interference','PASS — all 300 vehicle-part pairs','40 exact Boolean checks; 260 disjoint bounding boxes; contacts allowed'),
            ('Representative edits','PASS — five controls','RoofRise, WallThickness, RecessWidth, JointClearance and Explode'),
            ('Clean source regeneration','PASS — all 33 definitions','Zero volume, placed-bound and Boolean symmetric differences; no binary reproducibility claim'),
            ('STEP readback','PASS — 25 valid solids','Individual geometry matched to native parts in assembly coordinates'),
            ('STL readback','PASS — 30 individual meshes','25 vehicle parts plus 5 coupons; one connected closed mesh each'),
            ('3MF readback','PASS — three actual layouts','2 + 21 + 7 named objects; explicit millimetres; actual reader plus ZIP/XML inspection'),
            ('Saved GUI appearance','PASS — actual desktop review','Byte-identical isolated copy; assembled and exploded; roof/buffer curve review'),
            ('Slicer/support/layer preparation','NOT RUN','3MF contains geometry only, without machine settings or supports'),
            ('Printing, cure, fit, assembly, running','NOT RUN','No physical tests or measurements supplied'),
        ])+
        '<h2>Frozen master and runtime</h2><p>FreeCAD <b>1.0.0</b>, OpenCASCADE <b>7.8.1</b>, Linux. Native checks use stock FreeCAD and Part without importing the builder. Export checks use stock FreeCAD Part/Mesh plus an independent standard-library XML reader. [V01, V02]</p><p class="mono">VBA_R01.FCStd SHA-256<br>'+esc(n['master_sha256'])+'</p>'+
        note('Reading PASS correctly','A PASS confirms the named digital check and its stated assumptions. It does not turn inferred prototype detail into a measurement, establish global minimum wall thickness from samples, or demonstrate printability and running performance.')+
        '<p class="small">The original GUI-not-run entry in the headless native report concerns that validator’s scope. The later separate gui_visual_review.json records the actual desktop inspection. The report and all raw results remain linked to the master hash.</p>'))
    report.append(page('01 / DIMENSIONS','Final geometry measurements',
        '<p>The principal datums were measured on saved final solids, cylinder axes and extremal surfaces, not read only from parameter cells. The native comparison tolerance is 0.00001 mm; this is a numerical CAD test, not a prototype or printer accuracy claim. [V01]</p>'+table(['Datum','Target mm','Measured mm','Result'],datum_rows,'tight')+
        '<h2>Critical thickness and interface samples</h2>'+table(['Sample on final geometry','Measured mm','Result'],[(r['feature'],f"{r['measured_mm']:.3f}",r['status']) for r in n['details']['critical_spot_checks']], 'tight')+
        '<p class="small">These 15 probes cover specifically named features and intervals. They do not establish a global minimum section throughout every solid. The 0.20 mm discs, 0.25 mm roof hem and fine spring/handle relief remain physical coupon priorities.</p>'))
    report.append(page('02 / NATIVE BEHAVIOUR','Edits, restoration and assembly',
        table(['Ordinary parameter edit','Measured downstream response','Restoration'],[
            ('RoofRise 5.8 → 6.0 mm','Eaves lowered 0.20 mm; crown unchanged; roof and body volume changed','Restored 5.8; saved, closed and reopened'),
            ('WallThickness 0.90 → 1.05 mm','Wall and well backing each increased 0.15 mm','Restored 0.90; saved, closed and reopened'),
            ('RecessWidth 3.55 → 3.85 mm','Actual upper well width increased 0.30 mm','Restored 3.55; saved, closed and reopened'),
            ('JointClearance 0.15 → 0.20 mm','Roof gap increased 0.05 mm; floor width reduced 0.10 mm','Restored 0.15; saved, closed and reopened'),
            ('Explode 1.0 → 1.35','28 linked placements followed; physical source geometry unchanged','Restored 1.0; saved, closed and reopened'),
        ])+
        '<p>Every trial recomputed the same saved native document, checked source validity and both linked arrangements, restored its original value and verified a reopened saved copy. The master itself was not modified. All tested sketches were fully constrained; no custom Python proxy was required. These are representative checks, not a claim that arbitrary parameter combinations work. [V01]</p>'+
        table(['Assembly check','Method and result','Limit'],[
            ('25 physical parts / 300 pairs','40 exact Boolean common-volume checks and 260 disjoint boxes; no unintended overlap above 0.00001 mm³','Coupons and hardware symbols excluded from this pair set'),
            ('Nominal wheel/shaft/flange','Rigid bought-envelope checks against final components: PASS','12.5 wheel, 26 axle, 2 shaft, 14.5 back-to-back and 0.6 flange assumptions unmeasured'),
            ('Wheelset service path','Continuous 16 mm downward sweep with both carriers after detaching disc pack: PASS','Actual pinpoint shape, bearings, adhesive and hoses not physically tested'),
            ('Eight screw approaches','Continuous Ø2 mm straight-driver envelope: PASS','Actual screwdriver, screw head and engagement remain unmeasured'),
            ('Roof removal','Exact minimum gap 0.15 mm and continuous 12 mm upward path: PASS','Paint, friction and cured warping excluded'),
            ('Air and coupling references','Reference clearances and air-route/brake-crossbeam correction: PASS','Approximate envelopes; actual coupling retention unresolved'),
        ],'tight')+
        '<h2>One definition across views</h2><p>Twenty-five vehicle definitions and three hardware references each have assembled and exploded App::Link instances. Five coupons remain separate. Source changes propagate to both arrangements. STEP exports only the 25 vehicle solids; print files export each physical source once at its documented print placement.</p>'))
    max_vol=max(abs(x['relative_volume_error']) for x in e['stls'])*100
    max_bb=max(x['max_bbox_error_mm'] for x in e['stls'])
    tri=sum(x['triangles'] for x in e['stls'])
    max_step=max(abs(x['volume_delta_mm3']) for x in e['step']['component_matches'])
    report.append(page('03 / EXCHANGE FILES','Actual export readback',
        table(['Representation','Settings / units','Readback result'],[
            ('FreeCAD display','Deviation 0.01% of object size; Angular Deflection 5°','Metadata checked, then actual desktop assembled/exploded visual review'),
            ('Standard STL','Absolute deflection 0.01 mm, 5°, Relative=False','Applied to most parts; exported from native definitions'),
            ('Selective finer STL','0.005 mm, 2°, Relative=False','Roof, its mating coupon and four rounded buffer components'),
            ('STEP','Millimetres; assembly X/Y/Z rail datums','25 valid solids with individual native matches'),
            ('3MF','Explicit unit=millimeter; separate named resources/build items','Geometry-only layouts; no supports, profile or toolpaths'),
        ])+
        '<h2>Measured mesh agreement</h2>'+table(['Metric','Result'],[
            ('Individual STL files / total triangles',f'30 / {tri:,}'),
            ('Maximum absolute relative STL/native volume difference',f'{max_vol:.4f}%'),
            ('Maximum STL/native bound difference',f'{max_bb:.5f} mm'),
            ('Maximum per-component STEP/native volume difference',f'{max_step:.6f} mm³'),
            ('STL topology checks','All one connected closed mesh, consistently oriented, without reported non-manifold or corrupted facets'),
            ('3MF object counts','Resin shells 2; resin detail/coupons 21; FDM parts/coupons 7'),
        ])+
        '<p>The validator checks actual readback sizes and placements against rotated/translated native geometry. STL has no intrinsic unit tag; millimetres are established by the export convention and measured bounds. STEP retains rail coordinates; individual STLs rest at minimum Z = 0. 3MF build items preserve separation and object identity. [V02]</p>'+
        note('What the mesh checks do not claim','Requested deflection is a mesher setting, not a certified whole-surface error bound or printer accuracy. A dedicated global mesh self-intersection certification was <b>NOT RUN</b>; solid validity, closure, manifoldness, orientation and agreement checks were run. Production slicing, support/layer review and machine import remain <b>NOT RUN</b>.')+
        '<h2>Curves checked at the right level</h2><p>The native roof contains analytic cylindrical surfaces; rounded buffers retain analytic spherical/cylindrical features. The selected finer meshes and GUI inspection address their representation. Neither tessellation setting is used to claim the undimensioned prototype roof radius is exact. [T02, V01–V03]</p>'))
    report.append(page('04 / REFERENCE FIDELITY','Feature inventory and uncertainty',
        table(['Area','Delivered feature','Evidence and qualification'],feature_rows,'tight')+
        '<h2>Corrections made during construction</h2><p>The body uses the dated photograph’s three recesses and handle stations, seven ribs and lower red-band boundary. The roof rise/hem follows a separate VB003F trace. The VBB fixing matrix was omitted where selected-wagon evidence could not support it. Long-link suspension and disc braking replace incompatible donor equipment, and the through vacuum pipe is absent. The narrow red eaves lip is specified in paint guidance/previews; native viewport colours stay schematic.</p>'+
        '<p>Prototype dating is also qualified: the newer record/image gives 10 April 1988, while the original article gives 12 April. Lot 3840 and diagram 1/286 are supported; exact individual completion and initial painted TOPS code are not. The model is not described as an established ex-VBB conversion. [P01/P02, D01, B01/B02]</p>'+
        '<h2>Limits on fine detail</h2><p>Eleven spring relief bands illustrate a leaf pack; the exact selected-wagon count is unknown. Disc diameter and calliper detail, hidden pipe/rod routing, lamp brackets and some headstock/underframe fixing representations remain inferred. Stationary resin discs, thicker inward walls, supported handle relief and three concealed floor bearers are deliberate modelling/manufacturing choices.</p>'+
        '<p class="small">Source photographs and drawings were inspected internally. The package provides links, numeric traces, original CAD views and a separate fidelity record rather than reproducing unlicensed source images. The photo-comparison camera is approximate and must not be read as a calibrated silhouette overlay.</p>'))
    report.append(page('05 / RELEASE EVIDENCE','Disposition and outstanding trials',
        '<h2>Reproducibility and preservation</h2><p>A clean native-only build in a separate directory produced all 33 expected definitions. Both documents recomputed as valid single solids without object errors. Volume, placed bounds and two-way Boolean differences were zero for every definition. This proves geometry regeneration under the recorded runtime; FCStd binary identity is not claimed. [V04]</p><p>All 727 donor files and 25 reference-pack files matched their archive bytes. Four VBB carriers, four buffers and the bearing coupon matched exactly, with 27 shared parameter values retained. [A01/A02]</p>'+
        table(['Unperformed activity','Status','Required evidence to close'],[
            ('Final PreForm/Bambu job and layer inspection','NOT RUN','Chosen resin/material settings, orientations, supports and layer previews'),
            ('Printed detail survival and distortion','NOT RUN','Washed/cured resin coupon and full shell/roof measurements'),
            ('Bearing, axle, thread and roof fit','NOT RUN','Actual hardware dimensions, coupon results, cured/painted clearances'),
            ('Physical assembly and servicing','NOT RUN','Coupling retention, removable disc attachment, screw engagement and practical access'),
            ('Track running and coupling behaviour','NOT RUN','Back-to-back, free rolling, curves, points and buffer/coupling tests'),
            ('Transfers and finish','NOT RUN','White opacity, print scale, adhesion and paint compatibility trial'),
            ('Exact unseen prototype detail','NOT RUN','Additional dated photographs or works drawings; no fabricated certainty'),
        ])+
        '<h2>Where to find the measured evidence</h2>'+table(['Record','Contents'],[
            ('native_verification.json and native_phases/','97 check results, actual metrics, parameter edits and restoration'),
            ('independent_exports.json','Per-file hashes, topology, bounds, units and native comparison'),
            ('regeneration_verification.json','Fresh-build comparison, invocation, runtime and master hashes'),
            ('gui_visual_review.json / view_configuration.json','Desktop review versus saved view metadata'),
            ('component_reuse_final.json / donor_audit/','Actual donor inspection, component classification and preservation'),
            ('prototype_research.json / prototype_fidelity_review.json','Evidence strength, all-round feature review and source discrepancies'),
            ('livery/livery_verification.json','Artwork size/outlines and inspected two-page placement proof'),
        ],'tight')+
        '<p class="small">The complete construction guide carries source IDs P01–M02 and links. SHA256SUMS.txt identifies the packaged files. A later geometry or export change requires relevant checks to be repeated; historical PASS records must not be relabelled as results for another file. Report layout review is separate from CAD validation.</p>'))
    write_report('VBA_R01_Verification_Report','VBA R01 verification report',report)
    print('Generated construction guide (13 designed pages), verification report (6 designed pages), CSV inventories and brief.')


if __name__ == '__main__':
    main()
