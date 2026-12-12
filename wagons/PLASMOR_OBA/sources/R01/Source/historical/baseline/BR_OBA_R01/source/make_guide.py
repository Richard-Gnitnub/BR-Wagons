#!/usr/bin/env python3
"""Build the illustrated OBA guide and readable project records.

The editable master is reports/guide_source.json. Dynamic tables read the current
build manifest, parameter inventory and records/guide_verification_input.json.
No candidate verification file is promoted to release evidence automatically.
Run with Python 3 plus reportlab and pypdf. Existing native geometry is read only.
"""
from __future__ import annotations
import argparse, collections, csv, hashlib, html, json, math, re, subprocess
from pathlib import Path
import zipfile
import xml.etree.ElementTree as ET

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import EmbeddedType1Face, Font
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph,
                               Spacer, Table, TableStyle, Image, PageBreak,
                               KeepTogether, Flowable)
from pypdf import PdfReader

ROOT=Path(__file__).resolve().parents[1]
BLUE=colors.HexColor('#004667')
RED=colors.HexColor('#c34638')
GREY=colors.HexColor('#e9eded')
INK=colors.HexColor('#22282b')
MUTED=colors.HexColor('#59676d')
WHITE=colors.white
PAGE_W,PAGE_H=A4
MARGIN=18*mm
WIDTH=PAGE_W-2*MARGIN


def load(path, default=None):
    return json.loads(Path(path).read_text()) if Path(path).exists() else default


def first_json(paths, default=None):
    for p in paths:
        if Path(p).exists():return load(p,default)
    return default


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def P(text):return {'kind':'paragraph','text':text}
def H(text):return {'kind':'subhead','text':text}
def I(name,caption,height=68):return {'kind':'image','path':'views/'+name+'.png','caption':caption,'height_mm':height}
def T(name):return {'kind':'table','name':name}
def N(text):return {'kind':'note','text':text}


REFERENCES=[
 ('S01','BR OB001C Issue 1','Original BR design sheet, PDF page 7. Principal Shildon dimensions and equipment.', 'http://www.barrowmoremrg.co.uk/BRBDocuments/Book_320pt3_Issue.pdf'),
 ('S02','BR diagram revisions','OB001C Issue 2, PDF page 14; revision letter of 13 June 1989, page 6. OCA OC001A on page 17.', 'http://www.barrowmoremrg.co.uk/BRBDocuments/Book320Part03Dugdale01_Issue.pdf'),
 ('S03','Earlier variants','Original OB001A Ashford sheet, PDF page 7; OB001B prototype sheet, page 8.', 'http://www.barrowmoremrg.co.uk/BRBDocuments/Wagons/Book_320_part_3_(Jan_2021_D_Morgan)_web.pdf'),
 ('S04','110678, near-side detail','Gavin Judd, Taynuilt, 3 September 1988. Caption and 1024-pixel published scan inspected.', 'https://ukrailwaypics.smugmug.com/UKRailRollingstock/O/OBA-drop-side-open-wagons/i-NWNPhCs'),
 ('S05','110678, complete side','Gavin Judd, same place/date. Equal panels, unequal fittings and dated livery.', 'https://ukrailwaypics.smugmug.com/UKRailRollingstock/O/OBA-drop-side-open-wagons/i-QDvm6H7'),
 ('S06','OAA/OBA history','LTSV historical synthesis: batches, differences, conversions and six turnover bolsters.', 'https://www.ltsv.com/w_profile_026.php'),
 ('S07','110678 number history','LTSV Rail Data: later DC110678/ZDA and return to OBA-M. Exact individual build date unresolved.', 'https://www.ltsv.com/rd/number_detail.php?id=WA-110678'),
 ('S08','Bartlett OBA collection','Photographer introduction distinguishes Ashford/Shildon panels and suspension.', 'https://paulbartlett.zenfolio.com/broba'),
 ('S09','Preserved 110711','Didcot custodian account and later construction photographs. Present finish is not 1988 evidence.', 'https://didcotrailwaycentre.org.uk/article.php/275/no-110711-oba-open-wagon'),
 ('S10','Preserved 110772','Didcot explicitly records a replacement steel floor for coal traffic.', 'https://didcotrailwaycentre.org.uk/article.php/276/no-110772-oba-open-wagon'),
 ('S11','Turnover-floor description','Cambrian official 2011 catalogue, PDF page 4. Manufacturer description of floor planks turning onto neighbouring planks.', 'http://www.cambrianmodels.co.uk/pdfs/2011catfirst.pdf'),
 ('S12','Shildon detail comparator','Martyn Read, 110681 at Millbrook, 1 November 2006. Later detail, not selected-wagon 1988 evidence.', 'https://ukrailwaypics.smugmug.com/UKRailRollingstock/O/OBA-drop-side-open-wagons/i-3qcJXgQ'),
 ('S13','Form Studio 1','Manufacturer product page: 200 x 125 x 235 mm build volume.', 'https://formlabs.com/uk/products/form-studio-1-complete-founders-edition/'),
 ('S14','Alpha Model Resin V1','Manufacturer product and process information. Material remains untested on this model.', 'https://formlabs.com/products/alpha-model-resin/?fl_pdp_static=true'),
 ('S15','Alpha Model Resin data sheet','Manufacturer washing, drying and curing instructions; verify current resin/device settings before use.', 'https://formlabs.com/eu/materials/tds/alpha-model-resin/'),
 ('S16','Alan Gibson wheels','Catalogue, page 8: 4013 disc-braked wheelset. Nominal 12 mm wheels, 26 mm pinpoint axle, 2 mm axle.', 'https://www.alangibsonworkshop.com/catalogue.pdf'),
 ('S17','ScaleLink bearing','WPY54 top-hat bearing catalogue dimensions; actual cup cone and tolerances unmeasured.', 'https://www.scalelink.co.uk/acatalog/Locomotive_Bogie___Tender__wagon___coach_wheels.html'),
 ('S18','NEM 362','MOROP English 2004 sheet. The 8.5 mm height is the aperture roof, not centreline.', 'https://www.morop.org/images/NEM_register/NEM_E/nem362_en_2004.pdf'),
 ('S19','NEM pockets in OO','Double O Gauge Association adoption and practical application.', 'https://doubleogauge.com/nem-coupling-pockets/'),
 ('S20','Kadee NEM heads','Published shoulder-to-pulling-face lengths; No.20 is 11.68 mm.', 'https://www.kadee.com/media/documents/NEM-362.pdf'),
 ('S21','Bambu Lab X1 Carbon','Manufacturer printer specification: 256 mm cubic envelope. No slicer job is supplied.', 'https://public-cdn.bambulab.com/store/bambulab-X1-carbon-tech-specs.pdf?v=20250715085516'),
 ('S22','Representative OBA timber duty','Primary photograph of 110691 carrying hardwood logs, 9 April 1990. Not a documented load on 110678.', 'https://www.flickr.com/photos/36034969%40N08/6919713188'),
]


