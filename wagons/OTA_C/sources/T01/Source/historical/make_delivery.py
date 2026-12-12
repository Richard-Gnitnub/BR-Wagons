"""Compose exact-CAD review figures and the final model/editing guide.

This makes technical presentation boards from the exported CAD renders. It
does not create, retouch or infer any prototype photograph or model geometry.
"""
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT=Path(__file__).resolve().parent
M=json.loads((ROOT/'build_manifest.json').read_text())
V=json.loads((ROOT/'verification_ota_t01.json').read_text())
if not V.get('PASS'):
    raise RuntimeError('Finish the native verification before creating the release guide.')
BG=(246,244,238);INK=(28,43,52);BLUE=(35,103,123);MUTED=(82,96,103)
FONT='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
BOLD='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'


def font(size,bold=False):return ImageFont.truetype(BOLD if bold else FONT,size)
def label(canvas,xy,text,size=30,colour=INK,bold=False):
    ImageDraw.Draw(canvas).text(xy,text,font=font(size,bold),fill=colour)
def base(size,title,subtitle):
    im=Image.new('RGB',size,BG);d=ImageDraw.Draw(im)
    d.rectangle((0,0,size[0],178),fill=INK)
    label(im,(64,26),title,58,(255,255,255),True)
    label(im,(67,112),subtitle,28,(210,224,228))
    return im
def place(canvas,name,box):
    image=Image.open(ROOT/name).convert('RGBA')
    alpha=image.getchannel('A');bbox=alpha.getbbox()
    if bbox:image=image.crop(bbox)
    x,y,w,h=box
    image.thumbnail((w,h),Image.Resampling.LANCZOS)
    canvas.paste(image,(int(x+(w-image.width)/2),int(y+(h-image.height)/2)),image)

im=base((2100,1430),'OTA 112380  /  T01','OCA conversion · BR diagram OT001C · Thames Board configuration · OO 1:76.2')
place(im,'render_assembled.png',(55,205,1990,1000))
label(im,(68,1240),'18 separate stakes',34,BLUE,True)
label(im,(760,1240),'16 strap winches',34,BLUE,True)
label(im,(1450,1240),'39 print components',34,BLUE,True)
label(im,(68,1310),'Exact CAD render. Colours are illustrative; photo-estimated detail remains editable.',26,MUTED)
label(im,(68,1356),'Native FreeCAD · STEP · individual STL · geometry-only 3MF',26,MUTED)
im.save(ROOT/'OTA_112380_T01_Preview.png')

im=base((2100,1640),'OTA 112380  /  COMPONENTS','Linked exploded arrangement · same native component definitions as the assembled model')
place(im,'render_exploded.png',(55,205,1990,1250))
label(im,(68,1490),'Lift-out floor  ·  separate stakes  ·  socket and winch rails  ·  complete ends',28,BLUE,True)
label(im,(68,1545),'Running gear stays assembled in this view. Explosion offsets are presentation controls.',26,MUTED)
im.save(ROOT/'OTA_112380_T01_Exploded_Preview.png')

im=base((2100,1670),'OTA 112380  /  DETAIL','Original drawing dimensions govern the envelope; photographs guide the visible fittings')
label(im,(65,205),'Extended end and hydraulic buffers',28,BLUE,True)
place(im,'render_end.png',(50,255,720,1170))
label(im,(850,205),'Braced sockets and strap winches',28,BLUE,True)
place(im,'render_socket_detail.png',(830,250,1210,650))
label(im,(850,950),'Observed-side handbrake',28,BLUE,True)
place(im,'render_handbrake.png',(850,995,1160,490))
label(im,(65,1505),'Socket height 3.8 mm and gusset run 3.0 mm are photographic estimates.',27,MUTED)
label(im,(65,1555),'Buffers and screw couplings are static display parts. Printing and running remain untested.',25,MUTED)
im.save(ROOT/'OTA_112380_T01_Detail.png')

