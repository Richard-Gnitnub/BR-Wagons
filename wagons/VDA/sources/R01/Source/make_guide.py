"""Build the illustrated HTML/PDF guide from final records and CAD previews.

Requires Python 3, WeasyPrint and the Nimbus Sans font family. The editable HTML
embeds its illustrations; the PDF is a companion, not the sole project record.
"""
from pathlib import Path
import base64
import csv
import html
import json
from weasyprint import HTML

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / 'documentation'


def pic(name, cls='', caption=''):
    path = ROOT / 'previews' / name
    encoded = base64.b64encode(path.read_bytes()).decode()
    return f'<figure class="{cls}"><img src="data:image/png;base64,{encoded}"><figcaption>{caption}</figcaption></figure>'


def table(headers, rows, cls=''):
    return '<table class="'+cls+'"><thead><tr>'+''.join('<th>'+s+'</th>' for s in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+str(s)+'</td>' for s in row)+'</tr>' for row in rows)+'</tbody></table>'


def main():
    manifest = json.loads((ROOT/'evidence/build_manifest.json').read_text())
    summary_path = ROOT/'evidence/verification_summary.json'
    summary = json.loads(summary_path.read_text()) if summary_path.exists() else {'checks': [], 'native_hash': 'Verification pending'}
    physical = [p for p in manifest['parts'] if not p.get('coupon')]
    meshes = sum(p['triangles'] for p in manifest['parts'])
    pages = []
    pages.append('''<section class="page cover"><div class="eyebrow">BR 3D MODELS · OO / 1:76.2 · R01</div>
    <h1>VDA 210283</h1><h2 class="subtitle">Construction and verification guide</h2>
    <p class="lead">Standard production van in Railfreight red and grey.<br>Bridgend, 1 December 1988.</p>'''
    + pic('assembled.png','hero','Actual exported CAD geometry, with a flat paint and lettering study. Bought wheelsets and metal fittings appear as reference envelopes.')
    + '''<div class="bar">25 vehicle parts · 20 resin · 5 FDM · 4 separate trial coupons</div>
    <div class="cols"><div><h2>Selected prototype</h2><p><b>210283, VD001A, lot 3908.</b> BR Shildon batch 210100–210399, recorded as 1977 by LTSV. Gavin Judd’s dated photograph establishes the observed side and livery. The individual completion date is unknown. [S1–S5]</p>
    <p>Long-link suspension, roller axleboxes, hydraulic buffers, BR screw couplings and air-disc brakes follow the original BR diagram. The VDA body, roof and running gear use their own references.</p></div>
    <div><h2>Delivery status</h2><p>The native model, linked arrangements, exchange geometry, individual meshes and engineering records form a <b>digital construction candidate</b>. The verification table on page 6 records the checks actually performed.</p>
    <p><b>Physical printing, cured fit, bearing fit and running trials: NOT RUN.</b> Slicer support and layer inspection also remain outstanding. Start with the supplied coupons.</p></div></div>
    <p class="small">Construction standard: BR 3D Modelling Reference Pack R01, core requirements and OO fine-detail railway profile. The present brief assigns visible detail to resin and hidden functional parts to the X1C. Accepted VBB R02 files remain unchanged.</p></section>''')

    dims = [('Over buffers','11,250','147.6378'),('Over headstocks','10,210','133.9895'),('Wheelbase','6,320','82.9396'),('Overall roof width','2,692','35.3281'),('Rail to floor','1,199','15.7349'),('Rail to crown','3,745','49.1470'),('Central doorway','4,978','65.3281'),('Each cupboard pair opening','2,486','32.6247'),('Clear door height','1,989','26.1024'),('Buffer centre height','1,041','13.6614'),('Buffer centres','1,740','22.8346'),('Buffer head diameter','457','5.9974'),('Prototype wheel diameter','860','11.2861')]
    pages.append('<section class="page"><div class="eyebrow">01 · PROTOTYPE AND GEOMETRY</div><h1>Datums before detail</h1>'
    + '<p>The controlling drawing is <b>BR VD001A, Issue 3</b>, PDF page 47 of <i>Book320part4Issue</i>. It names lots 3855 and 3908 and references GA F-A1-7832. The detailed works GA itself was not recovered. [S1]</p>'
    + '<div class="cols"><div>'+table(['Dimension','BR mm','OO mm'],dims,'numeric')+'</div><div><h2>Evidence classes</h2><p><b>D — documented:</b> printed dimensions and equipment types from the BR diagram.</p><p><b>P — traced estimate:</b> photographed proportions, end framing, roof section and local fittings. These have source uncertainty.</p><p><b>I — inferred:</b> hidden geometry, reverse-side details and unobserved fittings on 210283.</p><p><b>M — manufacturing:</b> wall thickness, relief, working clearances, stationary cosmetic discs and commercial wheel choice.</p><h2>Wheel choice</h2><p>PS34 is a candidate 11.5 mm plain-disc wheelset on a 24.5 mm axle. Its diameter exceeds exact scale by <b>0.2139 mm</b>; the axle centre sits 0.1070 mm higher than exact scale. The floor and buffer heights remain at the BR datums. [M4]</p><h2>Internal dimensions</h2><p>BR inside dimensions are 10,156 × 2,520 mm. The model’s nominal closed cavity is approximately <b>130.19 × 32.40 mm</b>, reduced by thicker walls, inset end skins and local feet. It is an explicit manufacturing departure.</p></div></div>'
    + '<h2>Tracing and cross-check</h2><p>The selected side was corrected using a four-point homography, calibrated to the documented inside length and clear doorway height. Ambiguous panel/frame edges limit its precision. The central opening occupies 0.4934 of the traced length, against 0.4902 from the drawing. Wheel hubs provide an independent horizontal calibration. Raw points and the transform accompany the model.</p>'
    + '<p>A separate end-diagram trace estimates an eave height of 3,276 ±30 mm. The roof uses a circular approximation with <b>6.15 mm rise</b>, approximately 28.44 mm radius, and a supported 1.10 mm eaves hem. Crown and width are documented; radius, eave and hem are estimates. Roof seams were not resolved.</p></section>')

    inventory = [
        ('Both sides','6 leaves; 4 operating wells; 7 intermediate strips / 8 courses per leaf.','Selected side observed; opposite side inferred.'),
        ('Door mechanisms','2 central sliders; 2 cupboard pairs; 8 cupboard hinges per side; opposed slider handles and cupboard quadrants.','BR diagram / 210283 / 200955 detail.'),
        ('Fixings','One fine internal row per cupboard leaf, three per slider; round relief heads, hex keeper fasteners.','Rows observed; exact full fixing schedule unresolved.'),
        ('Both ends','2 intermediate T posts, 2 horizontal rails, outer posts; broad flange narrows near roof and continues over the beam.','Same-design 200955 detail; 210283 ends unavailable.'),
        ('Roof','Smooth removable circular shell; eaves hem; two concealed locating ribs.','Documented envelope; traced section; seam count unresolved.'),
        ('Underframe','Deep-centre solebars; 4 long-link suspension units; roller caps; outboard discs; separate side levers.','Equipment documented; hidden sizes/routing inferred.'),
        ('Small fittings','2 lamp irons; central screw-coupling pilots; air-only pipe; runner brackets and locking wells.','Type evidence / explicit inference. No unsupported extra steps or handrails invented.')]
    pages.append('<section class="page"><div class="eyebrow">02 · DEFINING FEATURES</div><h1>Reference comparison</h1>'
    + '<div class="imagegrid">'+pic('door_detail.png',caption='Sliding-door runners, courses and recessed operating handle.')+pic('cupboard_detail.png',caption='Cupboard hinge, paired seam and curved operating quadrant.')+pic('end_detail.png',caption='External framing and its relationship to the headstock.')+pic('suspension_detail.png',caption='Long links, roller axlebox and wheel-face disc representation.')+'</div>'
    + table(['Area','Model inventory','Evidence coverage'],inventory,'compact')
    + '<p class="small">Only the photographed side of 210283 has direct dated visual coverage. Both sides, both ends, roof and underframe have been inspected as CAD views; that does not establish unobserved prototype details. Repeated fittings are identified as inferences rather than independent photographic confirmations.</p></section>')

    pages.append('<section class="page"><div class="eyebrow">03 · PARTS AND ASSEMBLY</div><h1>A removable, serviceable build</h1>'
    + pic('exploded.png','exploded','The exploded arrangement uses the same component definitions and offsets as the native file. Wheels, couplings and air pipe are bought or formed references.')
    + table(['Printed group','Quantity / process','Attachment'],[
        ('Body and roof','2 resin','Captured-nut feet; roof locating ribs'),('Floor and bearing blocks','1 + 4 FDM','Four body screws; four bearing-block screws'),('Solebars and suspension','2 + 4 resin','Located against floor / carrier datums; adhesive'),('Headstocks and buffers','2 + 4 resin','End abutments; Ø1.10 mm buffer pegs'),('Brake details and air equipment','2 disc units + 2 levers + reservoir + cylinder, resin','Mounting lands against floor / solebar')],'compact')
    + '<ol class="assembly"><li><b>Prove the interfaces.</b> Measure the bought wheels and bearings. Print the bearing and matching body/roof coupons with the intended material, orientation and cure. Select the fit before printing the long parts.</li><li><b>Prepare the chassis.</b> Fit four bearings to the removable blocks. Fit the complete wheelsets and blocks to the floor, using the four M1.6 block screws from above. Check free rotation and end float before adding cosmetic brake parts.</li><li><b>Secure the running gear.</b> Raise each slotted brake pack from below around the axle. Use small removable adhesive tacks at its floor pads; detach the pack before servicing a wheelset. Align and bond the solebars, cosmetic suspension and air equipment. Keep adhesive away from bearings and rotating clearances.</li><li><b>Complete the ends.</b> Fit headstocks and buffer pegs, then bought metal screw couplings. Thread and form the air pipe through its seats; use flexible sleeving for the hose tails. Keep the underside accessible for adjustment.</li><li><b>Join body and floor.</b> Insert four M1.6 nuts into the body feet through the open top. Fit four trial M1.6 ×4 screws from below. Dry-fit the roof on its two ribs; retain access to the bearing screws.</li><li><b>Finish and test.</b> Prime and paint after dry fitting. Apply lettering using the placement sheet. Add secured ballast only after a running trial, then test your tightest curves, pointwork and coupling pull before final bonding.</li></ol></section>')

    pages.append('<section class="page"><div class="eyebrow">04 · MANUFACTURE AND BOUGHT PARTS</div><h1>Trial settings, explicit allowances</h1>'
    + '<div class="cols"><div><h2>Resin detail</h2><p><b>Form Studio 1 / Alpha Model Resin V1.</b> Verified nominal build volume 200 ×125 ×235 mm and 35 µm XY pixels. Use the current official PreForm material profile. Start with 50 µm layers and compare 30 µm on the detail coupon. Pixel pitch is not a proven minimum feature size. [M1–M3]</p><p>The linked Form 4 / Grey V5 design guide does not validate this printer/material pair. No exposure values, support design or cured-fit claims are supplied.</p></div><div><h2>Functional FDM</h2><p><b>Bambu Lab X1C / unfilled PLA.</b> Trial 0.4 mm nozzle and 0.12 mm layers for the hidden floor and bearing blocks. This is a functional-part adaptation of the reference pack’s 0.2 mm / 0.08 mm fine-detail starting profile. Match the actual nozzle in Bambu Studio. [M5]</p><p>Floor STL is inverted for its flat upper face; bearing bores face vertically in their print orientation. Review bridging and first-layer effects in the slicer.</p></div></div>'
    + table(['Feature','Nominal model value','Qualification'],[
        ('Body / roof','0.90 / 0.80 mm','Inward body wall; radial roof wall'),('Door-well substrate','0.47 mm','0.90 minus 0.43 mm recess; selected spots checked'),('Roof hem / disc ring','0.25 / 0.20 mm','Supported fine resin detail; handling trial required'),('Body/roof location','0.15 mm per mating face','Before paint, shrinkage and cure variation'),('Buffer peg / seat','Ø1.10 / Ø1.40 mm','0.15 mm radial allowance'),('Body screw-head relief','Ø3.40 mm plus open hanger notch','Hidden tabs widened to 0.80 mm; 0.30 mm outer land'),('Small fixing heads','Ø0.22 ×0.08 mm relief','Enlarged shallow round representation; primer trial'),('Bearing coupon','Ø2.05 / 2.15 / 2.25 mm','From notched end; 2.8 mm depth, Ø3.2 ×0.4 flange seat'),('Roof-joint coupons','Actual body and roof end sections','Print and cure together; assess the real mating joint')],'compact')
    + '<h2>Buy or supply</h2>'
    + table(['Item','Quantity','Candidate / measurement required'],[
        ('Wheelsets','2 axles','Peters Spares PS34, one pack; 11.5 mm disc / 24.5 mm axle / 2 mm shaft [M4]'),('Pinpoint bearings','4','Alan Gibson 4M63; measure body, flange and internal point depth [M6]'),('Fasteners','8 screws +4 nuts','M1.6 ×4 socket cap trial; M1.6 DIN934 nuts. Check engagement [M7]'),('Screw couplings','2','MJT 4951, one at each end; fit to 1.2 ×2.2 mm pilot [M8]'),('Wire / hose','As required','0.31 mm for optional handles or lamp irons; 0.4 mm air-pipe core with sleeve [M9]'),('Railfreight transfers','2 pairs','Fox FRH4900/1+/2 logo candidate; separate/custom 210283 panel [M10]'),('Other','As required','Adhesive, primer, Railfreight paints and secured ballast')],'compact')
    + '<p class="small">Three geometry-only 3MF layouts fit the nominal resin/FDM bed rectangles before supports. They contain no machine settings, exposures or toolpaths. Full bearing endplay, wheel flange/back-to-back dimensions and rotating clearances remain dependent on actual hardware.</p></section>')

    checks = [(html.escape(c['item']),c['status'],html.escape(c['result'])) for c in summary.get('checks',[])]
    if not checks: checks=[('Final verification','NOT RUN','Awaiting final hash-bound records.')]
    pages.append('<section class="page"><div class="eyebrow">05 · DIGITAL VERIFICATION</div><h1>What has been checked</h1>'
    + table(['Check','Status','Result / scope'],checks,'compact')
    + '<p class="small">Detailed results, methods and file hashes are in <code>evidence/</code>. PASS means the stated digital check passed within its recorded tolerance. It is not a substitute for a physical fit or an exhaustive minimum-wall analysis.</p>'
    + '<h2>Native editing</h2><p>Open <b>VDA_R01.FCStd</b> in FreeCAD 1.0 or a compatible later version. The geometry and interface cells in <b>Parameters</b> drive ordinary native features and expressions. <b>Scale</b> records the job scale; it does not rescale the model. No external Python proxy is required to reopen or recompute. Use a copy for edits. Fixed detail topology, such as the selected number of fixing sites, remains fixed unless the feature construction is edited.</p>'
    + '<p>Show <b>Assembled</b> or <b>Exploded</b>, leaving the other hidden. Both contain App::Links to the same source components. <b>Explode</b> changes presentation offsets only. <b>TrialCoupons</b> and <b>BoughtComponents</b> are separately identified; bought envelopes are excluded from manufacturing exports.</p>'
    + '<h2>Display and export settings</h2>'
    + table(['Use','Linear setting','Angular setting'],[('Saved FreeCAD display','0.01% View Deviation','5°'),('Resin component meshes','0.005 mm absolute','2°'),('FDM component meshes','0.01 mm absolute','5°')],'compact')
    + f'<p>Mesh export uses <code>Relative=False</code> and explicit degrees-to-radians conversion. The {len(manifest["parts"])} printable STLs contain {meshes:,} triangles in total. Fine settings preserve small resin fittings; the nominal deflection is a mesher target, not a measured maximum surface error or printer accuracy.</p>'
    + '<p class="small">Reproduction: run <code>source/build_vda.py</code> with FreeCAD’s Python modules, then <code>configure_view.py</code>, <code>make_layouts.py</code> and the validation/render scripts. The README gives tested commands and dependencies. Source changes require fresh exports and checks.</p></section>')

    pages.append('<section class="page"><div class="eyebrow">06 · VBB REUSE AND OPEN EVIDENCE</div><h1>Preserve the donor; qualify the variant</h1>'
    + table(['VBB item / method','VDA decision'],[
        ('Native authoring helpers','Retain native helper methods. VBB R02 source and native files remain unchanged; input hashes recorded.'),('Body / roof','New VDA geometry: six leaves per side, four wells, external end framing and a new circular roof section.'),('Floor fixing pattern','Retain four M1.6 centres at X ±54, Y ±12.6 mm and the concealed captive-nut method. Floor outline and thickness are VDA controls.'),('Bearing architecture','Retain removable blocks, cup/flange seats and accessible screws. VDA axle height and carrier centres differ; each carrier moves inward 0.75 mm for the shorter axle candidate.'),('Hydraulic buffers','Retain the native construction and locating-peg method. VDA installation uses 1,041 mm height and 1,740 mm centres. Local comparison is recorded separately.'),('Solebars / suspension','New deep-centre VDA solebars and long-link/roller-box appearance. Hidden attachment relief clears the retained body screws. VBB wheel size and suspension detail do not carry over.'),('Brake equipment','New outboard wheel-face disc representation and side levers. Tread-brake parts and vacuum piping are omitted.'),('Couplings / air route','Retain the 1.2 ×2.2 mm coupling pilot method, with a bought metal screw coupling. Air-only wire route remains a declared inference.'),('Fit coupons','Retain the three-seat bearing trial method; add real body/roof mating sections and a resin detail coupon.')],'compact')
    + '<h2>Consequential uncertainties</h2><p><b>Same-wagon coverage.</b> The reverse side and both complete ends of 210283 were not recovered. Their geometry follows VD001A and supplementary 200955 photographs, a different wagon and batch. Paul Bartlett’s gallery text was read, but full-size image access was blocked. The actual detailed BR works GA was unavailable.</p>'
    + '<p><b>Handed fittings.</b> The two handbrake levers have independent controls. Lamp irons occupy the left outer panel as viewed from each end, based on type evidence. The inferred through air pipe stays at global Y +4.5 mm: it appears left at End A and right at End B. This end-to-end arrangement has not been verified on 210283.</p>'
    + '<p><b>Detail and finish.</b> Exact full fixing counts/types, roof seams, hidden caliper/actuator sizes, pipe routing and small stencils are unresolved. Regularised fixing rows and eleven illustrative spring leaves are estimates. The render’s red/grey colours and Nimbus Sans lettering are placement aids, not certified paint matches or exact transfer artwork.</p>'
    + '<p><b>Operating departures.</b> Doors are closed and non-working; suspension is rigid and cosmetic. Static resin disc annuli sit clear of the rotating wheels. Upward entry slots allow installation around complete wheelsets; the brake pack must remain removable for wheel servicing. Resin durability, bearing retention, coupling strength and track performance require physical trials. The model is not certified to an EM/P4 wheel or track standard.</p></section>')

    source_links = [
      ('S1','Original BR VD001A Issue 3 — PDF page 47','http://www.barrowmoremrg.co.uk/BRBDocuments/Book320part4Issue.pdf'),
      ('S2','Gavin Judd: 210283, Bridgend, 1 December 1988','https://ukrailwaypics.smugmug.com/UKRailRollingstock/V-Tops-codes/VDA-vans/i-7Vt5HSC'),
      ('S3','LTSV VAA/VBA/VCA/VDA family history','https://www.ltsv.com/rd/profile_detail.php?id=27'),
      ('S4','LTSV lot 3908','https://www.ltsv.com/rd/lot_detail.php?id=LBW-3908'),
      ('S5','LTSV batch 210100–210399','https://www.ltsv.com/rd/batch_detail.php?id=BWA-210100'),
      ('S6','Paul Bartlett’s VDA gallery — text read; full images unavailable','https://paulbartlett.zenfolio.com/brvda'),
      ('S7','200955, York, 13 April 2007 — end framing','https://ukrailwaypics.smugmug.com/UKRailRollingstock/V-Tops-codes/VDA-vans/i-vb578rW'),
      ('S8','200955, York, 13 April 2007 — suspension','https://ukrailwaypics.smugmug.com/UKRailRollingstock/V-Tops-codes/VDA-vans/i-MGJdxB6'),
      ('M1','Formlabs — printer specifications','https://formlabs.com/uk/3d-printers/resin/tech-specs/'),
      ('M2','Formlabs — material selection','https://formlabs.com/support/Choosing-the-Right-Material/'),
      ('M3','Formlabs — PreForm release notes','https://formlabs.com/support/PreForm-Release-Notes/'),
      ('M4','Peters Spares — PS34 wheelsets','https://www.petersspares.com/p/peters-spares-ps34-lima-replacement-115mm-wagon-coach-wheels-x1-pair-one-wheellive-to-axle'),
      ('M5','Bambu Lab — X1-Carbon specifications','https://public-cdn.bambulab.com/store/bambulab-X1-carbon-tech-specs.pdf?v=20250125035215'),
      ('M6','Alan Gibson — catalogue, wheelsets and bearings','https://www.alangibsonworkshop.com/catalogue.pdf'),
      ('M7','Accu — M1.6 ×4 socket cap screw','https://www.accu.co.uk/metric-cap-head-screws/3781-SSCF-M1-6-4-A2'),
      ('M8','MJT — 4951 screw couplings','https://www.dartcastings.co.uk/mjt/4951.php'),
      ('M9','Cambrian — 0.31 mm brass wire','https://www.cambrianmodelrail.co.uk/store/Brass-Straight-Wire-0-31mm-dia-x-250mm-Packs-of-10-and-100-p545566620'),('M10','Fox — Railfreight logo transfers, OO','https://www.fox-transfers.co.uk/transfers/railfreight-livery-logos')]
    sources='<div class="sources">'+''.join(f'<p><b>{code}</b> <a href="{html.escape(url)}">{label}</a></p>' for code,label,url in source_links)+'</div>'
    pages.append('<section class="page"><div class="eyebrow">07 · SOURCES AND FILES</div><h1>Use the records with the model</h1>'
    + '<p>The full source record includes access status, tracing method, source hashes, dated-photo caption feed and supplementary 2019 detail links. Copyright photographs and the scanned BR document are linked, not redistributed. Source access and supplier research: 25 November 2026.</p>'
    + sources
    + '<h2>Pack contents</h2>'
    + table(['Location','Purpose'],[('VDA_R01.FCStd','Editable master; assembled and exploded links'),('source/','Reproducible native build, export/layout, rendering and checking code'),('exports/resin/ and exports/fdm/','29 individually identified printable STLs, including four coupons'),('exports/3mf/','Three geometry-only bed layouts'),('exports/VDA_R01_Assembly.step','25 printed vehicle-part solids in assembly coordinates'),('previews/','Assembled, exploded, both sides, both ends, roof, underframe and detail images'),('evidence/','Source, reuse, parameters, trace, hashes and verification results'),('livery/','1:1 model-mm SVG placement study; read its qualifications')],'compact')
    + '<p class="small">The additional <code>*_assembly.stl</code> and <code>bought_envelope_*.stl</code> files support reproducible previews; they are not the individual print set. The HTML version of this guide is editable and self-contained. Nimbus Sans is a practical modern sans-serif substitute; it is not Rail Alphabet. The BR double-arrow redraw used in the placement study is credited in the livery record.</p>'
    + '<div class="bar">Next practical step: print the coupons, measure the actual hardware, then trial one complete running chassis.</div></section>')

    css='''@page {size:A4;margin:15mm 17mm 16mm; @bottom-left {content:"BR 3D Models  |  VDA 210283  |  R01";font-family:"Nimbus Sans",sans-serif;font-size:8pt;color:#596166} @bottom-right {content:counter(page);font-family:"Nimbus Sans",sans-serif;font-size:8pt;color:#596166}}
    *{box-sizing:border-box}body{font-family:"Nimbus Sans",Arial,sans-serif;font-size:9.5pt;line-height:1.28;color:#202b30;margin:0} .page{break-after:page} .page:last-child{break-after:auto}h1{font-size:27pt;line-height:1.03;margin:3mm 0 5mm;font-weight:700;letter-spacing:-.3pt} h2{font-size:13pt;line-height:1.12;margin:4mm 0 2mm}p{margin:0 0 2.6mm}b{font-weight:700}.eyebrow{border-top:2mm solid #993f36;padding-top:3mm;color:#596166;font-size:9pt;letter-spacing:.8pt;font-weight:700}.subtitle{font-size:19pt;margin:0 0 5mm}.lead{font-size:14pt;line-height:1.25}.bar{background:#202b30;color:white;font-size:10pt;padding:3mm 4mm;margin:4mm 0}.cols{display:flex;gap:7mm}.cols>div{width:50%}table{border-collapse:collapse;width:100%;margin:2mm 0 4mm;font-size:9pt;line-height:1.2}th{text-align:left;background:#e7e7e1;border-top:1pt solid #202b30;padding:2mm 1.8mm;vertical-align:top;font-weight:700}td{border-bottom:.4pt solid #c6cac7;padding:1.8mm;vertical-align:top}tr{break-inside:avoid}.compact{font-size:8.7pt}.compact td{padding:1.6mm 1.8mm}.numeric td:nth-child(n+2){text-align:right;white-space:nowrap}.numeric th:nth-child(n+2){text-align:right}.numeric td:first-child{width:54%}.small{font-size:8.3pt;color:#4a575d;line-height:1.28}figure{margin:0 0 2mm}figure img{width:100%;height:auto;display:block}figcaption{font-size:8pt;color:#536068;margin-top:1.4mm;line-height:1.2}.hero{margin:3mm -4mm 3mm}.hero img{height:99mm;object-fit:contain}.exploded img{height:87mm;object-fit:contain}.imagegrid{display:grid;grid-template-columns:1fr 1fr;gap:4mm;margin:2mm 0 4mm}.imagegrid img{height:42mm;object-fit:contain}.assembly{padding-left:5mm;margin:3mm 0;font-size:9pt;line-height:1.24}.assembly li{margin-bottom:2.3mm;padding-left:1mm;break-inside:avoid}.sources{columns:2;column-gap:8mm;font-size:8.7pt;line-height:1.25;margin-bottom:3mm}.sources p{break-inside:avoid;margin-bottom:2.4mm}.sources b{color:#993f36}a{color:#202b30;text-decoration:underline;text-decoration-color:#8c979b}code{font-family:"DejaVu Sans Mono",monospace;font-size:.86em;overflow-wrap:anywhere}'''
    content='<!doctype html><html lang="en-GB"><head><meta charset="utf-8"><title>VDA 210283 — R01 construction and verification</title><style>'+css+'</style></head><body>'+''.join(pages)+'</body></html>'
    DOC.mkdir(exist_ok=True)
    path=DOC/'VDA_R01_Construction_Guide.html';path.write_text(content)
    HTML(string=content,base_url=str(DOC)).write_pdf(DOC/'VDA_R01_Construction_Guide.pdf')
    with (ROOT/'evidence/parameters.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['Parameter','Nominal_value_or_expression','Evidence_class','Meaning_and_scope']);w.writerows(manifest['rows'])
    print('Guide written; final status source:',summary_path)


if __name__=='__main__':main()