def default_source():
    pages=[
      {'title':'BR OBA R01','cover':True,'subtitle':'Construction, research and verification','blocks':[
        P('Shildon production OBA 110678\nRailfreight red and grey, Taynuilt, 3 September 1988\nOO gauge, 1:76.2'),
        I('assembled','The delivered empty-wagon arrangement. Metal wheelsets, bearings and wire fittings appear as separate references.',105),
        P('A native, multipart OBA foundation with separate doors, ends, stanchions, turnover timbers and serviceable running gear. This guide connects the historical evidence, editable geometry and proposed manufacturing process.'),
        N('Release record: {{release_status}}. Physical printing, assembly, durability, transfer application and track trials remain NOT RUN.'),
        P('Revision R01 | 27 November 2026 | British Rail corporate-era report styling') ]},
      {'title':'Open, inspect and edit','blocks':[
        P('Open BR_OBA_R01.FCStd in FreeCAD. The saved document contains the native construction, spreadsheet expressions and linked arrangements. Ordinary edits do not require the external builder or a custom Python proxy. Read the evidence notes before changing dimensions.'),
        T('delivery'),
        H('The saved tree'),
        P('Parameters contains driving values, derived expressions and evidence notes. Construction retains the native history. ComponentDefinitions holds physical parts; Assembled and Exploded link to them. BoughtHardware contains metal and wire references; Coupons contains trial pieces. RaisedStanchions and StaticLoading provide separate static configurations; OptionalParts holds the alternative loading door.'),
        N('{{count_summary}}'),
        H('First editing session'),
        P('Save a working copy. Open Parameters, edit a relevant value, press Enter and run ordinary recompute (F5, or App.ActiveDocument.recompute() in the Python console). Inspect the changed component and both linked presentations. Restore the baseline, recompute, save, close and reopen. If any feature reports an error, investigate that feature before exporting.'),
        P('The coordinate origin is the vehicle centre at rail level. X is longitudinal, Y transverse and Z rises above rail. End A is negative X; End B is positive X. Side L is negative Y and is the photographed side. The 1:76.2 Scale entry is informational: converted model dimensions drive the geometry.'),
        P('The source rebuild is a recovery and reproducibility route. It is not the normal editing workflow. See README.txt for commands and records/parameter_inventory.csv for every control.') ]},
      {'title':'The selected wagon and its evidence','blocks':[
        {'kind':'image_pair','paths':['views/side_L.png','views/side_R.png'],'captions':['Side L: photographed 3 September 1988; see S04 and S05.','Side R: no dated reverse-side photograph; lettering remains unassigned.'],'height_mm':42},
        P('Two dated photographs establish the selection of 110678. The close view records OBA, 31.0t, Tare 14 850kg and the individual number. The complete side shows ordinary Railfreight red/grey, with boxed BR and Railfreight markings on the leftmost door. The number was selected from photographic evidence, independently of any commercial model. [S04, S05]'),
        T('identity'),
        P('The unprefixed number and OBA classification support a revenue configuration. They do not identify a specific train or consignment. Timber visible beside the wagon is not evidence of its load. LTSV later records DC110678 as ZDA/ZD143C in August 1994 and OBA-M/OB001C again in 1999 and 2008; those later entries are not back-projected into 1988. [S07]'),
        H('What the photographs do not establish'),
        P('Both selected views show the same side. Reverse-side lettering, complete outer-end markings, hidden pipe routes and small maintenance inscriptions remain unresolved. The small yellow pictorial label is visible, but its fine text is unreadable. The model separates those limitations from the features that can be observed directly.'),
        N('The six-bolster layout, detailed floor interfaces and several small equipment positions remain modelling inferences. A valid solid or a successful export does not make an inference historically verified.') ]},
      {'title':'Dimensions and production variants','blocks':[
        P('Original BR OB001C Issue 1 is the principal dimensional authority. Issue 2, introduced by a revision letter dated 13 June 1989, retains the principal dimensions. These are diagram sheets, not full manufacturing drawings. The underlying general-arrangement drawing was not obtained. [S01, S02]'),
        T('dimensions'),
        P('The nominal imperial leads convert to 6324.6 mm wheelbase and 10458.45 mm over headstocks. The sheets actually print 6320 and 10450 mm. Their metric values govern this model; the differences are approximately 0.060 and 0.111 mm at OO scale.'),
        T('variants'),
        P('The drawing labels 2405/2445/2445/2405 mm apertures. Aperture width is not identical to door-panel width because corner posts and intermediate stanchions occupy different spaces. The model uses the photographed nominally equal Shildon panels with independent hinge and stop positions. [S01, S05, S08]'),
        N('BodyWidth and FloorWidth remain photographic/family estimates. The published 2674 mm overall envelope includes projecting fittings and must not be substituted automatically for the flat body or floor width.') ]},
      {'title':'Architecture and donor compatibility','blocks':[
        I('exploded','The exploded arrangement references the same authoritative components as the assembled view. Explosion offsets are presentation controls.',70),
        P('All seven requested donor releases were recovered and opened as native files. Their geometry, sources, parameter records and reports were inspected. Files were recomputed and closed without saving; preservation hashes match. The new OBA uses newly constructed geometry. Authoring methods and servicing ideas have been adapted, rather than treating a shared wheelbase as full compatibility.'),
        T('donors'),
        P('Bass R02 represents OCA-derived DC112006, and Seahorse R01 represents OCA-derived DC112040. Their three-door bodies and OCA interfaces are not OBA production evidence. OCA T05 and OTA 112380 provide useful lessons about removable floors and real clearance envelopes. VBB/VBA and OTA Ex-VDA inform separate bearing carriers and native construction, but their springs, wheelsets, body datums and brakes differ.'),
        N('Carry forward inward reinforcement, connected hinge solids, explicit fit definitions, complete removal-route assessments and actual export readback. Keep component reuse, method reuse and historical compatibility as separate claims.') ]},
      {'title':'Useful controls and ordinary recompute','blocks':[
        P('The parameter inventory contains {{parameter_count}} entries: independent dimensions, expressions and informational metadata. Dimensions below are model millimetres unless stated. Topology is fixed: four doors per side, six intermediate posts and six turnover timbers. A different part count requires a separately documented project.'),
        T('controls'),
        H('Stay within a coherent dimensional set'),
        P('FrameLength drives headstocks and InsideLength; the latter preserves the published 60 mm prototype difference. Baseline end inner faces are 136.352 mm apart. The 0.75 mm resin panels place their outer faces 0.356 mm beyond each headstock, with framing a further 0.65 mm outboard. This is an explicit manufacturing allowance. Coordinate door width, pitch, end gaps and sockets after editing the chassis.'),
        P('DoorThickness and EndThickness trial ranges are 0.65-0.95 mm and 0.65-1.00 mm. Per-side body and post clearances may be explored at 0.10/0.15/0.20 mm using coupons. These are proposed manufacturing trials, not fully validated operating ranges. Only the specific edits listed in the final independent report have been digitally tested.'),
        P('StanchionExtension changes the baseline post state; RaisedPostExtension controls the separate raised-post presentation. Neither proves a working miniature telescope. Explode changes presentation spacing. LoadingDoorAngle controls the separate, tongue-free L2 door; its 95-degree pose requires a support jig and does not establish a working hinge.'),
        N('Final edit/reopen evidence: {{edit_summary}}. The report records measured downstream changes and baseline restoration when available; it does not infer editability merely from the presence of a spreadsheet.') ]},
      {'title':'Doors, catches and stanchions','blocks':[
        I('side_L','Five planks per door, two hinge straps and a plain centre strip. Fitting offsets differ between doors.',54),
        T('door_offsets'),
        P('Each door is separate for painting and replacement. Shallow plank joints retain a solid resin backing. The centre strip is not a third hinge. Square stops align with the bangers; catches are distinct. The lower circular fittings are modelled as observed, with their function unresolved. Traced offsets carry uncertainty of roughly 0.02-0.03 of a door width. [S04, S05]'),
        I('raised_stanchions','Alternative raised-post presentation. Shared native definitions retain the same outer posts and replaceable inner sections.',58),
        P('The 1988 views show lowered stanchions. Each side has three outer posts, static inner pieces and brass-wire hoops; exact sectional gauges remain inferred. Use artwork/BR_OBA_R01_Wire_Templates_1to1.pdf at 100% and check its 50 mm calibration before bending. The cut list provides initial blanks for hoops, end grabs, hoses and the air main.'),
        N('The normal configuration uses robust fixed hinge geometry. A lowered-door loading scene is an optional static arrangement, not evidence that printed hinges operate or survive repeated cycling.') ]},
      {'title':'Ends and the complete empty deck','blocks':[
        I('interior','The empty wagon includes transverse floor joints and six separate stowed turnover timbers. Precise bolster stations and pivots remain inferred.',78),
        P('Tall fixed ends have analytic rounded upper corners and external framing. Locating tongues lie below the deck. Small inner root blocks remain visible at deck level: these and the thickened end panels are model-strengthening allowances, not recovered 1988 brackets. Later Shildon views inform posts, framing and handholds, with their dates retained. [S12]'),
        {'kind':'image_pair','paths':['views/end_A.png','views/end_B.png'],'captions':['End A, negative X.','End B, positive X; unseen dated details remain inferred.'],'height_mm':46},
        P('Six turnover bolsters are documented for the type. The maker account describes selected timber floor planks tipping onto adjacent planks to raise the load for forklift access. The delivered six transverse removable timbers are a practical interpretation; exact station spacing, pivot/recess form and full-width construction have not been proved from an original works drawing. [S06, S11]'),
        P('The normal floor is flush. Open-top U-shaped pin seats allow each timber to lift out; BolsterLift is a removal-study offset, not an evidenced deployed position. Physical interchangeability remains NOT RUN. Didcot records 110772\'s steel floor as a later coal-traffic change. Later inner end lining does not establish its material on 110678 in 1988. [S10]') ]},
      {'title':'Running gear and bought hardware','blocks':[
        I('underframe','Independent brake equipment, removable carriers and coupling mounts beneath the OBA chassis. Hidden routes and several equipment footprints are inferred.',62),
        T('running_hardware'),
        I('suspension_detail','Neutral inspection colours reveal the four-leaf Bruninghaus-type representation, cosmetic axlebox and separate bearing carrier. Leaf profiles use analytic circular approximations.',50),
        P('The BR sheet identifies air discs and hand lever, self-contained buffers and BR screw coupling. The model separates those prototype details from the functional OO NEM interface. Reservoir, cylinder, distributor and each handbrake side have independent placements; hidden brake and air routes remain qualified rather than silently mirrored. [S01]'),
        N('The nominal Gibson 12 mm wheel is a deliberate hardware compromise against the prototype 952 mm diameter, which scales to 12.493 mm. Body and buffer heights remain independently fixed. Sample wheel, flange, axle-tip and bearing-cone measurements are still required.') ]},
      {'title':'Resin and FDM manufacturing','blocks':[
        P('The Fine-Detail Railway Models profile supplies the evidence, editability and mesh discipline. Visible wagon parts are assigned to resin; the rigid concealed chassis, bearing carriers and coupling spacers use FDM where toughness and servicing are useful. No installed resin batch, shrinkage factor or physical fit is assumed.'),
        T('processes'),
        H('Orientation and support access'),
        P('Trial doors and ends at an oblique angle with supports on concealed faces or removable margins. Keep the visible plank and strap surfaces clear of heavy contact marks. Long thin parts need support against warp. Orient the frame with its broad plane near the bed, then inspect bridges, carrier mounting faces and ballast access in the actual slicer. Do not promise support-free printing from CAD alone.'),
        P('The geometry-only layouts reserve space for supports/brims; they do not contain supports or a validated orientation. Actual PreForm and Bambu Studio layer inspection must check islands, thin features, collision with the build plate, resin drainage, cleaning and cure access. Small pockets and open channels can retain uncured resin even though the main parts are solid.'),
        H('Cleaning, curing and compensation'),
        P('Use current resin/device instructions. The recovered data sheet specifies a 5-minute wash or until clean in greater than 90% IPA or Resin Washing Solution, then 30 minutes drying at room temperature or compressed air. Form Studio Wash + Cure lists a 5-minute cure. Confirm the material/device version and complete drying before curing. These supplier settings are untested on this model. Measure cured coupons before applying shrinkage compensation. [S14, S15]'),
        N('{{export_settings_summary}} Geometry-only 3MF files contain no exposure settings, supports, raft, toolpaths or prepared slicer job.') ]},
      {'title':'Clearances, thin sections and coupons','blocks':[
        P('A clearance must state its direction and interpretation. Per-side, radial, diametral and total values are not interchangeable. Print the actual interface coupon in the intended material, orientation and layer profile before committing to a complete component batch.'),
        T('fits'),
        H('Coupon sequence'),
        T('coupon_summary'),
        P('Measure after full cure or cooling: nominal CAD size, actual bore/slot, mating hardware and assembly force. The floor web below a bolster recess is 0.40 mm; this is not a whole-model minimum. The lifting-loop cap is enlarged to 2.05 x 1.05 mm to retain 0.30 mm edge material around its 0.45 mm holes. This is a manufacturing allowance. Thin-fin and hinge coupons test cleaning, support removal and handling damage.'),
        N('Do not convert a coupon result from one process into an assumed fit for another. A FDM bearing seat, resin post socket and painted door tongue each need their own measurement record.') ]},
      {'title':'Assembly and servicing order','blocks':[
        I('exploded','Assemble from the rigid chassis outward, retaining access to carrier screws, coupling pivots and the removable deck.',68),
        T('assembly'),
        H('Wheelset and deck servicing'),
        P('First lift out all six inner stanchions with their attached wire hoops: their enlarged caps otherwise obstruct deck removal. Keep these inner pieces removable; do not glue them permanently. Then unscrew and lift the deck with its bolsters, access the carrier screws from above, and lower each axle with both carriers and bearings while supporting the wagon clear of the track. Verification samples this sequence; physical tool access remains NOT RUN.'),
        P('The deck fixes through four axes at X=+/-29 mm and Y=+/-8 mm. Its ballast recess accepts a measured flat strip within the available 50 x 18 x 0.65 mm space. Secure the ballast so it cannot reach the wheelsets. Trial removal with the doors and outer posts installed, after withdrawing the inner posts, before final paint and adhesive.'),
        N('Static display hooks do not provide a functional screw-coupling claim. Use the NEM cassette with measured bought heads for running trials, or develop a separately tested metal screw-coupling installation.') ]},
      {'title':'Livery, transfers and optional scenes','blocks':[
        {'kind':'image','path':'artwork/BR_OBA_R01_SideL_placement_1to1.svg','caption':'Observed Side L transfer allocation. The SVG is 1:1 model size; this PDF illustration is scaled to fit and must not be used as a transfer template.','height_mm':50},
        P('The upper two door planks and outer ends are red; the lower three planks are grey. CAD/document RGB values are working approximations, not calibrated paint matches. A white handbrake grip is visible, but vegetation and overlapping gear obscure which lever it belongs to. Applying white to the model Side L grip is an inferred choice; it is not mirrored onto the other lever. [S04, S05]'),
        P('The first photographed door carries the boxed BR emblem, a separate Railfreight box and the OBA/capacity/tare/number panel. The supplied lettering uses Nimbus Sans Bold as a disclosed approximation and is converted to vector paths. Only legible text is included. Small unreadable labels and reverse-side allocation remain unresolved.'),
        T('livery_positions'),
        P('Use the dedicated transparent decal sheet at 100%, with page fitting disabled. Measure its separate 50 mm registration line on paper. White artwork requires a white-capable printing process. Spare sets are unassigned and do not establish opposite-side placement. Transfer printing, setting-solution compatibility and application are NOT RUN.'),
        I('loading','Separate tongue-free L2 door in a 95-degree static loading pose. A support jig is required; no working hinge or historical scene is claimed.',50),
        P('OBAs served steel and general-merchandise duties; 110691 is photographed with hardwood logs in April 1990. These support future representative removable loads, not a consignment on 110678. No load has been constructed in R01: the delivery and optional loading pose both show an empty wagon. [S06, S22]') ]},
      {'title':'Curve geometry and coupling assessment','blocks':[
        P('The assessment considers representative 505, 600, 900 and 1200 mm radii. It is a planar geometry calculation using the delivered datums and a stated coupling reach. It does not simulate wheel/rail contact, flange climb, track twist, spring dynamics or turnout behaviour.'),
        T('curves'),
        {'kind':'curve_diagram'},
        P('For wheelbase WB and curve radius R, the body-centre track radius is h=sqrt(R^2-(WB/2)^2). Inward centre sweep is R-h and axle attack angle is asin(WB/(2R)). End and corner sweeps use the actual body or buffer envelope. The paired-wagon calculation additionally depends on the pivot position and the head pulling-face reach.'),
        N('{{curve_summary}}'),
        P('NEM 362 places the roof of the internal aperture 8.5 mm above rail, not its centre. The model aperture is nominally 3.2 x 1.75 mm. The Kadee No.20 reference uses its published 11.68 mm shoulder-to-pulling-face length. A native pivot cassette is not close-coupling kinematics, so the complete chosen head must be checked through yaw and against adjacent stock. [S18-S20]'),
        P('Run physical tests empty and with the intended removable load, in both directions and with representative mixed stock. Include transitions, reverse curves, points, crossovers, gradients and low-speed propelling. Digital positive gaps do not establish track-running capability.') ]},
      {'title':'Digital verification and release evidence','blocks':[
        P('Historical conformity, digital verification and physical acceptance are independent records. PASS means the named check ran and met its stated criterion. FAIL records a failed check. NOT RUN records work not executed. NOT APPLICABLE is reserved for a genuinely irrelevant check, not a missing tool or unavailable evidence.'),
        T('verification'),
        H('Actual delivered files'),
        P('The native model is the editing master. STEP preserves exchange solids; STL and 3MF preserve tessellated manufacturing geometry. Reopen and inspect the actual delivered files. Export checks should compare units, bounds, orientation, connectivity, winding and volume, not simply confirm that a file exists.'),
        P('Display deviation is 0.01 percent with 5-degree angular deflection. Export targets are absolute millimetre tolerances with relative deviation disabled. Selective fine meshing uses 0.005 mm and 2 degrees. These are meshing targets, not measured printer accuracy or a proof of maximum surface error.'),
        N('{{verification_notes}}'),
        P('Verification reads current release records at guide-build time. Candidate files are retained as development history only. Native file SHA-256 at this render: {{native_sha}}.') ]},
      {'title':'Physical trials and the OBA family','blocks':[
        T('physical_schedule'),
        P('Record resin/filament batch, machine, nozzle, layer height, orientation, supports, wash/cure cycle and measured results for each trial. Revisit only the interfaces affected by a correction. No physical trial has been performed during this digital release.'),
        H('Reusable interface boundary'),
        P('The OBA foundation owns the primary chassis, rail and axle datums, removable bearing carriers, independent suspension, headstocks and serviceable coupling/deck interfaces. Door, end, stanchion, floor and specialised equipment definitions remain replaceable modules. The interface specification records both nominal mating dimensions and unresolved evidence.'),
        T('family'),
        P('Each derivative must be a separate project with its own individual/date evidence, conversion drawing and compatibility review. Preserve R01 and link or copy an identified source revision; do not silently retitle this production wagon. Existing Bass R02 is OCA-derived and cannot act as evidence for an OBA-derived Bass.'),
        N('The family list defines future architecture only. R01 does not build, validate or historically approve these conversions. See reports/family_interfaces.txt for the interface contract and reports/physical_validation_schedule.csv for the full trial record.') ]},
      {'title':'Historical sources and research limits','blocks':[
        {'kind':'references','ids':[f'S{i:02d}' for i in range(1,13)]},
        H('Further drawing investigation'),
        P('Rolling Stock Recognition 2: BR and Private Owner Wagons, Colin J. Marsden, Ian Allan, 1984, ISBN 0711014035, was identified bibliographically. Its actual OBA drawing was not obtained, so its application to Shildon production remains NOT VERIFIED. LTSV warns separately that OCA and SPA drawings in that book were transposed; that is not evidence of an OBA drawing error.'),
        P('Bibliographic lead: https://rcts.org.uk/wp-content/uploads/library/Library_Books_For_Sale_Public_Version.pdf'),
        P('Drawing caution: https://www.ltsv.com/w_profile_031.php'),
        N('The OB001C general-arrangement number is partly illegible, F-S-1?331. No definitive original works GA was inspected. Do not promote an early tentative reading into a confirmed source.') ]},
      {'title':'Manufacturing sources and document control','blocks':[
        {'kind':'references','ids':[f'S{i:02d}' for i in range(13,23)]},
        H('Project records and typography'),
        P('The supplied BR_3D_Modelling_Standard_R01.txt and BR_3D_Modelling_Reference_Guide_R01.pdf govern the method. The actual donor audit, source research, parameter inventory, component register and final verification JSON files retain the exhaustive evidence behind this guide.'),
        P('Identity mode: corporate British Rail with restrained 1988 Railfreight context. Actual report fonts: {{font_disclosure}}. Rail Alphabet was not available and is not claimed. Working colours are #004667 blue, #C34638 red, #E9EDED grey and #22282B ink; these are document colours, not paint matches. The small vector emblem uses the disclosed manual photographic trace also supplied with the livery artwork.'),
        P('The editable master is reports/guide_source.json; source/make_guide.py rebuilds this PDF from that text and current machine-readable project records. It imports final model views when present. The final package checksums identify the actual delivered revision. No donor release is modified by the guide generator.'),
        N('Physical manufacture remains NOT RUN. The document records the digital work completed and the precise remaining historical or physical limits; it does not certify unseen details or unperformed trials.') ]},
    ]
    return {'project':'BR OBA R01','revision':'R01','date':'2026-11-27',
            'design_tokens':{'identity':'Corporate British Rail, 1988 Railfreight context','page':'A4 portrait','margins_mm':18,'body_pt':9.6,'table_pt':8.5,'caption_pt':8.2,'colours':{'blue':'#004667','red':'#C34638','grey':'#E9EDED'}},
            'references':[dict(id=i,title=t,note=n,url=u)for i,t,n,u in REFERENCES], 'pages':pages}


