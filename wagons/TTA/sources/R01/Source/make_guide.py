#!/usr/bin/env python3
"""Build the eight-page TTA guide from the final model evidence and renders.

Run with the primary Python runtime (ReportLab and Pillow required):
    python3 source/make_guide.py --final

This script does not rebuild, alter or validate CAD. It reports the evidence
already supplied beside the model. Copyrighted prototype images are not used.
"""
from pathlib import Path
import argparse
import hashlib
import json
import re
from xml.sax.saxutils import escape

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image,
    PageBreak, KeepTogether,
)

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / 'evidence'
GUIDE = ROOT / 'guide'
GUIDE.mkdir(exist_ok=True)
NAVY = colors.HexColor('#18364a')
RED = colors.HexColor('#b53a32')
INK = colors.HexColor('#233642')
GREY = colors.HexColor('#5b6c75')
PALE = colors.HexColor('#edf2f4')
LINE = colors.HexColor('#ccd7dc')
WHITE = colors.white
FONT_DIR = Path('/usr/share/fonts/truetype/dejavu')
for face, filename in [('Guide', 'DejaVuSans.ttf'), ('GuideBold', 'DejaVuSans-Bold.ttf'),
                       ('GuideMono', 'DejaVuSansMono.ttf')]:
    pdfmetrics.registerFont(TTFont(face, str(FONT_DIR / filename)))
pdfmetrics.registerFontFamily('Guide', normal='Guide', bold='GuideBold', italic='Guide', boldItalic='GuideBold')

S = {
    'body': ParagraphStyle('Body', fontName='Guide', fontSize=9.0, leading=12.4,
                           textColor=INK, spaceAfter=6),
    'small': ParagraphStyle('Small', fontName='Guide', fontSize=7.7, leading=10.4,
                            textColor=GREY, spaceAfter=4),
    'caption': ParagraphStyle('Caption', fontName='Guide', fontSize=7.5, leading=10.1,
                              textColor=GREY, spaceAfter=6),
    'h1': ParagraphStyle('H1', fontName='GuideBold', fontSize=21, leading=25,
                         textColor=NAVY, spaceAfter=9),
    'h2': ParagraphStyle('H2', fontName='GuideBold', fontSize=11.1, leading=14,
                         textColor=NAVY, spaceBefore=7, spaceAfter=5),
    'title': ParagraphStyle('Title', fontName='GuideBold', fontSize=36, leading=40,
                            textColor=NAVY, spaceAfter=9),
    'subtitle': ParagraphStyle('Subtitle', fontName='Guide', fontSize=13, leading=18,
                               textColor=INK, spaceAfter=9),
    'kicker': ParagraphStyle('Kicker', fontName='GuideBold', fontSize=8.5, leading=12,
                             textColor=RED, spaceAfter=9),
    'cell': ParagraphStyle('Cell', fontName='Guide', fontSize=8.1, leading=10.6,
                           textColor=INK),
    'tinycell': ParagraphStyle('TinyCell', fontName='Guide', fontSize=7.5, leading=9.5,
                               textColor=INK),
    'headcell': ParagraphStyle('HeadCell', fontName='GuideBold', fontSize=8.1,
                               leading=10.5, textColor=WHITE),
    'mono': ParagraphStyle('Mono', fontName='GuideMono', fontSize=7.5, leading=10.3,
                           textColor=INK, spaceAfter=5),
}


def load(name, optional=False):
    path = EVIDENCE / name
    if not path.exists():
        if optional:
            return None
        raise FileNotFoundError(path)
    return json.loads(path.read_text())


def p(text, style='body'):
    return Paragraph(text, S[style])


def para(text, style='body'):
    return p(escape(text), style)


def table(rows, widths, small=False, header=True):
    style = 'tinycell' if small else 'cell'
    data = [[p(escape(str(v)), 'headcell' if header and i == 0 else style)
             for v in row] for i, row in enumerate(rows)]
    t = Table(data, colWidths=[w * mm for w in widths], hAlign='LEFT', repeatRows=1 if header else 0)
    t.spaceAfter = 5
    commands = [
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
        ('TOPPADDING', (0, 0), (-1, -1), 4 if small else 5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4 if small else 5),
        ('LINEBELOW', (0, 0), (-1, -1), 0.35, LINE),
    ]
    if header:
        commands += [('BACKGROUND', (0, 0), (-1, 0), NAVY),
                     ('ROWBACKGROUNDS', (0, 1), (-1, -1), [WHITE, PALE])]
    else:
        commands += [('ROWBACKGROUNDS', (0, 0), (-1, -1), [PALE, WHITE])]
    t.setStyle(TableStyle(commands))
    return t


