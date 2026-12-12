#!/usr/bin/env python3
"""Build the six-page R03 resin-candidate supplement.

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
GUIDE = ROOT / 'guide/r03'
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
        'revision': 'VGA R03',
        'freecad_version': '1.0.0; OCCT 7.8.1',
        'assembly_parts': 22,
        'fit_coupons': 8,
        'metal_reference_parts': 8,
        'triangle_summary': 'PENDING - final export manifest',
        'mesh_settings': 'PENDING - final export settings',
        'assets': {
            'assembled': 'previews/assembled_overview.png',
            'exploded': 'previews/exploded_overview.png',
            'ribs': 'previews/detail_ribs.png',
            'suspension': 'previews/detail_suspension.png',
            'before_ribs': 'previews/baseline_detail_ribs.png',
            'before_suspension': 'previews/baseline_detail_suspension.png',
            'coupon': 'previews/detail_resin_coupon.png',
            'diagnostic': 'validation/resin_diagnostics/detail_preview.png'
        },
        'detail_changes': [],
        'coupon_description': 'PENDING - final native coupon definition',
        'coupon_rows': [],
        'diagnostic_description': 'PENDING - actual diagnostic result and scope',
        'diagnostic_is_formlabs_job': False,
        'validation': [],
        'limitations': 'PENDING - final review',
        'edit_controls': [],
        'evidence_files': [],
    }


def validate(data, draft):
    if draft:
        return
    if not data.get('release_ready'):
        raise ValueError('Final mode requires release_ready=true after reviewing actual evidence.')
    if re.search(r'\b(?:WAIT|PENDING)\b', json.dumps(data)):
        raise ValueError('Final inputs contain pending claims. Use honest PARTIAL/NOT RUN results where appropriate.')
    for key in ('assembled', 'exploded', 'ribs', 'suspension', 'before_ribs', 'before_suspension', 'coupon', 'diagnostic'):
        if not (ROOT / data['assets'][key]).is_file():
            raise ValueError('Missing final image: ' + key)
    for item in data['validation']:
        if item['status'] == 'PASS':
            paths = item.get('evidence_files', [])
            if not paths or not all((ROOT / p).is_file() for p in paths):
                raise ValueError('PASS needs existing evidence files: ' + item['check'])
    for path in data.get('evidence_files', []):
        if not (ROOT / path).is_file():
            raise ValueError('Missing evidence file: '+path)
    if data.get('diagnostic_is_formlabs_job'):
        raise ValueError('This supplement is scoped to independent diagnostics. Revise it explicitly if genuine PreForm evidence becomes available.')


class Guide:
    def __init__(self, path, data, draft):
        self.c = canvas.Canvas(str(path), pagesize=A4, pageCompression=1, initialFontName='BR-Regular')
        self.c.setTitle('VGA R03 - Form Studio 1 resin candidate')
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
            ('FONTNAME', (0, 0), (-1, -1), 'BR-Regular'),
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
        self.items[-1]['source_file'] = str(p.relative_to(ROOT))
        self.items[-1]['crop_pixels'] = list(crop) if crop else None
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
        c.drawString(LEFT, 803, 'BR 3d Models  /  VGA R03  /  OO 1:76.2')
        if self.draft:
            c.setFillColor(colors.HexColor(RED)); c.drawRightString(PW-LEFT, 803, 'DRAFT - validation pending')
        c.setFont('BR-Regular', 7.5); c.setFillColor(colors.HexColor(MID))
        c.drawString(LEFT, 28, section + '  |  Dimensions in millimetres unless stated')
        c.drawRightString(PW-LEFT, 28, str(self.page))
        c.bookmarkPage(f'page_{self.page}'); c.addOutlineEntry(section, f'page_{self.page}', 0)

    def pair(self, before, after, top, height, label, before_crop=None, after_crop=None):
        gap = 15; w = (WIDTH-gap)/2
        self.text('<b>R02 exported mesh</b>', LEFT, top, w, 'small')
        self.text('<b>R03 exported mesh</b>', LEFT+w+gap, top, w, 'small')
        self.image(before, LEFT, top-17, w, height, 'R02 '+label, before_crop)
        self.image(after, LEFT+w+gap, top-17, w, height, 'R03 '+label, after_crop)
        return top-17-height

    def save(self, path):
        self.c.save()
        reader = PdfReader(path)
        text = '\n'.join(p.extract_text() or '' for p in reader.pages)
        manifest = {
            'guide_file': str(path.relative_to(ROOT)), 'guide_sha256': sha(path), 'draft': self.draft,
            'builder_file': 'source/build_resin_guide.py', 'builder_sha256': sha(Path(__file__)),
            'input_file': self.data.get('_input_file'), 'input_sha256': self.data.get('_input_sha256'),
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
            'figure_sha256': {name: sha(ROOT/name) for name in sorted(self.sources)},
            'evidence_sha256': {name: sha(ROOT/name) for name in self.data.get('evidence_files', []) if (ROOT/name).is_file()},
            'figure_encoding': 'Inspection-render previews use JPEG quality 95 in the PDF only. Delivered PNG sources are unchanged; source traces and slicer plots are embedded losslessly.',
            'content_integrity': 'New R03 supplement. Accepted R02 report and original references are preserved. The guide distinguishes native CAD checks, geometric diagnostics and unperformed PreForm/physical qualification.',
            'visual_review': 'Awaiting page-by-page review of this exact PDF hash.',
        }
        (GUIDE/'R03_guide_inventory.json').write_text(json.dumps(manifest, indent=2)+'\n')
        (GUIDE/'VGA_R03_Resin_Candidate_Guide.txt').write_text(text)
        return manifest


def build(data, output, draft):
    validate(data, draft)
    GUIDE.mkdir(parents=True, exist_ok=True)
    g = Guide(output, data, draft)
    assets = data['assets']

    g.begin('Scope and process target')
    g.arrow(LEFT, 770, 48)
    g.c.setFillColor(colors.HexColor(BLUE)); g.c.setFont('BR-Bold', 29)
    g.c.drawString(LEFT+65, 751, 'VGA for resin')
    y = g.text('R03 / Form Studio 1 candidate', LEFT, 715, WIDTH, 'sub')
    y = g.text('This supplement develops the accepted R02 VGA for a finer resin process. '
               'It retains the verified OO envelope, native FreeCAD construction and component interfaces. '
               'The changed fine detail is a manufacturing candidate for practical comparison, not a qualified Formlabs print.', LEFT, y-10, WIDTH)
    g.image(assets.get('assembled'), LEFT, y-12, WIDTH, 218, 'R03 assembled mesh inspection render', (180, 150, 1620, 920))
    y = g.text('Figure 1. R03 exported meshes in an assembled inspection render. Colours identify components. '
               'Wheelsets and metal fittings are reference parts; their appearance does not prove a purchased interface or physical fit.', LEFT, y-239, WIDTH, 'caption')
    y = g.text('The chosen process', LEFT, y-16, WIDTH, 'sub')
    y = g.table(['Item', 'R03 basis and limit'], [
        ['Printer envelope', 'Form Studio 1: 200 x 125 x 235 mm. Allow additional space for supports and the raft. [F1]'],
        ['Detail material', 'Alpha Model Resin V1. Begin at 50 microns; compare the coupon at 30 microns using the actual available PreForm profile. [F2]'],
        ['Resolution', 'The published 35-micron XY pixel size is not a fit tolerance or a proven minimum feature. [F1]'],
        ['Model structure', 'Body/roof walls remain 1.4 mm and the chassis deck 1.8 mm. Clearances remain editable; they require cured fit trials.'],
        ['Preparation status', 'PreForm is the required preparation software. No actual R03 PreForm job or Form Studio 1 print is supplied. [F5]'],
    ], [112, WIDTH-112], LEFT, y-10)
    y = g.text('Prototype and evidence continuity', LEFT, y-16, WIDTH, 'sub')
    g.text('The model remains an unnumbered production VGA, diagram VG001C, with closed sliding panels and clasp brakes. '
           'The late-1980s presentation is a modelling choice. R02 traces of 210550 and 210633 remain the evidence for visible forms; '
           'they do not establish a specific late-1980s vehicle or VKA conversion. The R02 audit and report are retained in baseline/R02; shared source images remain in reference/.', LEFT, y-8, WIDTH)

    g.begin('Fine-detail changes')
    y = g.title('01  Finer visible detail')
    y = g.text('The principal surfaces retain their native sketches and circular shoulder curves. '
               'R03 reduces selected FDM allowances while retaining the photo-derived layout. '
               'Matched views below use the delivered exported meshes.', LEFT, y, WIDTH)
    bottom = g.pair(assets.get('before_ribs'), assets.get('ribs'), y-12, 147, 'panel fixings',
                    (365, 60, 1035, 510), (365, 60, 1035, 510))
    y = g.text('Figure 2. R02 and R03 panel fixings with the same view and lighting. '
               'The source photograph suggested heads of roughly 0.10-0.20 mm in OO; that estimate remains approximate [P1].', LEFT, bottom-6, WIDTH, 'caption')
    rows = data.get('detail_changes') or [['Selected detail', 'R02', 'PENDING', 'Candidate geometry awaiting final audit.']]
    y = g.table(['Feature', 'R02 mm', 'R03 mm', 'Decision'], rows, [100, 50, 50, WIDTH-200], LEFT, y-11)
    bottom = g.pair(assets.get('before_suspension'), assets.get('suspension'), y-14, 145, 'suspension detail',
                    (115, 230, 1240, 825), (115, 230, 1240, 825))
    y = g.text('Figure 3. The cosmetic suspension stays rigid. Native springs, links and axlebox detail remain independent of the retained bearing seats and axle datums.', LEFT, bottom-6, WIDTH, 'caption')
    g.text(escape(data.get('underframe_detail', 'Underframe trial values are recorded in the change audit.'))+
           ' These sizes are process allowances. Wire rods/grabrails remain 0.50 mm metal with 0.60 mm mounting bores; trial-fit and ream after cure.', LEFT, y-10, WIDTH, 'small')

    g.begin('Trial coupon and geometric diagnostics')
    y = g.title('02  Compare before committing')
    y = g.text(escape(data['coupon_description']), LEFT, y, WIDTH)
    g.image(assets.get('coupon'), LEFT, y-12, WIDTH, 225, 'Resin comparison coupon exported mesh')
    y = g.text('Figure 4. Actual R03 native coupon exports: fasteners at left, grooves/channels at right. Each trial feature is a candidate; the smallest visible CAD feature is not automatically the best printable choice.', LEFT, y-244, WIDTH, 'caption')
    rows = data.get('coupon_rows') or [['PENDING', 'PENDING - final comparison dimensions']]
    y = g.table(['Comparison', 'What to record after washing, curing and primer'], rows, [130, WIDTH-130], LEFT, y-10)
    g.image(assets.get('diagnostic'), LEFT, y-14, WIDTH, 149, 'Independent geometric diagnostic')
    y = g.text('Figure 5. Independent geometric diagnostic from the delivered mesh. This is not a PreForm layer preview, exposure calculation or Form Studio 1 job.', LEFT, y-166, WIDTH, 'caption')
    g.text(escape(data['diagnostic_description']), LEFT, y-9, WIDTH, 'small')

    g.begin('Preparation, orientation and assembly')
    y = g.title('03  First print trial')
    y = g.text('Use the exact Form Studio 1 / Alpha Model V1 profile in current PreForm. Import individual parts at 1:1 in millimetres, '
               'verify an envelope dimension and inspect supports, islands, cups and the complete build envelope. '
               'Geometry-only 3MF files contain no exposure or support prescription [F5].', LEFT, y, WIDTH)
    y = g.table(['Part / trial orientation', 'Support and inspection priority'], [
        ['Panels: 25 degrees', 'Outer face upwards; long axis tilted 25 degrees. Put contacts on the inside and concealed edges; protect the broad outer skin, rib faces and runner grooves.'],
        ['Roof: 30 degrees', 'Crown upwards; long axis tilted 30 degrees. Support concealed inner/end margins and check drainage, first crown/eave layers and key access.'],
        ['Ends / buffers: 25 degrees', 'Exposed face upwards at a 25-degree face tilt. Support concealed back faces; keep bores, heads and fine channels clear.'],
        ['Suspension: 20 degrees', 'Axlebox detail upwards, length tilted 20 degrees. Support the inboard structure and keep bearing seats, straps and slots accessible.'],
        ['Chassis / ballast / couplings', 'Start at 25 degrees. Chassis detail faces upwards; the hidden deck top takes supports. The ballast well is an open-through ring, with a separate cover. Preserve socket and fixing access.'],
    ], [137, WIDTH-137], LEFT, y-11)
    y = g.text('Native PrintRotation supplies these trial orientations. Geometry-only layouts reserve 5 mm laterally and 6 mm below parts as planning allowances. '
               'Actual supports, rafts and removal access need PreForm review and may change the arrangement. No qualified .form job is supplied.', LEFT, y-10, WIDTH, 'small')
    y = g.text('Wash, dry, cure and compare', LEFT, y-17, WIDTH, 'sub')
    y = g.text('For Alpha Model V1, current instructions give a 5-minute wash or until clean, using over 90% IPA or Resin Washing Solution; '
               'dry for 30 minutes at room temperature or with compressed air; then cure for 5 minutes in Studio Wash+Cure. '
               'Other curing hardware has different settings. Confirm the current resin and device instructions when printing [F3, F4].', LEFT, y-8, WIDTH)
    y = g.text('Print the two resin coupons, the relevant retained fit coupons and one suspension module first. '
               'Then test one complete panel. Compare straightness after wash, drying, cure and a light primer coat. '
               'Record profile version, resin lot, orientation, supports and processing times so a 30/50-micron comparison is meaningful.', LEFT, y-10, WIDTH)
    y = g.text('Assembly order and bought parts', LEFT, y-17, WIDTH, 'sub')
    y = g.text('Clean and dry-fit the chassis, ends and roof. Trial the bearings and selected wheelsets, then check free rotation and brake clearance. '
               'Secure ballast with access preserved; fit the coupling hardware and panels; add wire fittings after the main structure. '
               'Use the R03 parts list and retained R02 assembly record for quantities and datums. No resin selection has qualified a functional bearing, coupling or spring.', LEFT, y-8, WIDTH)
    g.text(f'This release contains {data["assembly_parts"]} printable assembly parts, {data["fit_coupons"]} coupons and '
           f'{data["metal_reference_parts"]} metal reference parts. The running interfaces remain editable until actual wheelsets, bearings and couplings are measured.', LEFT, y-12, WIDTH, 'small')

    g.begin('Editing and digital validation')
    y = g.title('04  Editing and verification')
    y = g.text('Open the saved FCStd, select the named control group, change its Data property and recompute. '
               'Routine edits use native features in the file. Rebuild scripts are only needed to construct a fresh document. '
               'Assembled and exploded links reference the same component definitions; print placements remain separate.', LEFT, y, WIDTH)
    y = g.text('The checked document contains 1,685 objects and 4,848 expressions, with no FeaturePython or static Part::Feature geometry.', LEFT, y-8, WIDTH, 'small')
    rows = data.get('edit_controls') or [['D / Fit', 'Principal datums, walls, clearances and running interfaces.'], ['BodyDetails / UFrame', 'Visible details and resin candidate controls; see final native property names.']]
    y = g.table(['Control', 'Use'], rows, [148, WIDTH-148], LEFT, y-11)
    g.image(assets.get('exploded'), LEFT, y-12, WIDTH, 185, 'R03 exploded mesh inspection render', (220, 100, 1590, 1120))
    y = g.text('Figure 6. R03 exploded arrangement from the same component definitions. This illustration is not a supported print layout.', LEFT, y-204, WIDTH, 'caption')
    rows = [[x['check'], x['status'], x['detail']] for x in data.get('validation', [])]
    if not rows: rows = [['Digital checks', 'PENDING', 'Actual evidence is being collected.']]
    g.table(['Check', 'Result', 'Evidence scope'], rows, [110, 54, WIDTH-164], LEFT, y-11)

    g.begin('Settings, limits and source record')
    y = g.title('05  Release record')
    y = g.text('<b>FreeCAD:</b> '+escape(data['freecad_version'])+'. '
               '<b>Display:</b> View Deviation 0.01% and Angular Deflection 5 degrees. '
               '<b>Export:</b> '+escape(data['mesh_settings'])+'. '
               'Relative deviation is disabled and angular export values are explicitly converted to radians. '
               'These are requested meshing tolerances; actual surface deviation is not claimed measured.', LEFT, y, WIDTH)
    y = g.text('<b>Mesh record:</b> '+escape(data['triangle_summary']), LEFT, y-10, WIDTH, 'small')
    if data.get('mesh_adjustment'):
        y = g.text(escape(data['mesh_adjustment']), LEFT, y-9, WIDTH, 'small')
    y = g.text('What remains to be established', LEFT, y-18, WIDTH, 'sub')
    y = g.text(escape(data['limitations']), LEFT, y-8, WIDTH)
    y = g.text('No dedicated Studio 1 / Alpha Model minimum-feature validation was identified. '
               'The linked Form 4 design guide was tested with Grey V5 at 50 microns, so its numeric minima do not qualify this model [F6]. '
               'The Alpha Model TDS describes 100-micron mechanical-test specimens, while the current material table lists 30/50-micron profiles. '
               'The latter governs this trial plan; no bulk-strength qualification is inferred [F2, F3].', LEFT, y-10, WIDTH, 'small')
    y = g.text('Primary sources checked 23 November 2026', LEFT, y-18, WIDTH, 'sub')
    refs = [
        ('F1', 'Form Studio 1 specifications', 'https://formlabs.com/uk/3d-printers/resin/tech-specs/', 'Build envelope and XY pixel size; material-specific accuracy is not inferred.'),
        ('F2', 'Choosing the right resin', 'https://formlabs.com/support/Choosing-the-Right-Material/', 'Alpha Model V1: Form Studio 1, 30/50-micron profiles.'),
        ('F3', 'Alpha Model V1 technical data sheet', 'https://formlabs.com/uk/materials/tds/alpha-model-resin/', 'Revision 28 September 2026; material/device-specific processing.'),
        ('F4', 'Studio Wash+Cure time settings', 'https://formlabs.com/uk/support/form-studio-wash-cure-time-settings/', 'Current Alpha Model wash and cure table.'),
        ('F5', 'Form Studio 1 FAQ', 'https://formlabs.com/global/3d-printers/form-studio-1/', 'PreForm requirement; third-party slicers are not compatible.'),
        ('F6', 'Form 4 generation design guide', 'https://formlabs.com/support/Design-specifications-for-3D-models-Form-4-generation/', 'Different printer, material and test scope.'),
        ('P1', 'R02 prototype trace evidence', 'https://www.flickr.com/photos/camperdown/46735691704/in/album-72157704738536361', 'VGA 210550, Hugh Llewelyn, 1 May 2010, CC BY-SA 2.0. R02 records source pixels and uncertainties.'),
    ]
    for key, title, url, note in refs:
        y = g.text('['+key+'] <link href="'+url+'" color="'+BLUE+'">'+title+'</link>. '+note, LEFT, y-7, WIDTH, 'small')
    y = g.text('Reproduction and traceability', LEFT, y-18, WIDTH, 'sub')
    y = g.text('source/RESIN_REPRODUCTION.txt records the proposed resin workflow. '
               'reference/r03/form_studio_1_sources.json records sources and disagreements. '
               'The body_resin_changes and underframe_resin_changes CSV files in guide/r03 retain the complete measured change audit. '
               'This guide is generated by source/build_resin_guide.py from guide/r03/R03_resin_guide_inputs.json. '
               'The inventory identifies figure inputs and the exact reviewed PDF hash. Original and accepted R02 evidence remain preserved.', LEFT, y-8, WIDTH, 'small')
    g.text('Report identity uses the supplied BR Double Arrow and installed Nimbus Sans, a documented substitute. '
           'Rail Blue/grey/red are working document RGB colours, not paint standards. Rail Alphabet is not installed and is not claimed.', LEFT, y-10, WIDTH, 'caption')
    return g.save(output)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--inputs', type=Path, default=GUIDE/'R03_resin_guide_inputs.json')
    parser.add_argument('--output', type=Path, default=ROOT/'guide/VGA_R03_Resin_Candidate_Guide.pdf')
    parser.add_argument('--draft', action='store_true')
    parser.add_argument('--write-initial-inputs', action='store_true')
    args = parser.parse_args()
    args.inputs = args.inputs.resolve()
    args.output = args.output.resolve()
    GUIDE.mkdir(parents=True, exist_ok=True)
    if args.write_initial_inputs:
        if args.inputs.exists():
            raise FileExistsError('Refusing to replace existing guide inputs')
        args.inputs.write_text(json.dumps(initial_inputs(), indent=2)+'\n')
        return
    data = json.loads(args.inputs.read_text())
    data['_input_file'] = str(args.inputs.relative_to(ROOT))
    data['_input_sha256'] = sha(args.inputs)
    manifest = build(data, args.output, args.draft)
    print(json.dumps({k: manifest[k] for k in ('guide_file', 'guide_sha256', 'page_count', 'word_count', 'missing_figure_count')}, indent=2))


if __name__ == '__main__':
    main()