passed_dims=len(V['dimensions']['checks'])
native_count=V['native_construction']['sketch_count']
fully=V['native_construction']['fully_constrained_sketches']
mesh=json.loads((ROOT/'mesh_checks_ota_t01.json').read_text())
triangles=sum(x['triangles'] for x in M['stl_exports'])
readme=f'''BR 3D MODELS — OTA 112380 T01
Native OCA-to-OTA conversion, OO 1:76.2
24 November 2026

THE MODEL

This is a separate OTA derivative of the accepted OCA T05. It represents the
nine-position OT001C timber-wagon arrangement, using OTA112380 in Thames Board
blue at Taynuilt on30August1987 as the principal photographic reference. An
empty view of the same wagon at Mossend on20February2012 reveals the sockets,
winches and inner end face. The later wagon has missing stakes and weathering;
this model uses the full diagram arrangement and does not claim that the loaded
1987 view independently exposes every far-side stake.

The OCA files remain unchanged. The derivative carries forward the native
frame architecture, fixed/rocking axle carriers and suspension. It removes
the six drop doors, four door posts and obsolete folded hinge cleats. New
native features supply extended ends, eighteen removable stakes, eighteen
braced sockets, sixteen strap winches, a notched timber floor, four hydraulic
buffer exteriors, two static screw couplings and one observed-side handbrake.

OPEN FIRST

OTA_112380_T01.FCStd is the editable master and opens assembled.
OTA_112380_T01_Exploded.FCStd opens the linked exploded arrangement. It contains
the same complete feature definitions, so it does not require another file.
Treat the assembled file as the master for subsequent edits; the exploded file
is a separate self-contained snapshot and does not synchronise after you edit
the other file. Within each document, its exploded links follow the source
parts through ordinary recompute.

OTA_112380_T01_Preview.png shows the assembled geometry.
OTA_112380_T01_Detail.png shows the end, socket/winch and handbrake detail.
OTA_112380_T01_Exploded_Preview.png identifies the component divisions.
The raw orthographic, interior and detail renders are also included.
These are renders of the actual exported CAD meshes, with illustrative colours.
No extra geometry, livery lettering, weathering or timber load was added for
the pictures.

The STL folder holds39 individual physical components in initial fabrication
orientations, translated toZ=0. OTA_112380_T01_Parts.3mf contains the same39
meshes as separate objects on one geometry-only layout. It contains no printer,
filament, process or support profile. OTA_112380_T01.step contains all39 resolved
solid components in assembled coordinates; it is an exchange model, not the
native feature history. Bought wheels and fixing envelopes are excluded from
the physical-part exports.

DRAWING DATUMS

Coordinates: X along wagon; Y across; Z above rail top. Origin is the wagon
centre on the rail plane. EndA is negativeX, endB positiveX. Left is negativeY.
The reference photograph's near end is assigned negativeX as a convention;
the physical prototype A/B identity has not been established.

Dimension                         Prototype mm       Model mm
Wheelbase                              6320           82.93963
Length over headstocks                10450          137.13911
Length over buffers                   11490          150.78740
Inside length between ends            10438          136.98163
Maximum end height above rail          3658           48.00525
Width over end body                    2435           31.95538
Flat top width of end                  1524           20.00000
Overall width                          2621           34.39633
Finished floor height                  1288           16.90289
Buffer centre height                   1060           13.91076
Buffer centre spacing                  1714           22.49344
Buffer head diameter                    457            5.99738

Stake X stations in prototype millimetres:
-4550, -3550, -1850, -850, 0, 850, 1850, 3550, 4550.
Both sides follow this exact dimension chain. The16 winches use the diagram's
adjacent-to-socket pattern; their300mm offsets are traced estimates.

The original OCA sheet reads1298mm floor height, whereas OT001A/B/C read1288mm.
Both readings were visually checked; the reason for the10mm difference is
unknown. This separate OTA uses1288mm, lowering its inherited deck datum by
0.131234mm in OO. It is not a claim that the conversion physically lowered the
floor. Use the matched OTA parts together rather than mixing frame/end revisions.

Neither2435mm over the end nor2621mm overall is a dimensioned timber-floor width.
The model retains the OCA floor-width basis and adds local recesses around the
new sockets. The inherited2570mm headstock width remains a separate datum.

EVIDENCE AND ESTIMATES

The original BR OT001C Issue1, Lot4014 diagram explicitly identifies OC001A as
the donor. It controls the dimensions above, nine stake stations and16 winches.
It is a general arrangement, not a fabrication drawing of every steel section.

The dated photographs support the retained lower OCA end joint, angled upper
extension, two outer intermediate uprights, plain inner end face, parallel-sided
stakes, triangular socket cheeks, thin longitudinal winches and visible handbrake.
The final socket height3.8mm and gusset run3.0mm follow a registered photographic
comparison; each remains uncertain by roughly0.5mm at model scale. Shoulder
height3000mm and stake-top height3150mm are estimates, distinct from the labelled
3658mm end height. Stake sections, framing depth, winch sizes, hydraulic housing
profile and static coupling details also remain inferred/model-adapted.

No acquired photograph provides a reliable elevated empty-deck survey. Plank
direction/pitch remain provisional, carried from the supplied OCA model. No
unverified EXTE bolster system has been transplanted from OT001B. The absence
of extra modelled bolster beams is not proof that112380 never carried any.

Only the observed negative-Y handbrake detail is included. Its guide position
is estimated at+400 +/-200 prototype mm using the nine stake stations. A simple
open guide slot replaces unresolved perforations. Hidden air/disc brake gear,
pipe routing and an undocumented opposite-side arrangement remain unfinished.

NATIVE EDITING

Open Parameters and change the yellow input cells, then recompute. Green cells
derive from them. Some grey legacy mechanism controls are retained for context;
the notes identify inactive aliases. Ordinary edits require no builder, mesh
replacement or custom Python geometry proxy. The graph has{native_count} sketches,
of which{fully} report fully constrained in the delivered document.

Useful current controls:
PrototypeOTAEndTop =3658mm: raises the new end top independently of the retained
OCA joint. A change to3734.2mm was tested and raised the ends by exactly1mm in OO.
OTAEndWallThickness =0.6mm: native end skin. A0.7mm trial was tested and restored.
PrototypeOTAEndShoulder =3000mm and PrototypeOTAStakeTop =3150mm: photo estimates.
OTAStakeWidth/Depth =1.2/0.9mm: model rectangular stake section.
OTASocketHeight =3.8mm; OTAGussetRun =3.0mm: final photographic proportion controls.
OTAStakeSocketClearance =0.10mm: TOTAL pocket allowance, not per-side clearance.
FloorSocketClearance =0.10mm: PER-FACE floor-to-socket recess allowance.
FloorPlankPitch =3mm and FloorGrooveDepth =0.12mm: provisional timber detail.
PrototypeOTAHandbrakeGuideX: photographic position control, if changing the detail.

The tested end height/thickness changes propagated into the exploded links and
restored successfully before a clean reopen. This proves those representative
edits, not every possible parameter combination or another scale. Keep1:76.2
for this release; substantial section/scale changes need another geometry review.

ASSEMBLY AND MANUFACTURE

The starting application profile is the OG fine-detail railway profile: X1C,
0.2mm nozzle and0.08mm layers. Material remains unspecified. No slicer or physical
print was available for this build; orientations and small features require
checking with the chosen material/process. The files are a verified CAD study,
not a print-qualified kit or a certified running mechanism.

1. Assemble the inherited fixed/rocking mechanism and removable sideframes using
   the established OCA/T05 interfaces. The bearing settings were not redesigned
   or retested. Bought wheelsets and fasteners in the native view are schematic
   reference envelopes; do not print them from the assembly.
2. Fit the two OTA ends; each includes its headstock once. Their local deck and
   end-fitting reliefs are model assembly provisions.
3. Fit the two blue side-furniture rails and the floor's18 socket recesses.
   Keep the timber floor removable to preserve access to the existing fixings.
4. Fit the18 separate stakes in their sockets. The0.10mm total clearance is a
   model trial value, not a tested bearing or sliding fit.
5. Fit four buffers using their0.8mm locating pegs in1.0mm pilots. This is a
   nominal0.2mm diametral allowance; the buffers are rigid display exteriors.
6. The two screw couplings glue to the central end pads. They are static detail
   and do not provide a working train-coupling interface.
7. Fit OTAHandbrakeObservedLeft at its assembly coordinates. Its small tab meets
   the outer solebar flange; the guide and hanging link are static connected detail.

Default socket walls are0.30mm in X and Y. Winch guide side strips, top bridge
and plate depth are0.20mm. These are specific inspected features, not a global
minimum-wall certificate. Named cores fill the inaccessible upper end-channel
interiors while preserving their visible faces and lower open toes.

VALIDATION OF THIS RELEASE

PASS —39 native final components, each one valid solid.
PASS —{passed_dims} checks of actual drawing datums/feature positions.
PASS —new-body/final-part interference checks and changed deck/screw interfaces.
PASS —representative native height/thickness edits, restoration and reopen.
PASS —native assembled/exploded link geometry and saved view properties.
PASS —STEP reimport contains all39 solids with matching volumes.
PASS —39 actual STLs: closed, connected, consistently oriented; no degenerate
       or duplicate triangles; dimensions and counts match their records.
PASS —actual geometry-only3MF contents match the individual STL geometry.
NOT RUN —slicer import/layer preview, physical printing, fitting and running.
NOT RUN —independent maximum surface-error measurement and global wall analysis.

FreeCAD1.0.0 was used. Display:0.01% deviation and5degrees. Export meshes:
0.01mm absolute linear deflection,5degrees angular deflection, Relative=False.
Fresh native triangulation was used. The39 printed meshes contain{triangles:,}
triangles in total. Requested mesher deflections are targets, not independently
measured error bounds or printer-accuracy claims.

The offscreen native GUI saved its colours, visibility and opening cameras;
those properties were checked in the saved files. OpenGL screen rendering was
unavailable in that environment. Visual review used exact exported geometry
rendered in Blender4.3.2, not a claimed screenshot of the native GUI.

See verification_ota_t01.json, mesh_checks_ota_t01.json and3mf_checks_ota_t01.json
for scope, tolerances, measurements and limitations. Source scripts are included.

REBUILD

Use a Python interpreter with FreeCAD, Part, Sketcher and MeshPart available:
  /usr/bin/python3 build_ota_t01.py
  QT_QPA_PLATFORM=offscreen /usr/bin/python3 finish_freecad_views.py
  /usr/bin/python3 verify_ota_t01.py
  python3 check_stl_ota_t01.py
  python3 check_3mf_ota_t01.py

The first exporter dropped direct App::Link stakes from STEP. The delivered
exporter resolves each source Shape in a temporary exchange-only document;
those copies are never used as the native master. The complete saved FCStd
retains its real feature tree and shared linked stake definition.

PRIMARY SOURCES AND PROVENANCE

Original BR diagram OT001C, physicalpage25:
http://www.barrowmoremrg.co.uk/BRBDocuments/Book320Part03Dugdale01_Issue.pdf
Original diagrams courtesy of Chris Dugdale; original copyright BRB Residuary Ltd.

Adrian Nicholls,112380 atTaynuilt,30August1987:
https://www.flickr.com/photos/36034969@N08/6916231300
Andy Jupe/Gingespotting,112380 atMossend,20February2012:
https://gingespotting.smugmug.com/Wagons/O-TOPS-Code/OTA/i-sczbTC8
Photographer's dated survey:
https://gingespotting.wordpress.com/2012/02/22/rusty-timber/
Supporting sister112286:
https://gingespotting.smugmug.com/Wagons/O-TOPS-Code/OTA/i-J7vgjFJ

The reference_audit folder records exact source roles, conflicting datums,
photographic estimates, baseline preservation and limited verification results.
Full third-party photographs and the complete BR diagram book are not bundled.
The inherited OCA frame/suspension includes source-led geometry from the supplied
PJD1974 OCA model, whose supplied Cults README specifies private use. This pack
does not assert an open redistribution licence for those inherited shapes.
'''
# Keep prose readable when numerical source labels adjoin words in source notes.
import re
readme=re.sub(r'(?<=[a-zA-Z])(?=\d)', ' ', readme)
readme=re.sub(r'(?<=\d)(?=[a-zA-Z])', ' ', readme)
# Restore code identifiers, filenames and URLs verbatim; their original tokens
# must never be altered by typographic spacing.
original_lines=readme.splitlines()
# The prose is deliberately explicit; script/code/URL lines use a protected copy.
raw=locals()['readme']
for name in ['T01','T05','T04','OT001C','OT001A/B/C','OC001A','OT001B','X1C','3MF','PJD1974']:
    spaced=re.sub(r'(?<=[a-zA-Z])(?=\d)', ' ',name)
    spaced=re.sub(r'(?<=\d)(?=[a-zA-Z])',' ',spaced)
    readme=readme.replace(spaced,name)