def figure(filename, max_width_mm=180, max_height_mm=120):
    path = ROOT / 'images' / filename
    if not path.exists():
        raise FileNotFoundError('Final render missing: ' + str(path))
    w, h = PILImage.open(path).size
    factor = min(max_width_mm * mm / w, max_height_mm * mm / h)
    return Image(str(path), width=w * factor, height=h * factor, hAlign='CENTER')


def section(number, title):
    return [para(f'BR 3D MODELS / TTA R01 / {number:02d}', 'kicker'), para(title, 'h1')]


def source_note(text):
    return para(text, 'caption')


def footer(canvas, doc):
    canvas.saveState()
    canvas.setStrokeColor(LINE)
    canvas.setLineWidth(0.5)
    canvas.line(15 * mm, 13 * mm, 195 * mm, 13 * mm)
    canvas.setFont('Guide', 7)
    canvas.setFillColor(GREY)
    canvas.drawString(15 * mm, 9 * mm, 'TTA TT077A / CAIB 55503 / R01 / OO 1:76.2')
    canvas.drawRightString(195 * mm, 9 * mm, f'{doc.page} / 8')
    canvas.restoreState()


def verdict(value):
    if value is True or value == 'PASS':
        return 'PASS'
    if value is False or value == 'FAIL':
        return 'FAIL'
    return str(value if value is not None else 'NOT RECORDED')


def verification_rows(manifest):
    """Read final reports only; missing reports are never treated as a pass."""
    native = load('native_verification.json')
    dim = load('dimensions_and_walls.json')
    mesh = load('mesh_verification.json', optional=True)
    mesh_file = 'mesh_verification.json'
    if mesh is None:
        mesh = load('stl_verification.json', optional=True)
        mesh_file = 'stl_verification.json'
    step = load('step_verification.json', optional=True)
    step_file = 'step_verification.json'
    if step is None:
        step = native.get('step_exports')
        step_file = 'native_verification.json'
    mesh_export = load('mesh_export.json')
    three = load('3mf_validation.json')
    consumer = load('3mf_consumer_import.json', optional=True)
    clearance = load('assembly_interferences.json', optional=True)
    judgement = load('assembly_contact_acceptance.json', optional=True)
    display = load('saved_display_settings.json', optional=True)
    components = native.get('components', [])
    tests = native.get('edit_tests', [])
    rows = [['Check', 'Result and scope', 'Evidence file']]
    ok = sum(x.get('pass') is True for x in components)
    rows.append(['Native solids', f'{ok}/{len(components)} valid single solids. Overall native report: {verdict(native.get("pass"))}.', 'native_verification.json'])
    rows.append(['Save, close, reopen', verdict(native.get('save_close_reopen', {}).get('pass')) + '; geometry and error states checked.', 'native_verification.json'])
    passed = sum(x.get('pass') is True for x in tests)
    rows.append(['Ordinary recompute', f'{passed}/{len(tests)} edits passed; geometry and links checked, then restored.', 'native_verification.json'])
    rows.append(['Shared definitions', verdict(native.get('links', {}).get('pass')) + '; A_ and E_ App::Links share source components.', 'native_verification.json'])
    dd = dim.get('dimensions', [])
    rows.append(['Dimensions', f'{sum(x.get("status") == "PASS" for x in dd)}/{len(dd)} checks passed at 0.001 mm CAD tolerance. Inferred inputs remain inferred.', 'dimensions_and_walls.json'])
    wall = dim.get('wall_samples', {})
    minimum = wall.get('head_sampled_minimum_mm')
    mintext = f'{minimum:.3f} mm' if isinstance(minimum, (int, float)) else 'not recorded'
    rows.append(['Wall samples', f'{len(wall.get("barrel", []))} barrel sections; {len(wall.get("head", []))} head rays. Head sampled minimum {mintext}; no global proof.', 'dimensions_and_walls.json'])
    closed = sum(x.get('closed') is True for x in mesh_export)
    if mesh is not None:
        mesh_parts = mesh.get('components', [])
        mesh_passed = sum(x.get('pass') is True for x in mesh_parts)
        triangles = sum(x.get('triangles', 0) for x in mesh_parts)
        worst = max([abs(x.get('volume_error_percent', 0)) for x in mesh_parts] or [0])
        mesh_result = f'{mesh_passed}/{len(mesh_parts)} topology and volume checks passed; {triangles:,} triangles. Worst volume difference {worst:.3f}%.'
    else:
        mesh_result = f'{closed}/{len(mesh_export)} exports closed on FreeCAD readback; no separate topology report.'
    rows.append(['STL export/readback', mesh_result, mesh_file if mesh is not None else 'mesh_export.json'])
    if step:
        rows.append(['STEP reimport', verdict(step.get('pass', step.get('status'))) + '; neutral solids reimported and checked.', step_file])
    rows.append(['3MF packages', f'{sum(x.get("status") == "PASS" for x in three)}/{len(three)} structure/index checks passed. Geometry only.', '3mf_validation.json'])
    if consumer:
        if isinstance(consumer, list):
            passed = sum(x.get('status') == 'PASS' for x in consumer)
            pieces = sum(x.get('physical_instance_count', 0) for x in consumer)
            result = f'{passed}/{len(consumer)} FreeCAD reader imports passed; {pieces} pieces including the coupon.'
        else:
            result = verdict(consumer.get('status', consumer.get('pass'))) + '; consumer import is separate from production slicing.'
        rows.append(['3MF consumer import', result, '3mf_consumer_import.json'])
    else:
        rows.append(['3MF consumer import', 'NOT RUN / no final consumer report supplied.', '3mf_validation.json'])
    if judgement:
        js = judgement.get('status', judgement.get('pass', judgement.get('accepted', 'See report')))
        penetration = judgement.get('maximum_normal_depth_mm')
        detail = f'; static ramp seat accepted at {penetration:.5f} mm depth. Other functional overlaps cleared.' if isinstance(penetration, (float, int)) else '; see the contact review.'
        rows.append(['Assembly contacts', verdict(js) + detail, 'assembly_contact_acceptance.json'])
    elif clearance:
        rows.append(['Assembly contacts', 'Measured; see the contact report and release notes. Positive common volume alone does not identify an assembly fault.', 'assembly_interferences.json'])
    else:
        rows.append(['Assembly contacts', 'Final engineering contact review not recorded.', 'Not supplied'])
    if display:
        rows.append(['Saved display', verdict(display.get('status')) + '; 17 definitions at 0.01% / 2°. Assembly visible; XML checked.', 'saved_display_settings.json'])
    return rows, native, dim


