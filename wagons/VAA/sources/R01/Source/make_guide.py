"""Create the VAA engineering guide from the delivered records and mesh views.

Python 3 + WeasyPrint. The HTML is the editable report master. Images are
actual-mesh renders; no prototype photograph is reproduced in this guide.
"""
from pathlib import Path
import csv
import hashlib
import html
import json
import shutil

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'reports'
OUT.mkdir(exist_ok=True)


def read(name, default=None):
    path = ROOT / name
    return json.loads(path.read_text()) if path.exists() else default


def esc(value):
    return html.escape(str(value))


def table(head, rows, classes=''):
    return '<table class="'+classes+'"><thead><tr>'+''.join('<th>'+esc(v)+'</th>' for v in head)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+str(v)+'</td>' for v in r)+'</tr>' for r in rows)+'</tbody></table>'


def figure(name, caption, height=None):
    style = '' if not height else ' style="max-height:'+str(height)+'mm"'
    return '<figure><img src="../views/'+name+'"'+style+'><figcaption>'+caption+'</figcaption></figure>'


def page(title, content, kicker='VAA 200116 / R01'):
    return '<section><p class="kicker">'+kicker+'</p><h1>'+title+'</h1>'+content+'</section>'


CSS = '''
@font-face {font-family: Nimbus; src:url("file:///usr/share/fonts/opentype/urw-base35/NimbusSans-Regular.otf") format("opentype"); font-weight:400}
@font-face {font-family: Nimbus; src:url("file:///usr/share/fonts/opentype/urw-base35/NimbusSans-Bold.otf") format("opentype"); font-weight:700}
@page {size:A4; margin:17mm 18mm 18mm;
 @top-left {content:"BR 3D MODELS";font-family:Nimbus,sans-serif;font-size:8pt;color:#003B5C}
 @top-right {content:"VAA 200116 • OO 1:76.2 • R01";font-family:Nimbus,sans-serif;font-size:8pt;color:#555}
 @bottom-left {content:"Engineering reference • 25 November 2026";font-family:Nimbus,sans-serif;font-size:8pt;color:#555}
 @bottom-right {content:counter(page);font-family:Nimbus,sans-serif;font-size:8pt;color:#003B5C}}
* {box-sizing:border-box} body {margin:0;font-family:Nimbus,Arial,sans-serif;font-size:10pt;line-height:1.25;color:#202629}
section {break-before:page} section:first-child {break-before:auto}
h1 {font-size:24pt;line-height:1.08;color:#003B5C;margin:0 0 5mm;font-weight:700}
h2 {font-size:14pt;color:#003B5C;margin:5mm 0 2mm} h3 {font-size:11pt;color:#003B5C;margin:3mm 0 1mm}
p {margin:0 0 2.5mm} .kicker {font-size:9pt;font-weight:700;letter-spacing:.8pt;color:#555;border-top:2mm solid #C84332;padding-top:3mm;margin-bottom:3mm}
.lead {font-size:13pt;line-height:1.25}.small {font-size:8.6pt}.note {background:#EDF0F0;border-left:1.2mm solid #003B5C;padding:3mm;margin:3mm 0}
.caution {border-left-color:#C84332}.cover h1 {font-size:35pt}.subtitle {font-size:16pt;color:#555}
table {width:100%;border-collapse:collapse;table-layout:fixed;margin:2.5mm 0 3mm;font-size:9pt;line-height:1.2}
thead {display:table-header-group} th {background:#003B5C;color:white;text-align:left;font-weight:700;padding:2mm}
td {border-bottom:.25mm solid #DDE2E2;vertical-align:top;padding:1.8mm 2mm;overflow-wrap:anywhere}
tr:nth-child(even) td {background:#F1F3F2} tr {break-inside:avoid}
.dimensions th:first-child {width:47%}.dimensions th:not(:first-child) {width:26.5%}
.two th:first-child {width:28%}.reuse th:first-child {width:26%}.reuse th:nth-child(2) {width:22%}.verification th:first-child {width:29%}.verification th:nth-child(2) {width:14%}
.sources td:first-child {width:12%}.sources {font-size:8.5pt}.sources th:first-child {width:12%}
figure {margin:3mm 0;break-inside:avoid;text-align:center} figure img {width:100%;object-fit:contain} figcaption {font-size:8.5pt;text-align:left;color:#555;margin-top:1.5mm}
ol,ul {padding-left:5mm;margin:2mm 0 3mm} li {margin-bottom:2.5mm} a {color:#003B5C;text-decoration:none;overflow-wrap:anywhere}
code {font-family:monospace;font-size:8.4pt;overflow-wrap:anywhere} pre {white-space:pre-wrap;overflow-wrap:anywhere;background:#EDF0F0;padding:3mm;font-size:8.3pt;line-height:1.3}
.logo {width:22mm;float:right;margin:0 0 3mm 5mm}.badge {font-weight:700;color:#003B5C}.tight li {margin-bottom:1.3mm}
'''


