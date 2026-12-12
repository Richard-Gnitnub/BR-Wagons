#!/usr/bin/env python3
"""Build the six-page R02 evidence and fine-detail supplement.

Python 3 dependencies: reportlab, Pillow, pypdf. Installed Nimbus Sans Type 1
fonts are embedded; font files are not distributed. Source photographs remain
unchanged. Inputs supply actual CAD/export/slicer results; this script does not
create validation claims. Run with --draft until release evidence is complete.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import io
import json
import re
from pathlib import Path
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

from PIL import Image as PILImage
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.platypus import Paragraph, Table, TableStyle
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / 'guide'
REF = ROOT / 'reference/r02'
PW, PH = A4
LEFT = 45.0
WIDTH = PW - 2 * LEFT
BLUE = '#005A7C'
RED = '#E33F24'
INK = '#17212A'
GREY = '#E9EDF0'
MID = '#52606B'
LINE = '#CBD2D7'

for weight in ('Regular', 'Bold', 'Italic'):
    afm = Path('/usr/share/fonts/type1/urw-base35') / f'NimbusSans-{weight}.afm'
    pfb = Path('/usr/share/fonts/X11/Type1') / f'NimbusSans-{weight}.pfb'
    if not afm.is_file() or not pfb.is_file():
        raise RuntimeError('Install the URW base35 Nimbus Sans Type 1 fonts before reproducing the guide.')
    face = pdfmetrics.EmbeddedType1Face(str(afm), str(pfb))
    pdfmetrics.registerTypeFace(face)
    pdfmetrics.registerFont(pdfmetrics.Font(f'BR-{weight}', face.name, 'WinAnsiEncoding'))
pdfmetrics.registerFontFamily('BR-Regular', normal='BR-Regular', bold='BR-Bold', italic='BR-Italic')

ST = {
    'body': ParagraphStyle('body', fontName='BR-Regular', fontSize=9.7, leading=12.3, textColor=colors.HexColor(INK)),
    'small': ParagraphStyle('small', fontName='BR-Regular', fontSize=8.4, leading=10.5, textColor=colors.HexColor(INK)),
    'caption': ParagraphStyle('caption', fontName='BR-Italic', fontSize=8.0, leading=10.1, textColor=colors.HexColor(MID)),
    'table': ParagraphStyle('table', fontName='BR-Regular', fontSize=8.5, leading=10.5, textColor=colors.HexColor(INK)),
    'head': ParagraphStyle('head', fontName='BR-Bold', fontSize=8.5, leading=10.5, textColor=colors.white),
    'sub': ParagraphStyle('sub', fontName='BR-Bold', fontSize=12, leading=14, textColor=colors.HexColor(BLUE)),
}


def plain(value):
    return str(value).replace('\u2011', '-').replace('\u2013', '-').replace('\u2014', '-').replace('≈', 'approx. ').replace('−', '-').replace('±', '+/-').replace('×', 'x')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def initial_inputs():
    return {
        'release_ready': False,
        'revision': 'VGA R02',
        'freecad_version': '1.0.0; OCCT 7.8.1',
        'assembly_parts': 22,
        'fit_coupons': 7,
        'metal_reference_parts': 8,
        'triangle_summary': 'PENDING - final export manifest',
        'mesh_settings': '0.01 mm absolute / 5 degrees; final component exceptions PENDING',
        'assets': {
            'assembled': 'previews/assembled_overview.png',
            'ribs': 'previews/detail_ribs.png',
            'end': 'previews/detail_end_framing.png',
            'suspension': 'previews/detail_suspension.png',
            'before_ribs': 'previews/baseline_detail_ribs.png',
            'before_end': 'previews/baseline_detail_end_framing.png',
            'before_suspension': 'previews/baseline_detail_suspension.png',
            'coupon': 'previews/detail_rib_runner_coupon.png',
            'slicer_coupon': 'validation/slicing/Fit_Rib_Runner_Detail/layer_previews.png',
        },
        'validation': [
            {'check': 'Native solids and recompute', 'status': 'PENDING', 'detail': 'Full R02 assembly checks are in progress.', 'evidence_files': []},
            {'check': 'Parameter edits and restore', 'status': 'PENDING', 'detail': 'Meaningful R02 geometry and detail mutations are in progress.', 'evidence_files': []},
            {'check': 'Envelope and interfaces', 'status': 'PENDING', 'detail': 'Compare retained datums and interfaces against R01.', 'evidence_files': []},
            {'check': 'Controlled export and reimport', 'status': 'PENDING', 'detail': 'Final STL, STEP and 3MF round-trip evidence is in progress.', 'evidence_files': []},
            {'check': 'Actual slicing', 'status': 'PENDING', 'detail': 'Diagnostic 0.2 mm nozzle / 0.08 mm layer slices are in progress.', 'evidence_files': []},
            {'check': 'Save, reopen and display', 'status': 'PENDING', 'detail': 'Final saved native document and display settings await release review.', 'evidence_files': []},
            {'check': 'Physical print, fit and running', 'status': 'NOT RUN', 'detail': 'No physical X1C print, fit trial or running trial has been completed.', 'evidence_files': []},
        ],
        'limitations': 'Bambu Studio qualification, bought-part measurements, printed fits and running remain outstanding. Photo section depths, hidden pneumatic detail and the opposite-side brake arrangement remain inferred.',
    }


def validate(data, draft):
    if draft:
        return
    if not data.get('release_ready'):
        raise ValueError('Final mode requires release_ready=true after reviewing actual evidence.')
    if re.search(r'\b(?:WAIT|PENDING)\b', json.dumps(data)):
        raise ValueError('Final input contains pending claims. Use honest PARTIAL/NOT RUN results where appropriate.')
    for key in ('assembled', 'ribs', 'end', 'suspension', 'before_ribs', 'before_end', 'before_suspension', 'coupon', 'slicer_coupon'):
        if not (ROOT / data['assets'][key]).is_file():
            raise ValueError('Missing final image: ' + key)
    for item in data['validation']:
        if item['status'] == 'PASS':
            paths = item.get('evidence_files', [])
            if not paths or not all((ROOT / p).is_file() for p in paths):
                raise ValueError('PASS needs existing evidence files: ' + item['check'])


class Guide:
    def __init__(self, path, data, draft):
        self.c = canvas.Canvas(str(path), pagesize=A4, pageCompression=1)
        self.c.setTitle('VGA R02 - Fine detail development and validation')
        self.c.setAuthor('BR 3d Models')
        self.data = data
        self.draft = draft
        self.page = 0
        self.items = []
        self.sources = set()

    def record(self, kind, text, box):
        self.items.append({'page': self.page, 'kind': kind, 'text': plain(text), 'box_pt': [round(x, 2) for x in box]})

    def text(self, text, x, top, width, style='body'):
        p = Paragraph(plain(text), ST[style])
        _, h = p.wrap(width, 1000)
        if top-h < 43:
            raise ValueError(f'Page {self.page} text crosses footer: {text[:80]}')
        p.drawOn(self.c, x, top-h)
        self.record('paragraph', re.sub('<[^>]+>', '', text), [x, top-h, width, h])
        return top-h

    def title(self, text, top=762):
        self.c.setFillColor(colors.HexColor(BLUE))
        self.c.setFont('BR-Bold', 21)
        self.c.drawString(LEFT, top, text)
        self.record('heading', text, [LEFT, top-3, WIDTH, 27])
        return top-22

    def table(self, headers, rows, widths, x, top):
        cells = [[Paragraph(escape(plain(v)), ST['head']) for v in headers]]
        cells += [[Paragraph(escape(plain(v)), ST['table']) for v in row] for row in rows]
        t = Table(cells, colWidths=widths, repeatRows=1)
        t.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor(BLUE)),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor(GREY)]),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 6), ('RIGHTPADDING', (0, 0), (-1, -1), 6),
            ('TOPPADDING', (0, 0), (-1, -1), 5), ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
            ('LINEBELOW', (0, -1), (-1, -1), .4, colors.HexColor(LINE)),
        ]))
        w, h = t.wrap(sum(widths), 1000)
        if top-h < 43:
            raise ValueError(f'Page {self.page} table crosses footer: {headers}')
        t.drawOn(self.c, x, top-h)
        self.record('table', json.dumps([headers]+rows), [x, top-h, w, h])
        return top-h

    def image(self, path, x, top, width, height, label='', crop=None):
        p = ROOT / path if path else None
        if p is None or not p.is_file():
            if not self.draft:
                raise ValueError('Final figure missing: ' + str(path))
            self.c.setFillColor(colors.HexColor(GREY)); self.c.rect(x, top-height, width, height, stroke=0, fill=1)
            self.c.setFont('BR-Regular', 10); self.c.setFillColor(colors.HexColor(MID))
            self.c.drawCentredString(x+width/2, top-height/2, 'Awaiting ' + label)
            self.record('placeholder', label, [x, top-height, width, height])
            return top-height
        im = PILImage.open(p)
        if crop:
            im = im.crop(crop)
        if im.mode in ('RGBA', 'LA'):
            bg = PILImage.new('RGB', im.size, 'white'); bg.paste(im, mask=im.getchannel('A')); im = bg
        else:
            im = im.convert('RGB')
        scale = min(width/im.width, height/im.height)
        iw, ih = im.width*scale, im.height*scale
        if str(p.relative_to(ROOT)).startswith('previews/'):
            # Compact the report's rendered illustrations only. Delivered PNGs,
            # calibrated traces and slicer line plots remain unchanged/lossless.
            encoded = io.BytesIO()
            im.save(encoded, format='JPEG', quality=95, subsampling=0, optimize=True)
            encoded.seek(0)
            reader = ImageReader(encoded)
        else:
            reader = ImageReader(im)
        self.c.drawImage(reader, x+(width-iw)/2, top-ih, width=iw, height=ih)
        self.sources.add(str(p.relative_to(ROOT)))
        self.record('figure', label or path, [x+(width-iw)/2, top-ih, iw, ih])
        return top-height

    def arrow(self, x, top, width=53):
        """Import the actual supplied SVG path, preserving its viewBox ratio."""
        root = ET.parse(REF / 'BR_Flame_Red_logo.svg').getroot()
        element = next(e for e in root.iter() if e.tag.endswith('path'))
        tokens = re.findall(r'[a-zA-Z]|[-+]?(?:\d*\.\d+|\d+)(?:e[-+]?\d+)?', element.attrib['d'])
        v = [float(n) for n in root.attrib['viewBox'].split()]
        c = self.c; c.saveState(); scale = width/v[2]
        c.translate(x, top); c.scale(scale, -scale); c.translate(-v[0], -v[1]-247)
        p = c.beginPath(); px = py = 0.; i = 0; cmd = None
        while i < len(tokens):
            if tokens[i].isalpha():
                cmd = tokens[i]; i += 1
            if cmd == 'z':
                p.close(); continue
            if cmd in ('m', 'l'):
                px += float(tokens[i]); py += float(tokens[i+1]); i += 2
                p.moveTo(px, py) if cmd == 'm' else p.lineTo(px, py)
                if cmd == 'm': cmd = 'l'
            elif cmd == 'h':
                px += float(tokens[i]); i += 1; p.lineTo(px, py)
            elif cmd == 'v':
                py += float(tokens[i]); i += 1; p.lineTo(px, py)
            else:
                raise ValueError('SVG command outside verified logo subset: ' + str(cmd))
        c.setFillColor(colors.HexColor(element.attrib['fill'])); c.drawPath(p, fill=1, stroke=0); c.restoreState()

    def begin(self, section):
        if self.page: self.c.showPage()
        self.page += 1
        c = self.c
        c.setStrokeColor(colors.HexColor(BLUE)); c.setLineWidth(1.3); c.line(LEFT, 795, PW-LEFT, 795)
        c.setFillColor(colors.HexColor(MID)); c.setFont('BR-Bold', 8)
        c.drawString(LEFT, 803, 'BR 3d Models  /  VGA R02  /  OO 1:76.2')
        if self.draft:
            c.setFillColor(colors.HexColor(RED)); c.drawRightString(PW-LEFT, 803, 'DRAFT - validation pending')
        c.setFont('BR-Regular', 7.5); c.setFillColor(colors.HexColor(MID))
        c.drawString(LEFT, 28, section + '  |  Dimensions in millimetres unless stated')
        c.drawRightString(PW-LEFT, 28, str(self.page))
        c.bookmarkPage(f'page_{self.page}'); c.addOutlineEntry(section, f'page_{self.page}', 0)

    def pair(self, before, after, top, height, label, before_crop=None, after_crop=None):
        gap = 15; w = (WIDTH-gap)/2
        self.text('<b>R01 exported mesh</b>', LEFT, top, w, 'small')
        self.text('<b>R02 exported mesh</b>', LEFT+w+gap, top, w, 'small')
        self.image(before, LEFT, top-17, w, height, 'R01 '+label, before_crop)
        self.image(after, LEFT+w+gap, top-17, w, height, 'R02 '+label, after_crop)
        return top-17-height

    def save(self, path):
        self.c.save()
        reader = PdfReader(path)
        text = '\n'.join(p.extract_text() or '' for p in reader.pages)
        manifest = {
            'guide_file': str(path.relative_to(ROOT)), 'guide_sha256': sha(path), 'draft': self.draft,
            'page_count': len(reader.pages), 'word_count': len(text.split()),
            'paragraph_count': sum(x['kind']=='paragraph' for x in self.items),
            'heading_count': sum(x['kind']=='heading' for x in self.items),
            'table_count': sum(x['kind']=='table' for x in self.items),
            'figure_count': sum(x['kind']=='figure' for x in self.items),
            'missing_figure_count': sum(x['kind']=='placeholder' for x in self.items),
            'fonts': ['Nimbus Sans Regular', 'Nimbus Sans Bold', 'Nimbus Sans Italic'],
            'font_note': 'Installed URW Nimbus Sans Type 1 font programmes embedded. Rail Alphabet is not installed and is not claimed.',
            'identity_mode': 'British Rail Corporate Modern Image',
            'working_colours': {'Rail Blue': BLUE, 'Flame Red accent': RED, 'Rail Grey': GREY, 'ink': INK},
            'colour_note': 'Document working RGB values, not physical paint matches. The imported logo retains its original SVG colour.',
            'logo': {'file': 'reference/r02/BR_Flame_Red_logo.svg', 'sha256': sha(REF/'BR_Flame_Red_logo.svg'),
                     'source': 'https://commons.wikimedia.org/wiki/File:British_Rail_-_Flame_Red_logo.svg',
                     'creator': 'Tobyclifton, redrawn from British Rail Corporate Identity Manual; SVG cleanup VulcanSphere',
                     'licence': 'Commons public-domain UK Government attribution; trade-mark status retained in source record.'},
            'figure_inputs': sorted(self.sources), 'layout_inventory': self.items,
            'figure_encoding': 'Inspection-render previews use JPEG quality 95 in the PDF only. Delivered PNG sources are unchanged; source traces and slicer plots are embedded losslessly.',
            'content_integrity': 'New R02 supplement. R01 report and original references preserved. Explicit evidence classes and unresolved detail retained in prose and dimension CSV.',
            'visual_review': 'Awaiting page-by-page review of this exact PDF hash.',
        }
        (GUIDE/'R02_guide_inventory.json').write_text(json.dumps(manifest, indent=2)+'\n')
        (GUIDE/'VGA_R02_Detail_Development_Guide.txt').write_text(text)
        return manifest


def build(data, output, draft):
    validate(data, draft)
    g = Guide(output, data, draft)
    assets = data['assets']
    def baseline(key, fallback):
        chosen = assets.get(key)
        return chosen if chosen and (ROOT/chosen).is_file() else fallback

    g.begin('Scope and tracing method')
    g.arrow(LEFT, 770, 48)
    g.c.setFillColor(colors.HexColor(BLUE)); g.c.setFont('BR-Bold', 30)
    g.c.drawString(LEFT+65, 751, 'VGA finer detail')
    g.text('R02 detail development and validation', LEFT, 716, WIDTH, 'sub')
    y = g.text('Unnumbered production VGA, diagram VG001C, with closed sliding panels and clasp brakes. '
               'R02 develops the accepted native R01 construction from the original model and scaled prototype evidence. '
               'The late-1980s presentation remains a modelling choice; the photographs do not establish a specific vehicle in that period.', LEFT, 693, WIDTH)
    g.image(assets.get('assembled'), LEFT, y-12, WIDTH, 193, 'R02 assembled wagon')
    g.text('Figure 1. Flat-shaded Blender inspection render from R02 exported meshes. Wheelsets and metal wire fittings are reference parts; colours distinguish components.', LEFT, y-209, WIDTH, 'caption')
    y = g.text('A measured starting point', LEFT, 405, WIDTH, 'sub')
    g.image('reference/r02/210550_side_trace.png', LEFT, y-10, WIDTH, 181, 'Calibrated 210550 side trace')
    y = g.text('Figure 2. VGA 210550, Hugh Llewelyn, Didcot, 1 May 2010, CC BY-SA 2.0 [2]. Cyan marks trace ribs; yellow marks the centre-edge bands; pink marks the visible lower rail lines.', LEFT, 195, WIDTH, 'caption')
    y = g.text('The two axle centres span 2,323 source pixels. The stated 9,000 mm wheelbase gives 118.110 mm in OO and 19.668 pixels per OO mm. '
               'An affine shear levels the axle line. Perspective, lens distortion and differences in depth remain, so photo estimates do not replace dimensioned BR datums [1].', LEFT, y-9, WIDTH)
    g.table(['Evidence labels used throughout', 'Meaning'], [
        ['D / R / P', 'D: explicitly dimensioned; R: drawing-raster estimate; P: photograph-scaled estimate.'],
        ['I / F', 'I: inferred or unresolved geometry; F: deliberate adjustment for printing or assembly.'],
    ], [145, WIDTH-145], LEFT, y-10)

    g.begin('Panel surfaces and fine fittings')
    y = g.title('01  Sliding panels')
    y = g.text('The broad, straight panel skins and native circular shoulder bends are retained. New detail follows the same shared profile and panel split, so seals continue over the shoulders and the four panels remain independent editable parts.', LEFT, y, WIDTH)
    bottom = g.pair(baseline('before_ribs', 'baseline/R01/previews/detail_ribs.png'), assets.get('ribs'), y-12, 163, 'panel ribs')
    y = g.text('Figure 3. Matched flat-shaded mesh renders of the native R01 and R02 solids. Compare section depth and fastener relief; these are not FreeCAD viewport captures.', LEFT, bottom-6, WIDTH, 'caption')
    y = g.table(['Feature', 'Original / R01 / R02 decision', 'Class'], [
        ['Rib face and pitch', 'Original mesh face 1.196. R01 face 0.72. Photo estimate 0.71-0.92 supports retaining 0.72 and five ribs per half.', 'P'],
        ['Paired fasteners', '15 rows per rib. Photo pitch approx. 1.58 +/-0.12; R02 fitted pitch 1.662. Weathered repetition is inferred. Heads: diameter 0.30, relief 0.12.', 'P / I / F'],
        ['Centre joint', '0.90-wide edge treatments and a 0.24 lip follow the curved panel. The 0.25 panel gap and 0.20 seal-to-roof clearance are separate manufacturing controls.', 'P / I / F'],
        ['Lower rail relief', 'Two 0.24-high edges at 0.32 centres leave a 0.08 groove, with local stops on the retained panel rail. These relief sizes do not measure the shadowed lower photographic bands.', 'I / F'],
    ], [89, WIDTH-130, 41], LEFT, y-11)
    g.image('reference/VGA_210550_Hugh_Llewelyn.jpg', LEFT, y-15, 64, 152, 'Upper fastener source crop', (390, 1207, 447, 1353))
    g.text('<b>What the crop establishes.</b> The clear upper pairs support two columns of small fixings. Marks farther down the weathered strip are less distinct. The 0.10-0.20 photo-scaled head diameter is enlarged to 0.30 for FDM; it is not a surveyed prototype bolt size.', LEFT+82, y-15, WIDTH-82)
    g.text('<b>Controls.</b> BodyDetails.FastenerDiameter, FastenerRelief, FastenerEndInset, CentreSealWidth, SealBeadWidth, RunnerFaceHeight and RunnerStep drive their features. FastenerRowPitch follows panel height. SealRoofClearance stops the raised seal/bead 0.20 clear of the roof eave lip. The rib face sits behind the head relief to preserve maximum width.', LEFT+82, y-88, WIDTH-82)
    g.text('Figure 4. Upper rib fixings, original 210550 pixels [2]. The complete marked trace and uncertainty record are supplied separately.', LEFT, y-174, WIDTH, 'caption')

    g.begin('End framing and wire fittings')
    y = g.title('02  End framing')
    y = g.text('The BR end elevation and the exposed end of 210633 support broad upright faces with a narrower web behind. Four crossmember levels remain; the broad flanges interrupt the visible bars. R01\'s narrow rectangular uprights made the end read as an overly open grille [1, 3].', LEFT, y, WIDTH)
    # Documentary crops retain original aspect ratios. Full annotated originals
    # remain in reference/r02; these tighter crops are report layout only.
    g.image('reference/r02/VG001C_end_trace_compact.png', LEFT, y-10, 245, 253, 'Traced BR end elevation')
    g.image('reference/VGA_210633_Hugh_Llewelyn.jpg', LEFT+265, y-10, 170, 253, '210633 end photograph', (3235, 960, 3520, 1775))
    y = g.text('Figure 5. BR VG001C end trace [1] and oblique detail of 210633 [3]. Drawing axes use separate width and rail-to-crown calibrations. Undimensioned details remain approximate.', LEFT, y-269, WIDTH, 'caption')
    bottom = g.pair(baseline('before_end', 'baseline/R01/previews/detail_end_framing.png'), assets.get('end'), y-10, 148, 'end framing')
    y = g.text('Figure 6. Matched flat-shaded mesh renders. Both native end definitions remain independently editable. The common diagram governs them; a numbered-vehicle asymmetry is not established.', LEFT, bottom-7, WIDTH, 'caption')
    g.table(['R02 control / feature', 'Baseline and evidence'], [
        ['T uprights', '3.4-wide faces at +/-8.0, replacing R01 0.9 at +/-6.7. Outer flange 0.30, narrower web 0.55 and projection 1.05. Face width/stations traced; section depth inferred. [R / I / F]'],
        ['Four cross-channels', 'Levels approx. 18.2 / 23.6 / 30.1 / 37.2 above rail. Return thickness 0.25, projection 0.70; lower face heights 0.72, upper face 1.60. [R / I / F]'],
        ['Cap recess and operating rods', '12 x 3 outline; 0.70-deep blind recess. Photograph does not prove a through-opening. Rod centres approx. +/-12.2. [R / I]'],
    ], [169, WIDTH-169], LEFT, y-10)

    g.begin('Suspension and underframe')
    y = g.title('03  Underframe refinement')
    y = g.text('The original model remains a useful detail reference. R02 retains the bearing seats, module fixings, axle positions and established wheel/coupling datums while refining the visible suspension and brake representations.', LEFT, y, WIDTH)
    bottom = g.pair(baseline('before_suspension', 'baseline/R01/previews/detail_suspension.png'), assets.get('suspension'), y-12, 162, 'suspension')
    y = g.text('Figure 7. Matched flat-shaded mesh renders. R02 has a shorter leaf pack, inclined slotted links and a tapered axlebox front. The cosmetic suspension remains rigid, without compensation or springing.', LEFT, bottom-6, WIDTH, 'caption')
    g.image('reference/VGA_210550_Hugh_Llewelyn.jpg', LEFT, y-10, 250, 123, '210550 suspension source crop', (340, 1720, 930, 2010))
    g.image('reference/VGA_210550_Hugh_Llewelyn.jpg', LEFT+265, y-10, WIDTH-265, 123, '210550 lever source crop', (1550, 1710, 2100, 1960))
    y = g.text('Figure 8. Suspension and visible-side handbrake landmarks on 210550 [2]. The complete trace records each manually selected source pixel; opposite-side operating detail is not established by these crops.', LEFT, y-139, WIDTH, 'caption')
    y = g.table(['Feature', 'Trace / reconstruction', 'Class'], [
        ['Main leaf half-length', 'Approx. 8.5 +/-1.0; reduced from R01 11.6. Leaf shortening and camber remain inferred.', 'P / I'],
        ['Long links', 'Upper pin offsets approx. +/-8.3; lower approx. +/-11.0. Outward inclination follows the photograph; slot/strap sizes suit printing.', 'P / I / F'],
        ['Axlebox and leaf relief', 'Tapered front and U-shaped horn plate. Six cover heads draw on the original mesh; their prototype bolt layout is not photo-resolved. Seams: 0.16 wide, 0.22 deep.', 'I / F'],
        ['Visible-side brake lever', 'Root X -5.3 / Z 5.85; grip X +12.0 / Z 11.70. Root pin unresolved; approx. +/-0.8 Z uncertainty. Keeper X +8.9, height 5.0. Opposite side inferred.', 'P / I'],
        ['Solebars and pneumatics', 'Native channel/I sections, reservoir bands and cylinder flange detail. Existing layout retained; concealed pipe routing is not asserted.', 'I / F'],
    ], [91, WIDTH-132, 41], LEFT, y-10)
    g.text('<b>Controls:</b> UFrame.SpringHalfLength, LinkUpperHalfSpan, LinkLowerHalfSpan, SpringSeamWidth, SpringSeamDepth, CaseNoseLength, HandbrakePivotX/Z, HandbrakeGripX/Z and HandbrakeKeeperX. Bearing geometry stays in Fit. The lever root datum is cosmetic; its pivot-pin centre is not resolved.', LEFT, y-13, WIDTH, 'small')

    g.begin('Editing, printing and assembly')
    y = g.title('04  Editing and assembly')
    y = g.text('Open the saved FCStd in FreeCAD. Select D, Fit, BodyDetails or UFrame in the tree and edit the named property in the Data tab; then recompute. Derived properties are read-only. Assembled and exploded links use the same component definitions. External construction scripts are needed only to build a fresh document.', LEFT, y, WIDTH)
    y = g.table(['Control group', 'Use'], [
        ['D / Fit', 'Prototype envelope, wheelbase and datums; panel split, wall thickness, clearances and bought-part interfaces.'],
        ['BodyDetails', 'Rib fixings, curved joint lips, runners, end T sections, crossmember levels, recess and wire mounting stations.'],
        ['UFrame', 'Cosmetic spring/link proportions, axlebox relief, handbrake layout and underframe sections.'],
        ['AssemblyControls', 'Explode moves display links only. CouplingAngleA/B controls the two drawbar angles. Print geometry uses separate placements.'],
    ], [112, WIDTH-112], LEFT, y-12)
    y = g.text('Metal fittings and access', LEFT, y-17, WIDTH, 'sub')
    y = g.table(['Quantity / part', 'Nominal fitting provision'], [
        ['4 operating rods', '0.50 wire; approximately 23.5 visible straight length between the model\'s rod datums. Cut slightly long, fit and trim.'],
        ['4 grabrails', '0.50 wire; 10.8 mounting-centre height, 1.20 stand-off. Allow bend radius and insertion tails when cutting; 10.8 is not the wire blank length.'],
        ['Mounting bores', 'Fit.WireBore = 0.60; drill/ream the printed holes and trial-fit before painting. MetalDetails holds 8 editable reference parts excluded from printable exports.'],
    ], [112, WIDTH-112], LEFT, y-8)
    y = g.text('Print and assemble', LEFT, y-17, WIDTH, 'sub')
    y = g.table(['Starting orientation', 'Practical reason / check'], [
        ['Panels: longitudinal end down', '5 mm brim; keep support contact off the broad outer panels. Check tiny fasteners and runner edges in layers.'],
        ['Roof: longitudinal end down', '5 mm brim; inspect tall-part stability. A horizontal alternative needs support on the hidden concave underside.'],
        ['Ends: lower headstock edge down', 'Support inward tabs/header. Keep the end framing vertical and clear the wire bores after printing.'],
    ], [155, WIDTH-155], LEFT, y-8)
    y = g.text('Print the new fine-detail resolution coupon, the relevant fit coupons and one suspension module first; inspect the leaf relief and support cleanup. Dry-fit the chassis, ends and roof; install bearings/wheelsets and check free rotation before fixing the panels. Fit ballast and couplings with access preserved. Add wire fittings after the main structure and paint. The retained R01 guide covers the full assembly interfaces.', LEFT, y-12, WIDTH, 'small')
    y = g.text(f'Package: {data["assembly_parts"]} printed assembly parts, {data["fit_coupons"]} coupons and {data["metal_reference_parts"]} metal reference parts. Starting process: X1C, 0.2 mm nozzle, 0.08 mm layers. A successful diagnostic slice is not a physical print result.', LEFT, y-13, WIDTH, 'small')
    g.image(assets.get('coupon'), LEFT, y-12, 170, 82, 'Fine-detail coupon render')
    g.image(assets.get('slicer_coupon'), LEFT+185, y-12, WIDTH-185, 82, 'Fine-detail coupon slice')
    g.text('Figure 9. Fine-detail coupon and diagnostic layer preview. Use the full-resolution evidence files to inspect small features; this strip shows the test piece and the type of layer check.', LEFT, y-100, WIDTH, 'caption')

    g.begin('Validation, limits and sources')
    y = g.title('05  Validation and source record')
    y = g.text('Checks below apply to R02 only. Preserved R01 evidence remains a baseline and does not substitute for validation of changed geometry. FreeCAD ' + escape(data['freecad_version']) + '.', LEFT, y, WIDTH)
    rows = [[x['check'], x['status'], x['detail']] for x in data['validation']]
    y = g.table(['Check', 'Result', 'Recorded scope / limit'], rows, [126, 55, WIDTH-181], LEFT, y-10)
    y = g.text('Surface settings and exports', LEFT, y-16, WIDTH, 'sub')
    y = g.text('<b>Display:</b> View Deviation 0.01% and Angular Deflection 5 degrees. <b>Export:</b> ' + escape(data['mesh_settings']) + '. Relative surface deviation is disabled; export angular values are converted explicitly to radians. These are requested meshing tolerances, not measured actual deviations.<br/><b>Triangle record:</b> ' + escape(data['triangle_summary']), LEFT, y-6, WIDTH, 'small')
    if data.get('slice_detail_summary'):
        y = g.text('<b>Fine-detail slicing.</b> ' + escape(data['slice_detail_summary']), LEFT, y-10, WIDTH, 'small')
    y = g.text('<b>Remaining limits.</b> ' + escape(data['limitations']), LEFT, y-11, WIDTH, 'small')
    y = g.text('Primary sources and reproduction', LEFT, y-17, WIDTH, 'sub')
    refs = [
        '[1] <link href="http://www.barrowmoremrg.co.uk/BRBDocuments/Book320Part04Dugdale01_Issue.pdf" color="'+BLUE+'">BR VG001C Issue 2, Book 320 Part 4, PDF page 58</link>. Stated dimensions govern. Original BRB (Residual) Ltd; scan courtesy Chris Dugdale / Barrowmore MRG. Undimensioned diagram details remain schematic.',
        '[2] <link href="https://www.flickr.com/photos/camperdown/46735691704/in/album-72157704738536361" color="'+BLUE+'">VGA 210550</link> and [3] <link href="https://www.flickr.com/photos/camperdown/33582491198/in/album-72157704738536361" color="'+BLUE+'">VGA 210633</link>, Hugh Llewelyn, Didcot, 1 May 2010. Photographic derivatives retain <link href="https://creativecommons.org/licenses/by-sa/2.0/" color="'+BLUE+'">CC BY-SA 2.0</link>. These photographs establish visible forms, not late-1980s condition.',
        '[4] <link href="https://commons.wikimedia.org/wiki/File:Didcot_-_VGA_210650.JPG" color="'+BLUE+'">VGA 210650</link>, Geof Sheppard, Didcot, 12 April 2015, CC BY-SA 4.0: corroborating shape/suspension inspection. The requested <link href="https://paulbartlett.zenfolio.com/brvga" color="'+BLUE+'">Paul Bartlett VGA/VKA gallery</link> supplied bibliographic context; image access returned 403. No Bartlett image is claimed inspected or reproduced.',
    ]
    for ref in refs:
        y = g.text(ref, LEFT, y-7, WIDTH, 'small')
    y = g.text('guide/r02/detail_trace_dimensions.csv contains 21 source estimates; detail_dimensional_audit.csv records 65 R01/R02 measurements and their evidence classes. prototype_trace_evidence.json retains source pixels. Recreate overlays with reference/r02/build_trace_evidence.py, and this guide with source/build_detail_guide.py plus R02_detail_guide_inputs.json. Final mode rejects pending results.', LEFT, y-10, WIDTH, 'small')
    g.text('Design record: Nimbus Sans Regular/Bold/Italic, embedded from installed URW fonts; no Rail Alphabet substitution claim. Document working colours follow a restrained British Rail palette. <link href="https://commons.wikimedia.org/wiki/File:British_Rail_-_Flame_Red_logo.svg" color="'+BLUE+'">Double Arrow SVG</link>: Tobyclifton / British Rail manual, Commons public-domain attribution. R01 files and source images are preserved.', LEFT, y-10, WIDTH, 'caption')

    manifest = g.save(output)
    print(json.dumps({k: manifest[k] for k in ['guide_file', 'page_count', 'word_count', 'draft', 'missing_figure_count']}, indent=2))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--draft', action='store_true')
    ap.add_argument('--data', default='guide/R02_detail_guide_inputs.json')
    ap.add_argument('--output', default='guide/VGA_R02_Detail_Development_Guide.pdf')
    args = ap.parse_args()
    data_path = ROOT / args.data
    if not data_path.is_file():
        data_path.write_text(json.dumps(initial_inputs(), indent=2)+'\n')
    data = json.loads(data_path.read_text())
    build(data, ROOT/args.output, args.draft)


if __name__ == '__main__':
    main()