def context(root):
    manifest=load(root/'records/build_manifest.json',{'parts':[],'parameters':[],'sketches':[],'errors':['No build manifest']})
    parameters={r[0]:r[1]for r in manifest.get('parameters',[])}
    pfile=root/'records/parameter_inventory.csv'
    if pfile.exists():
        parameters={r['Alias']:r['Initial_value_or_expression'] for r in csv.DictReader(pfile.open())}
    actual=manifest['parts']; wagon=[p for p in actual if not p.get('coupon') and not p.get('reference') and not p.get('optional')]
    coupons=[p for p in actual if p.get('coupon')]; references=[p for p in actual if p.get('reference')]
    optional=[p for p in actual if p.get('optional')]
    native=root/'BR_OBA_R01.FCStd'; object_count='unrecorded'; native_sha='NOT AVAILABLE'
    if native.exists():
        native_sha=sha(native)
        try:
            with zipfile.ZipFile(native)as z:
                data=ET.fromstring(z.read('Document.xml'));object_count=len(data.findall('./Objects/Object'))
        except Exception:pass
    donor=first_json([root/'reports/donor_audit_summary.json',root/'records/donor_audit_summary.json',root.parent/'work/donor_audit/donor_audit_summary.json'],[])
    manufacturing=first_json([root/'reports/manufacturing_research.json',root/'references/manufacturing_research.json',root.parent/'research_work/manufacturing_research.json'],{})
    verification=load(root/'records/guide_verification_input.json',{})
    curve_path=verification.get('curve_file')
    curve=load(root/curve_path,{})if curve_path else first_json([root/'records/curve_geometry.json',root/'reports/curve_geometry_actual_module.json',root.parent/'work/runninggear_test/curve_geometry_actual_module.json'],{})
    if not curve_path and curve:curve=dict(curve,guide_scope='Provisional module calculation; replace with final delivered-geometry assessment')
    export_path=verification.get('export_file');export=load(root/export_path,{})if export_path else first_json([root/'records/export_verification.json',root/'records/export_manifest.json'],{})
    edits=first_json([root/'records/independent_edits_final.json',root/'records/independent_edits.json',root/'records/parameter_verification.json'],{})
    if not edits:
        final_edit_files=sorted((root/'records').glob('independent_edits_final_*.json'))
        if final_edit_files:
            final_edits=[load(p,{})for p in final_edit_files]
            edits={'tests':[r for report in final_edits for r in report.get('tests',[])],
                   'status':'PASS'if all(r.get('status')=='PASS'for r in final_edits)else'FAIL',
                   'reports':[str(p.relative_to(root))for p in final_edit_files]}
    counts=collections.Counter(p.get('process','unspecified')for p in wagon)
    count_summary=(f"{len(actual)} manifest rows: {len(wagon)} empty-wagon printable parts ({counts.get('resin',0)} resin, {counts.get('fdm',0)} FDM), "
                   f"{len(coupons)} coupons, {len(optional)} optional alternative and {len(references)} bought/wire references. Native object count: {object_count}. Counts follow the current manifest.")
    return dict(root=root,manifest=manifest,parameters=parameters,parts=actual,wagon=wagon,coupons=coupons,references=references,donor=donor,
                manufacturing=manufacturing,verification=verification,curve=curve,export=export,edits=edits,
                count_summary=count_summary,parameter_count=len(parameters),native_sha=native_sha,object_count=object_count)