def write_readme(manifest, native=None):
    entries = manifest['components']
    lines = [
        'BR 3D MODELS - TTA TT077A R01',
        'CAIB 55503, Frodingham, 6 April 1991. OO 1:76.2. All CAD and export units are millimetres.',
        'Issue date: 24 November 2026.',
        '',
        'START HERE',
        '1. Read guide/TTA_TT077A_R01_Guide.pdf for evidence, assembly, manufacturing choices and remaining checks.',
        '2. Open CAD/TTA_TT077A_R01.FCStd in FreeCAD. The model was built and digitally checked with FreeCAD 1.0.0.',
        '3. Use STL/ for individual print geometry. 3MF/ contains geometry layouts with quantities, not supported or sliced jobs.',
        '4. STEP/ contains neutral solid exports. They do not preserve the native FreeCAD construction history.',
        '',
        'CONTENTS AND COUNTS',
        '17 component definitions: 16 assembly-part definitions and one fit coupon.',
        '25 printed assembly pieces: 21 visible resin pieces and four FDM bearing carriers.',
        'One extra FDM fit coupon. Two bought metal wheelsets appear as reference geometry and are not printable running wheels.',
        '',
        'PRINT QUANTITIES',
    ]
    for item in entries:
        process = 'FDM' if item['role'] == 'fdm' else 'RESIN'
        qualifier = ' (coupon; outside assembly)' if item['source_name'] == 'FitCoupon' else ''
        lines.append(f"{item['source_name']}.stl: {item['quantity']} x {process}{qualifier}")
    lines += [
        '',
        'EDITING',
        'Open the Parameters spreadsheet. Edit its B-column cells as bare millimetre numbers (for example 1.1, not 1.1 mm).',
        'Use ordinary FreeCAD recompute after an edit. The saved file uses native Part/Sketcher features and expressions; it needs no custom Python proxy.',
        'The documented ranges are local study ranges, not a guarantee that arbitrary combinations will work or print.',
        'The Scale cell records the OO job scale; it is not a tested global rescaling control.',
        'The Assembled group holds A_ App::Links and Exploded holds E_ App::Links to the same component definitions.',
        'Show one view group at a time; keep Construction and Components hidden during normal viewing.',
        'ExplodeGap (B40) changes only the exploded spacing. Restore to 20 for the supplied presentation.',
        '',
        'PROCESS STARTING POINT',
        'Visible parts: Form Studio 1 / Alpha Model Resin V1 / 50 micrometre layers. Actual installed resin is unconfirmed.',
        'Functional carriers: Bambu X1C / unfilled PLA / 0.4 mm nozzle / 0.12-0.16 mm layers, subject to measured trial fits.',
        'End-cap locating clearance: 0.15 mm RADIAL, or 0.30 mm on diameter.',
        'Carrier peg clearance: 0.20 mm RADIAL, or 0.40 mm on diameter. Cradle radial glue allowance: 0.18 mm.',
        'TankWall: 1.00 mm. HeadWall: 1.15 mm nominal approximation, not a constant normal offset.',
        'The barrel has open ends. Clean and cure internal surfaces before fitting the end caps.',
        'Orient and support all resin parts in the actual slicer. Check cups, islands, fragile fittings and support access.',
        '',
        'COUPON AND HARDWARE',
        'Coupon peg holes, from left to right: 0.10 / 0.15 / 0.20 / 0.25 mm radial clearance against the 2.00 mm carrier peg.',
        'Coupon bearing pocket diameters: 1.90 / 2.00 / 2.10 / 2.20 mm at default settings; pockets are blind, 2.00 mm deep.',
        'Measure the actual brass bearings and wheelsets. The model assumes nominal 12.5 mm metal wheels and a 26 mm pinpoint axle.',
        'An FDM coupon does not establish a fit in the resin frame: test the mating resin socket as well, after the intended wash and cure.',
        'Couplings and ballast remain user-selected hardware; no working NEM coupling or sprung suspension is certified.',
        '',
        'EVIDENCE AND LIMITS',
        'The TT077A Issue 2 diagram fixes wheelbase, headstock length, buffer dimensions, wheel diameter and overall width.',
        'Tank diameter, shell length, centre height, head shape and solebar width are documented inferences.',
        'Only one prototype side/oblique photograph was visually accessible. Opposite-side, end and top photographic checks remain incomplete.',
        'Six model views and detail renders aid inspection; they do not replace missing prototype photographs.',
        'No production slicing, physical print, fit, handling or running test has been performed.',
        'No full triangle self-intersection proof or measurement of actual maximum mesh-to-CAD error has been performed.',
        'FreeCAD interactive OpenGL/opening-view inspection was unavailable; the native file was checked through recompute and saved-file reopening.',
        'Use the final reports in evidence/ for exact digital checks and their scope.',
        '',
        'TESSELLATION',
        'Display: Deviation 0.01 percent; AngularDeflection 2 degrees.',
        'Export: absolute linear deflection 0.005 mm; angular deflection 2 degrees; Relative=False.',
        'Display deviation is a relative display setting. It is not the export chord tolerance.',
        '',
        'PROTOTYPE SOURCES',
        'BR TT077A Issue 2: http://www.barrowmoremrg.co.uk/BRBDocuments/Book300Part3Dugdale01_Issue.pdf (PDF page 397).',
        'CAIB 55503 photograph: https://www.flickr.com/photos/60854097@N06/48697722573/ (Pats Trains UK / PWS collection).',
        'Paul Bartlett catalogue: https://paulbartlett.zenfolio.com/standardtta (TT077A/B family and fitting identification).',
        '',
        'PROVENANCE',
        'Supplied reference: Maridunian_Models, TT/3mm 45T TTA Tank Wagon, Cults design 2124289.',
        'The uploaded archive contained four STL files and no native CAD, drawing, instructions or licence file.',
        'The supplied meshes informed comparison only. Their originals and copyrighted prototype images are not redistributed here.',
        'Native construction and verification standard: BR 3D Modelling Reference Pack R01; railway OO profile.',
        '',
        'REBUILDING',
        'source/build_tta.py rebuilds this R01 model and overwrites the package CAD/STEP/STL exports. Work in a copy.',
        'The build script records its FreeCAD module paths and off-screen invocation. Adapt installation paths to your computer.',
        'source/make_3mf.py rebuilds geometry layouts. source/make_guide.py --final rebuilds this guide from final evidence and renders.',
        'Ordinary model editing does not require running these build scripts.',
    ]
    (GUIDE / 'README.txt').write_text('\n'.join(lines) + '\n')