# Restore the exact file/module and web tokens from the explicit release set.
for token in [p.name for p in ROOT.iterdir()] + [
    'http://www.barrowmoremrg.co.uk/BRBDocuments/Book320Part03Dugdale01_Issue.pdf',
    'https://www.flickr.com/photos/36034969@N08/6916231300',
    'https://gingespotting.smugmug.com/Wagons/O-TOPS-Code/OTA/i-sczbTC8',
    'https://gingespotting.wordpress.com/2012/02/22/rusty-timber/',
    'https://gingespotting.smugmug.com/Wagons/O-TOPS-Code/OTA/i-J7vgjFJ']:
    spaced=re.sub(r'(?<=[a-zA-Z])(?=\d)',' ',token)
    spaced=re.sub(r'(?<=\d)(?=[a-zA-Z])',' ',spaced)
    readme=readme.replace(spaced,token)
readme=readme.replace('/usr/bin/python 3','/usr/bin/python3').replace('python 3','python3')
readme=readme.replace('atTaynuilt','at Taynuilt').replace('atMossend','at Mossend')
for a,b in [('BR 3 D MODELS','BR 3D MODELS'),('.3 mf','.3mf'),('toZ=0','to Z = 0'),('EndA','End A'),('endB','end B'),('negativeX','negative X'),('positiveX','positive X'),('negativeY','negative Y'),('physicalpage','physical page')]:
    readme=readme.replace(a,b)
readme += '\nBuild-time dependencies: FreeCAD Python modules; NumPy for mesh checks; Pillow for review boards; Blender for exact-CAD renders. Ordinary FCStd editing needs only FreeCAD.\n'
(ROOT/'OTA_112380_T01_Readme.txt').write_text(readme)
(ROOT/'README.txt').write_text(readme)
print('REVIEW FIGURES AND GUIDE COMPLETE')