def val(ctx,key,default='not recorded',digits=3):
    value=ctx['parameters'].get(key,default)
    try:return f'{float(value):.{digits}f}'
    except (ValueError,TypeError):return str(value)


def dynamic_tables(ctx):
    def table(head,rows,widths=None):return {'headers':head,'rows':rows,'widths':widths}
    dim=[('Over headstocks',10450),('Wheelbase',6320),('Over buffers',11490),('Internal length',10390),('Floor above rail',1288),('Fixed-end height above rail',2616),('Overall width incl. fittings',2674),('Between stanchions',2284),('Buffer height',1050),('Buffer centres',1714),('Buffer head diameter',457)]
    tables={
     'delivery':table(['File / folder','Purpose'],[
        ['BR_OBA_R01.FCStd','Native editing master; open this first.'],['exports/','Assembly and part STEP, individual STL and geometry-only 3MF layouts.'],['records/ and reports/','Parameters, component provenance, evidence, checks and open trials.'],['source/','Reproducible native builder, export and independent verification scripts.'],['artwork/ and views/','Path-based decals, placement guide and comparable model views.']],[.33,.67]),
     'identity':table(['Item','Selected condition'],[
        ['Builder / lot','BR Shildon / 3930'],['Batch','110501-110800; construction 1978-79'],['Individual date','Not established; batch date is not an individual build certificate.'],['Design / classification','Original OB001C; visible OBA in 1988; OBA-M on BR sheet.'],['Tare / carrying capacity','14,850 kg / 31,000 kg, visible on selected photograph.'],['Dated finish','Railfreight red and grey, 3 September 1988.']],[.28,.72]),
     'dimensions':table(['Published dimension','Prototype mm','OO target mm'],[[n,str(p),f'{p/76.2:.3f}']for n,p in dim],[.54,.23,.23]),
     'variants':table(['Variant','Distinction retained'],[
        ['110000 prototype / OB001B','OAA-derived; 10210 mm headstocks and different height/floor dimensions.'],['Ashford / lot 3909','Original OB001A, unequal panels, original 15-leaf springs and round stops.'],['Shildon / lot 3930','OB001C, nominally equal panels, Bruninghaus springs and square stops.'],['Later conversions','Plasmor, timber, hooded and departmental bodies need separate dated definitions.']],[.29,.71]),
     'donors':table(['Inspected release','Objects / rows','Compatibility conclusion'],[[d['donor'],f"{d['objects']} / {d['manifest_rows']}", 'Methods adapted; geometry not approved unchanged.']for d in ctx['donor']],[.29,.20,.51]),
     'controls':table(['Control','Current value','Use / limit'],[
        ['FrameLength',val(ctx,'FrameLength'),'Headstock datum; inside length follows with a fixed difference.'],['Wheelbase',val(ctx,'Wheelbase'),'Axle, carriers and running-gear station spacing.'],['DeckHeight',val(ctx,'DeckHeight'),'Published rail-to-floor height, independent of wheel size.'],['DoorPanelWidth / DoorPitch',val(ctx,'DoorPanelWidth')+' / derived','Four-door topology; check end and post gaps.'],['DoorThickness / EndThickness',val(ctx,'DoorThickness')+' / '+val(ctx,'EndThickness'),'Resin webs; end thickness grows outboard of the fixed inner face.'],['JointClearance / PostFitClearance',val(ctx,'JointClearance')+' / '+val(ctx,'PostFitClearance'),'Per-side allowances, not total gaps.'],['BearingMouthSpacing',val(ctx,'BearingMouthSpacing'),'Provisional; set from measured cups and axle points.'],['StanchionExtension',val(ctx,'StanchionExtension'),'Static baseline; a separate raised configuration is supplied.'],['Explode',val(ctx,'Explode',digits=0),'Presentation multiplier, not a physical fit.']],[.34,.21,.45]),
     'door_offsets':table(['Door, Side L','Hinge fraction from left edge','Stop fraction from left edge'],[[str(i),f"{val(ctx,'Door'+str(i)+'HingeLeft',digits=2)} / {val(ctx,'Door'+str(i)+'HingeRight',digits=2)}",f"{val(ctx,'Door'+str(i)+'StopLeft',digits=2)} / {val(ctx,'Door'+str(i)+'StopRight',digits=2)}"]for i in range(1,5)],[.24,.38,.38]),
     'running_hardware':table(['Item','Working selection','Outstanding measurement'],[
        ['Wheelsets, 2','Alan Gibson 4013, specify OO; nominal 12 mm, 26 mm axle, 2 mm axle diameter.','Tread, flange, back-to-back and pinpoint geometry. [S16]'],['Bearings, 4','ScaleLink WPY54; body 2.00 x 2.25 mm, flange 3.15 x 0.25 mm.','Cup cone, effective depth and actual tolerance. [S17]'],['Coupling heads, 2','Kadee No.20 geometry reference in a separate NEM cassette.','Insertion, height, complete envelope and articulation. [S18-S20]'],['Wire','0.35 mm brass hoops/handholds; 0.55 mm pipe/hose reference.','Finished bends and fit in actual printed holes.']],[.20,.43,.37]),
     'processes':table(['Process','Starting profile','Scope / status'],[
        ['Visible resin parts','Form Studio 1; Alpha Model Resin V1; 50 micrometre layers.','200 x 125 x 235 mm nominal envelope. Physical trial NOT RUN. [S13-S15]'],['Fine resin comparison','30 micrometre layers on selected coupons.','Compare useful detail and handling; not a blanket quality claim.'],['Concealed functional FDM','X1C; unfilled PLA, 0.4 mm nozzle, 0.12 mm layers as recovered trial profile.','Confirm actual material, nozzle and slicer settings.'],['Reference-pack fine FDM','0.2 mm nozzle, 0.08 mm layers.','Optional alternative; not a claim that this nozzle is installed. [S21]']],[.24,.39,.37]),
     'fits':table(['Interface','Nominal model allowance','Definition'],[
        ['General body locators',val(ctx,'JointClearance')+' mm','PER SIDE; nominal total width relief 0.30 mm.'],['Post socket',val(ctx,'PostFitClearance')+' mm','PER SIDE at each mating face.'],['Bearing body seat','2.05 mm bore for 2.00 mm cup','0.05 mm DIAMETRAL = 0.025 mm RADIAL trial clearance.'],['Bearing flange seat','3.25 mm for 3.15 mm flange','0.10 mm DIAMETRAL; depth relief 0.05 mm TOTAL.'],['Wire hoop drilling','0.45 mm for 0.35 mm wire','0.10 mm DIAMETRAL relief.'],['Buffer peg','1.80 mm peg / 2.10 mm bore','0.15 mm RADIAL = 0.30 mm DIAMETRAL.'],['M1.6 clearance bore','1.80 mm diameter','0.20 mm DIAMETRAL over nominal screw.'],['NEM pivot gap','0.15 mm','TOTAL vertical gap; not per face.'],['Axle end float','0.15 mm provisional','TOTAL reference envelope, not measured running fit.']],[.28,.36,.36]),
     'coupon_summary':table(['Trial piece','Question to settle'],[
        ['Bearing seats / actual carrier frame','Which bore and carrier span fit measured metal hardware?'],['End, post and actual door-tongue joints','Does 0.10, 0.15 or 0.20 mm PER SIDE survive full cure and paint?'],['Thin sections / hinge details','Which fins and supported knuckles survive printing and handling?'],['Wire fittings','Which DIAMETRAL relief accepts actual bent wire without splitting?'],['Bolster interfaces / actual NEM pocket','Does the actual mating part fit and remain replaceable?']],[.40,.60]),
     'assembly':table(['Stage','Action'],[
        ['1. Coupons','Measure bought parts; print and assess the actual interface coupons.'],['2. Frame','Print chassis and carriers; clean holes and inspect flatness.'],['3. Bearings and wheels','Fit cups and wheelsets; set end float and confirm free rotation.'],['4. Coupling mounts','Fit spacers and removable cassettes; gauge pocket/head height.'],['5. Underframe','Add solebars, headstocks, brake modules and formed air main.'],['6. Ballast and deck','Secure ballast, fit deck fasteners and test full removal.'],['7. Body','Dry-fit separate ends, doors and post outers before paint/glue.'],['8. Fine fittings','Fit hoops and inner posts; keep the six inner posts removable. Add grabs, hoses and brackets.'],['9. Finish','Paint, apply tested transfers and install the selected bolster state.'],['10. Acceptance','Repeat servicing checks, then perform loaded/unloaded running trials.']],[.24,.76]),
     'livery_positions':table(['Artwork','X / bottom Z, mm','Width x height, mm'],[
        ['Boxed BR emblem','-61.50 / 24.50','6.40 x 3.40'],['Boxed Railfreight','-54.45 / 24.50','14.55 x 3.40'],['TOPS panel','-60.80 / 19.00','7.80 x 4.05']],[.40,.30,.30]),
     'family':table(['Separate future project','Interface review required'],[
        ['OBA-derived ZDA Bass; ZCA Sea Urchin','Body height, doors, end alterations and departmental details.'],['OTA-F; Plasmor OBA / PNA','Posts, end extensions, mesh sides, load and floor interfaces.'],['RRA runner; ZEA Bream; BNFL PFA','Deck/body removal, specialised mounts and equipment clearances.'],['OEA hooded; ZRA departmental hooded','Hood/runner interfaces, enclosure clearances and dated equipment.']],[.43,.57]),
    }
    checks=ctx['verification'].get('checks',[])
    if not checks:
        checks=[dict(area=a,status='NOT RUN',detail='Final release evidence has not yet been supplied to this guide.')for a in ['Native validity and dimensions','Ordinary parameter changes / reopen','Link agreement and interference','Service access and section checks','STEP / STL / 3MF readback','Clean regeneration','Final GUI and mesh inspection']]
    tables['verification']=table(['Check','Status','Evidence / limit'],[[r.get('area','Unnamed check'),r.get('status','NOT RUN'),r.get('detail','')]for r in checks],[.30,.16,.54])
    curves=ctx['curve'].get('results',[])
    tables['curves']=table(['Radius mm','Centre in mm','End out mm','Axle angle deg','Coupler yaw deg','Buffer edge gap mm'],[
       [str(r.get('radius_mm','')),f"{r.get('centre_inward_sweep_mm',0):.3f}",f"{r.get('body_end_centre_outward_sweep_mm',0):.3f}",f"{r.get('axle_attack_angle_deg',0):.2f}",f"{r.get('coupler_yaw_each_deg',0):.2f}",f"{r.get('conservative_inner_buffer_edge_gap_mm',0):.3f}"]for r in curves]or[['505 / 600 / 900 / 1200','NOT RUN','NOT RUN','NOT RUN','NOT RUN','NOT RUN']],[.14,.16,.16,.17,.17,.20])
    tables['physical_schedule']=table(['Trial','Evidence required','Status'],[[r['Trial'],r['Acceptance_evidence'],r['Status']]for r in physical_rows()[:8]],[.28,.55,.17])
    return tables