def build_final():
    manifest = load('components.json')
    params = {x['name']: x for x in load('parameters.json')}
    rows, native, dim = verification_rows(manifest)
    model_hash = hashlib.sha256((ROOT / 'CAD/TTA_TT077A_R01.FCStd').read_bytes()).hexdigest()
    if native.get('model_sha256') != model_hash:
        raise RuntimeError('Native verification does not match the final CAD hash.')
    if dim.get('native_sha256') != model_hash:
        raise RuntimeError('Dimension/wall evidence does not match the final CAD hash.')
    if len(manifest['components']) != 17 or len(manifest['occurrences']) != 25:
        raise RuntimeError('Component/occurrence counts changed; review guide text.')
    write_readme(manifest, native)
    story = []

    # 1 / Cover
    story += [para('BR 3D MODELS / CONSTRUCTION AND VERIFICATION RECORD', 'kicker'),
              para('TTA / TT077A', 'title'),
              p('CAIB 55503<br/>Frodingham, 6 April 1991', 'subtitle'),
              para('R01  |  OO 1:76.2  |  24 November 2026', 'small'),
              figure('TTA_R01_Hero.png', 180, 112),
              source_note('Render of the delivered native geometry. Grey tank and red frame refer to the photographed condition; decals and weathering are not reproduced.'),
              table([['Length over buffers', 'Wheelbase', 'Tank outside diameter'],
                     ['119.948 mm', '65.617 mm', '35.433 mm - inferred']], [60, 60, 60]),
              Spacer(1, 10),
              para('Model and manufacturing scope', 'h2'),
              para('Seventeen native component definitions form 25 printed assembly pieces, with one extra fit coupon. Visible parts use resin; four hidden bearing carriers use FDM. Two bought metal wheelsets appear as reference geometry.'),
              para('The file follows the BR 3D Modelling Reference Pack R01 railway profile. Prototype dimensions, photographic inference and deliberate manufacturing allowances are recorded separately.'),
              para('Digital checks accompany the model. Production slicing, printed fit, handling and running trials remain open. The proposed resin profile is Form Studio 1 with Alpha Model Resin V1 at 50 µm; the actual installed resin has not been confirmed.'),
              source_note('Start with CAD/TTA_TT077A_R01.FCStd. Read pages 4-7 before manufacturing. The guide does not certify a supported or sliced print job.'), PageBreak()]

    # 2 / Geometry
    story += section(2, 'Prototype geometry and decisions')
    story += [para('BR diagram TT077A Issue 2 identifies Standard Railway Wagon Co Ltd, batch 55500-55509 and a 1976 build date [1]. CAIB 55503 supplies the photographic condition [2]. Bartlett’s gallery describes 1977 [3]; this guide uses the BR diagram date.'),
              para('Dimensioned BR data', 'h2')]
    dims = [('Length over buffer faces', 9140), ('Length over headstocks', 7900),
            ('Wheelbase', 5000), ('Overall width envelope', 2716),
            ('Wheel diameter', 952), ('Buffer centre height above rail', 1060),
            ('Buffer centres / head diameter', '1730 / 406'), ('Buffer projection', 620),
            ('Journal centres', 2000)]
    exact_rows = [['Dimension', 'Prototype, mm', 'OO, mm']]
    for label, value in dims:
        oo = f'{value / 76.2:.3f}' if isinstance(value, (int, float)) else '22.703 / 5.328'
        exact_rows.append([label, str(value), oo])
    story.append(table(exact_rows, [91, 43, 46], small=True))
    story += [para('Inferred geometry', 'h2'),
              table([['Control', 'Prototype estimate, mm', 'OO value, mm'],
                     ['Tank diameter', '2700 ±50', '35.433'],
                     ['Shell crown-to-crown length', '7600 ±150', '99.738'],
                     ['Tank centre above rail', '2400 ±60', '31.496'],
                     ['Curved head depth', '510 ±150', '6.693'],
                     ['Outside frame width', '2440 ±50', '32.021']], [80, 57, 43], small=True),
              para('The 7,680 mm upper dimension spans the tank/access envelope. The shell uses 7,600 mm. The 2,716 mm overall width is separate from the narrower frame. Head depth follows the photograph: the diagram’s seam-to-crown distance does not describe the curved part of the head.'),
              para('Photo tracing used the 5,000 mm wheelbase across 393 pixels in the 1200 × 800 original. Frame tilt and unequal apparent head depths reveal perspective, so a single image scale cannot fix every feature. The diagram end view checks proportions; stated uncertainty covers tangent choice and perspective.', 'small'),
              para('Changes from the supplied 3 mm mesh', 'h2'),
              para('A uniform 4/3 enlargement would leave an axlebox spacing of 60.040 mm, against the required 65.617 mm. Its approximately 33.333 mm tank diameter also falls below the adopted 35.433 mm estimate. The new underframe therefore uses TTA dimensions; an OCA frame is not reused.'),
              para('All four supplied STLs [4] contain nonmanifold edges and degenerate triangles. Their access and suspension observations informed reconstruction; the native model does not depend on imported faceted solids.', 'small'),
              source_note('Evidence: reference_trace.json; source_mesh_audit.json; source_audit.txt; parameters.json. BR source: Book300Part3Dugdale01_Issue.pdf, page 397.'), PageBreak()]

    # 3 / Visual review
    story += section(3, 'Defining features and view review')
    story += [figure('TTA_R01_Orthographic_Review.png', 145, 148),
              source_note('Six views of the delivered model. These views inspect the CAD; they are not additional prototype photographs.'),
              table([['Feature', 'Evidence and limit'],
                     ['Tank and heads', 'Smooth barrel and shallow heads follow the accessible side/oblique photograph; exact dishing remains inferred.'],
                     ['Openings and divisions', 'No body doors or glazing. Access manlid and smaller roof fittings are represented; shell seams and cradle fasteners use inferred relief. No unsupported ribs added.'],
                     ['Access and roof', 'Ladders occupy A end only. Near-side access is photographed; far-side ladder and exact lid details remain inferred.'],
                     ['Cradle and suspension', 'Long low fastener lips and Gloucester pedestal family are supported. Fine hanger, leaf and fastener dimensions are inferred.'],
                     ['Brake and discharge gear', 'Central underside equipment is visible. Opposite-side controls and complete pipe routing remain open.'],
                     ['Asymmetry', 'The plain B end has no duplicate ladders. Handed levers and an offset walkway remain separate definitions.']],
                    [38, 142], small=True),
              source_note('One prototype side/oblique photo was visually accessible. End-face, roof and opposite-side photographic acceptance is incomplete. See reference_trace.json and the source list on page 8.'), PageBreak()]

    # 4 / Manufacturing
    story += section(4, 'Manufacturing choices')
    story += [table([['Parts', 'Proposed process'],
                     ['Visible body, frame and fittings', 'Form Studio 1; Alpha Model Resin V1; 50 µm layers. Resin actually installed is unconfirmed.'],
                     ['Four bearing carriers and coupon', 'Bambu X1C; unfilled PLA; 0.4 mm nozzle; 0.12-0.16 mm layers as a trial starting point.']], [58, 122]),
              para('All allowances below are engineering choices for this model. They are not manufacturer minimum dimensions or measured printing tolerances.', 'small'),
              table([['Allowance', 'Model value', 'Purpose'],
                     ['Barrel wall', '1.00 mm', 'Added inward to retain the outside contour.'],
                     ['Head wall control', '1.15 mm', 'Approximate ellipsoidal offset; sampled normal thickness varies.'],
                     ['End-cap locating clearance', '0.15 mm radial', '0.30 mm on diameter, before material calibration.'],
                     ['Carrier peg clearance', '0.20 mm radial', '0.40 mm on diameter; resin socket/FDM peg pairing.'],
                     ['Cradle glue allowance', '0.18 mm radial', 'Tank-to-cradle separation.'],
                     ['Walkway / rung / stile', '0.45 / 0.45 / 0.55 mm', 'Thicknesses enlarged for handling.'],
                     ['Fastener / seam relief', '0.32 mm / 0.07 mm', 'Fine representations; pitch and relief are inferred.']], [66, 46, 68], small=True),
              para('Prepare the resin parts', 'h2'),
              para('The barrel has open ends and separate caps so internal surfaces remain accessible for washing and curing. Assess a 20-35° barrel tilt in the actual slicer; place supports on concealed joint faces or the underside where practical. Check every cup, island, unsupported fitting and support-removal route in layer preview.'),
              para('Print and cure a trial fit before closing the tank. Long thin resin ladders may need local adjustment or metal replacements after handling tests. The supplied STL orientation and 3MF layout are storage arrangements, not approved production orientations.'),
              para('Coupon and bought hardware', 'h2'),
              para('Coupon peg clearances run left to right: 0.10, 0.15, 0.20 and 0.25 mm radial. The other row contains 1.90, 2.00, 2.10 and 2.20 mm diameter blind bearing pockets at the default settings. Test the resin mating socket too; an FDM-only coupon does not calibrate resin shrinkage.'),
              para('Measure the selected nominal 12.5 mm metal wheelsets, assumed 26 mm pinpoint axles and brass bearings. The 2.00 mm bearing pockets are provisional. Couplings, ballast and running tolerances remain hardware-dependent; the model does not claim working springing or a certified NEM interface.'),
              source_note('Evidence and manufacturer links: manufacturing_references.json. No PreForm job, slicing, printed coupon or physical running test has been completed.'), PageBreak()]

    # 5 / Parts
    story += section(5, 'Parts and linked exploded view')
    story += [figure('TTA_R01_Exploded.png', 166, 98),
              source_note('A and B end caps share one definition. Four buffers and four FDM carriers also share their respective definitions. Bought wheelsets are shown for reference.'),
              table([['STL / STEP stem', 'Qty', 'Process', 'STL / STEP stem', 'Qty', 'Process'],
                     ['Underframe', 1, 'Resin', 'TankBarrel', 1, 'Resin'],
                     ['TankEndCap', 2, 'Resin', 'TankCradle', 1, 'Resin'],
                     ['PedestalSuspension', 2, 'Resin', 'BearingCarrier', 4, 'FDM'],
                     ['AccessLadders', 1, 'Resin', 'RoofWalkway', 1, 'Resin'],
                     ['SingleActionManlid', 1, 'Resin', 'MushroomVent', 1, 'Resin'],
                     ['AuxiliaryRoofCover', 1, 'Resin', 'HydraulicBuffer', 4, 'Resin'],
                     ['BrakeLever_L', 1, 'Resin', 'BrakeLever_R', 1, 'Resin'],
                     ['AirAndDischargeGear', 1, 'Resin', 'BrakeShoeSet', 2, 'Resin'],
                     ['FitCoupon', 1, 'FDM; extra', 'Assembly total', 25, '21 resin + 4 FDM']],
                    [57, 10, 23, 57, 10, 23], small=True),
              para('The coupon is outside the 25-piece assembly. The two pedestal strips and two brake-shoe sets serve both axles. The twin ladders and their bridge form one connected print component at A end.'),
              para('Use the quantity table when importing individual STLs. The 3MF files already contain the intended instance counts: two resin geometry layouts hold 21 pieces, and the FDM layout holds four carriers plus the coupon.'),
              para('Neutral STEP solids support inspection and transfer into other CAD software. The FCStd remains the editable master with construction history and expressions. Display colours are identification aids; they do not imply coloured print materials.'),
              source_note('Evidence: components.json; mesh_export.json; 3mf_validation.json. Axes: X along the vehicle, A ladder end at -X; Y across it; Z above the railhead.'), PageBreak()]

    # 6 / Assembly and editing
    story += section(6, 'Assembly and ordinary editing')
    assembly = [
        ('1. Establish the running base.', 'Trial the bearings and carriers, then fit the two bought wheelsets. Check axle freedom and sideplay before securing the carriers.'),
        ('2. Add the visible underframe.', 'Fit pedestal strips, brake-shoe sets and central equipment around the running base. Check clearances by turning each axle and moving it through its available sideplay.'),
        ('3. Complete the vessel.', 'Wash and cure the barrel interior and caps. Trial the locating spigots, then join the caps without closing uncured resin inside. Seat the vessel in the cradle.'),
        ('4. Add the exposed fittings.', 'Fit buffers, the A-end ladder unit, walkway, manlid and smaller roof fittings. Fit the handed levers in their linked positions. Finish couplings only after checking the chosen hardware.'),
    ]
    for lead, body in assembly:
        story.append(p('<b>' + escape(lead) + '</b> ' + escape(body)))
    story += [para('Edit the master file', 'h2'),
              p('Open the Parameters spreadsheet. Enter bare millimetre numbers in column B, then use ordinary FreeCAD recompute. For example, type <b>1.1</b>, not <b>1.1 mm</b>, in TankWall. The dimensions are already in OO scale. The Scale cell records the job scale; it is not a tested global rescaling control.'),
              table([['Control', 'Cell', 'Default, mm', 'Effect'],
                     ['FrameWidth', 'B5', '32.021', 'Inferred solebar envelope; separate from overall width.'],
                     ['Wheelbase', 'B6', '65.617', 'Axle, carrier and related suspension positions.'],
                     ['TankDiameter / TankLength', 'B12 / B13', '35.433 / 99.738', 'Vessel profile; review cradle and access after changes.'],
                     ['HeadDepth', 'B15', '6.693', 'Shallow head shape; photographic inference.'],
                     ['TankWall / HeadWall', 'B16 / B17', '1.00 / 1.15', 'Internal allowance; head value is approximate.'],
                     ['JointClearance', 'B18', '0.15 radial', 'End-cap spigot clearance.'],
                     ['BearingBore / FdmClearance', 'B27 / B30', '2.00 / 0.20 radial', 'Bearing size and carrier locating fit.'],
                     ['ExplodeGap', 'B40', '20.00', 'Exploded presentation only.']], [62, 26, 36, 56], small=True),
              para('Show either Assembled or Exploded. The A_ and E_ App::Links share the same physical component definitions; do not edit a disconnected copy. Keep Construction and Components hidden for normal viewing. Follow the spreadsheet’s local study ranges and inspect affected neighbours after an edit.'),
              para('Display tessellation is Deviation 0.01% and AngularDeflection 2°. Export tessellation uses 0.005 mm absolute linear deflection and 2° angular deflection, with Relative=False. The display percentage is not an export chord tolerance.', 'small'),
              source_note('The saved master needs no custom Python proxy or build macro for ordinary recompute. source/build_tta.py is a separate reproducible rebuild script and overwrites generated outputs; run it in a copy.'), PageBreak()]

    # 7 / Verification
    story += section(7, 'Verification and remaining checks')
    story += [para('The following results describe the delivered native file and exported geometry. They do not establish physical print quality or prototype certainty. The reference trace retains all inferred inputs.'),
              table(rows, [37, 92, 51], small=True),
              para('Checks not performed', 'h2'),
              para('No production slicer run, support or layer-preview inspection, printed fit coupon, physical print, handling test or running trial has been completed. Actual resin and bought wheelset, bearing and coupling dimensions remain unconfirmed.'),
              para('Interactive FreeCAD OpenGL and the opening view were not inspected because an off-screen graphics context was unavailable. Saved-file reopening and ordinary recompute were checked separately. No full triangle self-intersection proof or actual maximum mesh-to-CAD deviation measurement was run.'),
              para('The 24 barrel sections and six head rays are samples, not a global wall-thickness proof. The six model views do not close the missing opposite-side, end and roof photographic comparisons.'),
              source_note('Final CAD SHA-256: ' + model_hash), PageBreak()]

    # 8 / Sources and files
    story += section(8, 'Sources, files and provenance')
    sources = [
        ('[1] BR TT077A Issue 2', 'Dimensioned general arrangement and equipment specification. PDF page 397; sister TT077B on page 398.',
         'http://www.barrowmoremrg.co.uk/BRBDocuments/Book300Part3Dugdale01_Issue.pdf'),
        ('[2] CAIB 55503 photograph', 'Pats Trains UK / PWS collection, Frodingham, 6 April 1991. The accessible 1200 × 800 px original informed the head profile and visible detail.',
         'https://www.flickr.com/photos/60854097@N06/48697722573/'),
        ('[3] Paul Bartlett: Standard TTA', 'Catalogue identifies TT077A/B, Gloucester pedestal suspension and single-action manhole lids. Image pixels were unavailable; no full photographic review is claimed.',
         'https://paulbartlett.zenfolio.com/standardtta'),
        ('[4] Supplied model provenance', 'Maridunian_Models, TT/3mm 45T TTA Tank Wagon; Cults design 2124289. Four STLs supplied, without a licence file. Original files are not redistributed.',
         'https://cults3d.com/en/3d-model/game/tt-3mm-45t-tta-tank-wagon'),
        ('[5] Form Studio 1 and materials', 'Manufacturer printer and supported-material guidance. Proposed profile: Alpha Model Resin V1, 50 µm. Numerical allowances remain this project’s engineering choices.',
         'https://formlabs.com/3d-printers/form-studio-1/'),
        ('[6] Supported material settings', 'Material compatibility and layer-height reference. More process and Bambu manufacturer links are retained in manufacturing_references.json.',
         'https://formlabs.com/support/Choosing-the-Right-Material/'),
    ]
    for title, text, url in sources:
        story += [p('<b>' + escape(title) + '</b> - ' + escape(text), 'small'),
                  p('<link href="' + escape(url, {'"': '&quot;'}) + '" color="#315d7a">' + escape(url) + '</link>', 'caption')]
    story += [para('Package map', 'h2'),
              table([['Folder', 'Contents'],
                     ['CAD/', 'Native FCStd master; editable parameters and linked assembly views.'],
                     ['STL/ and STEP/', 'Seventeen component exports plus a STEP assembly.'],
                     ['3MF/', 'Two resin layouts and one FDM layout; geometry and quantities only.'],
                     ['images/', 'Own model renders: assembled, exploded, sides, ends, roof and underside.'],
                     ['evidence/', 'Reference trace, parameters, source audit, native, mesh and manufacturing checks.'],
                     ['source/ and guide/', 'Build/export/review scripts; this guide and README.']], [34, 146], small=True),
              para('Construction standard and reuse', 'h2'),
              para('The BR 3D Modelling Reference Pack R01 railway profile governs this build. TTA geometry comes from its own references. Existing OCA underframes do not match this wheelbase and suspension, so this model has a TTA-specific frame. Useful source observations were retained where supported, while fitting allowances and hidden carriers were rebuilt for this manufacturing brief.'),
              para('The package contains no redistributed source STLs or copyrighted prototype photographs/drawings. Sources retain their authorship. The new CAD, export scripts and evidence remain together so later corrections can be traced to a stated dimension or observation.', 'small')]

    pdf_path = GUIDE / 'TTA_TT077A_R01_Guide.pdf'
    # SimpleDocTemplate's frame adds 6 pt of padding on each side.
    # Compensate here so text, 180 mm tables, images and footers share one grid.
    doc = SimpleDocTemplate(str(pdf_path), pagesize=A4, leftMargin=15 * mm - 6,
                            rightMargin=15 * mm - 6, topMargin=14 * mm,
                            bottomMargin=18 * mm, title='TTA TT077A R01 - Construction and verification guide',
                            author='BR 3D Models', subject='CAIB 55503 finescale OO model')
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    report = {'pdf': pdf_path.name, 'native_sha256': model_hash,
              'source_evidence': ['components.json', 'parameters.json', 'reference_trace.json',
                                  'native_verification.json', 'dimensions_and_walls.json',
                                  'stl_verification.json', 'mesh_export.json', '3mf_validation.json',
                                  '3mf_consumer_import.json', 'assembly_contact_acceptance.json',
                                  'saved_display_settings.json', 'manufacturing_references.json'],
              'status': 'Generated; visual inspection still required',
              'copyrighted_source_imagery_embedded': False}
    (EVIDENCE / 'guide_generation.json').write_text(json.dumps(report, indent=2))
    print(pdf_path)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--final', action='store_true', help='Generate only after the final model and renders are frozen.')
    parser.add_argument('--readme-only', action='store_true')
    args = parser.parse_args()
    if args.readme_only:
        write_readme(load('components.json'))
        print(GUIDE / 'README.txt')
    elif args.final:
        build_final()
    else:
        parser.error('Use --final after the final-model signal, or --readme-only.')
