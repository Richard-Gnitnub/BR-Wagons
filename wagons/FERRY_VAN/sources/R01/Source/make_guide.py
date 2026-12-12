#!/usr/bin/env python3
"""Reproducible illustrated project documentation; no FreeCAD import required.

Build the engineering guide only after final geometry, manifest and images exist.
The verification report additionally requires an explicit evidence record. This
script never infers PASS merely from a file's presence. See --help for invocations.
"""
from __future__ import annotations
import argparse
import csv
import json
import math
import textwrap
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate, Frame, PageTemplate, Paragraph, Spacer, PageBreak,
    Table, TableStyle, Image, KeepTogether, Flowable,
)
from reportlab.lib.utils import ImageReader

ROOT = Path(__file__).resolve().parents[1]
INK = colors.HexColor('#20262b')
RED = colors.HexColor('#b82231')
GREY = colors.HexColor('#e7e9eb')
PALE = colors.HexColor('#f4f5f6')
MID = colors.HexColor('#56616b')
GREEN = colors.HexColor('#2b6354')
AMBER = colors.HexColor('#946223')
WIDTH, HEIGHT = A4
MARGIN = 17 * mm
CW = WIDTH - 2 * MARGIN


def load(path, required=False):
    p = Path(path)
    if not p.exists():
        if required:
            raise FileNotFoundError(f'Required report input is absent: {p}')
        return None
    return json.loads(p.read_text())


def fonts():
    base = Path('/usr/share/fonts/truetype/dejavu')
    names = [('Rail', 'DejaVuSans.ttf'), ('Rail-Bold', 'DejaVuSans-Bold.ttf'),
             ('Rail-Italic', 'DejaVuSans-Oblique.ttf'), ('Mono', 'DejaVuSansMono.ttf')]
    for name, fn in names:
        p = base / fn
        if not p.exists():
            raise FileNotFoundError(f'Install DejaVu fonts or adapt font paths: {p}')
        pdfmetrics.registerFont(TTFont(name, str(p)))
    pdfmetrics.registerFontFamily('Rail', normal='Rail', bold='Rail-Bold', italic='Rail-Italic', boldItalic='Rail-Bold')


fonts()
STYLES = {
    'body': ParagraphStyle('Body', fontName='Rail', fontSize=9.1, leading=13.3,
                           textColor=INK, spaceAfter=6.2),
    'small': ParagraphStyle('Small', fontName='Rail', fontSize=7.8, leading=10.8,
                            textColor=INK, spaceAfter=5.5),
    'caption': ParagraphStyle('Caption', fontName='Rail', fontSize=7.6, leading=10.6,
                              textColor=MID, spaceAfter=9.5),
    'h1': ParagraphStyle('H1', fontName='Rail-Bold', fontSize=18, leading=22,
                         textColor=INK, spaceAfter=10, keepWithNext=True),
    'h2': ParagraphStyle('H2', fontName='Rail-Bold', fontSize=11.4, leading=15,
                         textColor=RED, spaceBefore=9, spaceAfter=6, keepWithNext=True),
    'title': ParagraphStyle('Title', fontName='Rail-Bold', fontSize=32, leading=35,
                            textColor=INK, spaceAfter=12),
    'subtitle': ParagraphStyle('Subtitle', fontName='Rail', fontSize=13, leading=18,
                               textColor=MID, spaceAfter=11),
    'table': ParagraphStyle('Table', fontName='Rail', fontSize=7.4, leading=10.1,
                            textColor=INK, spaceAfter=0),
    'tablehead': ParagraphStyle('TableHead', fontName='Rail-Bold', fontSize=7.4,
                                leading=10.1, textColor=colors.white, spaceAfter=0),
    'mono': ParagraphStyle('Mono', fontName='Mono', fontSize=7.2, leading=10.3,
                           textColor=INK, spaceAfter=6, wordWrap='CJK'),
    'url': ParagraphStyle('URL', fontName='Rail', fontSize=7.1, leading=10.3,
                          textColor=MID, spaceAfter=6, wordWrap='CJK'),
}


def plain(s):
    # ReportLab's embedded DejaVu font handles Greek and degree signs. Keep dashes
    # ordinary for portability and predictable extraction.
    return str(s).replace('\u2011', '-').replace('\u2013', '-').replace('\u2014', ' - ')


def p(s, style='body', markup=False):
    return Paragraph(plain(s) if markup else escape(plain(s)).replace('\n', '<br/>'), STYLES[style])


def table(rows, widths=None):
    cols = len(rows[0])
    if widths is None:
        widths = [CW / cols] * cols
    else:
        widths = [CW * w / sum(widths) for w in widths]
    converted = [[p(v, 'tablehead' if i == 0 else 'table') for v in row] for i, row in enumerate(rows)]
    t = Table(converted, colWidths=widths, repeatRows=1, hAlign='LEFT')
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), INK),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('LEFTPADDING', (0, 0), (-1, -1), 6),
        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
        ('TOPPADDING', (0, 0), (-1, -1), 5.5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5.5),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [PALE, colors.white]),
        ('LINEBELOW', (0, 0), (-1, 0), 1.1, RED),
        ('LINEBELOW', (0, 1), (-1, -1), 0.2, GREY),
    ]))
    return t