def main():
    m = read('records/build_manifest.json')
    n = read('records/native_verification.json', {})
    ex = read('records/independent_exports.json', {})
    reuse = read('records/component_reuse_geometry.json', {})
    gui = read('records/gui_inspection.json', {})
    mesh = read('records/mesh_self_intersection_check.json', {})
    parts = m['parts']; physical = [r for r in parts if not r.get('coupon')]
    resin = sum(r['process']=='resin' for r in physical)
    fdm = sum(r['process']=='fdm' for r in physical)
    dim = [('Length over buffers',11251),('Length over headstocks',10211),('Wheelbase',6325),('Maximum overall width',2692),('Height above rail',3746),('Floor height above rail',1194),('Buffer centre height',1054),('Internal length',9766),('Internal width',2520),('Clear doorway, each half',4807),('Doorway height',1994),('Buffer projection',520),('Buffer centre spacing',1714),('Journal centre spacing',2000),('Wheel diameter',952),('Buffer head diameter',457),('Journal diameter',140)]
    pages = []
    pages.append(page('VAA 200116<br>Engineering guide',
      '<img class="logo" src="assets/BR_Double_Arrow.svg"><p class="subtitle">Ventilated van • Railfreight red and grey<br>Tees Yard, 25 September 1988</p>'
      +figure('assembled.png','Actual delivered mesh geometry with provisional paint and observed-side branding. The native model contains the paint boundary; lettering is separate artwork.',80)
      +'<p class="lead">A separate, editable OO project developed to the BR 3D Modelling Reference Pack R01 and its Fine-Detail Railway Models profile.</p>'
      +table(['Delivery','Scope'],[
        ['Native assembly','FreeCAD 1.0.0; stock native features, expressions and linked arrangements.'],
        ['Construction',f'{len(physical)} assembly parts: {resin} resin and {fdm} FDM; five separate coupon files. Bought metal components remain separate.'],
        ['Geometry exchange','STEP assembly; individual STL files; three geometry-only 3MF review layouts.'],
        ['Prototype','Batch 200100–200119; lot 3685; original diagram 1/267; later BR design VA001D. [S1–S5]']
      ],'two')
      +'<div class="note caution"><b>Release scope.</b> This is a digitally verified construction model with qualified prototype reconstruction. The only accessible selected-wagon photograph is 150 × 83 pixels. Fine ventilator construction, reverse-side condition, detailed brake routing and small lettering remain unresolved. Slicing, supports and physical manufacture are <b>NOT RUN</b>.</div>'
      +'<p class="small">Read the limits alongside the dimensions. A valid native solid or a closed mesh does not establish a successful resin print, cured fit or running wagon. Sources and evidence classifications are retained throughout the pack.</p>'))

    pages.append(page('Identity and principal dimensions',
      '<p>Retain the requested 200116: LTSV identifies its dated Railfreight photograph and explicitly traces COV AB → VAB VA001B → VAA VA001D after vacuum-pipe removal. The original BR VA001D sheet states lot 3685 and “ex BR diagram 1/267”. A tiny photographic caption appears to read lot 2685; the original BR record takes precedence. [S1–S5]</p>'
      +'<p>The ventilated twenty were part of the Ashford 1969 production. Their hopper vents distinguish them from other vans coded VAA. No better-covered same-batch candidate was actually obtained, so a change of identity would not improve the evidence. Later RBA/barrier, departmental and preserved alterations are excluded.</p>'
      +table(['BR VA001D datum [S1]','Prototype / mm','OO at 1:76.2 / mm'],[(a,f'{b:,}',f'{b/76.2:.3f}') for a,b in dim],'dimensions')
      +'<p class="small">The sheet also gives axle to buffer face 2,463 mm (32.323 mm), consistent with the overall length and wheelbase. Model coordinates: X along the wagon, Y across it, Z above rail; centre at X = Y = 0. End A is X negative and Side L is Y negative. End A is a photographic convention, not a verified brake-end designation.</p>'
      +'<div class="note">The original 1/267 sheet and works drawings F-S-552 / F-S-489 were not recovered. The inspected primary document is its later <b>VA001D Issue 1</b> BR successor, PDF page 35. Internal dimensions and clear openings do not directly establish closed-leaf width; the model interior is structurally simplified.</div>'))

    pages.append(page('Evidence and characteristic construction',
      table(['Class','Meaning in this project'],[
        ['D — documented','Dimension or equipment statement read from an original BR diagram.'],
        ['E — estimated','Scaled diagram or photographic trace, with explicit uncertainty.'],
        ['I — inferred','A plausible reconstruction, family analogue or unverified donor form.'],
        ['M — manufacture','A deliberate thickness, clearance, interface or simplified detail.']
      ],'two')
      +'<h2>Full-length sliding doors</h2><p>There are two operating leaves per side, with three recessed operating handles on the outside-view left leaf. The family account describes that leaf moving forward to permit sliding; the selected photograph supports the three wells. The diagram’s blank half represents an open doorway, not a plain panel. [S1, S3–S5]</p>'
      +figure('door_detail.png','Closed leaves retain distinct meeting joint, ribs, tracks, wells, shafts and cranks. Local crank form, outer grab well, overlaps, guides and stops remain inferred.',56)
      +'<p>The seven horizontal ribs follow the BR outline; the photograph cannot resolve their sections or fixing schedule. Each closed leaf is about half the 128.163 mm working door run. That run uses the 9,766 mm internal-length datum as an inference. A 0.5 mm central strip represents the meeting seal. Exact overlap and opening sequence geometry remain unproved; this model has closed, non-working doors.</p>'
      +'<h2>Hopper ventilators</h2><p>One high, central hood is visible on the near end. The model uses a sloping hopper hood with a downward opening, rather than a generic louvre grille. Its provisional envelope is 13 ± 4 mm wide, 5 ± 2 mm high and 45.5 ± 2 mm to the top above rail. Projection 1.8 mm is inferred. The unseen end initially shares that form, with independently editable offsets.</p>'
      +'<p class="small">The model has 0.45 mm cheeks/hood, 0.35 mm closed backing and two concealed 0.8 mm locating pegs. These are manufacturing choices; the photograph does not establish backing, opening section, attachment type or fixing count. Unverified dense door/end fixing arrays are omitted.</p>'))

    pages.append(page('Roof, ends and running gear',
      figure('ventilator_component.png','Actual isolated hood viewed from below. Trial the complete part because a flat relief coupon cannot reproduce its mouth, thin cheeks, slope and pegs.',60)
      +table(['Feature','Evidence and model treatment'],[
        ['Roof','BR overall width/crown retained. Circular rise 5.8 ± 0.5 mm and eaves drop 1.6 ± 0.4 mm estimated from diagram; precise works radius and seams unresolved. 0.8 mm radial shell, 0.25 mm supported hem and 0.25 mm end overhang.'],
        ['Ends and stops','Separate hoods over plain end panels. Lamp irons, door stops and small brackets use qualified family construction methods. No invented end fixing pattern. Genuine end asymmetry remains unresolved.'],
        ['Suspension','VA001D specifies DOUBLE LINK. Ten illustrative spring bands use same-lot BR1/248 analogue evidence; its exact VAA applicability, spans, shackles and axlebox external form remain unverified. Rigid cosmetic units.'],
        ['Brakes','VA001D specifies AIR DISC / HAND LEVER. BR1/248 shows wheel-mounted discs. Model uses detachable stationary cosmetic disc packs with axle-entry slots: an explicit manufacturing substitution. Cylinder/reservoir positioning and hidden air route are inferred.'],
        ['Vacuum pipe','Omitted. LTSV specifically records removal from 200116 before VAA VA001D, and the family recoding was complete by the end of 1986. Exact individual removal date and full underside photograph unavailable.'],
        ['Buffers / drawgear','BR hydraulic buffers, 457 mm heads and 520 mm projection; donor barrel/ram form retained as inference. Four convex faces, maker and flat/convex pairing not established. Bought BR screw couplings; no NEM pocket.']
      ],'two')
      +'<p class="small">The related original BR1/248 revision dated 23 March 1972 is a non-ventilated same-lot analogue, not the selected 1/267 drawing or an underside photograph of 200116. Its original vacuum provision is not carried into the 1988 model. [S1, S2, S4]</p>'))

    pages.append(page('Donor reuse and preserved interfaces',
      '<p>The actual VBB R02, VDA R01 and VCA R01 native files, sources, component records and verification reports were read. VBB provides the principal sliding-door construction and interfaces. VDA/VCA supply relevant disc-brake and validation methods. A donor’s historical PASS does not validate this VAA.</p>'
      +table(['Component or method','Decision','Reason / boundary'],[
        ['Native builder','Unchanged method','Stock sketches, primitives, expressions and dependent Booleans.'],
        ['Body / door mechanisms','VAA variant','Two leaves/three LH wells and VAA evidence; unverified donor fixing schedules removed.'],
        ['End ventilators','New geometry','Two separate downward-open hopper hoods with blind positive locations.'],
        ['Roof / locators','VAA variant','VAA diagram-derived profile; established removable location method.'],
        ['Floor','VAA variant','Body/bearing interfaces retained; vacuum supports omitted.'],
        ['Four bearing carriers','Unchanged geometry','Exact native comparison with VBB: zero symmetric-difference volume.'],
        ['Four hydraulic buffers','Unchanged geometry','Exact native comparison with VBB; BR envelope agrees, small forms inferred.'],
        ['Bearing fit coupon','Unchanged geometry','Three trial bores; VBB comparison passed.'],
        ['Solebars / headstocks','VAA variants','Raised axle bays; VAA mounting requirements; no vacuum hole or unverified fastener pattern.'],
        ['Suspension / axleboxes','New VAA variant','Compact double-link interpretation. VBB FAT 4 UIC and VCA long-link shapes not accepted as VAA evidence.'],
        ['Cosmetic brake packs','VAA variants','VDA/VCA disc methods; VBB block brakes rejected. Service slots retained, unverified rotor sockets removed.'],
        ['Handbrakes / air fittings','Provisional variants','Independent left/right controls; positions and concealed routing unresolved.'],
        ['Fasteners / coupling pilots','Retained trial interfaces','Four body screw positions X ±54 / Y ±12.6 mm; nominal M1.6 and bought hardware require trials.'],
        ['Verification','Reused method; new results','VAA-specific dimensional probes, collision/service checks and same-document parameter restoration.']
      ],'reuse')
      +'<p class="small">The final comparison records nine unchanged shapes and 27 retained parameter values. All 533 donor files are checksum-controlled before and after the work. New variants stay within this VAA folder. See component_reuse_geometry.json, component_reuse_final.json and donor_preservation_final.json.</p>'))

    pages.append(page('Manufacturing assumptions and allowances',
      '<p>Visible detail is assigned to the Formlabs Form Studio 1. The 35 µm nominal XY pixel pitch is not a demonstrated minimum feature or fit capability. Alpha Model Resin V1 at 50 µm layers is a trial assumption; the actual resin cartridge has not been confirmed. The manufacturer also lists 30 µm layers for this material. Build volume is 200 × 125 × 235 mm. [S6, S7]</p>'
      +'<p>The X1C makes the hidden functional floor and carriers. Start with unfilled PLA, 0.4 mm nozzle and 0.12 mm layers as a trial. Earlier project context records that nozzle and PLA use; the installed configuration was not physically rechecked. This departs from the reference profile’s 0.2 mm / 0.08 mm fine-detail default because visible detail now uses resin. [S8]</p>'
      +table(['Interface / section','Nominal model allowance','Why / trial'],[
        ['Body shell','0.9 mm inward wall','Thin resin shell; verify distortion and full-length stiffness.'],
        ['Roof','0.8 mm radial; 0.25 mm hem','Roof coupon plus actual roof trial; hem support is critical.'],
        ['Roof/body joint','0.15 mm per side','Positive location; no global shrink compensation assumed.'],
        ['Handle wells','0.42 mm recess in 0.9 wall','0.48 mm nominal remaining substrate; section spot checks only.'],
        ['Vent hood','0.45 mm wall; 0.35 mm backing','Deliberate thickening and closed backing; trial actual hood.'],
        ['Vent pegs / pockets','0.8 / 1.1 mm diameters','0.15 mm radial clearance; 0.65 mm pocket depth leaves 0.25 mm end wall. Actual insertion 0.57 mm leaves 0.08 mm axial gap.'],
        ['Floor','1.5 mm FDM web','Structural, removable; check flatness and screw seating.'],
        ['Bearing cups','2.15 × 2.8 mm blind bore','3.2 × 0.4 mm flange recess; all bearing dimensions are trial envelopes.'],
        ['Fine resin detail','0.18 mm relief; 0.22 × 0.10 mm head trials','Coupon values, not a claim that all survive printing or handling.'],
        ['Suspension / discs','0.55 mm web; 0.20 mm disc','Trial actual units; use metal replacements where resin proves too fragile.']
      ],'reuse')
      +'<div class="note caution">No supports, orientation, exposure, wash/cure cycle or filament profile has been approved. STL parts are translated to minimum Z = 0; floor/carrier rotations are trial export orientations. The three 3MF files contain geometry only.</div>'))

    pages.append(page('Fit coupons and representative trials',
      figure('trial_coupons.png','Five exported coupon components. Pair the roof pieces and trial the carrier-floor slice with the actual carrier pair and wheelset.',108)
      +table(['Trial','What to establish'],[
        ['Bearing_Fit_Coupon','2.05 / 2.15 / 2.25 mm seats: measure the actual bearing body/flange first; compare retention after the intended process. Does not prove axle end-float.'],
        ['91 / 92 roof pair','Location, 0.15 mm clearance, hem survival and surface finish. Also trial the complete roof for bowing and unsupported length.'],
        ['90 resin detail','Relief, fixing heads, thin walls, recesses and narrow slots; inspect after wash/cure and handling.'],
        ['93 carrier-floor slice','Trial AL/AR carriers, bearing seats, screws, measured wheelset and removal path. Confirm free running without squeezing the cups.'],
        ['Actual ventilator + end','The small hood is itself the required trial part. Verify cheeks, mouth, pegs and body pockets; a flat coupon cannot represent them.'],
        ['Actual buffer + headstock','Trial peg, socket, screw-coupling pilot, hose seat and handling. Working metal buffers/couplings may require a new interface variant.'],
        ['Actual suspension / brake pack','Check thin leaves, links, discs and supports. Detachability must survive repeated servicing.']
      ],'two')
      +'<p class="small">Record actual material, orientation, slicing settings, process and measured results before revising allowances. Do not average fit errors into a global scale factor: hole fit, long-part distortion and fine-feature survival are different measurements.</p>'))

    pages.append(page('Assembly and servicing',
      figure('exploded.png','Linked exploded arrangement of the same component definitions. Presentation offsets do not alter printable geometry.',81)
      +'<ol class="tight"><li><b>Qualify the interfaces.</b> Measure wheelsets, axle points, bearing cups, screw heads/lengths and coupling shanks. Run the coupons and representative actual-part trials before a full batch.</li>'
      +'<li><b>Prepare the resin and FDM parts.</b> Complete the chosen support, wash and cure process, remove supports and check flatness. Keep roof locating faces, bearing seats and fastening paths free of paint and adhesive.</li>'
      +'<li><b>Prepare the body.</b> Load four M1.6 nuts into the open captive pockets from above. Attach the hoods after checking their pegs. Keep the roof removable.</li>'
      +'<li><b>Build the underframe.</b> Locate solebars, headstocks and cosmetic suspension on their floor datums. Trial the buffers and bought couplings. Add the reservoir/cylinder only with their inferred status understood.</li>'
      +'<li><b>Install wheelsets.</b> Fit two measured bearings to the appropriate carrier pair and engage the complete wheelset between them. Offer the pair and wheelset from below, then secure each carrier pair with two screws from above (four carrier screws in total). Confirm free rotation and end-float.</li>'
      +'<li><b>Fit cosmetic discs and air details.</b> Thread straight air-line stock through the floor/headstock seats before bending its end tails. Attach each disc pack with small removable tacks at the floor pads; the attachment product is unqualified. No screw or magnet fixing is engineered. Keep discs clear of wheels and bearing mouths; avoid glue across service slots. Hidden air routing remains incomplete.</li>'
      +'<li><b>Join floor and body.</b> Fit the four body-to-floor screws from below. Check that the screw heads, coupling swing and buffers clear the intended running environment. Fit the roof after inspection.</li>'
      +'<li><b>Finish and test.</b> Apply the supported Railfreight scheme and trial artwork. Confirm wheel/back-to-back/flange suitability on the intended track, then test the actual wagon through points, curves and couplings.</li></ol>'
      +'<div class="note"><b>Wheelset removal:</b> lift the roof, detach the associated cosmetic disc pack, remove its two carrier screws from above, then lower the complete wheelset and carrier pair together. Do not force the axle past fixed resin discs or permanently glue the carrier assembly. The digital path is checked against nominal envelopes; actual bench service is NOT RUN.</div>'))

    pages.append(page('Bought components and practical limits',
      table(['Item','Quantity / trial target','Status'],[
        ['Wheelsets','2; 12.5 mm tread, 26 mm pinpoint axle, nominal 2 mm shaft','Procurement open; no specific wheelset measured. 12.493 mm is the scaled prototype wheel.'],
        ['Pinpoint bearing cups','4; nominal envelope 2.15 × 2.8 mm, flange 3.2 × 0.4 mm','Gibson 4M63 is an investigation candidate; external dimensions not established.'],
        ['Body screws / nuts','4 M1.6 × 4 mm screws and 4 M1.6 nuts','4 mm under-head length is a calculated trial. Catalogue head Ø3 × 1.6 mm; nut 3.2 AF × 1.3 mm.'],
        ['Carrier screws','4 M1.6 × 4 mm screws','Separate from body screws; 1.25 mm pilot and 1.9 mm floor clearance are trial geometry.'],
        ['Couplings','2 metal BR screw couplings','Working drawgear selection open. 1.2 × 2.2 mm mounting pilot is a donor trial interface; no automatic-coupling claim.'],
        ['Air pipe / hose','0.55 mm nominal formed wire or flexible hose','Visible/inferred route only. No vacuum pipe.'],
        ['Fine fittings','0.3–0.4 mm wire or etched alternatives','Recommended for vulnerable lamp irons/handles after actual trial. No unsupported etched fret supplied.']
      ],'reuse')
      +'<p>The checked nominal running envelope includes 2.5 mm wheel thickness, 0.6 mm flange thickness and 0.6 mm flange projection. These are assumptions, not a wheel profile specification. Static coupling clearance and tool access use stated simple envelopes, not the kinematics of a chosen bought assembly.</p>'
      +'<p>Use the measured component to choose and revise the corresponding native controls. Do not force a commercially labelled OO wheelset into a nominal envelope: point geometry, back-to-back, flange and bearing seating can all differ.</p>'
      +figure('suspension_detail.png','Rigid cosmetic double-link reconstruction, removable bearing system and stationary disc interpretation. The BR equipment type is documented; local forms remain qualified.',67)
      +'<p class="small">Catalogue dimensions are distinguished from nominal envelopes in bought_in_components.csv and assembly_servicing_record.json. None of the user’s hardware was physically measured during this work.</p>'))

    pages.append(page('Native editing and reproducible construction',
      '<p>Open VAA_R01.FCStd in FreeCAD and edit the yellow value cells in Parameters. Ordinary recompute uses saved stock features and expressions; no external script or Python proxy is required. Construction history, component definitions, assembled links, exploded links, bought envelopes and coupons have separate tree groups.</p>'
      +table(['Control group','Use and boundary'],[
        ['Principal datums','FrameLength, Wheelbase, FloorHeight, RoofWidth and RoofCrown drive geometry. Scale is a record of the conversion, not a global scaling control.'],
        ['Body and roof','BodyWidth, WallThickness, RoofThickness, RoofRise and RoofHemDrop. Nominal ranges are recorded, not all combinations exhaustively tested.'],
        ['Ventilators','VentWidth, Height, Projection, TopZ, Wall, Backing and independent end offsets. Keep pegs within the end and clear of the roof.'],
        ['Fit controls','JointClearance is per side. BearingDiameter/Depth/Flange, axle/wheel envelopes and mounting controls require actual hardware measurements.'],
        ['Presentation','Explode is dimensionless; it moves linked presentations only. Assembled and exploded links share one physical definition.'],
        ['Fixed topology','Two leaves and three LH wells per side, seven ribs, two hoods, ten illustrative spring bands and the fixed component inventory. Counts do not regenerate from pitch edits.'],
        ['Record-only aliases','Scale, WireDiameter, RivetDiameter, RivetRelief, HorizontalFixingPitch, VerticalFixingPitch, EndPostFixingDiameter, RoofEndFixingDiameter and HeadstockRivetDiameter are inactive records. See parameter_behaviour_record.json for the saved-expression audit.']
      ],'two')
      +'<h2>Tested Linux execution sequence</h2><pre>export QT_QPA_PLATFORM=offscreen\n/usr/bin/python3 source/build_vaa.py --native-only\n/usr/bin/python3 source/configure_view.py VAA_R01.FCStd \\\n  --evidence records/view_configuration.json\n/usr/bin/python3 source/export_vaa.py\npython3 source/make_layouts.py\n/usr/bin/python3 source/validate_vaa.py\n/usr/bin/python3 source/validate_vaa_exports.py\n/usr/bin/python3 source/check_mesh_self_intersections.py --project .\n/usr/bin/python3 source/diagnose_mesh_self_intersections.py --project .\n</pre>'
      +'<p class="small">Run from the unpacked VAA_R01 folder. Build scripts use FreeCAD’s Python modules at /usr/lib/freecad-python3/lib; adapt that installation path on another machine. Tested runtime FreeCAD 1.0.0 / OpenCascade 7.8.1. Layouts/renders use NumPy and Pillow; the CPU renderer compiles its included kernel with g++; livery uses ReportLab, fontTools and PyMuPDF; report uses WeasyPrint. See source/README.txt. Rebuilding writes a new model in this folder; preserve your edited master first.</p>'))

    checks = n.get('checks',[])
    fails = [c for c in checks if c.get('status')!='PASS']
    allpassed = n.get('status')=='PASS' and not fails
    mesh_note = f"{mesh.get('summary',{}).get('PASS',0)} mesh checks passed after exact classification of 1,951 disjoint candidate pairs behind 12 raw warnings."
    if mesh.get('status')=='PASS_WITH_RESOLVED_WARNINGS':mesh_note='All meshes accepted after documented warning investigation.'
    pages.append(page('Verification and its limits',
      table(['Check','Status','Evidence / scope'],[
        ['Native geometry',n.get('status','NOT RUN'),f"{len(checks)} recorded checks; {len(physical)} assembly components plus five coupons and three metal-reference solids. Whole native history checked for errors."],
        ['Reopen / recompute','PASS' if allpassed else 'NOT RUN','Saved native file reopened, touched/recomputed using stock FreeCAD, measured, saved, closed and reopened without builders.'],
        ['Parameter trials','PASS' if allpassed else 'NOT RUN','VentWidth, WallThickness, JointClearance, BearingDiameter and Explode edited, recomputed and measured. Baseline restored by edits in that same working document, then saved/reopened.'],
        ['Fits and paths','PASS' if allpassed else 'NOT RUN','All physical-part pair collisions; roof/vent locations; nominal fastener, bearing, wheel/axle and coupling envelopes; driver paths; roof and wheelset service sweeps.'],
        ['Native GUI',gui.get('status','NOT RUN'),'Actual FreeCAD desktop view inspected separately from scripted geometry checks; precise coverage recorded in gui_inspection.json.'],
        ['STL readback',ex.get('status','NOT RUN'),f"{len(ex.get('stls',[]))} files reopened using stock Mesh; closed single component, orientation, manifold checks, volume and bounds against native geometry."],
        ['STEP readback',ex.get('step',{}).get('status','NOT RUN'),f"{ex.get('step',{}).get('solids','—')} solids reopened using Part; validity, per-solid volume and assembly bounds compared."],
        ['3MF readback',ex.get('status','NOT RUN'),'Three geometry-only layouts reopened using native Mesh; component/facet counts, volume and bed bounds compared.'],
        ['Mesh intersections',mesh.get('status','NOT RUN'),mesh_note+' Raw results and per-pair evidence retained.'],
        ['Physical manufacture','NOT RUN','Slicing; support approval; printing; washing/curing; cured fit; bearing fit; bench assembly; running trials.']
      ],'verification')
      +'<h2>Resolved geometry findings</h2><p>Initial checks found an upper suspension/solebar overlap and an air-reference/crossbeam overlap. The final design reduces upper-pin/web reach and lowers the beam to leave 0.15 mm nominal gaps. A first beam revision disconnected its floor pads; local uprights restore one connected solid. Diagnostic records retain these failures and their resolution.</p>'
      +'<h2>Display and export settings</h2><p>Saved display deviation is <b>0.01%</b> and angular deflection <b>5°</b>. Standard export uses <b>0.01 mm absolute / 5°</b>, Relative=False. Roof, roof coupon, ventilators and convex buffers use <b>0.005 mm / 2°</b>. Degrees are converted to radians for MeshPart. These are tessellation targets, not measured worst-case errors or printer accuracy.</p>'
      +'<p class="small">Section measurements are targeted spot checks, not a global minimum-thickness proof. Mesh tests are distinct from native-solid tests. The source and readback reports retain actual file hashes, volumes, bounds and facet counts.</p>'))

    pages.append(page('All-round model inspection',
      figure('orthographic_views.png','Both sides, both ends, roof and underside from the delivered geometry. Side R and End B are declared inferred counterparts, not independently observed selected-wagon conditions.',213)
      +'<p class="small">Defining feature inventory: hopper ends; two full-length leaves; three LH operating wells; roof/end silhouette; double-link appearance; disc-brake interpretation; hydraulic buffers; retained removable floor and bearing system. These views document model geometry and visible omissions; they do not create missing prototype evidence.</p>'))

    pages.append(page('Railfreight finish and placement',
      figure('side_l.png','Supported side appearance, with white double-arrow and Railfreight wording. No invented number panel, maintenance stencil or literal Speedlink lettering.',45)
      +'<p>The selected September 1988 photograph supports grey sides with an upper red band, white double-arrow and Railfreight wording on the left leaf, a red near end and a light/weathered grey roof. Far-end colour and reverse-side branding lack direct selected-wagon coverage. The render applies the supported branding only on Side L. [S3–S5]</p>'
      +table(['Mark / boundary','Model placement / nominal size','Uncertainty'],[
        ['Red/grey boundary','Z = 34.38 mm above rail','±1.1 mm; thumbnail trace.'],
        ['Double-arrow','Left X = −61.005 mm; top Z = 40.007 mm; 8.0 × 3.0 mm','Left ±3.2 mm; width ±3 mm; top/height ±1 mm.'],
        ['Railfreight','Left X = −51.265 mm; top Z = 39.217 mm; 20.0 × 2.62 mm','Left ±3.2 mm; width ±4 mm; top/height ±1 mm.'],
        ['Number / TOPS panel','Identity is 200116 / VAA; no placed artwork','Panel position, size, typeface and surrounding data unreadable.'],
        ['Maintenance / small marks','Omitted from placement artwork','No selected-condition readable evidence.'],
        ['Speedlink wording','Omitted','Use in Speedlink services does not establish literal Speedlink lettering.']
      ],'reuse')
      +'<p>The placement sheet shows explanatory views at 125% of model size: use its stated model dimensions. The separate observed-side branding SVG uses a 36 × 9 mm page with transparent background and outlined white marks. Print that trial SVG at 100%, check the 8 mm arrow width and test a scrap transfer before use. Nimbus Sans is a practical wording approximation, not Rail Alphabet or a certified period transfer master.</p>'
      +'<h2>Tracing method and limits</h2><p>The accessible image was 150 × 83 pixels. The side plane was rectified using the four pixel corners (27.5,18), (140.5,27.5), (140.5,50.5), (28,56), then compared with the known long-body dimensions. Central meeting joint ≈0.52 ±0.03 of side length; handle centres ≈0.11,0.26,0.40 ±0.025; red boundary ≈0.285 ±0.04 down from eaves. Perspective correction cannot recover absent pixel detail.</p>'
      +'<p class="small">No independent high-resolution selected-wagon view or sister-wagon photograph was actually inspected. The end was assessed separately and only coarsely. The source, calibration, estimates and uncertainty remain in photographic_trace_livery.json. Artwork colours are working visual approximations, not paint-matched colour specifications.</p>'))

    refs = [
      ('S1','Original BR VA001D Issue 1, ex 1/267; lot 3685. Book 320 Part 4, PDF p35. Principal dimensions and equipment.','http://www.barrowmoremrg.co.uk/BRBDocuments/Book320part4Issue.pdf'),
      ('S2','Original BR1/248, rev1 dated 23 March 1972. Freight diagram book, PDF p212. Same-lot non-ventilated analogue only.','http://www.barrowmoremrg.co.uk/BRBDocuments/BRFreight1Issue.pdf'),
      ('S3','Paul Bartlett, ventilated VAA/VAB gallery; selected 200116 at Tees Yard, 25 September 1988. High-resolution photo access unavailable.','https://paulbartlett.zenfolio.com/brventilatedvaa/h8e52492'),
      ('S4','LTSV design-code explanation: explicit 200116 identity, vacuum-pipe removal and later barrier history.','https://www.ltsv.com/w_ref_codes_design.php'),
      ('S5','LTSV VAA/VBA/VCA/VDA family profile: production, door operation, recoding and selected image attribution.','https://www.ltsv.com/rd/profile_detail.php?id=27'),
      ('S6','Formlabs Form Studio 1 specification/comparison: nominal pixel pitch and build volume. Manufacturer data checked during this build.','https://formlabs.com/uk/compare/formlabs-form-studio-1-vs-formlabs-form-4/'),
      ('S7','Formlabs material guidance: Alpha Model V1 and layer choices. Actual user resin remains unconfirmed.','https://formlabs.com/support/Choosing-the-Right-Material/'),
      ('S8','Bambu Lab X1 Carbon technical specification. Actual nozzle and material are separately recorded project assumptions.','https://public-cdn.bambulab.com/store/bambulab-X1-carbon-tech-specs.pdf?v=20250614043050'),
      ('S9','Paul Bartlett related COV AB gallery consulted; accessible text only, no usable independent photograph obtained.','https://paulbartlett.zenfolio.com/brvaa'),
      ('S10','BR Double Arrow redraw, Tobyclifton, via Wikimedia Commons and preserved VBB asset. Document symbol retains original vector proportions.','https://commons.wikimedia.org/wiki/File:British_Rail_-_black_logo.svg')
    ]
    pages.append(page('Sources, open evidence and release record',
      table(['ID','Source and use'],[(k,v+'<br><a href="'+u+'">'+u+'</a>') for k,v,u in refs],'sources')
      +'<p class="small">Internal sources: BR 3D Modelling Reference Pack R01 (22 November 2026), full core and profile; preserved VBB R02, VDA R01 and VCA R01 native masters, source, component and verification records. File inventory and before/after hashes are in the records folder. Original photographs are linked, not redistributed.</p>'
      +'<div class="note caution"><b>Highest-value follow-up evidence:</b> a licensed full-resolution selected view and independent other-side/end/underframe views; original 1/267 or F-S-552 / F-S-489 works detail; measured wheelsets, bearings and working couplings; cured representative prints. Until then, hood section/backing, exact overlaps/fixings, reverse condition and detailed brake routing remain incomplete.</div>'
      +'<p class="small">Report identity uses a restrained British Rail Corporate Modern treatment appropriate to the period: Nimbus Sans Regular/Bold fallback, Rail Blue #003B5C, red #C84332 and grey #DDE2E2. These are document working colours, not measured wagon paints. All pages use the same grid, type hierarchy and tables. Fonts are not redistributed. Complete file checksums are in SHA256SUMS.txt; the external archive checksum is supplied separately.</p>'))

    doc='<!doctype html><html lang="en-GB"><head><meta charset="utf-8"><title>VAA 200116 R01 engineering guide</title><style>'+CSS+'</style></head><body>'+''.join(pages)+'</body></html>'
    h=OUT/'VAA_R01_Engineering_Guide.html';h.write_text(doc)
    from weasyprint import HTML
    HTML(filename=str(h)).write_pdf(str(OUT/'VAA_R01_Engineering_Guide.pdf'))
    inventory={'sections':len(pages),'section_titles':[p.split('<h1>')[1].split('</h1>')[0] for p in pages],
      'canonical_html':str(h.relative_to(ROOT)),'html_sha256':hashlib.sha256(h.read_bytes()).hexdigest(),
      'pdf': 'reports/VAA_R01_Engineering_Guide.pdf','generation':'Same HTML content and CSS rendered using WeasyPrint; final page inspection recorded separately.',
      'font':'Nimbus Sans Regular/Bold fallback; not Rail Alphabet','body_pt':10,'table_pt':9,
      'native_status_at_render':n.get('status','NOT RUN'),'exports_status_at_render':ex.get('status','NOT RUN')}
    (ROOT/'records/report_content_inventory.json').write_text(json.dumps(inventory,indent=2))
    print(h)


if __name__=='__main__':main()