def physical_rows():
    return [
      dict(ID='P01',Trial='Bought hardware measurement',Acceptance_evidence='Record wheel tread/flange/back-to-back, axle tips and bearing cups/cones before fixing fit.',Process='Metal hardware',Status='NOT RUN',Sequence=1),
      dict(ID='P02',Trial='Bearing and carrier trial',Acceptance_evidence='Measure seat size, square cup seating, wheel rotation and TOTAL end float.',Process='FDM + bought bearings',Status='NOT RUN',Sequence=2),
      dict(ID='P03',Trial='Resin joints and fine details',Acceptance_evidence='Record cured socket dimensions, thin-fin survival, hinge relief and wire-hole fit.',Process='50 micrometre resin; optional 30 comparison',Status='NOT RUN',Sequence=3),
      dict(ID='P04',Trial='Slicer and post-processing',Acceptance_evidence='Inspect supports/islands/drainage; record wash, full drying and cure conditions.',Process='PreForm and Bambu Studio',Status='NOT RUN',Sequence=4),
      dict(ID='P05',Trial='Dry assembly and service access',Acceptance_evidence='Remove six inner posts/hoops first, then deck, carriers and couplings; check ballast retention.',Process='Complete assembly',Status='NOT RUN',Sequence=5),
      dict(ID='P06',Trial='Coupling and wheel clearance',Acceptance_evidence='Use height gauge and selected head; check yaw, buffer gap and wheel freedom.',Process='Complete rolling chassis',Status='NOT RUN',Sequence=6),
      dict(ID='P07',Trial='Transfers and handling durability',Acceptance_evidence='Print calibration, apply to painted coupon, test finish and fragile fittings.',Process='Paint / transfer / cured resin',Status='NOT RUN',Sequence=7),
      dict(ID='P08',Trial='Track-running programme',Acceptance_evidence='505/600/900/1200 mm curves; both directions; empty/loaded; transitions, points and propelling.',Process='Actual OO track',Status='NOT RUN',Sequence=8),
      dict(ID='P09',Trial='Interchangeable static options',Acceptance_evidence='Change posts/bolsters/doors without damage; do not infer working hinge/telescope operation.',Process='Loading and raised-post configurations',Status='NOT RUN',Sequence=9),
    ]


def hardware_rows():
    return [
      ['W01','Alan Gibson 4013 OO disc-braked wheelsets',2,'12 mm wheel; 26 mm pinpoint axle; 2 mm axle','S16','Catalogue nominal; actual sample NOT RUN'],
      ['W02','ScaleLink WPY54 brass bearings',4,'2.00 x 2.25 mm body; 3.15 x 0.25 mm flange','S17','Cone and tolerance measurement NOT RUN'],
      ['C01','Kadee No.20 NEM coupling heads',2,'11.68 mm shoulder-to-pulling-face reference','S20','Candidate, complete fit and operation NOT RUN'],
      ['F01','M1.6 fasteners, assorted lengths',10,'4 carrier + 4 deck + 2 pivot; determine length after measuring engagement','Native interface','Length/head style and retention provisional'],
      ['M01','Brass wire for hoops and grabs','100 mm allowance','0.35 mm nominal diameter','Native templates','Measure actual wire and bends'],
      ['M02','Wire/flexible hose for air fittings','200 mm allowance','0.55 mm nominal diameter','Inferred air route','Exact prototype routing unresolved'],
      ['M03','Flat steel or brass ballast strip',1,'Must fit 50 x 18 x 0.65 mm recess','Native chassis','Measure mass and retain securely; no target mass certified'],
      ['R01','Alpha Model Resin V1','As required','50 micrometre starting layer; optional 30 micrometre coupons','S14-S15','Material batch/shrinkage/durability NOT RUN'],
      ['R02','Unfilled PLA for concealed FDM parts','As required','0.4 mm nozzle / 0.12 mm layer recovered trial profile','Donor records','Actual filament and process remain to be recorded'],
      ['A01','Adhesive, primer, paint, transfer medium and varnish','As required','Select compatible products on cured/painted coupons; do not permanently bond the six inner posts','Assembly process','Compatibility, reversible retention and transfer application NOT RUN'],
    ]