class Doc(BaseDocTemplate):
    def __init__(self, filename, document_name):
        super().__init__(str(filename), pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN,
                         topMargin=20 * mm, bottomMargin=17 * mm,
                         title=f'BR Ferry Van R01 - {document_name}',
                         author='BR 3D Models', subject='B787148 VJX, OO 1:76.2')
        self.document_name = document_name
        frame = Frame(MARGIN, 17 * mm, CW, HEIGHT - 37 * mm,
                      leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
        self.addPageTemplates(PageTemplate(id='main', frames=[frame], onPage=self.page_decoration))

    def page_decoration(self, canv, doc):
        canv.saveState()
        canv.setFillColor(RED)
        canv.rect(MARGIN, HEIGHT - 12.8 * mm, 16 * mm, 1.5 * mm, stroke=0, fill=1)
        canv.setFillColor(MID)
        canv.setFont('Rail-Bold', 7.7)
        canv.drawString(MARGIN + 20 * mm, HEIGHT - 12.1 * mm, 'BR 3D MODELS / FERRY VAN R01')
        canv.setFont('Rail', 7)
        canv.setStrokeColor(GREY)
        canv.line(MARGIN, 12 * mm, WIDTH - MARGIN, 12 * mm)
        canv.drawString(MARGIN, 8.5 * mm, self.document_name)
        canv.drawRightString(WIDTH - MARGIN, 8.5 * mm, f'{doc.page:02d}')
        canv.restoreState()


class ServiceStack(Flowable):
    """Original vector assembly schematic, not an illustration of unseen prototype."""
    def __init__(self):
        Flowable.__init__(self)
        self.width = CW
        self.height = 84 * mm

    def draw(self):
        c = self.canv
        c.saveState()
        x, w = 15 * mm, 89 * mm
        levels = [(65, 8, 'Removable roof', RED), (40, 17, 'Open body shell', colors.HexColor('#b6bbc0')),
                  (27, 4, 'Floor + cross-members', INK), (13, 8, 'Bearing carriers', MID)]
        for yy, hh, label, colour in levels:
            y, h = yy * mm, hh * mm
            c.setStrokeColor(colour); c.setFillColor(colour)
            if label == 'Open body shell':
                c.setLineWidth(2); c.rect(x, y, w, h, fill=0, stroke=1)
                c.setDash(3, 3); c.line(x + 2 * mm, y + h / 2, x + w - 2 * mm, y + h / 2); c.setDash()
            elif label == 'Bearing carriers':
                for xx in [x + 15 * mm, x + 67 * mm]:
                    c.rect(xx, y, 7 * mm, h, fill=1, stroke=0)
                    c.setStrokeColor(INK); c.circle(xx + 3.5 * mm, y - 1 * mm, 4 * mm, stroke=1, fill=0)
            else:
                c.roundRect(x, y, w, h, 1.2 * mm, fill=1, stroke=0)
            c.setStrokeColor(MID); c.setLineWidth(.45)
            c.line(x + w + 2 * mm, y + h / 2, 115 * mm, y + h / 2)
            c.setFont('Rail-Bold', 8); c.setFillColor(INK)
            c.drawString(118 * mm, y + h / 2 - 2, label)
        # Two roof/body magnet pairs.
        for xx in [x + 12 * mm, x + w - 12 * mm]:
            c.setFillColor(INK)
            for yy in [61, 58]: c.rect(xx - 1.8 * mm, yy * mm, 3.6 * mm, 1.4 * mm, fill=1, stroke=0)
        # Section indication for the four corner floor/body bolts, one pair shown.
        c.setStrokeColor(RED); c.setLineWidth(1)
        for xx in [x + 7 * mm, x + w - 7 * mm]:
            c.line(xx, 23 * mm, xx, 43 * mm)
            c.line(xx - 1.5 * mm, 23 * mm, xx + 1.5 * mm, 23 * mm)
        c.setFont('Rail', 7.4); c.setFillColor(MID)
        c.drawString(x, 1 * mm, 'Schematic section: exploded vertically, no prototype scale or hidden-detail claim.')
        c.restoreState()


class CurveFigure(Flowable):
    def __init__(self):
        Flowable.__init__(self)
        self.width, self.height = CW, 65 * mm

    def draw(self):
        c = self.canv; c.saveState()
        # Exaggerated original diagram: track arc, chord, overhang stations.
        x0, y0, w = 17 * mm, 20 * mm, 115 * mm
        path = c.beginPath(); path.moveTo(x0, y0 + 16 * mm)
        path.curveTo(x0 + 35 * mm, y0 - 2 * mm, x0 + 80 * mm, y0 - 2 * mm, x0 + w, y0 + 16 * mm)
        c.setStrokeColor(MID); c.setLineWidth(1.2); c.drawPath(path)
        c.setStrokeColor(INK); c.setLineWidth(2)
        c.line(x0 + 5 * mm, y0 + 9 * mm, x0 + w - 5 * mm, y0 + 9 * mm)
        c.setLineWidth(1)
        for xx in [x0 + 27 * mm, x0 + 88 * mm]:
            c.line(xx, y0 + 3 * mm, xx, y0 + 16 * mm)
            c.setFillColor(INK); c.circle(xx, y0 + 9 * mm, 1.2 * mm, fill=1, stroke=0)
        c.setStrokeColor(RED)
        c.line(x0 + 57.5 * mm, y0 + 1 * mm, x0 + 57.5 * mm, y0 + 9 * mm)
        c.setFont('Rail-Bold', 8); c.setFillColor(INK)
        c.drawString(x0 + 31 * mm, y0 + 23 * mm, 'Rigid body on axle-centre chord')
        c.setFont('Rail', 7.6)
        c.drawString(x0 + 30 * mm, y0 - 8 * mm, 'a = half wheelbase; b = half length over buffers')
        c.drawString(x0 + 30 * mm, y0 - 13 * mm, 'Centre moves inside the curve; end stations move outside it.')
        c.setFillColor(RED); c.drawString(x0 + 62 * mm, y0 - 2 * mm, 'centre throw')
        c.setFillColor(MID); c.setFont('Rail', 7)
        c.drawString(x0, 2 * mm, 'Plan schematic, curvature exaggerated. This describes geometry only.')
        c.restoreState()


def section(story, title, new_page=True):
    if new_page and story: story.append(PageBreak())
    story.append(p(title, 'h1'))


def image_fit(path, maxh=80 * mm):
    iw, ih = ImageReader(str(path)).getSize()
    scale = min(CW / iw, maxh / ih)
    return Image(str(path), width=iw * scale, height=ih * scale, hAlign='CENTER')


def locate_view(root, names):
    for name in names:
        q = root / 'views' / name
        if q.exists(): return q
    files = sorted((root / 'views').glob('*.png'))
    for name in names:
        stem = Path(name).stem.lower()
        matches = [q for q in files if stem in q.stem.lower()]
        if matches: return matches[0]
    return None


def add_view(story, root, names, caption, maxh=80 * mm, required=False):
    clean_names = [Path(n).stem+'_clean.png' for n in names]
    q = locate_view(root, clean_names+names)
    if not q:
        if required: raise FileNotFoundError(f'Required model view missing; alternatives: {names}')
        return False
    story.extend([image_fit(q, maxh), p(caption + ' File: ' + q.name, 'caption')])
    return True


def curve_data():
    wheelbase, lob, frame = 8000 / 76.2, 14016 / 76.2, 12776 / 76.2
    a, b, h = wheelbase / 2, lob / 2, frame / 2 + 2
    result = []
    for radius in [600, 660, 900, 1200]:
        d = math.sqrt(radius * radius - a * a)
        result.append(dict(radius_mm=radius, half_chord_mm=a,
                           axle_angle_degrees=math.degrees(math.asin(a / radius)),
                           centre_throw_in_mm=radius - d,
                           buffer_station_throw_out_mm=math.hypot(d, b) - radius,
                           hook_station_throw_out_mm=math.hypot(d, h) - radius,
                           adjacent_body_angle_degrees=2 * math.degrees(math.atan2(b, d))))
    return dict(method='Two axle centres on a circular track-centre line; rigid body parallel to chord; no flange or sideplay simulation.',
                wheelbase_mm=wheelbase, length_over_buffers_mm=lob,
                axle_to_buffer_mm=b-a, axle_to_hook_reference_mm=h-a,
                hook_reference_datum='Headstock + 2 mm, from REF_Coupling in the CAD; not a measured bought hook.',
                radii=result,
                status='PASS', scope='Stated mathematical calculation only; no wheel/rail or coupling contact simulation.',
                physical_running_status='NOT RUN')


def orientation_data(manifest):
    """Conservative rotation of component bounding boxes, not a support simulation."""
    angle = math.radians(25)
    result = []
    for item in manifest['parts']:
        if item['process'] != 'resin': continue
        bb = item['bbox']; x, y, z = [bb[i+3] - bb[i] for i in range(3)]
        tilted = [abs(x * math.cos(angle)) + abs(z * math.sin(angle)), y,
                  abs(x * math.sin(angle)) + abs(z * math.cos(angle))]
        support = [tilted[0] + 10, tilted[1] + 10, tilted[2] + 13]
        result.append(dict(id=item['id'], native_bbox_mm=[x,y,z],
                           tilted_bbox_mm=tilted, reserved_bbox_mm=support,
                           nominal_fit=all(v <= lim for v,lim in zip(support,[200,125,235]))))
    return dict(printer='Formlabs Form Studio 1', volume_mm=[200,125,235],
                orientation='25 degrees about native Y; translate lowest point to support datum afterwards',
                allowances='5 mm each X/Y side, 8 mm support/raft below, 5 mm headroom above; provisional envelope reserve',
                method='Rotated axis-aligned bounding-box corners; conservative per-part envelope; no physical supports created.',
                parts=result, physical_status='NOT RUN', slicing_status='NOT RUN')


SOURCES = [
 ('D01', 'Original BR diagram 1/227, PDF page 196; actual scan inspected.', 'http://www.barrowmoremrg.co.uk/BRBDocuments/BRFreight1Issue.pdf'),
 ('D02', 'BR VJ002A Issue 1, PDF page 58; actual scan inspected.', 'http://www.barrowmoremrg.co.uk/BRBDocuments/Book320part4Issue.pdf'),
 ('D03', 'Second scanned copy of VJ002A, PDF page 60; same design, not an independent survey.', 'http://www.barrowmoremrg.co.uk/BRBDocuments/Book320Part04Dugdale01_Issue.pdf'),
 ('D04', 'BR E468 and number lists, PDF pages 73-76; actual scans inspected.', 'http://www.barrowmoremrg.co.uk/BRBDocuments/Book_03_Issue.pdf'),
 ('P01', 'B787148 at Willesden SW Sidings, 28 June 1986; original dated photographic source.', 'https://www.flickr.com/photos/15038/34457318012/'),
 ('P02', 'Adrian Nicholls, DB787299 at Hoo Junction, 26 July 1987; ZSX ex-VJX, used for research only.', 'https://www.flickr.com/photos/36034969@N08/6969347376'),
 ('P03', 'Paul Bartlett family gallery; family history and published-drawing lead.', 'https://paulbartlett.zenfolio.com/brferryvan'),
 ('P04', 'Huddersfield family underframe photograph, 7 April 1984; number uncertain, not B787148-specific evidence.', 'https://www.flickr.com/photos/95430950@N07/19113152085/'),
 ('H01', 'LTSV catalogue, diagram 1/227 builders, dates and lots; secondary record.', 'https://www.ltsv.com/rd/design_detail.php?id=DBWD-1227'),
 ('H02', 'LTSV individual record; later DB787148/ZRX listing, 4 February 1999.', 'https://www.ltsv.com/rd/number_detail.php?id=WB-787148'),
 ('H04', 'LTSV TOPS V-code guide: VIX is an RIV ferry van; VJX an ex-ferry van. Classification context only.', 'https://www.ltsv.com/w_ref_codes_tops_v.php'),
 ('M01', 'Formlabs official Form Studio 1 volume and Alpha Model Resin compatibility/settings.', 'https://formlabs.com/uk/products/form-studio-1-complete-founders-edition/'),
]


FEATURES = [
 ['Region', 'Implemented representation', 'Evidence / limit'],
 ['Observed side L (-Y)', 'Plywood panels; external posts and braces; four closed X-stiffened vent covers; single sliding leaf; upper runner/stops, latch/keeper seats and label holder.', 'P01 with approximate rectification. Fine fastener counts and steel section sizes unresolved. Door is represented closed; no operating-door claim.'],
 ['Opposite side R (+Y)', 'Separate side geometry and door hardware; same structural family layout where no contrary evidence exists.', 'Selected-date reverse photograph not found. Layout is inferred; observed-side decals and weathering are not duplicated as evidence.'],
 ['End A (-X)', 'Roof-following end sheet; four posts, transverse rails and lamp bracket.', 'D01 end elevation and family construction. Individual target end condition and tiny fittings unverified.'],
 ['End B (+X)', 'Separate end framing and opposite-hand lamp bracket.', 'Family inference. No invented end wording or weathering.'],
 ['Roof', 'Analytic circular shell, eaves lips and fine seams; removable magnet retention.', 'Overall height published. Roof chord, rise and seam spacing inferred; radial thickness is a manufacture choice.'],
 ['Underframe', 'Dedicated long floor, six bearers, channel solebars, deep truss, ferry lugs and headstocks.', 'D01/D02 overall geometry; P04 family form. Not a stretched VBA/VBB chassis.'],
 ['Suspension / running gear', 'Four removable bearing carriers; separate roller-box/leaf units; bought wheelset envelopes.', 'D01 roller journals and 1 metre wheels. Original leaf form inferred for B787148; no Bruninghaus conversion proof.'],
    ['Brakes / couplings', 'Air cylinder/reservoir/distributor, vacuum cylinder, hand levers, shoe yokes, wire pipe routes, end hose envelopes and bought screw-coupling references.', 'D02 supports active air and vacuum by design. Hidden layouts inferred; exact cock/keeper detail unresolved. Coupling retention needs the chosen bought part.'],
 ['Markings', 'Observed Railfreight wordmark, BR arrow, number/classification and supported principal paint division.', 'P01 only. No literal Speedlink or Railfreight International wording added. Unreadable maintenance/tare text not invented.'],
]


def make_engineering(root, manifest):
    output = root / 'reports' / 'BR_Ferry_Van_R01_Engineering_Guide.pdf'
    output.parent.mkdir(parents=True, exist_ok=True)
    physical = [i for i in manifest['parts'] if not i.get('coupon')]
    coupons = [i for i in manifest['parts'] if i.get('coupon')]
    values = {r[0]:r[1] for r in manifest['rows']}
    component_csv = root/'records/component_provenance.csv'
    parameter_csv = root/'records/parameter_inventory.csv'
    component_records = {r['component']:r for r in csv.DictReader(component_csv.open())} if component_csv.exists() else {}
    parameter_records = {r['parameter']:r for r in csv.DictReader(parameter_csv.open())} if parameter_csv.exists() else {}
    door_thickness = float(values['DoorThickness'])
    door_face_gap = float(values['DoorFaceGap'])
    door_leaf_width = float(values['DoorOpening']) + 2 * float(values['DoorOverlap'])
    curve = curve_data(); orientation = orientation_data(manifest)
    (root/'records/curve_clearance_assessment.json').write_text(json.dumps(curve,indent=2)+'\n')
    (root/'records/orientation_volume_assessment.json').write_text(json.dumps(orientation,indent=2)+'\n')
    story = []
    story.extend([p('BR Ferry Van R01', 'title'), p('Engineering and assembly guide\nDiagram 1/227 / OO 1:76.2', 'subtitle')])
    add_view(story, root, ['assembled.png','isometric.png','assembled_isometric.png'],
             'Render of actual delivered export geometry. Materials and colour are presentation choices; native behaviour is checked separately.', 82*mm, required=True)
    story.append(p('B787148 / VJX / Willesden SW Sidings / 28 June 1986', 'h2'))
    story.append(p('The photograph supports this red-and-grey visible condition. Actual revenue availability or traffic on that day is not established. The date precedes the preferred 1987-89 range; DB787299 in the supplied 1987 photograph is departmental ZSX and has not been substituted.'))
    story.append(table([['Delivery basis', 'What has and has not been proved'],
                       ['Native engineering model', f'{len(physical)} model parts plus {len(coupons)} trial coupons; linked assembled/exploded arrangements. See the separate verification report for actual digital results.'],
                       ['Prototype qualification', 'VJ002A assignment inferred from lot/classification; individual UIC cross-reference, complete all-face condition and active revenue duty unproven.'],
                       ['Manufacture / running', 'Physical printing, washing, curing, assembly fit, transfer application and track running: NOT RUN. STL/3MF geometry is not a prepared slicer job.']], [1,3]))

    section(story, '01 / Completed project brief')
    story.append(table([
        ['Field', 'Project decision'],
        ['Work / baseline', 'New, separate BR Ferry Van R01 reconstruction. Preserve all accepted VBB, VAA, VBA, VCA, VDA, VEA and VGA masters.'],
        ['Standard', 'BR 3D Modelling Reference Pack R01: core evidence, native editability, assembly, tessellation, verification and delivery requirements; Fine-Detail Railway Models profile.'],
        ['Process adaptation', 'User-requested Form Studio 1 resin for visible parts; X1C FDM for hidden floor/carriers. This changes the profile printer/process defaults explicitly.'],
        ['Subject / condition', 'B787148, visible VJX at Willesden, 28 June 1986; Railfreight red/grey. The observed photographic condition is documented; actual revenue duty remains unproven.'],
        ['Datums', 'Millimetres; X longitudinal, Y transverse, Z above rail. X=0 wagon centre; Z=0 rail. Side L=-Y is photographed side; end A=-X.'],
        ['Principal envelope', 'Wheelbase 104.986877; headstocks 167.664042; buffers 183.937008; roof crown 49.685039; maximum design width 35.000 mm.'],
        ['References', 'Original 1/227, E468 and VJ002A directly inspected; selected photograph for visible condition. Hidden details remain family/engineering inferences.'],
        ['Interfaces', 'M1.6 body/floor fasteners, M1.6 carrier fixings, 3x1 mm roof magnets, trial 13.1 mm / 26 mm wheelsets and separate brass bearings. Bought dimensions unconfirmed.'],
        ['Critical features', 'Long body and underframe; narrow continental body; external bracing; four vent flaps; sliding doors; shallow roof; long oval buffers; deep truss; dual brake systems.'],
        ['Acceptance', 'Native recompute and meaningful edit tests; restoration/reopen; linked-part identity; mesh/STEP readback; dimensions and declared local wall/clearance checks. Physical qualification remains outstanding.'],
    ], [1,3]))
    story.append(p('The reference pack is retained as standard/BR_3D_Modelling_Standard_R01.txt. Its requirements are acceptance criteria, not evidence that a particular check passed. The separate verification report records the actual outcomes.', 'small'))

    section(story, '02 / Prototype and dated condition')
    story.append(p('The original diagram covers 150 lot-3413 vans, GB786873-GB787022, and 250 lot-3472 vans, GB787098-GB787347 [D01]. The selected number belongs to lot 3472. LTSV records BR Ashford and 1963 for that batch/vehicle; the Nicholls caption describes Ashford production as 1963-64. Use 1963 as the secondary individual record and 1963-64 as the conservative batch range, without claiming an inspected works ledger [H01,H02,P02].'))
    story.append(p('VJ002A identifies lot 3472, VJX and ex-E468, all referring to general arrangement DN 31002 [D02,D03]. That makes VJ002A the applicable working design assignment, inferred from the vehicle lot and visible classification. No dated individual TOPS record was found that independently confirms B787148\'s design code or operational role in June 1986.'))
    story.append(p('The LTSV V-code guide lists VIX as an RIV ferry van and VJX as an ex-ferry van [H04], consistent with the BR VJ002A sheet\'s ex-RIV title. This establishes classification context, not the selected wagon\'s route, revenue availability or load on the photographed day.'))
    story.append(table([
        ['Identity / date', 'Evidence and restraint'],
        ['Original GB787148', 'Falls in the original lot 3472 number range. P01 shows the later domestic B787148 number.'],
        ['UIC number', 'The E468 list includes 2140.200, but no inspected cross-reference maps it to GB787148. Sequential correspondence is an inference; no inferred UIC number/check digit is applied.'],
        ['28 June 1986', 'P01 shows VJX and Railfreight red/grey. Foreground stock hides most underframe. Loading, active-versus-stored status and revenue use are unestablished.'],
        ['26 July 1987 comparator', 'DB787299 at Hoo is ZSX ex-VJX, explicitly identified by its photographer. Older VIX paint does not establish its current class or revenue status [P02].'],
        ['4 February 1999', 'A secondary listing records DB787148, ZRX, pool 7784 [H02]. It does not establish when conversion occurred.'],
    ], [1,3]))
    story.append(p('The MRC Annual 1985 article by Paul W. Bartlett and T. Mann, pages 18-29, remains a source lead. Those pages and the actual DN 31002 production drawing were not located or inspected. Commercial models have no authority over this model\'s geometry or livery.'))
    story.append(p('Both vacuum and air systems are brakes in the inspected BR documentation. VJ002A gives 10 t vacuum and 20 t air brake-force entries and hand lever equipment. That is stronger evidence than a through-pipe photograph, but does not prove both systems operated on B787148 on the selected date [D01,D02,D04].'))

    section(story, '03 / Principal geometry and source conflicts')
    dims = [('Wheelbase',8000),('Headstocks length',12776),('Buffers length',14016),('Roof crown above rail',3786),
            ('Extreme width',2667),('Floor height',1243),('Buffer height',1048),('Buffer spacing',1740),
            ('Doorway width',4115),('Doorway height',2019),('Inside length - information',12738),('Inside width - information',2222)]
    story.append(table([['Quantity', 'Prototype mm', 'OO mm', 'Basis']] + [[n,str(v),f'{v/76.2:.6f}','VJ002A [D02]'] for n,v in dims], [2.4,1,1.1,1.1]))
    story.append(p('A scale conversion is a calculation from a published input. It is not an independent measurement of the photograph. The 12,738 mm body dimension is explicitly internal; the external body alignment with the headstock planes is an engineering inference. Printable walls reduce the model\'s interior space deliberately.'))
    story.append(table([
        ['Conflict / inference', 'Adopted treatment'],
        ['Door width: 3962 vs 4115 mm', 'Original 1/227 and E468 show about 3962; VJ002A shows 4115. Later value adopted. Widening, opening-versus-leaf or transcription explanations remain unproved.'],
        ['Buffer height: 1065 vs 1048 mm', 'Original/E468 about 1065; later VJ002A 1048. Later baseline adopted; the selected wagon\'s actual ride height is unmeasured.'],
        ['Roof height agrees', 'Original 12 ft 5 1/16 in = 3786.1875 mm, agreeing with later 3786 to conversion rounding.'],
        ['Body and roof widths', '31.8 mm body / 32.4 mm roof are inferred; body uncertainty approximately +/-1 mm OO. 35 mm is the full design envelope, not the panel width.'],
        ['Roof profile', '4.2 mm rise and 33.342857 mm analytic circular radius are inferred construction choices. Exact prototype radius and seams are unmeasured.'],
        ['Buffer crown', 'Published oval head envelope retained. A true spherical crown of 25 mm model radius is an inferred shaping choice, not a sourced full-size curvature. Check native surface and export smoothness separately.'],
        ['Solebar / securing eyes', 'Final solebar depth 2.0 mm and eye centre Z=12.9 mm follow the selected photograph. Approximately +/-0.7 mm uncertainty includes tracing and parallax; these are not independent published dimensions.'],
    ], [1.3,2.7]))

    section(story, '04 / Feature inventory and comparison views')
    story.append(table(FEATURES, [1.05,2.1,2.5]))
    story.append(p('This regional summary is supported by records/feature_inventory.csv, the full 20-row audit covering both sides, both ends, roof and underframe. It also records steps/handholds, unresolved lower-door guides, end cocks/keepers, incomplete rigging detail and the limits of visible fastener counts.', 'small'))
    story.append(p('Structural detail on unseen faces is labelled inference. The model does not invent reverse-side lettering or copy weathering. Native feature names and component evidence fields preserve these distinctions. Approximate matching angles help visual comparison, but no image should be described as a calibrated overlay unless its camera calibration has actually been solved.', 'small'))
    section(story, '05 / Comparable model views')
    for names, caption in [
        (['side_l.png','side_L.png','side_left.png','observed_side.png'], 'Observed-side model elevation. Compare panel, vent and door positions with P01; camera angle is orthographic, not a solved photographic overlay.'),
        (['side_r.png','side_R.png','side_right.png','reverse_side.png'], 'Opposite side. Undocumented selected-date details remain inferred.'),
        (['end_A.png','end_a.png'], 'End A. The end framing is based on family construction and original diagram, not a dated target end photograph.'),
        (['end_B.png','end_b.png'], 'End B. No undocumented target markings are applied.'),
    ]:
        add_view(story, root, names, caption, 43*mm, required=True)
    story.append(p('The prototype photographs and full scanned books are cited, not republished in this package. records/photo_trace_B787148.json preserves the tracing inputs, homography, landmarks and uncertainty. Calibration body span/eaves are assumptions; their use in the trace cannot then validate the same dimensions.', 'small'))

    section(story, '05A / Roof and underframe views')
    add_view(story, root, ['roof.png'], 'Roof view. The analytic circular shell is distinct from fine inferred seam detail and from display tessellation.', 46*mm, required=True)
    add_view(story, root, ['underframe.png','underside.png'], 'Dedicated ferry underframe. The long frame, bearings and separate equipment are new ferry geometry; hidden equipment positions remain inferred.', 70*mm, required=True)
    add_view(story, root, ['brake_detail.png'], 'Air and vacuum equipment close view. VJ002A supports both braking systems by design; exact selected-wagon arrangement and serviceability remain unverified.', 63*mm, required=True)

    section(story, '05B / Photographic comparison')
    add_view(story, root, ['photo_comparison.png'], 'Approximate model angle for comparison with P01, B787148 at Willesden on 28 June 1986. This is not a calibrated photographic overlay.', 78*mm, required=True)
    add_view(story, root, ['door_detail.png'], 'Observed-side door, framing and vent detail in the model. The later-sheet opening controls the CAD; the original/later doorway discrepancy remains unresolved.', 76*mm, required=True)
    story.append(p(f'The four-point photographic trace uses an inferred exterior span and eaves height. Its approximate door landmarks give a span around 53 mm, while the adopted later-sheet opening is 54.003 mm and the model leaf is {door_leaf_width:.3f} mm including overlap. Landmark meaning, overlap and projection have not been resolved well enough to reconcile those values. The comparison is qualitative; it does not remove the 3962/4115 mm drawing conflict or establish an exact photographic match.', 'small'))

    section(story, '06 / Livery and markings')
    proof = root/'livery/BR_Ferry_Van_R01_B787148_Placement_Proof.png'
    if proof.exists():
        story.extend([image_fit(proof,55*mm),p('Observed-side artwork placement proof. This is a model paint/transfer guide, not a photograph or evidence of the unseen side.', 'caption')])
    story.append(p('P01 supports a red upper area, grey lower body, the outlined Railfreight treatment and the BR double arrow, with VJX and the domestic number. It does not support literal Speedlink lettering or Railfreight International wording. The artwork omits unresolved small text. The visible side receives the documented arrangement; no matching reverse-side transfer sheet is asserted.'))
    story.append(p('The BR symbol reuses the established VBB/VBA outline proportions with a new uniform scale and position; this artwork reuse is recorded separately from physical component geometry. Lettering uses outlined Nimbus Sans as an approximate substitute, not an authenticated Rail Alphabet font. The SVG needs no installed font for display, but the supplied generator requires the documented source font to reproduce it.'))
    story.append(table([
        ['Paint / artwork step', 'Instruction / qualification'],
        ['Separate parts', 'Paint body, doors, roof, frame and equipment separately where practical. Keep locating faces, bearing seats, screw/nut pockets and magnet mating surfaces free of paint build-up.'],
        ['Division height', 'Observed red/grey boundary is approximately Z=35.665 mm, with about +/-0.6 mm tracing uncertainty. Its reference is the native rail datum, not a guessed offset from a support raft.'],
        ['Colours', 'Red/grey/roof/frame colours in the render are approximations from a dated scan. No calibrated colour swatch or verified paint formula was obtained.'],
        ['Observed small fittings', 'P01 supports yellow on all four visible-side ferry securing straps/eyes and a light-metal/white long door grip. Corrected eye tracing suggests Z=12.83-12.97 mm, adopted 12.9 mm with about +/-0.7 mm uncertainty. Reverse colour remains unverified.'],
        ['Transfer scale', 'Use the physical dimensions in the SVG, disable fit-to-page scaling and measure a printed test ruler. White/light outlines require a suitable transfer process; transparency cannot print white on an ordinary printer.'],
        ['Application', 'Print a plain-paper placement proof first; then test a sample transfer on painted scrap. Thickness, opacity, adhesion, varnish response and physical application: NOT RUN.'],
    ], [1,3]))

    section(story, '07 / Manufacturing plan')
    story.append(table([
        ['Process', 'Starting specification', 'Evidence / status'],
        ['Visible parts', 'Formlabs Form Studio 1; 200 x 125 x 235 mm. Alpha Model Resin, 50 micrometre layer candidate.', 'Printer and candidate material compatibility supported by official page [M01]. User resin and chosen settings unconfirmed.'],
        ['Hidden floor / carriers', 'Bambu Lab X1C; PLA trial; 0.4 mm nozzle / 0.12 mm layers in current build notes.', 'X1C user preference established. PLA/nozzle/layer choice is a job trial, not a proven fit.'],
        ['Metal detail', '0.35 mm handles, 0.25 mm operating cables; 0.45 mm air / 0.65 mm vacuum pipe candidates; brass or suitable wire.', 'Durable alternatives to unsupported resin. Exact pipe route and hardware bends partly inferred.'],
        ['Wall choices', f'Body 1.00 mm; roof radial shell 0.85 mm; door {door_thickness:.2f} mm; floor 1.60 mm; spring leaves 0.18 mm on support bands.', 'Manufacturing choices. Physical survival, curing distortion and minimum reliable feature size untested.'],
    ], [1,1.8,2.2]))
    story.append(p('Delicate sections need special trial handling. Eight BRep sections just inside the four buffer rims measure 0.228149 mm axial material; the analytic edge limit is 0.227500 mm. Selected supported leaf bands measure 0.18 mm, solebar webs 0.55 mm and flanges 0.30 mm. The audit also measures 180 exposed body fastener faces at 0.26 mm diameter and 0.12 mm projection. See records/detail_thickness_audit.json for coverage; this is not a global minimum-wall analysis.', 'small'))
    story.append(p('These digital dimensions do not establish resin reproduction, cured strength or handling durability. Print and assess the coupons and representative delicate parts before a full production print. Physical printing, cure and strength tests remain NOT RUN.', 'small'))
    story.append(p('For body and roof, begin at a 25-degree tilt about native Y, with the interior/underside facing primary support contacts. Keep visible panel, vent and roof crown surfaces away from heavy support contacts. Support density, touch points and peel stability still require inspection in the chosen slicer. The tilt is an engineering starting point, not an already prepared print job.'))
    story.append(p('The body has open top and bottom; remove the roof for washing and inspection. The separate roof is an open shell. Keep all temporary openings clear during washing and curing; inspect blind magnet/bearing pockets for residue before final cure. Separate parts allow support removal and local finishing without trapping resin in a sealed wagon.'))
    story.append(p('Cure long body and roof parts on suitable straight support fixtures after the manufacturer\'s wash procedure. Protect locating lips and thin edge details. No measured shrinkage factor is supplied: use 1.000 scale initially as an unvalidated baseline, measure cured coupons, then adjust explicit fit parameters rather than disguising a print process error as a prototype dimension.'))
    largest = sorted(orientation['parts'], key=lambda i: i['reserved_bbox_mm'][0], reverse=True)[:4]
    story.append(table([['Part / orientation', 'Tilted box X/Y/Z mm', 'With reserve X/Y/Z mm', 'Nominal volume fit']] +
                       [[i['id'], ' / '.join(f'{v:.1f}' for v in i['tilted_bbox_mm']),
                         ' / '.join(f'{v:.1f}' for v in i['reserved_bbox_mm']), 'PASS' if i['nominal_fit'] else 'FAIL'] for i in largest], [1.5,1.2,1.2,.9]))
    story.append(p('The reserve is 5 mm at each X/Y edge, 8 mm below for supports/raft, and 5 mm above. The calculation rotates each actual component bounding box and checks it against the nominal build volume. It proves only that this conservative geometry envelope fits; no supports, wash/cure process, slice layers or printer job were tested.', 'small'))

    section(story, '08 / Fit definitions, coupons and hardware')
    story.append(table([
        ['Interface', 'Definition and trial value'],
        ['Roof/body and locator clearance', 'JointClearance=0.15 mm PER SIDE. A two-sided linear width therefore gains 0.30 mm total; a round locator gains 0.15 mm RADIAL / 0.30 mm DIAMETRAL.'],
        ['Magnet recess', '3.0 mm nominal magnet, 3.2 mm bore: 0.10 mm RADIAL / 0.20 mm DIAMETRAL. Axial seat depth includes a separate approximately 0.10 mm total allowance; measure the actual recess/part after curing.'],
        ['Door panel offset', f'DoorFaceGap={door_face_gap:.2f} mm TOTAL face-to-face gap between side plywood plane and rear of door leaf. It clears projecting frame detail and is not a per-side allowance.'],
        ['Nut pocket', 'M1.6 nut nominal 3.2 mm across flats plus 2 x 0.15 mm JointClearance, giving 3.5 mm pocket across flats. Verify chosen nuts before fitting.'],
        ['Screws', 'M1.6 body clearance 1.8 mm DIAMETER; carrier pilot 1.25 mm DIAMETER. Pilots have no printed thread: hand-tap and test on the FDM coupon.'],
        ['Bearing seats', '2.15 mm DIAMETER x 2.8 mm axial depth; flange seat 3.2 mm DIAMETER x 0.4 mm axial depth. These are provisional cup dimensions, not measured purchased parts.'],
        ['Wheelset envelope', '13.1 mm tread diameter, 26 mm axle tip-to-tip, 14.5 mm back-to-back, 2.5 mm tread width, 0.6 mm flange-depth envelope. Actual profile/cone/endplay are unconfirmed.'],
    ], [1.1,2.9]))
    story.append(p('The 22.0 mm bearing-mouth spacing and 26.0 mm axle assumption imply about 2.0 mm engagement at each end before endplay. Blind bore depth alone does not establish this: the bought bearing\'s internal cone controls where the pinpoint runs. Measure the actual axle, bearing body, flange, cone depth and free rotation, then update the native interface parameters.'))
    story.append(p('The nominal track assumption is 16.5 mm OO. The user\'s exact wheel/track standard and pointwork clearances are unconfirmed. The 14.5 mm back-to-back and 0.6 mm flange-depth envelopes are provisional bought-part assumptions, not certification to a finescale standard.', 'small'))
    story.append(table([
        ['Coupon', 'What to determine after curing / cooling'],
        ['90_DetailCoupon', '0.20/0.26/0.32/0.40 mm heads and ribs; 0.10/0.15/0.20 mm reliefs; slots with 0.10/0.15/0.20 mm per-side clearances. Check after primer as well as bare.'],
        ['91 / 92_RoofFit', 'Actual male roof slice and female body section. Compare insertion, paint allowance and magnet alignment before a full body/roof print.'],
        ['93_BearingCoupon', '2.05/2.15/2.25 mm blind bearing bores. Use the bought brass bearing and inspect retention, cracking and press fit.'],
    ], [1,3]))
    story.append(p('All physical coupon tests are NOT RUN. Once tested, record material batch, orientation, layer/exposure/nozzle settings, wash/cure cycle, measured dimensions, fit outcome and final chosen parameter. Do not convert a coupon label into a validated tolerance.', 'small'))

    section(story, '09 / Assembly and service access')
    story.append(ServiceStack())
    story.append(p('Dry-assemble the full structure before paint. The removable roof opens the whole length; four body/floor bolts and four independent carrier fixings preserve wheelset servicing. Retain tiny items during assembly and check magnet polarity before adhesive cures.'))
    steps = [
        ('1. Validate bought interfaces', 'Measure two wheelsets, four bearings, ten M1.6 screws, four M1.6 nuts and four 3 x 1 mm magnets. Print/test coupons. Adjust seats, endplay and clearances through Parameters before the final print.'),
        ('2. Finish and paint main parts', 'Remove supports from hidden faces; wash/cure fully; dress only necessary joint faces. Keep body/roof straight during cure. Mask threads, nut seats, bearing bores, magnets and locating lips.'),
        ('3. Prepare roof retention', 'Install two magnets in the body bridges and two in the roof bosses, forming two opposing pairs. Use adhesive compatible with cured resin and the magnets. Verify polarity, flushness and retention before final bonding.'),
        ('4. Install carriers and wheelsets', 'Fit four brass bearings in the four carriers. Place each bought wheelset between its carrier pair. Secure each carrier through the floor with one M1.6 screw into its prepared pilot. Confirm free spin and actual axle endplay; do not force the axle between fixed resin cosmetic boxes.'),
        ('5. Build the long underframe', 'Locate headstocks and solebars against the floor datums; dry-fit buffer heights and frame squareness. Bond fixed frame components with a suitable adhesive. Add the cosmetic suspension units after confirming separation from bought running parts.'),
        ('6. Fit equipment and metal detail', 'Secure the air and vacuum packs with one M1.6 screw each through their plates into prepared floor pilots. Add tread-brake yokes and handbrake parts using small accessible adhesive attachments where no screw joint exists. Form wire handles/pipes and end hoses. Keep carrier screws and axle release paths clear.'),
        ('7. Install couplings', 'Trial the chosen bought screw couplings through the 1.4 x 2.0 mm headstock slots. The final tail, spring, keeper and retention geometry depend on the purchased part and have not been verified. Secure the actual coupler using a suitable retained tail/keeper after testing; the CAD rings are reference envelopes only.'),
        ('8. Join body and floor', 'Seat four M1.6 nuts in the body feet. Attach the floor using four M1.6 screws from below into those nuts. Select screw lengths by actual stack measurement; no tip may break through a visible panel. Keep the four fixings accessible.'),
        ('9. Complete paint and transfers', 'Apply the observed-side markings and test protective finish on scrap first. Fit the separately painted closed doors to their locating pins with controlled adhesive. Fit buffers and fragile detail last, retaining replacement parts.'),
        ('10. Final checks and roof', 'Check rolling resistance, screw security, coupling movement and wheel/brake clearance before clipping the magnet-retained roof into place. Record the physical results. No running or durability claim follows from a static assembled view.'),
    ]
    for heading, body in steps:
        story.extend([p(heading, 'h2'), p(body)])
    story.append(p('Service sequence: lift the roof; access the upper floor and release both carrier screws for that axle; support the axle and lower the wheelset with its two carriers. Air and vacuum packs each have their own M1.6 screw for removal. For wider access, remove the four body/floor screws and lift the body. Do not use fine springs, levers or ferry lugs as handles. This is the designed access route; a physical servicing trial remains NOT RUN.', 'small'))

    section(story, '09A / Service interfaces in the model')
    add_view(story, root, ['roof_interface.png'], 'Roof/body interface: two opposing magnet pairs and internal locating lips. Keep adhesive and paint off the sliding mating faces; verify cured coupon fit.', 86*mm, required=True)
    add_view(story, root, ['bearing_interface.png'], 'Independent bearing carrier and floor interface. The sampled digital removal route lowers the wheelset with both carriers after releasing their screws. Bought bearing cone depth and wheelset endplay need measurement.', 86*mm, required=True)
    story.append(p('These are views of the delivered model. They illustrate intended access and geometry, not a completed physical assembly or a claim that the provisional bought hardware fits.', 'small'))

    section(story, '10 / Parts, materials and retention')
    story.append(table([
        ['Item', 'Quantity / candidate', 'Qualification'],
        ['Printed parts', f'{len(physical)} model parts; {len(coupons)} coupons', 'Use separated process-labelled exports; do not print bought-reference envelopes.'],
        ['Body-to-floor fasteners', '4 M1.6 screws + 4 M1.6 hex nuts', 'Screw length to actual stack; 1.8 mm clearances and 3.5 mm AF trial traps.'],
        ['Carrier fasteners', '4 M1.6 screws', 'One per carrier; prepared 1.25 mm pilots. Physical thread strength untested.'],
        ['Brake-pack fasteners', '2 M1.6 screws', 'One each for air and vacuum equipment plates into prepared floor pilots. Ten M1.6 screws total across model.'],
        ['Roof magnets', '4 magnets, nominal 3 mm diameter x 1 mm', 'Two opposing pairs. Polarity and adhesive fit to test.'],
        ['Wheelsets / bearings', '2 nominal 13.1 mm wheels / 26 mm axles; 4 brass bearings', 'Supplier, actual pinpoints and seat geometry unconfirmed.'],
        ['Couplings', '2 bought international/U-type screw couplings', 'Final mounting and spring/keeper retention unconfirmed.'],
        ['Wire / brass', '0.25, 0.35, 0.45 and 0.65 mm candidates', 'Operating cables, handles and brake pipes respectively; bend templates from model only where evidence supports route.'],
        ['Adhesive / finishing', 'Resin/metal-compatible adhesive; primer; red, grey, roof and frame finishes; decal medium and varnish', 'Product/material interactions and applied paint thickness untested.'],
        ['Ballast', 'Optional cut metal within the open floor pocket', 'Final mass and distribution not prescribed or physically evaluated. Keep electrically clear of wheelsets.'],
    ], [1.2,1.5,2.3]))
    add_view(story, root, ['exploded.png','exploded_isometric.png'],
             'Exploded view of the same linked component definitions. Displacements are presentation only; export parts from their definitions.', 100*mm, required=True)

    section(story, '11 / Long-wheelbase curve assessment')
    story.append(CurveFigure())
    story.append(p('Assume two axle centres lie on the circular track-centre line, 104.986877 mm apart. The body is a rigid chord. Let a be half the wheelbase, b half the 183.937008 mm length over buffers, and R the track radius. The chord centre lies at d=sqrt(R²-a²) from the curve centre. Centre throw is R-d; outward throw of a longitudinal station x is sqrt(d²+x²)-R. Axle angular mismatch is asin(a/R).'))
    story.append(table([['Radius mm', 'Axle angle deg', 'Centre in mm', 'Buffer out mm', 'Hook out mm', 'Adjacent yaw deg']] +
                       [[str(i['radius_mm']),f"{i['axle_angle_degrees']:.2f}",f"{i['centre_throw_in_mm']:.2f}",
                         f"{i['buffer_station_throw_out_mm']:.2f}",f"{i['hook_station_throw_out_mm']:.2f}",
                         f"{i['adjacent_body_angle_degrees']:.2f}"] for i in curve['radii']], [1,.95,.95,1,1,1.1]))
    story.append(p('The buffer-face overhang beyond an axle is 39.475 mm. The provisional CAD coupling station is 2 mm beyond each headstock, giving 33.339 mm beyond an axle; this is not a measured bought-coupler pivot. The adjacent-body angle assumes equal wagons with buffer-centre stations meeting geometrically on one curve, without extra slack or compression. It is an indicator for coupling articulation, not a buffer-locking simulation.'))
    story.append(p('At R600 the rigid-axle angle is about 5.02 degrees and the buffer station throws approximately 4.73 mm outside the track-centre circle. Fixed axles, flange profile, gauge, actual back-to-back, endplay and the long wheelbase may bind on tighter curves. This carrier design has no claimed steering or compensation mechanism. Prototype minimum curve 2.5 chains scales to R660, but does not certify R660 model operation [D01].'))
    story.append(p('The user\'s minimum radius, points, reverse curves and adjacent vehicles are unconfirmed. Test the completed wagon first on straight track, then large-radius curves, then the tightest intended curve and pointwork at low speed. Check for flange climb, bearing drag, buffer locking, coupling travel and overhang clearance. Track-running capability, recommended minimum radius and haulage reliability remain NOT RUN.'))

    section(story, '12 / Editing and native construction')
    story.append(p('The FCStd master contains stock FreeCAD feature history and spreadsheet expressions. Source scripts build that history, but ordinary editing must work by changing Parameters and recomputing the saved document. It must not depend on rerunning build_ferry.py or an unavailable Python proxy. Read the separate verification report for measured parameter changes, restoration, clean reopen and regeneration outcomes.'))
    story.append(table([
        ['Document group', 'Purpose'],
        ['00 Read first', 'Subject, datums, editing, manufacture and evidence notes.'],
        ['01 Native feature history', 'Primitives, analytic circles/ovals, sketches, cuts and unions that construct the final parts.'],
        ['02 Printable components', 'One authoritative final definition per physical component.'],
        ['03 Assembled / 04 Exploded', 'App::Links to those same component definitions. Explode changes presentation placements only.'],
        ['05 Bought hardware envelopes', 'Wheelsets, pipes and coupling references; excluded from physical-part exports.'],
        ['06 Actual fit and detail coupons', 'Trial geometry for interfaces and detail survival.'],
    ], [1.3,2.7]))
    story.append(p('Useful driving controls include FrameLength, Wheelbase, RoofRise, Wall, RoofThickness, JointClearance and the bought-bearing dimensions. Stay within the supplied inventory ranges and test the intended effect. Scale, InsideLengthPrototype and OverallWidth are informational. WireDiameter records nominal stock size; the individual wire features use explicit 0.25/0.35 mm sizes, so that entry is not a geometry driver. Scale alone does not rescale the model. Derived roof radius/eaves retain expressions; Explode is presentation only and RailfreightBandBottom is paint only.'))
    story.append(p('For a trial edit, save a separate copy; change one principal or interface control; recompute; measure both geometry and mating parts; inspect all linked arrangements; then restore or intentionally version the change. A successful recompute message alone does not establish a suitable wall, fit or curved profile.'))
    story.append(p('Display target: View Deviation 0.01% and Angular Deflection 5 degrees. Standard mesh target: absolute deflection 0.01 mm, 5 degrees, Relative=False. A selective 0.005 mm / 2 degree export may be used only where documented. These are tessellation settings, not global measured maximum error or printer accuracy. The roof and buffer shapes require analytic-surface checks separately from their display and mesh.'))
    story.append(p('The saved display metadata and actual-mesh previews are separate evidence. The native per-face colours approximate a red/grey boundary where a single face spans both areas; exact observed-side artwork is supplied as SVG/PNG and in the mesh renders. No raised lettering is added. A working native OpenGL opening-view capture was unavailable, so native visual-opening and GUI appearance-reopen inspection remain NOT RUN.'))
    story.append(p('For unchanged source regeneration in a complete project copy, run build_ferry.py --native-only, then restore_view_metadata.py and verify_view_metadata.py. The view template contains only GUI metadata and appearance assets; restoration checks names/types and preserves native archive members byte-for-byte. Use configure_view.py to author a fresh view template for intentional topology changes, then repeat verification. README.txt gives the complete command order.', 'small'))
    section(story, '13 / Exports and compatibility')
    story.append(table([
        ['Delivered representation', 'Units, orientation and intended use'],
        ['FCStd master', 'Editable native history at rail datums, with linked arrangements and separate bought-reference/coupon groups.'],
        ['STEP assembly / parts', 'Geometry exchange in millimetres at the rail datums. Assembly omits coupons and bought reference envelopes. It does not carry native feature history.'],
        ['Process-folder STL files', 'One physical component per file, model millimetres, centred in XY with minimum Z=0. Floor is inverted; carriers/doors have initial X-axis rotations. Final supports and tilt remain slicer work.'],
        ['Assembly-folder STL files', 'Source placements for comparison/rendering. Bought-reference envelopes are expressly labelled; do not manufacture them.'],
        ['Resin / FDM 3MF layouts', 'Separate named component meshes in millimetres. General geometry layouts can exceed a single printer build plate; they are not supported, sliced or assigned a validated resin/printer profile. Select and reorient actual parts for each job.'],
    ], [1.3,2.7]))

    story.append(p('Existing-model comparison', 'h2'))
    story.append(p('The actual seven existing native models and their sources/records were inspected, including VEA Vanwide R02 and VGA R03. They are completed existing projects. The audit opened/recomputed the seven masters in FreeCAD 1.0 / OCCT 7.8.1, recorded no native errors or custom proxies, and preserved their hashes. Original donor geometry is retained. See records/donor_audit for the full archive, native inspection and source-evidence records.'))
    story.append(table([
        ['Project', 'Frame / wheelbase mm', 'Roof / width / height comparison'],
        ['VBB R02, VBA R01, VAA R01, VCA R01', '134.003 / 83.005', 'Roof width 35.328; roof height 49.160.'],
        ['VDA R01', '133.990 / 82.940', 'Roof width 35.328; roof height 49.147.'],
        ['VEA Vanwide R02', '70.000 / 40.000', 'Overall width 33.990; height 47.283.'],
        ['VGA R03', '168.241 / 118.110', 'Roof width 35.827; roof height 50.840.'],
        ['Ferry Van R01', '167.664 / 104.987', 'Body 31.8 and roof 32.4 inferred; crown 49.685 from later BR sheet.'],
    ], [1.7,1.2,2.1]))
    story.append(p('VBB/VBA contribute the native construction, independent bearing-block, accessible screw and linked-arrangement methods. The ferry van has its own long underframe, truss, geometry and dated evidence. No donor component has been approved for unchanged reuse. All physical ferry geometry is new; method reuse does not establish dimensional or equipment compatibility.'))
    story.append(table([['Category', 'Reuse decision'],
                        ['Unchanged parts', 'None. No complete donor physical component is dimensionally and historically certified for this wagon.'],
                        ['Modified donor parts', 'None in the delivered geometry. Reworking a donor mesh would not establish correct ferry equipment.'],
                        ['New parts', 'Every model part and coupon has a new ferry-project definition; its method/evidence fields identify shared practice and source limitations.']], [1,3]))

    section(story, '14 / Component provenance inventory')
    story.append(p('The table lists the 31 printable model/coupon definitions. records/component_provenance.csv additionally records all ten bought-reference definitions, giving 41 component records with source, compatibility decision and method provenance.', 'small'))
    rows = [['Part', 'Process / status', 'Evidence and method']]
    for i in manifest['parts']:
        rec=component_records.get(i['id'],{})
        basis=rec.get('evidence_source',i.get('basis',''))
        basis+='\n'+rec.get('reason','') if rec.get('reason') else ''
        rows.append([i['id'] + '\n' + i.get('description',''), i['process'].upper()+'\n'+i.get('provenance','new').upper(), basis])
    story.append(table(rows, [1.7,.8,2.5]))
    story.append(p('Bought-reference envelopes are not printed components: ' + ', '.join(i['id'] for i in manifest['references']) + '. Their detailed geometry is illustrative and does not replace measurement of the selected parts.', 'small'))

    section(story, '15 / Parameter inventory')
    story.append(p('Values are model millimetres unless stated otherwise. Baselines come from the delivered build manifest; roles come from records/parameter_inventory.csv. An expression is a driven relationship. Informational entries do not become geometric controls merely because they appear in the spreadsheet.'))
    rows = [['Parameter', 'Baseline', 'Role / evidence / edit scope']]
    for name,val,basis,note in manifest['rows']:
        if isinstance(val,float): val=f'{val:.6f}'.rstrip('0').rstrip('.')
        role=parameter_records.get(name,{}).get('role','See source notes')
        rows.append([name,str(val),role.upper()+'\n'+basis+'\n'+note])
    story.append(table(rows,[1.3,1.05,2.65]))

    section(story, '16 / Sources and outstanding checks')
    story.append(p('Sources are classified by their role. The actual drawings were inspected; references mentioned inside them were not automatically treated as inspected. Photographic inference and manufacturing decisions remain separate from their calibration inputs. Full original photographs and scanned books are not bundled.'))
    for code,desc,url in SOURCES:
        story.append(p(f'<b>[{code}]</b> {escape(desc)}', markup=True))
        story.append(p(f'<link href="{escape(url)}" color="#56616b">{escape(url)}</link>', 'url', markup=True))
    story.append(p('Outstanding prototype questions', 'h2'))
    story.append(p('Revenue operation on 28 June 1986; exact individual UIC mapping; selected-date reverse/end photographs; individual suspension conversion; actual brake serviceability; hidden brake layouts, exact pipe routing and end cock/keeper details beyond the hose envelopes; original versus later doorway and buffer-height changes. These limits prevent an unqualified claim that every aspect of the requested dated revenue wagon has been established.'))
    story.append(p('Outstanding physical checks', 'h2'))
    story.append(p('Confirm material and bought hardware; print and measure coupons; slice/support the actual final parts; print/wash/cure; inspect distortion and detail; dry-assemble and measure bearing endplay/retention; trial coupling keeper; apply transfer sample; check servicing; then run on the intended track and pointwork. All these physical activities remain NOT RUN in this delivery.'))
    Doc(output, 'Engineering and assembly guide').build(story)
    return output


def stringify(value):
    if isinstance(value,(dict,list)): return json.dumps(value,ensure_ascii=False,indent=2)
    return str(value)


def make_verification(root, record):
    checks = record.get('checks')
    if not isinstance(checks,list) or not checks:
        raise ValueError('Verification input must have a non-empty checks list; no inferred PASS entries are generated.')
    allowed={'PASS','FAIL','NOT RUN','NOT APPLICABLE'}
    for i in checks:
        if i.get('status') not in allowed:
            raise ValueError('Explicit standard status needed for every check: '+str(i))
    output=root/'reports/BR_Ferry_Van_R01_Verification_Report.pdf'
    story=[p('BR Ferry Van R01','title'),p('Verification report\nMeasured digital results and outstanding checks','subtitle')]
    story.append(p('This report records the explicit evidence supplied by the project validation tools. It does not infer performance from the appearance of the model. PASS applies only to the stated check and coverage; a digital result does not validate a physical process.'))
    story.append(p('Very small comparison tolerances are internal CAD consistency criteria. They are not prototype measurement uncertainty, a global mesh-error bound or printer accuracy. Published scale conversions, inferred details and provisional manufacturing fits retain their separate evidence limits.', 'small'))
    if record.get('overall_status'):
        story.append(p(str(record['overall_status']),'h2'))
    for key in ['runtime','scope','configuration','verification_date','record_sha256']:
        if key in record: story.append(p(key.replace('_',' ').title()+': '+stringify(record[key]), 'small'))
    counts={s:sum(c['status']==s for c in checks) for s in ['PASS','FAIL','NOT RUN','NOT APPLICABLE']}
    story.append(table([['Status','Count','Meaning'],['PASS',counts['PASS'],'Recorded check met its stated criterion.'],
                       ['FAIL',counts['FAIL'],'Criterion not met; see effect and disposition.'],
                       ['NOT RUN',counts['NOT RUN'],'Not executed or required evidence unavailable.'],
                       ['NOT APPLICABLE',counts['NOT APPLICABLE'],'Outside this design/check scope with stated reason.']],[1,.7,3]))
    story.append(p('Prototype and physical qualification','h2'))
    story.append(p('The photographed B787148/VJX/red-grey condition is documented, but actual revenue duty, individual UIC correspondence and complete selected-date equipment are not established. Physical printing, curing, assembly fit, transfer application and running remain NOT RUN unless a specific evidence entry below states that they were performed.'))
    section(story,'01 / Verification results')
    for idx,c in enumerate(checks,1):
        story.append(p(f"{idx:02d}. {c.get('name',c.get('check','Unnamed check'))}  /  {c['status']}",'h2'))
        ordered = ['method','criterion','result','measured','evidence','coverage','limitations','disposition']
        ordered += [k for k in c if k not in ordered and k not in ['name','check','status']]
        for key in ordered:
            if key in c and c[key] not in ['',None,[]]:
                value=stringify(c[key])
                story.append(p(f'<b>{key.title()}.</b> {escape(plain(value)).replace(chr(10),"<br/>")}', 'small', markup=True))
    outstanding=record.get('outstanding',[])
    if outstanding:
        section(story,'02 / Outstanding checks and limitations')
        for i in outstanding:
            if isinstance(i,dict):
                story.append(p(i.get('name','Outstanding item'),'h2'))
                story.append(p(stringify(i)))
            else:story.append(p(str(i)))
    source_file=record.get('_input_filename','records/report_verification.json')
    story.append(p('Machine-readable evidence source: '+source_file+'. Keep the raw detailed records with this report; the summary does not supersede their measured values or coverage.','small'))
    Doc(output,'Verification report').build(story)
    return output


def auxiliary(root, manifest=None):
    if manifest is None:
        manifest = load(root/'records/build_manifest.json')
    values = {r[0]:r[1] for r in manifest['rows']} if manifest else {}
    curve=curve_data()
    (root/'records/curve_clearance_assessment.json').write_text(json.dumps(curve,indent=2)+'\n')
    text=f"""BR FERRY VAN R01 - MANUFACTURING BRIEF

SUBJECT AND EVIDENCE
B787148, visibly VJX, at Willesden SW Sidings on 28 June 1986.
The red/grey condition is documented. Revenue operation on that date,
complete selected-date equipment and the exact UIC mapping remain unproven.
The preferred 1987-89 date range is not met. No departmental alternative
has been silently substituted. See prototype_dimensions_and_equipment.txt.

STANDARD AND BASELINE
BR 3D Modelling Reference Pack R01 core plus Fine-Detail Railway Models.
New, separate project. Preserve all accepted existing models. All physical
ferry geometry is new; native construction, serviceable carriers and linked
arrangements reuse established methods.

SCALE, DATUMS AND GEOMETRY
OO 1:76.2; millimetres; X longitudinal, Y transverse, Z above rail.
X=0 at vehicle centre; Z=0 at rail; photographed side L=-Y; end A=-X.
Later VJ002A baseline: wheelbase 104.986877 mm; headstocks 167.664042 mm;
over buffers 183.937008 mm; roof crown 49.685039 mm; extreme width 35 mm;
buffer centres 22.834646 mm.
Body width 31.8 mm, roof width 32.4 mm and rise 4.2 mm are inferred.
Original doorway 3962 mm conflicts with later 4115 mm: later value adopted.
Original buffer height 1065 mm conflicts with later 1048 mm: later adopted.

VISIBLE PARTS - RESIN
Formlabs Form Studio 1, nominal build volume 200 x 125 x 235 mm.
Alpha Model Resin at 50 micrometre layers is a compatible candidate.
User resin, exposure, cure cycle and measured shrinkage are unconfirmed.
An initial scale of 1.000 is an unvalidated baseline, not compensation data.

HIDDEN FLOOR AND CARRIERS - FDM
Bambu Lab X1C; PLA, 0.4 mm nozzle and 0.12 mm layers as a job trial.
Actual material and settings remain unconfirmed. Resin preference for visible
parts explicitly overrides the reference pack's original process defaults.

ORIENTATION, SUPPORTS AND ACCESS
Body/roof starting orientation: 25 degrees about native Y. Reserve 5 mm on
each X/Y side, 8 mm below for raft/supports, and 5 mm above. The record checks
rotated bounding boxes, not actual supports or sliced jobs. The geometry-only
3MF layouts are not single printer plates and may exceed build volume.
Protect visible surfaces; favour interior/underside support contacts.
Open body top/bottom and separate open roof allow washing and inspection.
Inspect blind recesses before cure. Keep long components straight during cure.

WALLS AND EXPLICIT ALLOWANCES
Body wall 1.0 mm; radial roof 0.85 mm; door {values.get('DoorThickness',0.65)} mm;
floor 1.6 mm. These are manufacturing choices, not prototype plate thicknesses.
Eight local buffer-rim sections measure 0.228149 mm axial material, with an
analytic edge limit 0.227500 mm. Supported leaf bands measure 0.18 mm;
solebar webs/flanges measure 0.55/0.30 mm. Body fastener faces measure
0.26 mm diameter x 0.12 mm projection (180 faces). See detail_thickness_audit.json
for selected coverage. Global minimum-wall analysis is NOT RUN. These thin
features need resin reproduction, curing, strength and handling trials;
none of those physical outcomes is established by the digital dimensions.
JointClearance 0.15 mm PER SIDE. Round locators: 0.15 mm RADIAL / 0.30 mm
DIAMETRAL allowance. Magnet bore 3.2 mm for 3.0 mm magnet: 0.10 mm RADIAL /
0.20 mm DIAMETRAL; axial depth is a separate allowance.
DoorFaceGap {values.get('DoorFaceGap',0.55)} mm is the TOTAL face-to-face offset.
M1.6 nut pocket: 3.5 mm across flats. Screw clearance: 1.8 mm DIAMETER.
Carrier pilot: 1.25 mm DIAMETER, with no printed thread; hand-tap and test.
Bearing seat: 2.15 mm DIAMETER x 2.8 mm axial depth; flange recess 3.2 mm
DIAMETER x 0.4 mm axial depth. All bought-part seat values are provisional.
Bearing mouths 22 mm apart and a 26 mm axle imply about 2 mm engagement per
side, but the bought cone depth/endplay must be measured.

HARDWARE AND MATERIALS
- Four M1.6 body/floor screws and four M1.6 nuts.
- Four M1.6 bearing-carrier screws. Select lengths from the actual stack.
- Two M1.6 brake-pack screws: one each for the air and vacuum plates.
  Total: ten M1.6 screws, plus the four body/floor nuts.
- Four nominal 3 x 1 mm magnets, two opposing pairs.
- Two bought wheelsets: nominal 13.1 mm wheels and 26 mm pinpoint axles.
- Four bought brass bearings, with dimensions and cone geometry to confirm.
- Two bought screw couplings. The 1.4 x 2.0 mm headstock slot is provisional;
  actual tail, spring, keeper and secure retention need the selected part.
- Wire candidates: 0.25 mm cables, 0.35 mm handles, 0.45 mm air pipe and
  0.65 mm vacuum pipe. Detailed hidden routes remain inferred.
- Compatible adhesive, primer, red/grey/roof/frame paint and transfer finish.
Paint body, doors, roof, frame and fittings separately where practical.
Keep bearing seats, nut/screw pockets, magnet seats and joints free of paint.

COUPONS
90_DetailCoupon: fine heads/ribs and 0.10/0.15/0.20 mm PER-SIDE joint slots.
91/92_RoofFit: actual roof/body mating sections.
93_BearingCoupon: 2.05/2.15/2.25 mm bearing bores.
Test cooled/cured parts and, where relevant, after primer. Record material
batch, layer/exposure/nozzle, cure cycle, dimensions and fit outcome.
All physical coupon checks remain NOT RUN.

ASSEMBLY AND SERVICING
Lift the magnet-retained roof for access. Four M1.6 screws into captive nuts
join body and floor. For wheelset removal, release both carrier screws for
that axle and lower the wheelset together with its two carriers.
Fixed solebars/headstocks use adhesive faces. Air and vacuum packs each have
one M1.6 retaining screw. Smaller fitting attachments are not all screw retained.
Do not obstruct carrier screws or axle release.
Dry-assemble first, then paint and fit fragile details last. Test magnet
polarity before adhesive cures. See illustrated guide for the assembly order.

CURVES AND COUPLINGS
See curve_clearance_assessment.json for R600/R660/R900/R1200 calculations.
These describe the rigid chord, end throw and angles only. The user's minimum
radius is unconfirmed. The scaled prototype R660 minimum does not validate
model running. No steering/compensation is claimed. Trial bearing drag,
flanges, coupling articulation, buffer locking, reverse curves and pointwork.

ACCEPTANCE STATUS
Physical printing, washing, curing, assembly fit, transfer application and
track running: NOT RUN. Geometry-only 3MF files are not prepared slicer jobs.
Digital results are recorded separately; file existence does not mean PASS.
"""
    (root/'records/manufacturing_brief.txt').write_text(text)
    return root/'records/manufacturing_brief.txt'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project-root',type=Path,default=ROOT)
    parser.add_argument('--engineering',action='store_true')
    parser.add_argument('--verification-json',type=Path)
    parser.add_argument('--auxiliary-only',action='store_true')
    args=parser.parse_args()
    root=args.project_root.resolve(); (root/'records').mkdir(exist_ok=True,parents=True)
    auxiliary(root)
    outputs=[]
    if args.engineering:
        manifest=load(root/'records/build_manifest.json',required=True)
        outputs.append(make_engineering(root,manifest))
    if args.verification_json:
        record=load(args.verification_json,required=True)
        record['_input_filename']=str(args.verification_json.resolve().relative_to(root))
        outputs.append(make_verification(root,record))
    if not (args.engineering or args.verification_json or args.auxiliary_only):
        parser.error('Choose --engineering, --verification-json, or --auxiliary-only; PDFs are not generated prematurely.')
    for q in outputs: print(q)


if __name__=='__main__':
    main()