def write_records(ctx):
    root=ctx['root'];out=root/'reports';out.mkdir(exist_ok=True)
    with (out/'hardware_and_materials.csv').open('w',newline='')as f:
        w=csv.writer(f);w.writerow(['ID','Item','Quantity_or_allowance','Nominal_specification','Source','Validation']);w.writerows(hardware_rows())
    rows=physical_rows()
    with (out/'physical_validation_schedule.csv').open('w',newline='')as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    with (out/'feature_inventory.csv').open('w',newline='')as f:
        w=csv.writer(f);w.writerow(['Part_ID','Class','Process','Description','Provenance','Historical_basis','Builder_shape_check','Physical_acceptance'])
        descriptions={
            'Coupon_Bearing_Seats':'Five blind bores, diameters 2.00, 2.05, 2.10, 2.15 and 2.20 mm from left to right; measure after printing.',
            'Coupon_End_Joints':'End-tab socket gauge: 0.10 / 0.15 / 0.20 mm PER SIDE; use the actual end tongue.',
            'Coupon_Post_Joints':'Post sockets: 0.10 / 0.15 / 0.20 mm PER SIDE; use the actual outer-post foot.',
            'Coupon_Door_Joints':'Door-tongue sockets: 0.10 / 0.15 / 0.20 mm PER SIDE in both horizontal axes; use the actual closed-door tongue.',
            'Coupon_Thin_Sections':'Seven vertical fins: 0.25 / 0.30 / 0.35 / 0.40 / 0.50 / 0.65 / 0.75 mm; handling test required.',
            'Coupon_Wire_Fits':'Wire holes: nominal diameter plus 0 / 0.05 / 0.10 / 0.15 / 0.20 mm DIAMETRAL relief.',
            'Coupon_Hinge_Detail':'Five supported static knuckles, 0.6 to 1.0 mm diameter; no miniature-motion claim.',
            'Coupon_Bolster_Interfaces':'Three bolster recess widths: 0.10 / 0.15 / 0.20 mm PER SIDE; use the actual bolster end.',
        }
        for p in ctx['parts']:
            ident=p['id'];kind='coupon'if p.get('coupon')else'bought/wire reference'if p.get('reference')else'optional alternative'if p.get('optional')else'printable component'
            if ident.startswith('Door'):hist='Selected Side L photographs; opposite-side structural layout inferred'
            elif ident.startswith('Bolster')or ident=='Interior_Deck':hist='Type evidence; precise stations/pivots and floor details inferred'
            elif 'Suspension'in ident:hist='Shildon parabolic type supported; local profile/dimensions inferred'
            elif ident.startswith('HW_'):hist='Bought hardware catalogue dimensions; actual samples unmeasured'
            elif ident.startswith('Optional_'):hist='Manufacturing/display alternative; static pose not a documented 110678 loading scene'
            elif ident.startswith('RG_')or 'Air'in ident:hist='BR equipment class supported; many detailed footprints and routes inferred'
            elif kind=='coupon':hist='Manufacturing trial geometry; not a prototype feature'
            else:hist='BR principal datums and dated/type photographs; local dimensions qualified in Parameters'
            description=descriptions.get(ident,p.get('description','')).replace('Gibson4013','Gibson 4013').replace('NEM362','NEM 362')
            process='REFERENCE - do not print'if p.get('reference')else p.get('process','')
            w.writerow([ident,kind,process,description,'New native definition; donor methods adapted',hist,'PASS'if p.get('valid')and p.get('solids')==1 else'FAIL','NOT RUN'])
    family=f'''BR OBA R01 - OBA FAMILY INTERFACE SPECIFICATION
Revision: OBA_UF_R01. Units: model millimetres. Scale: 1:76.2.

AUTHORITY AND DATUMS
The native FCStd and current parameter inventory define these interfaces.
X is longitudinal, Y transverse, Z above rail. Origin is the vehicle centre
at rail top. End A is negative X; Side L is negative Y. Principal values:
FrameLength {val(ctx,'FrameLength')}; Wheelbase {val(ctx,'Wheelbase')};
DeckHeight {val(ctx,'DeckHeight')}; BufferHeight {val(ctx,'BufferHeight')}.
The chosen 12 mm wheel is a hardware adjustment. Do not lower the published
body or buffer datums merely because the prototype wheel scales to 12.493 mm.

MODULE BOUNDARIES
Primary_Chassis carries structural loads and remains rigid without body or load.
Solebars and headstocks are independent visible definitions. Cosmetic springs
and axleboxes are separate from removable functional bearing carriers. Brake
equipment has independent positions; body and conversion equipment must not
silently determine the running bearing geometry.

BEARING/CARRIER INTERFACE
Axle stations X=+/-Wheelbase/2; model axle height=WheelDiameter/2.
Four carrier fixing axes use X=axle station+CarrierFixOffsetX (currently
{val(ctx,'CarrierFixOffsetX')}) and Y=+/-CarrierFixY ({val(ctx,'CarrierFixY')}).
Bearing mouths are separated by {val(ctx,'BearingMouthSpacing')} TOTAL.
WPY54 nominal cup body 2.00 x 2.25; flange 3.15 x 0.25 mm. Current body allowance
is {val(ctx,'BearingBoreAllowance')} DIAMETRAL; flange allowance
{val(ctx,'BearingFlangeAllowance')} DIAMETRAL; depth relief
{val(ctx,'BearingFlangeDepthClearance')} TOTAL. Actual cup cones and axle tips
must establish final span and end float. Service access is part of this interface.

BODY/DECK INTERFACE
Deck fasteners X=+/-{val(ctx,'DeckFixX')}, Y=+/-{val(ctx,'DeckFixY')}.
General joint allowance {val(ctx,'JointClearance')} PER SIDE; post fit
{val(ctx,'PostFitClearance')} PER SIDE. End tongues are {val(ctx,'EndTabWidth')} wide,
{val(ctx,'EndTabDepth')} deep and {val(ctx,'EndTabHeight')} high, with transverse
centres at Y=+/-{val(ctx,'EndTabY')}. These are assembly choices,
not claims of prototype steel sections. A derivative may retain the frame
while replacing body interfaces, but must document that revision and recheck
full floor/carrier removal envelopes rather than seated fit alone.

InsideLength follows FrameLength minus 0.787402 mm, preserving the published
60 mm prototype difference. Baseline inner end faces are 136.351706 mm apart.
EndPosition equals InsideLength/2 + EndThickness. The 0.75 mm resin panels
therefore put their outer faces 0.356299 mm beyond each headstock, with external
framing a further 0.65 mm outboard. This is a manufacturing allowance chosen
to preserve the internal length and published height. FloorLength is
InsideLength minus two JointClearances: 136.051706 mm at baseline.
The locating tongues are concealed below the deck. Small inner end root
blocks remain visible at deck level; they are model-strengthening allowances,
not evidence of prototype brackets in the selected 1988 condition.

Six separate turnover timbers use open-top U-shaped pivot-pin seats: nominal
0.68 mm slot width and 0.85 mm axial extent. They lift vertically for removal.
BolsterLift is a removal-study offset, not an accepted deployed position.
The precise prototype stations, recesses and pivots remain inferred.

The lifting-loop cap uses a 2.05 x 1.05 mm manufacturing envelope, retaining
0.30 mm edge material around the 0.45 mm wire holes. Fine visible section
gauges remain photographic/manufacturing estimates; this is not a surveyed
prototype cap. Confirm the actual metal wire and cured-hole fit on coupons.
These enlarged caps obstruct deck withdrawal while the inner posts remain
fitted. The required service sequence removes all six inner posts with their
wire hoops before removing the deck. Do not permanently glue the inner posts.

COUPLINGS AND BUFFERS
Buffer centres {val(ctx,'BufferSpacing')} apart, height
{val(ctx,'BufferHeight')} above rail; nominal head diameter
{val(ctx,'BufferHeadDiameter')}. Self-contained prototype buffer type.
NEM aperture roof 8.5 mm above rail; aperture 3.2 x 1.75, length 7.1 mm.
Pivot setback 10.0 mm from headstock; pocket front setback 0.7 mm. Pivot gap
0.15 TOTAL. Pocket plus chosen head requires its own curve/height/service test.
Do not confuse aperture roof, aperture centre and coupling knuckle centre.

PRESENTATION AND EXPORT
Authoritative definitions feed assembled/exploded/static configuration links.
Explosion offsets are presentation only. Export source definitions, not
duplicate assembled/exploded instances. Bought references are not resin parts.
Geometry-only 3MF is not a slicer job. Keep the manifest and part IDs stable.
RaisedStanchions uses shared definitions with an additional static extension.
StaticLoading substitutes one tongue-free L2 door in a 95-degree pose. It
requires a support jig. Neither arrangement proves a working mechanism.

FUTURE PROJECTS, NOT BUILT OR ACCEPTED IN R01
OBA-derived ZDA Bass; ZCA Sea Urchin; OTA-F timber carrier; Plasmor OBA;
Plasmor PNA; RRA runner; ZEA Bream; BNFL PFA; OEA hooded wagon;
ZRA departmental hooded wagon. Each needs an individual/date selection,
conversion drawings, body and equipment changes, interface compatibility
review and its own release verification. Existing Bass R02 is OCA-derived
DC112006; it is not an OBA-derived Bass geometry authority.

KNOWN LIMITS
Body/floor width and fine section dimensions remain inferred. The exact six
turnover-bolster stations, pivots and recess geometry are not verified by a
works GA. Opposite-side 1988 markings and hidden equipment routes remain open.
This is a reusable production-OBA foundation, not acceptance of future variants.
'''
    (out/'family_interfaces.txt').write_text(family)
    readme=f'''BR OBA R01
Shildon production OBA 110678, Taynuilt, 3 September 1988. OO 1:76.2.

OPEN FIRST
BR_OBA_R01.FCStd is the native editable master. Open Parameters, change a
driving value and use ordinary recompute. No external builder or Python proxy
is required for normal editing. Read BR_OBA_R01_Construction_and_Verification.pdf.
{ctx['count_summary']}

COORDINATES
Millimetres. X longitudinal, Y transverse, Z above rail. End A is negative X;
End B is positive X. Side L is negative Y and is the photographed side.
Scale is informational;
converted model dimensions drive the saved geometry.

CONTENTS
source/: native builder, helpers, exporter, independent checks and guide source.
records/: build manifest, full parameter inventory and release checks.
reports/: research/provenance, family interface, hardware and physical schedule.
exports/: assembly/individual STEP, manufacturing STL and geometry-only 3MF.
artwork/: outlined white decals, observed-side placement, guide and metadata.
views/: assembled, exploded, orthographic, interior and equipment illustrations.
references/: the supplied BR 3D Modelling Reference Pack R01 and source records.

REBUILD IN A SEPARATE DIRECTORY
Make a complete working copy before any regeneration or export. Run the
following commands from that copy so accepted R01 files remain preserved.
Use the Python interpreter matched to the installed FreeCAD libraries.
Tested project runtime: FreeCAD 1.0.0 / OpenCASCADE 7.8.1.
QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/build_oba.py --output-dir /tmp/OBA_clean_build
Do not overwrite a working edited model with a regeneration command.
To export that separate rebuild, add --root /tmp/OBA_clean_build to the exporter.
Export: /usr/bin/python3 source/export_oba.py
Readback: /usr/bin/python3 source/export_oba.py --phase verify
Native check: /usr/bin/python3 source/verify_new_oba.py --phase baseline
Edit checks: /usr/bin/python3 source/verify_new_oba.py --phase edits
Guide: python3 source/make_guide.py
Artwork: python3 source/make_livery.py
Use each script's --help for alternate paths and detailed phases. Final report
commands and any environment restrictions are retained in the release records.

DEPENDENCIES
Normal editing needs FreeCAD only; it does not load a custom Python proxy.
Native build/check scripts use the Python interpreter matched to FreeCAD and
its Part, Sketcher and MeshPart modules. PDF rebuilding needs ReportLab and
pypdf; artwork rebuilding needs fontTools and an installed Nimbus Sans Bold
OpenType font. SVG previews use Inkscape. The CPU view renderer uses NumPy,
Pillow, a C++ compiler and Inkscape. The independent 3MF reader needs lib3mf.
See script headers and --help for platform paths and optional output controls.

SERVICING
First lift out all six inner stanchions with their attached wire hoops. Their
enlarged caps otherwise obstruct the deck: do not glue these inner pieces
permanently. Then unscrew and lift the deck with its six bolsters to reach the
carrier screws from above. Support the wagon clear of the track and lower an
axle with both carriers and its two bearings. Read the sampled removal-path
report; continuous swept volume, physical access and actual fit remain separate
checks. Determine removable retention from the cured-post coupon trials.

VERIFICATION INPUT TO GUIDE
The editable guide master is reports/guide_source.json. Optional current
release data belongs in records/guide_verification_input.json with keys:
release_status;checks[{{area,status,detail}}];curve_file;export_file;notes[].
Paths are relative to the project. Missing checks remain NOT RUN. Candidate
verification filenames are never promoted automatically to release PASS.

MANUFACTURING
Visible parts: proposed Form Studio 1 / Alpha Model Resin V1 at 50 micrometre
layers; compare 30 micrometre coupons if useful. Concealed chassis/carriers:
unfilled PLA on X1C, recovered 0.4 mm nozzle / 0.12 mm layer trial profile;
the reference-pack 0.2 mm nozzle / 0.08 mm layer profile is an optional trial.
Print coupons first. Settings, shrinkage and actual hardware fits remain
provisional until measured. Geometry-only 3MF does not contain supports,
exposure, toolpaths or a prepared slicer job. Hardware/wire references are not
manufacturing parts. Every clearance is labelled PER SIDE, RADIAL, DIAMETRAL
or TOTAL in the parameter and interface records.

HISTORICAL AND PHYSICAL LIMITS
Principal BR dimensions and the photographed side are supported. Exact local
sections, opposite-side lettering, hidden routes and turnover-bolster details
remain qualified. Exact individual build date is not established. Physical
printing, assembly, durability, transfers and running trials are NOT RUN.
Existing donor releases have been inspected and preserved. Bass R02 is an
OCA-derived wagon, not an OBA-derived donor. Each future conversion must be
a separate project with its own historical selection and acceptance.

The final package SHA-256 manifest identifies delivered files. Preserve this
R01 baseline and create a separately named working copy before modifications.
'''
    (root/'README.txt').write_text(readme)


def fonts():
    mapping={};families=[]
    for weight in ['Regular','Bold']:
        afm=Path('/usr/share/fonts/type1/urw-base35/NimbusSans-'+weight+'.afm')
        pfb=Path('/usr/share/fonts/X11/Type1/NimbusSans-'+weight+'.pfb')
        if afm.exists()and pfb.exists():
            face=EmbeddedType1Face(str(afm),str(pfb));pdfmetrics.registerTypeFace(face)
            name='OBA'+weight;pdfmetrics.registerFont(Font(name,face.name,'WinAnsiEncoding'));mapping[weight]=name;families.append(face.name)
        else:mapping[weight]='Helvetica-Bold'if weight=='Bold'else'Helvetica';families.append(mapping[weight])
    pdfmetrics.registerFontFamily(mapping['Regular'],normal=mapping['Regular'],bold=mapping['Bold'],italic=mapping['Regular'],boldItalic=mapping['Bold'])
    embedded=all(name.startswith('NimbusSans')for name in families)
    return mapping,', '.join(families)+('; embedded Type 1 fonts'if embedded else'; Helvetica fallback used where the named Nimbus face was unavailable')


class Arrow(Flowable):
    def __init__(self,width=22*mm,colour=RED):
        super().__init__();self.width=width;self.height=width*46/80;self.colour=colour
    def draw(self):
        c=self.canv;c.saveState();c.scale(self.width/80,self.height/46);c.setFillColor(self.colour)
        c.rect(0,13,80,6,stroke=0,fill=1);c.rect(0,28,80,6,stroke=0,fill=1)
        for pts in [[(20,46),(32,46),(56,30),(32,14),(20,14),(44,30)],[(60,32),(48,32),(24,16),(48,0),(60,0),(36,16)]]:
            p=c.beginPath();p.moveTo(*pts[0])
            for v in pts[1:]:p.lineTo(*v)
            p.close();c.drawPath(p,stroke=0,fill=1)
        c.restoreState()


class CurvePlot(Flowable):
    def __init__(self,curve,font):super().__init__();self.width=WIDTH;self.height=52*mm;self.curve=curve;self.font=font
    def draw(self):
        c=self.canv;rows=self.curve.get('results',[]);c.saveState();c.setFont(self.font,8.5)
        if not rows:c.setFillColor(MUTED);c.drawString(0,30,'No final curve results supplied.');c.restoreState();return
        left,bottom,w,h=30,23,self.width-45,self.height-43
        mx=max(r.get('body_end_centre_outward_sweep_mm',0)for r in rows)*1.15
        c.setStrokeColor(colors.HexColor('#b9c3c6'));c.setLineWidth(.4)
        for n in range(5):
            y=bottom+h*n/4;c.line(left,y,left+w,y);c.setFillColor(MUTED);c.drawRightString(left-5,y-3,f'{mx*n/4:.1f}')
        radii=[float(r['radius_mm'])for r in rows]
        lo,hi=min(radii),max(radii)
        x_at=lambda radius:left+(float(radius)-lo)*w/(hi-lo)if hi>lo else left+w/2
        for key,col in [('centre_inward_sweep_mm',BLUE),('body_end_centre_outward_sweep_mm',RED)]:
            points=[(x_at(r['radius_mm']),bottom+r.get(key,0)/mx*h)for r in rows]
            c.setStrokeColor(col);c.setLineWidth(1.5)
            p=c.beginPath();p.moveTo(*points[0])
            for point in points[1:]:p.lineTo(*point)
            c.drawPath(p)
            for x,y in points:c.setFillColor(col);c.circle(x,y,2,stroke=0,fill=1)
        c.setFillColor(MUTED)
        for r in rows:c.drawCentredString(x_at(r['radius_mm']),5,str(r.get('radius_mm',''))+' mm')
        c.setFillColor(BLUE);c.drawString(left,self.height-9,'Centre inward sweep')
        c.setFillColor(RED);c.drawString(left+150,self.height-9,'End-centre outward sweep')
        c.setFillColor(MUTED);c.drawString(0,self.height-9,'mm');c.restoreState()


class GuideDoc(BaseDocTemplate):
    def __init__(self,path,font,pages):
        super().__init__(str(path),pagesize=A4,leftMargin=MARGIN,rightMargin=MARGIN,topMargin=19*mm,bottomMargin=18*mm,
                         title='BR OBA R01 - Construction and verification',author='BR 3D Models',pageCompression=1)
        self.font=font;self.expected_pages=pages;self.section='';self.heading_index=0
        f=Frame(MARGIN,18*mm,WIDTH,PAGE_H-37*mm,id='normal',leftPadding=0,rightPadding=0,topPadding=0,bottomPadding=0)
        self.addPageTemplates(PageTemplate(id='body',frames=[f],onPage=self.decorate))
    def decorate(self,c,doc):
        c.saveState();c.setStrokeColor(BLUE);c.setLineWidth(.55);c.line(MARGIN,14*mm,PAGE_W-MARGIN,14*mm)
        c.setFillColor(MUTED);c.setFont(self.font['Regular'],7.5)
        c.drawString(MARGIN,9.5*mm,'BR OBA R01 | 110678 | OO 1:76.2')
        c.drawRightString(PAGE_W-MARGIN,9.5*mm,str(doc.page)+' / '+str(self.expected_pages))
        c.restoreState()
    def afterFlowable(self,f):
        if isinstance(f,Paragraph)and getattr(f,'is_section',False):
            self.heading_index+=1;key='section'+str(self.heading_index);self.canv.bookmarkPage(key);self.canv.addOutlineEntry(f.getPlainText(),key,0,False)


def replace_tokens(text,ctx,font_disclosure):
    v=ctx['verification'];edit=ctx['edits']
    tests=edit.get('tests',[])
    if v.get('edit_summary'):edit_summary=v['edit_summary']
    elif tests:edit_summary=' / '.join(str(t.get('alias',t.get('parameter','control')))+': '+t.get('status','NOT RUN')for t in tests)
    else:edit_summary='NOT RUN in final guide input'
    curve=ctx['curve'];curve_summary=curve.get('guide_scope')or curve.get('input_status')or'No final delivered-geometry curve report supplied.'
    if v.get('curve_file'):curve_summary='Current curve record: '+v['curve_file']+'. '+curve_summary
    settings='Standard export: 0.01 mm absolute / 5 degrees; selective curved details: 0.005 mm / 2 degrees; relative deviation off.'
    vals={'release_status':v.get('release_status','Digital release evidence pending final input').rstrip('.'), 'count_summary':ctx['count_summary'],
          'parameter_count':str(ctx['parameter_count']),'native_sha':ctx['native_sha'],'font_disclosure':font_disclosure,
          'edit_summary':edit_summary,'curve_summary':curve_summary,'export_settings_summary':v.get('tessellation_summary',settings),
          'verification_notes':' '.join(v.get('notes',[]))or'Final verification input has not yet been supplied; no candidate result is presented as a release PASS.'}
    return re.sub(r'\{\{([^}]+)\}\}',lambda m:vals.get(m.group(1),'UNRESOLVED TOKEN '+m.group(1)),text)


def prepare_image(path,root,qa):
    p=root/path
    if not p.exists():return None
    if p.suffix.lower()=='.svg':
        q=qa/(p.stem+'.png')
        if not q.exists()or q.stat().st_mtime<p.stat().st_mtime:
            cmd=['inkscape',str(p),'--export-type=png','--export-filename='+str(q),'--export-background=#ffffff','--export-background-opacity=1','--export-dpi=220']
            r=subprocess.run(cmd,capture_output=True,text=True)
            (qa/(p.stem+'_render.log')).write_text(r.stdout+r.stderr)
            if r.returncode or not q.exists():return None
        return q
    return p


def build_pdf(ctx,source,path,qa):
    font,disclosure=fonts();body=font['Regular'];bold=font['Bold']
    styles={
      'body':ParagraphStyle('body',fontName=body,fontSize=9.6,leading=12.1,textColor=INK,spaceAfter=6.5,allowWidows=0,allowOrphans=0),
      'sub':ParagraphStyle('sub',fontName=bold,fontSize=12.3,leading=15,textColor=BLUE,spaceBefore=7,spaceAfter=6,keepWithNext=True),
      'title':ParagraphStyle('title',fontName=bold,fontSize=20,leading=24,textColor=BLUE,spaceAfter=12,keepWithNext=True),
      'cover':ParagraphStyle('cover',fontName=bold,fontSize=32,leading=36,textColor=BLUE,spaceAfter=11),
      'subtitle':ParagraphStyle('subtitle',fontName=body,fontSize=16,leading=20,textColor=INK,spaceAfter=16),
      'caption':ParagraphStyle('caption',fontName=body,fontSize=8.2,leading=10.4,textColor=MUTED,spaceAfter=8),
      'table':ParagraphStyle('table',fontName=body,fontSize=8.5,leading=10.5,textColor=INK),
      'th':ParagraphStyle('th',fontName=bold,fontSize=8.5,leading=10.5,textColor=WHITE),
      'note':ParagraphStyle('note',fontName=body,fontSize=9.1,leading=11.5,textColor=INK,borderColor=RED,borderWidth=1.4,borderPadding=6,spaceBefore=6,spaceAfter=9),
      'reference':ParagraphStyle('reference',fontName=body,fontSize=8.05,leading=10.1,textColor=INK,spaceAfter=7,splitLongWords=1),
    }
    tables=dynamic_tables(ctx);story=[];fig_count=0;rendered_images=[];missing_images=[];text_blocks=[]
    def para(text,style='body'):
        t=replace_tokens(text,ctx,disclosure);text_blocks.append(t);return Paragraph(html.escape(t).replace('\n','<br/>'),styles[style])
    def picture(block,width=WIDTH):
        nonlocal fig_count
        image_path=prepare_image(block['path'],ctx['root'],qa)
        if not image_path:
            missing_images.append(block['path']);return []
        im=Image(str(image_path));ratio=min(width/im.imageWidth,block.get('height_mm',68)*mm/im.imageHeight)
        im.drawWidth=im.imageWidth*ratio;im.drawHeight=im.imageHeight*ratio;im.hAlign='CENTER'
        fig_count+=1;rendered_images.append(block['path'])
        return [im,Spacer(1,3),para('Figure '+str(fig_count)+'. '+block['caption'],'caption')]
    for page_index,page in enumerate(source['pages']):
        if page_index:story.append(PageBreak())
        if page.get('cover'):
            story.extend([Arrow(),Spacer(1,11*mm)])
            h=para(page['title'],'cover');h.is_section=True;story.append(h);story.append(para(page['subtitle'],'subtitle'))
        else:
            h=para(f'{page_index:02d}  '+page['title'],'title');h.is_section=True;story.append(h)
        for block in page['blocks']:
            k=block['kind']
            if k=='paragraph':story.append(para(block['text']))
            elif k=='subhead':story.append(para(block['text'],'sub'))
            elif k=='note':story.append(para(block['text'],'note'))
            elif k=='table':
                d=tables[block['name']];widths=[WIDTH*x for x in d['widths']]if d.get('widths')else None
                rows=[[Paragraph(html.escape(str(x)),styles['th'])for x in d['headers']]]
                rows.extend([[Paragraph(html.escape(str(x)),styles['table'])for x in row]for row in d['rows']])
                t=Table(rows,colWidths=widths,repeatRows=1,hAlign='LEFT')
                t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),BLUE),('VALIGN',(0,0),(-1,-1),'TOP'),('ROWBACKGROUNDS',(0,1),(-1,-1),[WHITE,GREY]),('LEFTPADDING',(0,0),(-1,-1),5),('RIGHTPADDING',(0,0),(-1,-1),5),('TOPPADDING',(0,0),(-1,-1),5),('BOTTOMPADDING',(0,0),(-1,-1),5),('LINEBELOW',(0,-1),(-1,-1),.4,colors.HexColor('#c3cccf'))]))
                story.extend([t,Spacer(1,8)])
            elif k=='image':
                things=picture(block)
                if not things and page.get('cover'):
                    things=picture(dict(path='artwork/BR_OBA_R01_SideL_placement_1to1.svg',height_mm=70,caption='Dated livery placement reconstruction; final assembled view will be inserted when available.'))
                story.extend(things)
            elif k=='image_pair':
                cols=[]
                for p,c in zip(block['paths'],block['captions']):cols.append(picture(dict(path=p,caption=c,height_mm=block['height_mm']),WIDTH/2-5))
                if any(cols):
                    t=Table([cols],colWidths=[WIDTH/2,WIDTH/2]);t.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),0),('RIGHTPADDING',(0,0),(-1,-1),4)]));story.append(t)
            elif k=='curve_diagram':story.extend([CurvePlot(ctx['curve'],body),Spacer(1,7)])
            elif k=='references':
                refs={r['id']:r for r in source['references']}
                for ident in block['ids']:
                    r=refs[ident];t=f'<b>[{r["id"]}] {html.escape(r["title"])}</b>. {html.escape(r["note"])}<br/><link href="{html.escape(r["url"],quote=True)}" color="#004667">{html.escape(r["url"])}</link>'
                    story.append(Paragraph(t,styles['reference']))
    doc=GuideDoc(path,font,len(source['pages']));doc.build(story)
    reader=PdfReader(path);extracted='\n'.join(p.extract_text()or''for p in reader.pages)
    content_inventory={'source_pages':len(source['pages']),'rendered_pages':len(reader.pages),'source_paragraph_blocks':sum(b['kind']in['paragraph','note']for p in source['pages']for b in p['blocks']),
                       'source_subheads':sum(b['kind']=='subhead'for p in source['pages']for b in p['blocks']),'source_tables':sum(b['kind']=='table'for p in source['pages']for b in p['blocks']),
                       'figures_rendered':fig_count,'reference_entries':len(source['references']),'pdf_words':len(extracted.split()),'pdf_links':sum(len(p.get('/Annots',[]))for p in reader.pages),
                       'rendered_images':rendered_images,'missing_images':missing_images,'fonts':disclosure,'native_sha256':ctx['native_sha'],'pdf_sha256':sha(path),
                       'unresolved_tokens':re.findall(r'UNRESOLVED TOKEN[^.]+',extracted),'page_count_status':'PASS'if len(reader.pages)==len(source['pages'])else'FAIL',
                       'content_integrity':'No source prose is intentionally deleted. Dynamic values and tables are regenerated from current records; missing images are listed explicitly. Final page-by-page visual review required.'}
    (qa/'guide_build_record.json').write_text(json.dumps(content_inventory,indent=2)+'\n')
    (qa/'guide_text.txt').write_text(extracted)
    return content_inventory


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--root',type=Path,default=ROOT);ap.add_argument('--source',type=Path);ap.add_argument('--refresh-source',action='store_true');ap.add_argument('--render',action='store_true');args=ap.parse_args()
    root=args.root.resolve();(root/'reports').mkdir(exist_ok=True);qa=root.parent/'work/guide_qa';qa.mkdir(parents=True,exist_ok=True)
    source_path=args.source or root/'reports/guide_source.json'
    if args.refresh_source or not source_path.exists():source_path.write_text(json.dumps(default_source(),indent=2)+'\n')
    source=load(source_path);ctx=context(root);write_records(ctx)
    out=root/'BR_OBA_R01_Construction_and_Verification.pdf';record=build_pdf(ctx,source,out,qa)
    if args.render:
        subprocess.run(['pdftoppm','-r','110','-png',str(out),str(qa/'page')],check=True)
    print(json.dumps(record,indent=2))
    if record['page_count_status']!='PASS':raise SystemExit('Unexpected pagination: repair content/spacing without reducing table type size.')


if __name__=='__main__':main()
