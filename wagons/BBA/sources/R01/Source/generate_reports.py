#!/usr/bin/env python3
"""Build the evidence-led BBA engineering guide from one editable content model.

Run with the primary Python runtime (ReportLab, Pillow and pypdf installed).
Native CAD is only read as bytes: this script does not open or modify FreeCAD.
The PDF, HTML and text share the same paragraphs, tables, captions and sources.
Final mode requires the named final records and hash-bound native illustrations.
Use --allow-incomplete only for a clearly labelled layout proof.
"""
from __future__ import annotations
import argparse, collections, csv, hashlib, html, json, math, re, sys
from pathlib import Path

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, Table, TableStyle, Image, Spacer
from pypdf import PdfReader

from report_content import ASSEMBLY_SECTIONS, assembly_text

BLUE = '#002B4C'
RED = '#C5352B'
GREY = '#EDF0F2'
INK = '#17242D'
ROOT = Path(__file__).resolve().parents[1]
PAGE_W, PAGE_H = A4
LEFT = RIGHT = 19 * mm
TOP = 27 * mm
BOTTOM = 19 * mm
WIDTH = PAGE_W - LEFT - RIGHT
HEIGHT = PAGE_H - TOP - BOTTOM
FONT_REG = 'BBARegular'
FONT_BOLD = 'BBABold'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def ascii_dashes(text):
    """Keep meaningful mathematical signs but avoid unreliable Unicode dashes."""
    return str(text).replace('\u2013', '-').replace('\u2014', ' - ').replace('\u2011', '-').replace('\u2212', '-')


def esc(text):
    return html.escape(ascii_dashes(text)).replace('\n', '<br/>')


def linked_sources(text, pdf=False):
    """Retain visible complete URLs and add actual PDF/HTML link annotations."""
    pieces=[];last=0;text=ascii_dashes(text)
    for match in re.finditer(r'https?://[^\s<>]+',text):
        pieces.append(esc(text[last:match.start()]))
        url=html.escape(match.group(0),quote=True)
        pieces.append(f'<link href="{url}" color="{BLUE}">{url}</link>' if pdf else f'<a href="{url}">{url}</a>')
        last=match.end()
    pieces.append(esc(text[last:]));return ''.join(pieces)


def fmt(value, digits=3):
    try:
        return f'{float(value):.{digits}f}'
    except (ValueError, TypeError):
        return str(value)


def register_fonts():
    files = []
    for label, weight in [(FONT_REG, 'Regular'), (FONT_BOLD, 'Bold')]:
        afm = Path('/usr/share/fonts/type1/urw-base35') / f'NimbusSans-{weight}.afm'
        pfb = Path('/usr/share/fonts/X11/Type1') / f'NimbusSans-{weight}.pfb'
        if not afm.exists() or not pfb.exists():
            raise FileNotFoundError('Install Nimbus Sans Type1 fonts or adapt the explicit font paths: ' + str(afm))
        face = pdfmetrics.EmbeddedType1Face(str(afm), str(pfb))
        pdfmetrics.registerTypeFace(face)
        pdfmetrics.registerFont(pdfmetrics.Font(label, face.name, 'WinAnsiEncoding'))
        files += [{'path': str(p), 'sha256': sha(p)} for p in [afm, pfb]]
    pdfmetrics.registerFontFamily(FONT_REG, normal=FONT_REG, bold=FONT_BOLD, italic=FONT_REG, boldItalic=FONT_BOLD)
    return files


def styles():
    return {
        'p': ParagraphStyle('Body', fontName=FONT_REG, fontSize=10.3, leading=13.2, textColor=colors.HexColor(INK), spaceAfter=7),
        'h': ParagraphStyle('Subhead', fontName=FONT_BOLD, fontSize=12, leading=14.5, textColor=colors.HexColor(BLUE), spaceBefore=4, spaceAfter=5),
        'source': ParagraphStyle('Sources', fontName=FONT_REG, fontSize=8.5, leading=10.5, textColor=colors.HexColor('#52616C'), spaceBefore=3, spaceAfter=5, splitLongWords=True),
        'caption': ParagraphStyle('Caption', fontName=FONT_REG, fontSize=8.5, leading=10.5, textColor=colors.HexColor('#43525C'), spaceAfter=8),
        'cell': ParagraphStyle('Table', fontName=FONT_REG, fontSize=9, leading=11.2, textColor=colors.HexColor(INK), splitLongWords=True),
        'thead': ParagraphStyle('TableHead', fontName=FONT_BOLD, fontSize=9, leading=11.2, textColor=colors.white, splitLongWords=True),
        'callout': ParagraphStyle('Callout', fontName=FONT_BOLD, fontSize=10.1, leading=13, textColor=colors.HexColor(BLUE)),
        'code': ParagraphStyle('Command', fontName=FONT_REG, fontSize=9, leading=11.5, textColor=colors.HexColor(INK), splitLongWords=True),
        'title': ParagraphStyle('PageTitle', fontName=FONT_BOLD, fontSize=19, leading=22, textColor=colors.HexColor(BLUE), spaceAfter=12),
    }


def P(text): return {'kind': 'p', 'text': text}
def H(text): return {'kind': 'h', 'text': text}
def S(text): return {'kind': 'source', 'text': text}
def C(text): return {'kind': 'callout', 'text': text}
def Code(text): return {'kind': 'code', 'text': text}
def T(headers, rows, widths=None): return {'kind': 'table', 'headers': headers, 'rows': rows, 'widths': widths}
def I(name, caption, height=78): return {'kind': 'image', 'name': name, 'caption': caption, 'height_mm': height}
def Pg(title, *blocks): return {'title': title, 'blocks': list(blocks)}


class Records:
    def __init__(self, root, allow_incomplete):
        self.root = root
        self.allow_incomplete = allow_incomplete
        self.inputs = {}
        self.issues = []
        self.native = root / 'BR_BBA_R01.FCStd'
        self.native_hash = sha(self.native)
        self.view_config = self.read('records/view_configuration.json', required=False)

    def read(self, rel, required=True):
        path = self.root / rel
        if not path.exists():
            if required: self.issues.append('Missing ' + rel)
            return {}
        self.inputs[rel] = sha(path)
        return json.loads(path.read_text())

    def rows(self, rel):
        path = self.root / rel
        if not path.exists():
            self.issues.append('Missing ' + rel)
            return []
        self.inputs[rel] = sha(path)
        with path.open(newline='') as f: return list(csv.DictReader(f))

    def current_hash(self, h):
        if h == self.native_hash: return True
        v = self.view_config
        return (h == v.get('source_sha256_before') and self.native_hash == v.get('file_sha256_after')
                and v.get('changed_native_payload_members') == [] and v.get('changed_native_brep_members') == [])

    def bind(self, data, rel, keys):
        h = next((data[k] for k in keys if data.get(k)), None)
        if data and not self.current_hash(h): self.issues.append('Unbound or stale native hash: ' + rel)

    def image(self, name, provenance):
        path = self.root / 'views' / (name + '.png')
        if not path.exists():
            self.issues.append('Missing native illustration ' + name)
            return None
        record = next((v for v in provenance.get('views', []) if v.get('name') == name), None)
        if record is None:
            self.issues.append('No render provenance for ' + name)
            return None
        if record.get('sha256') != sha(path) or record.get('native_model_sha256') != self.native_hash:
            self.issues.append('Stale or changed native illustration ' + name)
            return None
        self.inputs[str(path.relative_to(self.root))] = sha(path)
        return path


def summarise_curve(curve):
    if not curve:
        return P('Curve, coupling and service-clearance results are awaiting the final record. Their status in this layout proof is NOT RUN.'), [], []
    sweeps = curve.get('native_bogie_sweep', [])
    minima = []
    for row in sweeps:
        for end, val in row.get('ends', {}).items():
            q = val.get('minimum_free_clearance_mm', val.get('min_free_clearance_mm'))
            if isinstance(q, (int, float)):
                minima.append((q, row.get('curve_direction_angle_deg'), end))
    if minima:
        q, a, end = min(minima)
        text = (f"The saved curve assessment reports {curve.get('status', 'NOT RUN')} for its stated bogie/body, coupling-arm and service-access scope. "
                f'The smallest recorded free bogie/body clearance is {q:.3f} mm at {a:.3f} degrees on end {end}. '
                'This is a finite sample with stated assumptions, not a proof of every intermediate angle or reliable track running.')
    else:
        text = f"The saved curve assessment reports {curve.get('status', 'NOT RUN')}. Read its individual scenarios and scope; no physical running acceptance is implied."
    return P(text), curve.get('buffer_pair_scenarios', []), minima


def curve_tables(curve):
    pairs = curve.get('buffer_pair_scenarios', [])
    same, reverse = [], []
    for radius in [600, 900, 1200]:
        samerow, revrow = [str(radius)], [str(radius)]
        for other in ['BR BBA R01', 'VBA 200586 R01 actual donor']:
            matched = [p for p in pairs if p.get('vehicles', [None, None])[1] == other and p.get('radius_mm') == radius]
            const = next((p for p in matched if p.get('scenario') == 'same_constant_curve'), {})
            gap = const.get('smallest_tested_buffer_gap_passing_mm')
            samerow.append(fmt(gap, 1) if gap is not None else 'NOT RUN')
            centre = next((p for p in matched if p.get('scenario') == 'immediate_reverse_curve' and p.get('joint_station_x_mm') == 0), {})
            passed = [s['prescribed_face_centre_gap_mm'] for s in centre.get('samples', []) if s['status'] == 'PASS']
            revrow.append(', '.join(fmt(x, 0) for x in passed) if passed else 'NONE' if centre else 'NOT RUN')
        same.append(samerow);reverse.append(revrow)
    return same, reverse


def build_pages(R):
    native = R.read('records/native_verification.json')
    parameter = R.read('records/parameter_verification.json')
    export = R.read('records/export_verification.json')
    export_manifest = R.read('records/export_manifest.json')
    occurrence = R.read('records/assembly_occurrence_readback.json')
    curve = R.read('records/curve_clearance_assessment.json')
    curve_binding = R.read('records/curve_scope_equivalence.json', required=False)
    kadee = R.read('records/kadee_17_gap_assessment.json')
    regen = R.read('records/regeneration_verification.json')
    regen_scope = R.read('records/regeneration_source_scope.json')
    render = R.read('records/render_provenance.json')
    section = R.read('records/section_measurements.json')
    usage = R.read('records/parameter_usage_audit.json')
    build = R.read('records/build_record.json')
    identity = R.read('records/prototype_identity.json')
    manifest = R.read('records/component_manifest.json')
    preservation = R.read('records/provenance/donor_preservation.json')
    dims = {r['dimension_id']: r for r in R.rows('records/dimensions_evidence.csv')}
    fidelity = R.rows('records/feature_fidelity_inventory.csv')
    R.rows('records/manufacturing_schedule.csv')
    R.rows('records/materials_list.csv')
    R.rows('records/component_provenance.csv')
    R.rows('records/parameter_inventory.csv')
    sources = R.rows('references/source_register.csv')
    msources = R.rows('references/manufacturing_sources.csv')
    R.bind(native, 'native_verification.json', ['source_sha256'])
    R.bind(parameter, 'parameter_verification.json', ['source_sha256'])
    R.bind(export, 'export_verification.json', ['native_sha256'])
    R.bind(occurrence, 'assembly_occurrence_readback.json', ['native_sha256'])
    R.bind(regen, 'regeneration_verification.json', ['source_master_sha256'])
    R.bind(render, 'render_provenance.json', ['native_model_sha256'])
    R.bind(section, 'section_measurements.json', ['source_sha256'])
    R.bind(usage, 'parameter_usage_audit.json', ['source_sha256'])
    for name,record in [('native_verification',native),('parameter_verification',parameter),
            ('export_verification',export),('assembly_occurrence_readback',occurrence),('regeneration_verification',regen),
            ('regeneration_source_scope',regen_scope),('render_provenance',render),
            ('section_measurements',section),('parameter_usage_audit',usage)]:
        if record.get('status')!='PASS':R.issues.append(name+' is not a completed PASS')
    if kadee and not R.current_hash(kadee.get('source_native',{}).get('sha256')):
        R.issues.append('Conditional Kadee buffer supplement is bound to an earlier native file')
    # Curve scope comparisons may prove that final detail changes do not touch swept geometry.
    if curve and not R.current_hash(curve.get('master_sha256')):
        bridge = curve_binding
        if not (bridge and bridge.get('status') == 'PASS'
                and bridge.get('checked_master_sha256') == curve.get('master_sha256')
                and R.current_hash(bridge.get('final_master_sha256'))):
            R.issues.append('Curve report uses an earlier native hash without a recognised final-scope comparison')
    statuses = {
        'Native definitions and dimensions': native.get('status', 'NOT RUN'),
        'Parameter/presentation challenges': parameter.get('status', 'NOT RUN'),
        'Final STEP/STL/3MF readback': export.get('status', 'NOT RUN'),
        'Independent regeneration': regen.get('status', 'NOT RUN'),
        'Bogie/coupling/service digital scope': curve.get('status', 'NOT RUN'),
        '14.22 mm buffer-overlap criterion': kadee.get('status', 'NOT RUN'),
        'Named thin-section measurements': section.get('status', 'NOT RUN'),
        'Individual 1987-89 condition': 'FAIL',
        'Printing, assembly, paint, running': 'NOT RUN',
    }
    process = lambda r: 'BOUGHT' if r.get('process') == 'METAL' else r.get('process', '')
    counts = collections.Counter(process(r) for r in manifest) if isinstance(manifest, list) else {}
    quantities = collections.Counter()
    for r in manifest if isinstance(manifest, list) else []: quantities[process(r)] += r.get('quantity', 1)
    sk = native.get('checks', {}).get('sketch_constraints', {}).get('count', 'unrecorded')
    linkcount = native.get('checks', {}).get('source_linked_presentations', {}).get('links', 'unrecorded')
    single_solids = sum(c.get('solids') == 1 for c in native.get('components', []))
    measured = lambda key: fmt(native.get('principal_dimensions', {}).get(key, {}).get('measured_mm', 'NOT RUN'), 6)
    physical = 'Physical printing, fit, assembly, paint, servicing and track running: NOT RUN.'
    dimensional_scope_text=('The eight dimensional changes form one combined challenge, with each effect measured and all values restored. '
        +('Only that completed, hash-bound stage was retained from an interrupted combined run; the remaining stages ran afresh. No earlier master supplies acceptance evidence.'
          if parameter.get('original_combined_process_exit_code') is not None else
          'The delivered-master dimensional stage runs in a fresh process, separately from the linked-geometry, presentation and interference stages. Their source hashes identify the exact tested configuration.'))
    dim_ids = ['length_over_headstocks', 'buffer_projection', 'length_over_buffers', 'bogie_centres', 'bogie_wheelbase', 'frame_width', 'extreme_width', 'deck_height', 'overall_height', 'buffer_height', 'buffer_spacing', 'inside_length']
    dimrows = []
    for key in dim_ids:
        row = dims.get(key)
        if row: dimrows.append([row['name'], row['prototype_value'], fmt(row['model_value_mm'])])
    # Accommodate the exact dimension IDs without substituting guessed data.
    if len(dimrows) < 10:
        mainkeys = ['length', 'buffer', 'pivot', 'wheelbase', 'frame_width', 'extreme_width', 'deck', 'height']
        dimrows = [[r['name'], r['prototype_value'], fmt(r['model_value_mm'])] for r in dims.values()
                   if r['evidence_category'] == 'Published or directly measured' and r['model_value_mm'] and any(k in r['dimension_id'] for k in mainkeys)][:14]
    view_caption = 'Native model view generated from the delivered definitions. Colours are presentation choices; physical finish and individual 1988 configuration remain unverified.'
    assembly = dict(ASSEMBLY_SECTIONS)
    # Content is intentionally page-structured: overflow is an error, never silently shrunk.
    same_curve_rows, reverse_curve_rows = curve_tables(curve)
    curve_scope_text=('The final release uses a targeted clearance amendment to the recorded 35-state sweep: '
        'moving solids, buffer shapes and pivot datums remain identical; the headstocks only lose material, '
        'and relocated hoses receive fresh conservative motion/service-envelope checks. This is not a new full sweep '
        'or a claim of byte-identical final geometry. The binding report preserves the original measured minimum and its limiting pair. '
        '[records/curve_scope_equivalence.json]'
        if curve_binding.get('schema')=='BBA-R01-targeted-curve-amendment-1' else
        'The final curve-scope comparison binds the final native geometry to the frozen swept master; it does not repeat or enlarge the measured sweep. [records/curve_scope_equivalence.json]')
    krows=kadee.get('scenarios',[])
    kconstant=[r for r in krows if r.get('scenario')=='same_constant_curve']
    kreverse=[r for r in krows if r.get('scenario')=='immediate_reverse_curve']
    overlap_failures=sum(r.get('face_overlap_lost',False) for r in kreverse)
    intersection_count=sum(len(r.get('native_intersections',[])) for r in krows)
    centred_sentences=[]
    for second,label in [('BR BBA R01','BBA/BBA'),('VBA 200586 R01 actual donor','BBA/VBA')]:
        rows=[r for r in kreverse if r.get('vehicles',[None,None])[1]==second and r.get('joint_station_x_mm')==0]
        lost=[fmt(r['radius_mm'],0) for r in rows if r.get('face_overlap_lost')]
        if lost:centred_sentences.append(label+' loses overlap at '+', '.join(lost)+' mm')
        for row in rows:
            if row.get('status')=='PASS':
                overlap=min(v['projected_face_overlap_mm'] for v in row.get('buffer_projection',[]))
                centred_sentences.append(label+' retains '+fmt(overlap,3)+' mm overlap at '+fmt(row['radius_mm'],0)+' mm')
    centred_text='At centred reversal, '+'; '.join(centred_sentences)+'. ' if centred_sentences else ''
    kadee_text=(f"The separate conditional 14.22 mm screen completed with {kadee.get('assessment_execution','NOT RUN')} execution. "
        'It uses hashed buffer BREP members extracted directly from the final native archive, with the preserved VBA extracts. '
        f"{sum(r.get('status')=='PASS' for r in kconstant)} of {len(kconstant)} constant-curve cases pass; {overlap_failures} of {len(kreverse)} immediate-reverse cases lose projected buffer-face overlap. "
        f"There are {intersection_count} native buffer-solid intersections. "+centred_text+
        'This is an adverse result against the stated buffer-overlap criterion, not proof that an actual Kadee installation collides, derails or cannot run. Shoulder seating, head articulation and physical fit remain NOT RUN.'
        if krows else 'The separate conditional 14.22 mm buffer supplement is awaiting its final measured record. Actual coupling fit and running remain NOT RUN.')
    meshes=export.get('mesh_checks',[])
    raw_reviews=[r['self_intersection_review'] for r in meshes if r.get('self_intersection_review',{}).get('raw_FreeCAD_hasSelfIntersections')]
    positive_gaps=[r.get('smallest_proven_separation_mm') for r in raw_reviews if r.get('smallest_proven_separation_mm') is not None]
    mesh_audit_text=(f"The {len(meshes)} delivered print meshes contain {sum(r.get('triangles',0) for r in meshes):,} triangles. "
        f"The largest measured volume difference is {100*max(r.get('relative_volume_delta',0) for r in meshes):.5f}%. "
        f"{len(raw_reviews)} meshes produced raw kernel intersection flags; {sum(r.get('unique_reported_pairs',0) for r in raw_reviews):,} unique pairs received the independent audit. "
        f"The smallest proven separating gap is {min(positive_gaps):.9f} mm. No unresolved pair or mesh repair is accepted."
        if meshes and positive_gaps else 'The final production mesh-warning audit is recorded with each actual mesh in export_verification.json; the earlier two-coupon example does not establish final whole-project acceptance.')
    pages = [
        Pg('BR BBA R01',
           C('Bogie steel carrier | Engineering guide | OO gauge 1:76.2'),
           I('assembled', view_caption, 100),
           H('An editable BBA engineering candidate'),
           P('The supplied model develops the original end-equipped BBA form with a structural open frame, perforated deck, new FBT6A bogies, removable running components and source-linked exploded presentations. This guide explains the evidence, engineering choices, assembly and measured digital checks that accompany it.'),
           C('Historical acceptance as one documented wagon in 1987-89: FAIL. The working number 910570 is identified in 1980; its requested-period condition is not established.'),
           P(physical),
           S('Construction standard: BR 3D Modelling Reference Pack R01, Fine-Detail Railway Models profile. Full inventories and test records accompany this guide.')),
        Pg('Using this guide',
           P('Read the dated-identity limit before treating the livery or detail as historical fact. The native file is editable without the build scripts; the scripts reproduce the project and its checks. Each test label applies only to the scope stated beside it.'),
           T(['Acceptance area', 'Result'], list(statuses.items()), [0.77, 0.23]),
           H('Guide sections'),
           T(['Pages', 'Subject', 'Pages', 'Subject'], [
               ['3-5', 'Identity, dimensions and evidence', '14-16', 'Assembly, servicing and couplings'],
               ['6-9', 'Native frame, deck and ends', '17-20', 'Curve, native and export checks'],
               ['10-11', 'FBT6A and hardware', '21-22', 'Finish, provenance and derivatives'],
               ['12-13', 'Manufacture and test coupons', '23-24', 'Regeneration and source register'],
           ], [0.10, 0.40, 0.10, 0.40]),
           P('PASS means the stated digital or documentary criterion was met. FAIL records an unmet requirement, including the requested-period identity. NOT RUN records work that has not occurred. NOT APPLICABLE identifies a test or feature outside this configuration. A digital PASS never substitutes for a physical trial.'),
           S('Records: native_verification.json; parameter_verification.json; export_verification.json; regeneration_verification.json; curve_clearance_assessment.json; section_measurements.json.')),
        Pg('Prototype and dated condition',
           T(['Field', 'Recorded condition'], [
               ['Working identity', 'BBA 910570; British Rail, Ashford; lot 3959, 1980'],
               ['Examined individual image', 'Paul Bartlett, Ebbw Junction, 9 September 1980; small LTSV reprint'],
               ['Requested epoch', '1988 preferred; 1987-89 acceptable. No accepted individual image in this interval'],
               ['Dimensional drawing', 'Original BR BB001B Issue 2, PDF page 71; lot 3959 included; former diagram 1/519 allocated'],
               ['Code conflict', 'BB001F in the 1980 caption and later individual records; introduction date and physical differences unresolved'],
               ['Works general arrangements', 'F-S-7452 and F-S-7465 referenced by the diagram; neither obtained nor examined'],
           ], [0.29, 0.71]),
           P('The working identity comes from the photographer/LTSV caption; the painted number cannot be independently read in the 150-pixel reproduction. The image supports red end structures and a dark frame, but cannot resolve exact shade, lettering, detailed equipment or all four faces. The original Bartlett gallery returned a 403 challenge during ordinary access; this project does not claim a complete gallery examination. [BARTLETT-910570-1980; LTSV-PROFILE]'),
           P('John Dedman images at South Bank on 4 and 5 July 1988 provide dated family context for dark-framed, red-ended BBAs, including unloaded and coil-carrying formations. Their unreadable numbers cannot establish that any is 910570. A locomotive appearing on successive days does not establish the same wagon consist. [DEDMAN-1988-EMPTY; DEDMAN-1988-COILS]'),
           P('Retain the BB001B drawing as the geometry basis and the BB001F evidence as an unresolved identification issue. Withhold the design-code transfer and exact maintenance panels. The record does not assign a dated physical modification simply because a later database uses another code.'),
           S('Full identity, conflicts and chronology: records/prototype_identity.json and docs/Prototype_and_Evidence.txt.')),
        Pg('Principal geometry and datums',
           P('The examined BR metric diagram controls the baseline. Divide prototype millimetres by 76.2; do not treat 15,240 mm over headstocks as the length over buffers. The 620 mm projection is added at each end. These are nominal diagram dimensions, not fabrication tolerances or a measurement of the selected wagon in service. [BR-BB001B-I2]'),
           T(['Dimension', 'Prototype mm', 'Model mm'], dimrows, [0.58, 0.21, 0.21]),
           P('The model datum is the wagon centre: X longitudinal, end A negative and end B positive; Y transverse, side L negative and side R positive; Z above the rail. Bogie pivots lie at X +/-73.005249 mm. Wheel diameter is a bought 12.500 mm; this represents 952.5 mm full size. The diagram states 952 mm and the October 1988 WOSS table states 953 mm new, with different overhaul and scrap limits. None establishes the wear on 910570. [BR-WOSS-1988; M4]'),
           C('First-batch BB001C uses 520 mm buffer projection and 16,280 mm over buffers. Those values are not mixed into this BB001B-based candidate.'),
           S('Exact values, calibration, uncertainty, category and native aliases: records/dimensions_evidence.csv. Principal native measurements use a 0.002 mm numerical comparison tolerance, not a prototype accuracy claim.')),
        Pg('Evidence and fidelity audit',
           I('prototype_angle_1980', 'Approximate camera-angle comparison with the 1980 Bartlett reference. This is not a calibrated overlay, and the source photograph is not reproduced without permission.', 77),
           P('The original diagram establishes the envelope and equipment family. The examined Colin Craig 1999 BB001B model drawing supplies side, end and plan detail for tracing. It is not the missing works general arrangement. Scaled features retain their calibration datum and uncertainty in the dimension inventory. No perspective-corrected individual photographic overlay was possible from the small identified image. [BR-BB001B-I2; CRAIG-BB001B-1999]'),
           T(['Evidence category', 'How it is used'], [
               ['Published / directly measured', 'Original metric dimensions or a bought-hardware specification; source and limits retained'],
               ['Derived from drawing', 'Trace calibrated to stated dimensions; contour stations and tracing uncertainty recorded'],
               ['Photographically inferred', 'Appearance or position inferred from available views; individual and date scope retained'],
               ['Engineering adjustment', 'Print thickness, joint allowance, support or retention geometry; never passed off as full-size steel'],
           ], [0.31, 0.69]),
           P(f'The dimension inventory contains {len(dims)} entries and the feature inventory {len(fidelity)}, covering both sides, both ends, deck, frame, bogies, braking, securing, couplings and lettering. Family-level Confirmed entries do not override the separate Unverified status for 910570 in 1987-89.'),
           S('Audit: records/feature_fidelity_inventory.csv. External photographs and drawings remain linked references with their owners and examined scopes recorded.')),
        Pg('Native model and editing',
           I('exploded', 'Exploded presentation uses links to the same source definitions as the assembled wagon. Moving the presentation does not split or replace native source geometry.', 82),
           P(f"The native document contains {build.get('objects', 'unrecorded')} objects, {build.get('definitions', 'unrecorded')} component definitions and {build.get('assembled_instances', 'unrecorded')} assembled occurrences. The recorded check finds {sk} fully constrained sketches and {linkcount} source-linked presentation objects. Built-in sketches, extrusions, booleans, cylinders and helical sweeps retain native editable geometry; no custom Python proxy is required. [records/build_record.json; native_verification.json]"),
           P('Open BR_BBA_R01.FCStd in FreeCAD, expand Parameters and edit the intended driving cells. Length, pivot spacing, wheelbase, wheels, structural sections, deck, end structures, bearings, joints, pivots, couplings and explosion distances have named controls. A normal recompute updates the document. The perforated deck and mesh can make a cold recompute slow; allow it to finish before judging the file unresponsive.'),
           P('Use the parameter usage audit when choosing a control. Scale is informational: changing 76.2 alone does not rescale every dimension. Some future stake and side-bearer aliases are not active geometry drivers. The saved Assembled, Exploded and BogieExploded groups provide separate views; show one presentation at a time and retain the hidden source definitions.'),
           P('Yellow cells are direct inputs; blue cells contain formulae, including LengthOverBuffers and InsideLength as derived reporting values. Grey cells are metadata or future fields. Eight aliases do not drive geometry: those two reporting values plus Scale, FasciaMountZ, SideBearerOffset, SideBearerRockGap, StanchionHeight and StanchionWire. Consult parameter_usage.csv; BogieSideBearerGap controls the actual side-stop clearance.'),
           P('Native opening and ordinary recompute are checked with the FreeCAD core. The saved GUI/display metadata is inspected separately. Interactive GUI/OpenGL inspection is NOT RUN in the headless checking environment; native renders and an XML camera record do not substitute for it.'),
           S('Editable controls: records/parameter_inventory.csv; parameter_usage.csv; parameter_usage_audit.json. Reproduction is optional for normal native editing.')),
        Pg('Structural underframe',
           I('frame_without_deck', 'Frame with the deck presentation hidden. The open core, deep-centre solebar profile, cross-members, headstocks and bogie supports remain individual native construction.', 86),
           P('UF01_Open_Structural_Core supplies a one-piece concealed FDM structure, approximately 198.9 mm long, with longitudinal beam webs/flanges and transverse supports. Four resin UF02 solebar halves reproduce the changing visible depth without making the whole chassis a solid slab. Their seams are 0.15 mm TOTAL. UF03 headstocks carry hidden end joints, buffers and coupling supports; lower reliefs clear the sloping solebar flanges by 0.15 mm PER SIDE laterally and 0.15 mm TOTAL vertically at the highest overlap station. [M1]'),
           P('The visible solebar contour is traced from the examined drawing. Internal beam sections, cross-member details, fasteners and welds include reconstruction where the original works sections were unavailable. Printed webs and flanges are explicitly manufacturing choices: 0.65 mm visible solebar web, 0.35 mm supported resin flange, 1.00 mm inner core web and 0.65 mm core flange. These values are not unqualified prototype steel gauges. [CRAIG-BB001B-1999; dimensions_evidence.csv]'),
           P('Body support uses two side pads at end A and a central support at B, with nominal 0.25 mm vertical clearance at the B side stops. Removable shoulder bushes and washers retain the bogies without intentionally clamping their bolsters. This model arrangement aims to avoid over-restraint; roll/pitch behaviour and resistance to rocking still require physical trials.'),
           S('Definitions and material responsibilities: records/manufacturing_schedule.csv. Exact geometry and supports: source/bba_frame.py.')),
        Pg('Perforated deck and mesh',
           I('top', 'Unloaded deck plan. Four resin combs retain open perforations and cover four bought-metal mesh references; no solid deck slab is substituted.', 66),
           P('Forty-seven transverse ribs lie at 4.00 mm model pitch, reconstructed from the Craig plan. A single native hat-section master carries holes through the cap and both webs; linked ribs form four connected resin combs with 12, 12, 12 and 11 ribs. The exact prototype hat section, hole diameter and spacing remain provisional. The printable cap/web is 0.30 mm, cap width 1.40 mm, depth 1.20 mm and hole diameter 0.60 mm. [CRAIG-BB001B-1999; M1]'),
           P('The lattice is a bought-metal reference, not a resin print. Four nominal cuts are 46.700 x 30.420997 mm, using the SVG template at 100% after checking its 50 mm calibration bar. Stock gauge and pattern are unselected. The nominal 0.15 mm thickness, 1.00 mm pitch and 0.12 mm strands only support interface development. Leave 0.15 mm PER SIDE transversely, 0.30 mm TOTAL between metal panels, and 0.15 mm TOTAL between resin combs.'),
           C('The baseline mesh underside clears CoreTop by only 0.00735 mm nominally. This is not a credible physical tolerance allowance. Measure actual mesh gauge and printed flatness, then coupon-correct the support interface before bonding if it contacts.'),
           P('Use small concealed adhesive contacts, preserve drain/open areas, and avoid paint bridges in the perforations. Keep the deck accessible until the piping, screw access and support arrangements have passed dry fitting. Specialist coil cradles, removable bolsters and a solid/timber floor are not added to the unloaded baseline.'),
           S('Cutting template: artwork/Deck_Mesh_Cut_Templates.svg. Earlier standalone native deck checks: records/provenance/deck_test.json.')),
        Pg('End structures and equipment',
           I('end_b', 'End B shows the original-style four-upright outline and centre notch. End A has its own source definition; small fittings are not assumed to establish identical dated equipment.', 79),
           P('EN01_End_Frame_A/B have vertical notched inboard load plates, outer upright faces tapering inward towards the top and exterior lower bands. Their primary envelope follows the drawings; local plate gauges, welds and small fittings include inference. A 0.70 mm printed panel preserves handling strength. Hidden 1.50 x 3.00 mm tabs locate in 1.80 x 3.30 mm sockets, a 0.15 mm PER SIDE allowance. [BR-BB001B-I2; CRAIG-BB001B-1999; M1]'),
           P('The 6.036745 mm headstock depth derives from SolebarTop minus SolebarEndBottom and supports the complete buffer seats and fixings. BC01 buffers retain the 8.1365 mm projection and 6.10 mm round heads. Their rounded rectangular bases are 5.20 x 3.20 x 0.60 mm, with bolt centres +/-2.00 mm horizontally and +/-1.00 mm vertically. These adjusted local dimensions remain provisional; static buffers have no compression travel.'),
           P('CP03 drawhooks are cosmetic; the running coupling uses a removable NEM arm. The 0.35 mm wire handholds have unequal legs seating in 0.50 mm holes in the sloping band. Handhold and step lie viewer-left at each end, with the opposite-end condition inferred. Fit fragile steps and brackets after major handling.'),
           P('The BR diagram confirms an air-disc and hand-screw braking system. One reservoir, one distributor, end cocks, hoses and bogie equipment reconstruct obscured details. Do not mirror the distributor or add generic tread shoes. The main pipe is 200 mm of 0.50 mm wire, trimmed to the cocks; branches use 0.35 mm wire. Hoses move 0.30 mm towards the centreline to clear buffer bolts: an engineering route adjustment, not a prototype dimension. [BR-BB001B-I2; M1]'),
           S('Source dimensions and inferred equipment limits: bba_ends.py; bba_equipment.py; records/feature_fidelity_inventory.csv.')),
        Pg('New FBT6A bogie assembly',
           I('bogie_detail', 'New FBT6A reconstruction: shaped frames, axlebox/coil cosmetics, wheel-face disc/calliper detail, handbrake shaft and a separate functional bearing carrier.', 91),
           P('The original BR sheet names FBT6 and the published family description identifies FBT6A. The model uses the documented 2,000 mm wheelbase, 26.246719 mm at this scale, and independent new geometry. The Holdall WU83-style bogie is not reused. Exact spring rates, secondary suspension and side-bearer construction for the selected vehicle remain unresolved; the model does not claim working prototype suspension. [BR-BB001B-I2; LTSV-PROFILE; M11]'),
           P('Each bogie separates its FDM bolster and removable L/R bearing carriers from resin sideframes, four axlebox/coil packs, four disc/calliper assemblies, brake transom/actuator and handwheels. This keeps replaceable detail away from functional bearing seats. The 0.36 mm helical coil wire and nominal 0.24 mm inter-turn gap are cosmetic; an internal support web connects the springs for printing and handling.'),
           P('The 0.80 mm resin sideframe has a 0.30 mm recess, retaining 0.50 mm backing. This is a provisional manufacturing choice, not a measured full-size section or proof that every real frame pocket was blind. The later, different-variant NWPG comparator does not justify removing that backing. [records/fbt6_sideframe_review.json]'),
           P('The model discs remain stationary while the real wheel-face discs rotate. A nominal 0.45 mm axial gap at each model wheel face accommodates the assumed wheel width; the 3.0 mm disc centre opening passes the axle. These are explicit modelling compromises. Real wheel width, insulation and pinpoint geometry must be checked before accepting this interface.'),
           S('Construction: source/fbt6a.py. Bogie trial sequence and materials: records/manufacturing_schedule.csv; materials_list.csv; docs/Manufacturing_and_Assembly.txt.')),
        Pg('Bought hardware and fit conventions',
           T(['Item', 'Wagon requirement and confirmed basis'], [
               ['Wheelsets', '4 Dapol 4A-003-002 axles: 12.5 mm tread, 26 mm pinpoints, 14.4 +/-0.1 mm back-to-back. Maker pack: 10 axles [M4]'],
               ['Bearing cups', '8 MU23: stated 2 mm body, 3 mm flange and 2.5 mm length. Internal cone and flange thickness unmeasured [M5]'],
               ['Carrier retention', '8 M1.6 screws and 8 nuts. Actual head, length, nut AF and thread engagement require trial'],
               ['Bogie pivots', '2 nominal M1.6 x 6 screws and 2 washers, candidate 5 mm OD / 1.8 mm ID / 0.3 mm thick'],
               ['Couplings', '2 M1.6 retainers, length/head after trial; 2 Kadee #17 heads as fit-trial candidates only [M13]'],
               ['Mesh and wire', '4 metal mesh cuts; 0.35 mm handhold/branch wire, 0.50 mm main pipe, 0.80 mm shafts, 0.60 mm flexible hose stock'],
           ], [0.23, 0.77]),
           P('MU23 is advertised as 2.5 mm length; the supplier does not explicitly define flange inclusion. The native BearingBodyLength caption uses the phrase supplier overall length, but that interpretation remains a CAD assumption. Measure the real cup before accepting its axial location and the assumed 0.25 mm flange.'),
           T(['Interface', 'Allowance convention'], [
               ['Hidden end joint', '0.15 mm PER SIDE; 0.30 mm TOTAL across two faces'],
               ['MU23 2.00 mm body / 2.10 mm bore', '0.10 mm TOTAL DIAMETRAL; 0.05 mm RADIAL'],
               ['Pivot 3.00 mm shoulder / 3.20 mm bore', '0.20 mm TOTAL DIAMETRAL; 0.10 mm RADIAL'],
               ['Retained bogie movement', '0.15 mm TOTAL AXIAL; B side-stop separation 0.25 mm VERTICAL'],
               ['Stationary disc to wheel', '0.45 mm nominal AXIAL clearance at EACH wheel face'],
           ], [0.48, 0.52]),
           P('All untested fits are provisional. A pilot hole for a screw is not a clearance bore. Bonded contact is not an asserted interference fit. Do not interpret allowance values as achievable accuracy of a printer or as dimensional tolerances on the prototype.'),
           S('Complete purchase list, stock lengths, unmodelled nuts/fixings and outstanding measurements: records/materials_list.csv.')),
        Pg('Manufacturing plan',
           T(['Process', 'Definitions', 'Quantity including coupons', 'Responsibility'], [
               ['RESIN', counts.get('RESIN', 0), quantities.get('RESIN', 0), 'Visible structure, ends, bogie cosmetics and detail'],
               ['FDM', counts.get('FDM', 0), quantities.get('FDM', 0), 'Core, functional running interfaces and coupling parts'],
               ['BOUGHT', counts.get('BOUGHT', 0), quantities.get('BOUGHT', 0), 'Wheelsets, cups, fastener references, mesh and hoses'],
               ['WIRE', counts.get('WIRE', 0), quantities.get('WIRE', 0), 'Handholds, main/branch pipes and shafts'],
           ], [0.14, 0.16, 0.24, 0.46]),
           P('Quantities include coupons and reference envelopes. The four METAL mesh references in the native/export manifest are counted here as BOUGHT stock. The materials list also includes unmodelled nuts and fixing choices, so this table is not a complete purchase tally.'),
           P('The Form Studio 1 maker states 200 x 125 x 235 mm. Ownership, tank and installed resin are not confirmed. Alpha Model Resin V1 at 50 micrometre layers is a candidate; supports, exposure, wash and cure remain unvalidated. Confirm the material/tank compatibility, particularly Standard versus Pro tank requirements. [M7; M8]'),
           P('The X1C nominal envelope is 256 x 256 x 256 mm. A 0.2 mm nozzle, 0.08 mm layers and unfilled PETG are trial choices, not confirmed installed hardware or accepted settings. The one-piece core fits the nominal envelope; cool it flat. Resin halves and combs keep visible components well inside the nominal resin width. [M9; M1]'),
           T(['Parts', 'Candidate print orientation'], [
               ['UF01 core; FBT6 bolster', 'Core inverted about X with CoreTop on bed; bolster flat on underside'],
               ['Bearing carriers and coupon', 'Opposite +/-90-degree X rotations; bearing axis vertical'],
               ['Resin solebars / ends', 'Visible exterior away from support contacts; additional 25-degree incline'],
               ['Deck combs', '25 degrees about X; support stringer undersides and rib feet'],
           ], [0.40, 0.60]),
           C('3MF files are geometry-only layouts. They contain no supports, rafts, process profile or toolpaths. Check islands, support access and the actual slicer envelope before printing.'),
           S('Every part: records/manufacturing_schedule.csv. Export orientations and translations: records/export_manifest.json. All physical process trials NOT RUN.')),
        Pg('Coupons and thin features',
           P('Print and measure coupons using the actual material, orientation and post-processing before committing to the long structure. Record both raw and painted fits. Use an actual axle and cups in the adjustable fixture; changing a nominal CAD allowance does not measure the hardware.'),
           T(['Coupon / witness', 'What it resolves'], [
               ['Hidden_Joints + male', '1.50 x 3.00 mm male; 0.10 / 0.15 / 0.20 mm PER SIDE sockets'],
               ['Deck_Sections', 'Actual perforated rib and 0.30 / 0.40 / 0.50 mm walls; clean holes and post-paint strength'],
               ['Deck_Mesh_Fit', 'Actual metal gauge plus 0.05 / 0.10 / 0.15 mm TOTAL height clearance'],
               ['Bearing_Seat_Matrix', '0 / 0.05 / 0.10 / 0.15 mm TOTAL diametral cup allowance'],
               ['Wheelset_Fixture', 'L/R adjustment +/-0.60 mm each; total 1.20 mm travel per carrier'],
               ['Pivot_Fit_Matrix', '3.05 / 3.10 / 3.20 / 3.30 mm bores for a 3.00 mm shoulder'],
               ['NEM_Socket', 'Bought-head latch fit, gauge, retention and extraction'],
               ['Actual axlebox/coil pack', '0.36 mm wire and 0.24 mm nominal turn gap; washing and handling'],
           ], [0.35, 0.65]),
           P('The SF01 stake sockets now have a 0.65 mm pilot, retaining approximately 0.31476 mm per transverse wall. Optional 0.50 mm stake wire would have 0.15 mm TOTAL diametral clearance, but the baseline contains no installed stakes. A future 0.80 mm stake requires a metal or revised bracket. The reservoir drain handle has a 0.35 x 0.35 mm section.'),
           P(f"The named section measurement report is {section.get('status', 'NOT RUN')} for {len(section.get('checks', []))} sampled checks. Its line/chord measurements are spot checks, not an exhaustive minimum-wall field or a strength test. The separate physical strength and fit status remains NOT RUN."),
           S('Native coupon definitions: source/bogie_coupons.py; bba_deck.py; bba_ends.py. Actual measured sections: records/section_measurements.json.')),
        Pg('Frame, ends and deck assembly',
           I('underframe_detail', 'Use the saved underside arrangement to identify the single distributor, reservoir, pipe passages, pivot supports and access before attaching the deck.', 73),
           P('1. Prepare UF01_Open_Structural_Core and check straightness/twist on a flat reference. Keep passages and supports open. Dry-fit UF02_Solebar_LA/LB/RA/RB using their hidden tongues; preserve top-edge continuity and the 0.15 mm TOTAL seams. Fit UF03_Headstock_A/B and verify 200 mm over headstocks before bonding small tested contact areas. Once bonded straight and stable, fill the visible fascia seam with compatible modelling filler, then dress it carefully to preserve the fishbelly profile. Mask joint/socket interfaces; resin, filler and adhesive compatibility remain unverified.'),
           P('2. Fit SF01 sockets and SF02 lugs at their saved stations. Dry-fit EN01_End_Frame_A/B on the tabs/shelves and check each end separately. Trial-fit BC01_Buffer_AL/AR/BL/BR: 1.80 mm spigots in 2.10 mm sockets give 0.30 mm TOTAL diametral allowance. Preserve buffer height and projection. Leave handholds, fragile steps, lamp brackets and hoses until major handling is finished.'),
           P('3. Install BK01 reservoir and the single BK02 distributor. Thread nominal 200 mm BK03 0.50 mm wire through 0.90 mm passages and trim to the end cocks. Form BK04 branches from 0.35 mm wire, checking actual bends. Keep every wire clear of bogie and coupling travel; do not mirror unrecorded equipment.'),
           P('4. Dry-fit four metal mesh cuts and Deck_Comb_01-04, checking the gauge/flatness concern on page 8. Keep screw access until bogies and couplings work freely. Bond at small concealed points, leave perforations open and avoid loading unsupported caps. Complete the coupon-led dry build before final paint.'),
           S('Full numbered sequence, actual IDs and source citations: docs/Manufacturing_and_Assembly.txt. Do not count exploded presentation copies as additional manufactured parts.')),
        Pg('Bogie assembly and removal',
           I('bogie_exploded', 'One exploded FBT6A bogie. Links share the same component definitions as the two running assemblies; retention and closed disc openings determine the assembly order.', 76),
           P('5. Fit four actual M1.6 nuts in each bolster before their top access is covered. The nominal recess is about 3.2043 mm across flats; measure the real nuts. Prepare L/R carriers with cups and disc/calliper parts. Loosely mount one carrier. Feed wheelset pinpoints through the closed disc centre openings into the cups, then present the opposite carrier to the other pinpoints.'),
           P('6. Adjust carriers for free rotation and measured end float, then tighten without shifting them. The nominal 0.10 mm total end float depends on an unmeasured cup cone. Check each wheel-to-disc gap through a full revolution. Add sideframes and axlebox/coil cosmetics separately; never glue bearing or wheel surfaces. Fit the 0.80 mm shaft and handwheels, then trim and deburr.'),
           P('7. Mount each bogie with machinery towards its nearest wagon end. Fit UF04 bushes, HW01 washers and HW02 screws. The corrected shoulder end at Z 11.45 and bolster underside at Z 11.60 leave 0.15 mm TOTAL axial freedom. Tighten against the shoulder; verify that the moving bolster remains free. Check A-side pads and B central support independently.'),
           C('For wheel replacement, support any unsecured nuts and remove one carrier\'s two retaining screws. Withdraw it laterally with its cups and outboard closed disc assemblies beyond the pinpoints. The adjustment slots alone do not provide removal travel. A disc annulus cannot be pulled vertically through the axle.'),
           S('All assembly/removal steps are proposed procedures; physical servicing NOT RUN. See the full guide for cleaning and refitting checks.')),
        Pg('Couplings and servicing',
           P('Fit CP02 hangers beneath the headstocks and retain each CP01 swing arm with its M1.6 fixing. Current pivot X is +/-98.20 mm; the earlier +/-93 mm position is obsolete. CP03 cosmetic drawhooks sit separately above. Actual screw length, head/washer arrangement and material-specific pilot finishing require trial; preserve free swing without clamping the arm.'),
           T(['Coupling reference', 'Dimension / interpretation'], [
               ['NEM nominal internal cavity', '3.20 x 1.75 mm; functional depth 7.10 mm'],
               ['NEM rail datum', 'TOP of internal socket 8.50 mm above rail'],
               ['Model allowance', '0.10 mm PER SIDE in width and height; opening 3.40 x 1.95 mm; top 8.60 mm'],
               ['Kadee #17 candidate', '7.11 mm pulling face to dovetail shoulder; published centreline 9.9 mm'],
               ['Paired reach assumption', 'About 14.22 mm straight buffer gap IF both shoulders seat at the current buffer-plane pocket entries'],
           ], [0.41, 0.59]),
           P('Two #17 heads are fit-trial candidates. No matching head CAD or tested installation exists. The conditional 14.22 mm estimate lies outside the original 0-12 mm series; its separate buffer-only assessment is reported on page 18. That assessment does not establish actual shoulder seating, head articulation, latching or physical running. Increasing the gap can worsen immediate-reverse-curve buffer mismatch. Reducing CouplingFaceOffset needs renewed clearance checks. Use current maker instructions and a gauge because the product page contains conflicting trip-pin units. [M6; M13]'),
           P('For normal servicing, remove the central bogie screw/washer from below and label parts by end. The digital screwdriver envelope is 3 mm diameter; prove actual tool/head access. Remove cosmetic sideframes as needed to reach carrier screws. Inspect cup seating, pinpoints, insulation, end float, wheel-face gaps and screw slots after each change.'),
           S('Coupling swing and access results: records/curve_clearance_assessment.json. Physical coupling retention, centring and servicing: NOT RUN.')),
        Pg('Curve geometry and native sweep',
           P('The long 146.010499 mm bogie-centre spacing matters more than the wagon body alone. A rigid body supported on a circular curve follows the chord between its pivots. The bogie yaw relative to the body is approximately asin(C / 2R); body centre throw and end overhang follow from the same chord construction.'),
           T(['Track radius mm', 'Pivot yaw degrees', 'Centre throw mm', 'Buffer-centre throw mm'], [
               [r['radius_mm'], fmt(r['bogie_yaw_deg']), fmt(r['centre_throw_mm']), fmt(r['buffer_centre_outward_throw_mm'])]
               for r in curve.get('analytic_geometry', [])
           ] or [['Awaiting record','','','']], [0.22,0.25,0.25,0.28]),
           P('These analytic values describe body geometry with ideal supports, not an operating limit. The finite bogie wheelbase slightly changes the pivot path: the assessment records that correction and samples the actual native bogie/body geometry in both directions. Its stated angular steps do not prove continuous collision freedom between samples.'),
           summarise_curve(curve)[0],
           P(f"The record contains {len(curve.get('native_bogie_sweep', []))} bogie-angle samples and {len(curve.get('native_coupling_swing', []))} combinations of arm and bogie angle. Native disc-to-wheel distance is 0.450 mm against the provisional bought-wheel envelope. A 3 mm screwdriver route clears the retained bogie screws."),
           P(curve_scope_text),
           P(f"The final static assembly screen is {native.get('intersections', {}).get('status', 'NOT RUN')}: {native.get('intersections', {}).get('all_pairs_considered', 0):,} pairs considered and {native.get('intersections', {}).get('boolean_candidates', 0)} native Boolean candidates. Intended thread/wire insertions are declared. Metal mesh uses a direct Z-stack check; repeated within-bogie pairs have a separate 351-pair record. Read native_verification.json for those exclusions and contact meanings."),
           P('The assessment separately checks the coupling-arm sweep, rail-height interface, wheel/disc clearance, retaining stack and screwdriver approach. Intended seats, bonded contacts and hardware engagement are identified separately from unwanted collisions. A yaw check alone cannot establish roll/pitch freedom, suspension compliance, bearing friction or wheel unloading.'),
           C('Track running at 1,200, 900 and 600 mm, pulling and propelling, with actual couplers and stock: NOT RUN.'),
           S('Authoritative samples, pair identities, numerical methods, exact solid checks and limitations: records/curve_clearance_assessment.json.')),
        Pg('Reverse curves and buffer interaction',
           P('An immediate reverse curve can align bogies acceptably while moving facing buffer heads laterally past one another. The paired-wagon assessment therefore treats buffer clearance independently from bogie yaw and coupling-arm motion. It considers BBA-to-BBA and the inspected VBA donor geometry at 600, 900 and 1,200 mm, with stated straight-equivalent face-centre gaps.'),
           P('The VBA comparison uses inspected native donor dimensions and buffer extracts. It has no working NEM pocket, so the comparison does not establish a coupled installation. The BBA static buffer diameter is the provisional 6.10 mm model value. [records/provenance; curve_clearance_assessment.json]'),
           H('Same constant curve: smallest tested clear buffer gap'),
           T(['Radius mm', 'BBA / BBA gap mm', 'BBA / VBA gap mm'], same_curve_rows, [0.24,0.38,0.38]),
           H('Centred immediate reverse: tested gaps that pass'),
           T(['Radius mm', 'BBA / BBA passing gaps mm', 'BBA / VBA passing gaps mm'], reverse_curve_rows, [0.24,0.38,0.38]),
           P('The sampled gaps are 0, 1, 2, 3, 4, 5, 6, 8, 10 and 12 mm; only the passing samples appear above. NONE means every tested gap fails. These discrete tests do not optimise a threshold. At 1,200 mm the centred BBA/BBA pair loses buffer overlap at 10 and 12 mm; at 900 mm the BBA/VBA pair passes 1-3 mm but loses overlap from 4 mm. A larger gap is not automatically safer on a reverse curve.'),
           H('Supplement: conditional 14.22 mm gap'),
           P(kadee_text),
           C('Begin physical trials on straight track, then 1,200 mm, 900 mm and 600 mm curves. Test both directions and pulling/propelling separately. Record reverse-curve straight lengths, buffer passing, side loads and wheel unloading.'),
           S('Source series: curve_clearance_assessment.json. Supplement and off-centre cases: kadee_17_gap_assessment.json; kadee_17_gap_findings.txt. Neither produces general running acceptance.')),
        Pg('Native and parameter verification',
           T(['Check', 'Result / measured scope'], [
               ['Saved native geometry', f"{native.get('status', 'NOT RUN')}; {len(native.get('components', []))} definitions checked; {single_solids} contain one native solid each"],
               ['Constraint state', f'{sk} sketches fully constrained where recorded; no unavailable custom proxy'],
               ['Linked presentations', f'{linkcount} links checked against common source definitions'],
               ['Ordinary recompute', native.get('checks', {}).get('open_and_ordinary_recompute', {}).get('status', 'NOT RUN')],
               ['Named dimensions', native.get('checks', {}).get('principal_dimensions', {}).get('status', 'NOT RUN') + '; saved values compared with declared targets'],
               ['Linked geometric/interface trial', parameter.get('linked_geometric_trial', {}).get('status', 'NOT RUN') + '; source and both presentations measured'],
               ['Baseline restoration/reopen', parameter.get('checks', {}).get('save_close_reopen_after_restore', {}).get('status', 'NOT RUN')],
           ], [0.35,0.65]),
           P(f"Principal native bounds measure {measured('length_over_headstocks')} mm over headstocks and {measured('length_over_buffer_faces')} mm over buffer faces; pivot centres are {measured('bogie_centres')} mm, deck crest {measured('deck_crest')} mm and buffer centres {measured('buffer_centre_height')} mm above rail. Exact targets, differences and the 0.002 mm comparison tolerance are retained in the native report."),
           T(['Driving challenge', 'Measured before', 'Changed', 'Restored'], [
               [r['parameter'] + ' / ' + r['metric'], fmt(r['baseline']), fmt(r['changed']), r.get('restore_status','NOT RUN')]
               for r in parameter.get('parameter_changes', [])
           ] or [['Awaiting measured record','','','NOT RUN']], [0.44,0.20,0.20,0.16]),
           P(dimensional_scope_text),
           P('A separate worker adds 0.50 mm to BufferProjection and 0.05 mm per side to CouplingFit, measuring the buffer source, both presentations and cavity width. It restores those controls, then tests bogie/coupling yaw of 7/15 degrees and deck/general explosion of 32/24 mm. BREP signatures prove unchanged source geometry before saving the actual edited native file. A fresh worker verifies the file, checkpoint and checker hashes, reopens that edited state and restores its presentation values. It then saves, closes and reopens the restored copy, remeasuring geometry and placements. Intersections use another process; the delivered master remains untouched.'),
           S('The raw presentation FAIL came from a volume comparison against the wrong baseline. Reassessment uses captured identical BREP signatures and independent native differences; the actual restore/save/reopen then ran. Raw results and the executed checker remain archived. See native_presentation_trial_reassessment.json and Verification_Method_and_Limits.txt. Every stage retains its input hash; GUI-only changes require unchanged native payload. Section checks sample named locations.')),
        Pg('Exports and reproducibility checks',
           T(['Delivered format / check', 'Recorded result'], [
               ['Component and assembly STEP readback', f"{len(export.get('step_checks', []))} files; {export.get('status', 'NOT RUN')} overall export record"],
               ['Assembly occurrence correspondence', f"{occurrence.get('matched_occurrences', 0)} / {occurrence.get('expected_occurrences', 0)}; {occurrence.get('status', 'NOT RUN')}; one-to-one volume and six world bounds, not exact surface identity"],
               ['Printable STL readback', f"{len(export.get('mesh_checks', []))} files; topology, connectivity, bounds and volume compared"],
               ['Individual / layout 3MF', f"{len(export.get('three_mf_checks', []))} files; ZIP/OPC/XML and exact indexed vertices/faces checked"],
               ['Quantity placement', f"{len(export.get('quantity_checks', []))} part quantities checked against all numbered layouts"],
               ['Independent source regeneration', f"{regen.get('status', 'NOT RUN')}; fresh process, native graph, all definitions and link placements compared"],
               ['Vendor slicer import', export.get('vendor_slicer_import','NOT RUN')],
           ], [0.43,0.57]),
           P('Export tessellation requests absolute linear deflection 0.01 mm and angular deflection 5 degrees, with 0.005 mm / 5 degrees for coil packs. These are meshing inputs, not independently measured maximum surface error or printer accuracy. STEP uses native geometry. Display tessellation is recorded separately: 0.01 percent deviation and 5 degrees in the saved GUI metadata; the percent is not an absolute export distance.'),
           P('STL acceptance checks watertight edge use, winding, edge-connected component count, duplicate/degenerate facets, bounds and volume. The volume tolerance is 0.5% against native print geometry. Native defects are not hidden by mesh repair. Any kernel self-intersection warnings are retained and investigated with an independent triangle-contact audit; unresolved findings fail the export check.'),
           P(mesh_audit_text),
           P('Assembled STEP readback uses bounded memory: read the actual file once, extract its unmodified solids, then validate each in a fresh process. Hashes, topology and dimensions bind each extracted solid to that STEP. Earlier resource interruptions reported no geometric failure; their stdout-only passes were discarded. [records/export_pipeline_notes.md]'),
           P('3MF readback verifies exact indexed meshes, placements, quantities, envelopes and gaps; repeated copies share resources. Resin plates reserve 5 mm borders, gaps and base height. FDM reserves 5 mm borders/gaps and Y below 30 mm. Nominal bed sizes appear on page 12. These are geometry-only layouts.'),
           P('Regeneration compares geometry and native graph rather than demanding byte-identical FCStd archives, which may contain different save metadata. It reopens both files and compares every definition, source link and placement. Export and regeneration reports also record whether the delivered master remained unchanged.'),
           P('All nine delivered native-authoring modules match the executed rebuild snapshot; later export-check, render, report and replay utility edits do not alter that result and are verified separately. [records/regeneration_source_scope.json]' if regen_scope.get('status')=='PASS' else 'The delivered native-authoring source comparison is '+str(regen_scope.get('status','NOT RUN'))+'; consult records/regeneration_source_scope.json before treating the historical rebuild source list as identical to every later report or verification utility.'),
           S('Exact files, hashes, tolerances, warnings and readback results: records/export_manifest.json; export_verification.json; assembly_occurrence_readback.json; regeneration_verification.json.')),
        Pg('Livery, lettering and finish',
           I('side_l', 'Side L presentation. The dark frame and red ends illustrate the candidate colour separation; lettering positions and complete period finish are not historically accepted.', 58),
           P('Dark frames and red original ends are supported by the 1980 individual thumbnail and dated 1988 fleet views. Neither proves an exact paint shade or every marking on 910570 in the target period. The model therefore keeps the Railfreight-style finish provisional. No exact colour match, maintenance date, load/tare panel, repair patch or warning legend is invented. Opposite-side and end markings are not mirrored into evidence gaps. [BARTLETT-910570-1980; DEDMAN-1988-EMPTY]'),
           P('Confirmed_Identity_Content.svg records the confirmed text BBA and 910570 only. Its font, size, colour and placement remain candidates. Provisional_Livery_Sheet.svg contains separately labelled original approximations; it is not an accepted transfer master. Lettering_Placement_Candidates.csv provides model coordinates and evidence status rather than a calibrated photographic registration. Glyph paths use DejaVu Sans as a disclosed substitute; no Rail Alphabet font is bundled.'),
           P('Finish after coupon-led dry fitting. Separate wheels/cups, bogies, deck and delicate fittings. Mask bearing seats, pinpoints, treads/flanges, insulation, pivot/washer contacts, screw access, sliding lugs and NEM cavities/latches. Apply compatible primer and thin coats according to the selected material makers. Repeat clearances after paint, then fit handholds, steps, lamp brackets and hoses.'),
           C('This report uses embedded Nimbus Sans Regular/Bold as an available Swiss-style fallback. It does not claim Rail Alphabet typography. Blue, white and red report colours are a document palette, not prototype paint specifications.'),
           S('Artwork rights and typography: artwork/FONT_AND_ARTWORK_NOTE.txt. Painting and finishing trials: NOT RUN.')),
        Pg('Provenance, derivatives and open work',
           P('Actual native Holdall, Ferry Van, VBB, VBA and VGA masters were inspected in separate extracted audit folders. Their accepted files were not saved over. Before/after SHA-256 records cover retrieved inputs and examined masters. No compatible BBA/BAA/BDA donor geometry was established. All BBA physical geometry is new; unchanged geometry reuse is NONE. [M11]'),
           P('Methods adapted from the donors include long open-frame organisation, removable assemblies, native editable construction, linked presentations, hidden joints, coupons, component records and reproducible verification. The VBA cosmetic-disc method informed the approach, while BBA dimensions and interfaces were developed separately. Holdall WU83 geometry was explicitly rejected for the FBT6A.'),
           S('Actual VBA curve benchmark: 147.650919 mm over buffers; 83.005249 mm wheelbase; 13.832021 mm buffer height; 22.493438 mm spacing; 5.997375 mm buffer-head diameter. These measured donor dimensions do not establish BBA component compatibility.'),
           T(['Future direction', 'Potential common basis / required evidence'], [
               ['Modified end-equipped BBA', 'Frame/pivots may transfer only after matching lot, ends, floor, buffers and braking'],
               ['BBA carrying coils', 'Retain compatible base geometry; establish the actual removable loading/chain equipment'],
               ['BXA / BWA covered carriers', 'Research cover support, modified deck and chassis before sharing components'],
               ['Later BB002G or other conversion', 'Keep as a new dated variant; do not backdate its details into this candidate'],
           ], [0.34,0.66]),
           H('Consequential work still open'),
           P('Obtain a readable, identified 1987-89 image of the selected wagon or select a better documented individual. Resolve BB001B/BB001F chronology and the missing works GA detail. Confirm exact buffer, suspension, brake equipment, deck section/mesh and all marking locations. Physical priorities are real cups/axles, mesh gauge, resin strength, pivot/retainer fit, coupling geometry and reverse-curve trials.'),
           S('Preservation: records/provenance/donor_preservation.json. Every definition: component_provenance.csv. Future options: future_derivatives.csv. Preserve this R01 source before any derivative.')),
        Pg('Reproduction and package map',
           P('Extract the complete ZIP, keep the baseline unchanged and use a new output directory. The tested native runtime is stock FreeCAD 1.0.0 on Linux. Native geometry requires no donor, internet connection, external font, imported mesh or unavailable custom proxy. Ordinary editing needs only FreeCAD.'),
           Code('bba_work=/absolute/path/BBA_regenerated\nmkdir -p "$bba_work/source"\ncp -a source/. "$bba_work/source/"\n/usr/bin/python3 source/build_bba.py --output "$bba_work"\nQT_QPA_PLATFORM=offscreen /usr/bin/python3 source/configure_view.py "$bba_work/BR_BBA_R01.FCStd"\n/usr/bin/python3 source/verify_native.py --root "$bba_work" --parameters --intersections\nQT_QPA_PLATFORM=offscreen /usr/bin/python3 source/export_bba.py --root "$bba_work"\n/usr/bin/python3 source/verify_exports.py --root "$bba_work"'),
           P('Run these source commands from the extracted delivery folder. Copy source before verification because its workers execute from the new project\'s source directory; every target above names that working project. Configure GUI metadata before freezing native hashes for verification/export. Follow Regeneration_Instructions.txt for evidence files, curve replay, rendering and report generation. FreeCAD\'s library path may need adjustment on another installation. Reports require ReportLab, Pillow, pypdf and Nimbus Sans; rendering requires Blender.'),
           T(['Package location', 'Complete contents / purpose'], [
               ['BR_BBA_R01.FCStd; source/', 'Native assembly, reproducible builder and verification/export/report source'],
               ['exports/', 'Assembled STEP, component STEP, print-oriented STL, geometry-only 3MF parts/layouts'],
               ['views/', 'Assembled/exploded, both sides/ends, top, frame/underframe and bogie detail'],
               ['records/', 'Identity, dimensions, parameters, components, manufacture, fidelity, checks and provenance'],
               ['docs/; artwork/', 'This PDF/HTML/text, full assembly/regeneration instructions, vector lettering and mesh template'],
               ['references/; checksums', 'Source/rights registers and user standard; exact final SHA-256 package inventory'],
           ], [0.34,0.66]),
           P('Check the delivered checksum list and the final file-verification report before using the exports. The complete native and source definitions support future correction, while historical and physical acceptance retain their explicit open status.'),
           S('Full recipe and GUI limits: docs/Regeneration_Instructions.txt and README.txt. Deliverable index: docs/Deliverable_Map.txt; records/deliverable_inventory.csv.')),
        Pg('Source register and examination scope',
           P(f'The research register contains {len(sources)} entries, with examination limits and unaccepted leads stated individually. Citations refer to references/source_register.csv or the {len(msources)} manufacturing references in manufacturing_sources.csv. Selected links follow. Copyright remains with each owner; external photographs and drawings are linked, not republished without a redistribution licence.'),
           S('[BR-BB001B-I2 / M2] British Rail, BB001B Issue 2, PDF p.71. Original diagram actually examined; F-S-7452/F-S-7465 only referenced, not obtained.\nhttp://www.barrowmoremrg.co.uk/BRBDocuments/Book320Part1Issue.pdf'),
           S('[CRAIG-BB001B-1999 / M3] Colin Craig, BB001B drawing, 1999. Side, plan and end model drawing examined.\nhttp://www.barrowmoremrg.co.uk/Colin_Craig/Bxx/BBA_Bogie_steel_wagon_BB001B.pdf'),
           S('[LTSV-PROFILE; BARTLETT-910570-1980] Paul Bartlett individual photograph, 9 September 1980, examined as the small LTSV reprint; original gallery access limited.\nhttps://www.ltsv.com/w_profile_001.php\nhttps://paulbartlett.zenfolio.com/bba/hfeb0a90'),
           S('[LTSV-BATCH-3959; LTSV-NUMBER-910570] Secondary batch and individual chronology.\nhttps://www.ltsv.com/rd/batch_detail.php?id=BWA-910492\nhttps://www.ltsv.com/rd/number_detail.php?id=WA-910570'),
           S('[DEDMAN-1988-EMPTY; DEDMAN-1988-COILS] John Dedman, South Bank, 4/5 July 1988. Period fleet context; individual numbers unreadable.\nhttps://www.flickr.com/photos/johndedman/21297549753/\nhttps://www.flickr.com/photos/johndedman/21758443030/'),
           S('[BR-WOSS-1988 / M10] British Rail WOSS 612/10 Issue 2, October 1988, printed p.37 / PDF p.40; wheel limits.\nhttps://preserved.railcar.co.uk/documentation/woss/woss-612-10-2.pdf'),
           S('[M4] Dapol 4A-003-002 maker specification; bought axle profile partly unpublished.\nhttps://www.dapol.co.uk/products/4a-003-002-wagon-3-hole-disc-12-5mm-wheels-pack-20-wheels-on-10-axles'),
           S('[M5] 3SMR MU23 supplier external dimensions; internal cup geometry unmeasured.\nhttps://www.3smr.co.uk/wheelstock.html'),
           S('[M6; M13] MOROP NEM 362, nominal HO interface; Kadee #17 current product and installation guidance.\nhttps://www.morop.org/images/NEM_register/NEM_E/nem362_en_2004.pdf\nhttps://kadee.com/17-ho-scale-nem-362-european-style-couplers-short-7-11mm-280-inch-932\nhttps://kadee.com/media/documents/NEM-362.pdf'),
           S('[M7-M9] Formlabs Form Studio 1 envelope/tank guidance and Bambu Lab X1C specification; no installed materials or settings confirmed.\nhttps://formlabs.com/uk/support/What-is-the-largest-part-I-can-print-on-a-Formlabs-printer/\nhttps://formlabs.com/eu/support/resin-tank-types-form-studio-1/\nhttps://public-cdn.bambulab.com/store/bambulab-X1-carbon-tech-specs.pdf?v=20250715085516'),
           S('[M1; M11; M12] Project-native source, measured records, donor audit and identity record. Their hashes identify the actual examined files. The project reference standard is user-supplied and applied using its Fine-Detail Railway Models profile.'),
        ),
    ]
    # Build a shared exact content inventory before any renderer touches it.
    images = {}
    for pg in pages:
        for block in pg['blocks']:
            if block['kind'] == 'image' and block['name'] not in images:
                images[block['name']] = R.image(block['name'], render)
    return pages, images, statuses


def table_flowable(block, st):
    widths = [WIDTH*x for x in (block.get('widths') or [1/len(block['headers'])]*len(block['headers']))]
    rows = [[Paragraph(esc(x), st['thead']) for x in block['headers']]]
    rows += [[Paragraph(esc(x), st['cell']) for x in row] for row in block['rows']]
    t = Table(rows, colWidths=widths, hAlign='LEFT')
    t.setStyle(TableStyle([
        ('FONTNAME',(0,0),(-1,-1),FONT_REG),
        ('BACKGROUND',(0,0),(-1,0),colors.HexColor(BLUE)),
        ('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor(GREY)]),
        ('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),6),('RIGHTPADDING',(0,0),(-1,-1),6),
        ('TOPPADDING',(0,0),(-1,-1),5),('BOTTOMPADDING',(0,0),(-1,-1),5),
        ('LINEBELOW',(0,-1),(-1,-1),.5,colors.HexColor('#C5CED4')),
    ]))
    return t


def flowables(block, st, images):
    kind = block['kind']
    if kind in ['p','h','source']:
        return [Paragraph(linked_sources(block['text'],pdf=True) if kind=='source' else esc(block['text']), st[kind])]
    if kind == 'code':
        t = Table([[Paragraph(esc(block['text']), st['code'])]],colWidths=[WIDTH])
        t.setStyle(TableStyle([('FONTNAME',(0,0),(-1,-1),FONT_REG),('BACKGROUND',(0,0),(-1,-1),colors.HexColor(GREY)),('BOX',(0,0),(-1,-1),.4,colors.HexColor('#C5CED4')),('LEFTPADDING',(0,0),(-1,-1),8),('RIGHTPADDING',(0,0),(-1,-1),8),('TOPPADDING',(0,0),(-1,-1),8),('BOTTOMPADDING',(0,0),(-1,-1),8)]))
        return [t,Spacer(1,8)]
    if kind == 'callout':
        t = Table([[Paragraph(esc(block['text']), st['callout'])]],colWidths=[WIDTH])
        t.setStyle(TableStyle([('FONTNAME',(0,0),(-1,-1),FONT_REG),('BACKGROUND',(0,0),(-1,-1),colors.HexColor(GREY)),('LINEBEFORE',(0,0),(0,-1),3,colors.HexColor(RED)),('LEFTPADDING',(0,0),(-1,-1),10),('RIGHTPADDING',(0,0),(-1,-1),9),('TOPPADDING',(0,0),(-1,-1),8),('BOTTOMPADDING',(0,0),(-1,-1),8)]))
        return [t, Spacer(1,9)]
    if kind == 'table': return [table_flowable(block,st), Spacer(1,9)]
    if kind == 'image':
        path = images.get(block['name'])
        hmax = block['height_mm']*mm
        if path:
            w,h = PILImage.open(path).size
            s = min(WIDTH/w,hmax/h)
            im = Image(str(path),width=w*s,height=h*s)
            im.hAlign='CENTER'
            return [im,Spacer(1,4),Paragraph(esc(block['caption']),st['caption'])]
        box=Table([[Paragraph('LAYOUT PROOF - final native illustration pending: '+esc(block['name']),st['caption'])]],colWidths=[WIDTH],rowHeights=[hmax])
        box.setStyle(TableStyle([('FONTNAME',(0,0),(-1,-1),FONT_REG),('BOX',(0,0),(-1,-1),.6,colors.HexColor('#B3BEC6')),('VALIGN',(0,0),(-1,-1),'MIDDLE'),('BACKGROUND',(0,0),(-1,-1),colors.HexColor(GREY))]))
        return [box,Spacer(1,4),Paragraph(esc(block['caption']),st['caption'])]
    raise ValueError(kind)


def draw_pdf(path,pages,images,draft):
    st=styles()
    c=canvas.Canvas(str(path),pagesize=A4,pageCompression=1,initialFontName=FONT_REG,initialFontSize=10)
    c.setTitle('BR BBA R01 - Engineering Guide')
    c.setAuthor('BR 3D Models project')
    c.setSubject('Native OO BBA engineering candidate; historical acceptance open; measured digital checks')
    measured=[]
    for number,pg in enumerate(pages,1):
        c.setFillColor(colors.HexColor(BLUE)); c.rect(0,PAGE_H-17*mm,PAGE_W,17*mm,stroke=0,fill=1)
        c.setFillColor(colors.white);c.setFont(FONT_BOLD,9.5)
        c.drawString(LEFT,PAGE_H-10.5*mm,'BR 3D MODELS  /  BBA R01')
        c.setFont(FONT_REG,8);c.drawRightString(PAGE_W-RIGHT,PAGE_H-10.5*mm,'OO 1:76.2  |  ENGINEERING CANDIDATE')
        c.setFillColor(colors.HexColor(RED));c.rect(LEFT,PAGE_H-21*mm,22*mm,1.2*mm,stroke=0,fill=1)
        c.bookmarkPage('page'+str(number));c.addOutlineEntry(pg['title'],'page'+str(number),level=0)
        content=[Paragraph(esc(pg['title']),st['title'])]
        for block in pg['blocks']: content.extend(flowables(block,st,images))
        y=PAGE_H-TOP
        used=0
        for f in content:
            before=f.getSpaceBefore() if hasattr(f,'getSpaceBefore') else 0
            after=f.getSpaceAfter() if hasattr(f,'getSpaceAfter') else 0
            w,h=f.wrap(WIDTH,HEIGHT)
            y-=before+h
            if y<BOTTOM-0.1:
                c.save()
                raise ValueError(f'Page {number} ({pg["title"]}) overflows by {BOTTOM-y:.1f} points; edit content/layout rather than shrink type')
            x=LEFT
            if isinstance(f,Image):x=LEFT+(WIDTH-w)/2
            f.drawOn(c,x,y)
            y-=after;used+=before+h+after
        c.setStrokeColor(colors.HexColor('#BAC5CD'));c.setLineWidth(.4);c.line(LEFT,14*mm,PAGE_W-RIGHT,14*mm)
        c.setFillColor(colors.HexColor('#566670'));c.setFont(FONT_REG,8)
        c.drawString(LEFT,9.6*mm,'27 NOV 2026  |  PHYSICAL TRIALS NOT RUN')
        c.drawRightString(PAGE_W-RIGHT,9.6*mm,f'{number:02d} / {len(pages):02d}')
        if draft:
            c.setFillColor(colors.HexColor(RED));c.setFont(FONT_BOLD,7.5);c.drawCentredString(PAGE_W/2,18*mm,'LAYOUT PROOF - FINAL INPUTS PENDING')
        measured.append({'page':number,'title':pg['title'],'used_height_points':used,'available_height_points':HEIGHT,'remaining_points':HEIGHT-used})
        c.showPage()
    c.save()
    return measured


def text_blocks(pages):
    out=[]
    for i,pg in enumerate(pages,1):
        out += [f'{i:02d}. {pg["title"].upper()}','']
        for b in pg['blocks']:
            k=b['kind']
            if k in ['p','h','source','callout','code']:out += [ascii_dashes(b['text']),'']
            elif k=='table':
                out += [' | '.join(map(str,b['headers']))]
                out += [' | '.join(map(str,row)) for row in b['rows']]
                out += ['']
            elif k=='image':out += ['Figure: views/'+b['name']+'.png',ascii_dashes(b['caption']),'']
    return '\n'.join(out)


def write_html(path,pages,images,draft):
    css='''@page{size:A4;margin:0}*{box-sizing:border-box}body{margin:0;background:#dce2e6;color:#17242D;font-family:"Nimbus Sans",Arial,sans-serif}.page{width:210mm;min-height:297mm;margin:8mm auto;background:white;padding:27mm 19mm 19mm;position:relative;page-break-after:always}.brand{position:absolute;top:0;left:0;right:0;background:#002B4C;color:white;padding:6mm 19mm;font-size:10pt;font-weight:bold}.accent{height:1.2mm;width:22mm;background:#C5352B;position:absolute;left:19mm;top:20mm}h1{font-size:19pt;line-height:1.16;color:#002B4C;margin:0 0 12pt}h2{font-size:12pt;line-height:1.2;color:#002B4C;margin:8pt 0 5pt}p{font-size:10.3pt;line-height:1.28;margin:0 0 7pt}.source,figcaption{font-size:8.5pt;line-height:1.24;color:#52616C;overflow-wrap:anywhere}.callout{font-weight:bold;color:#002B4C;background:#EDF0F2;border-left:3px solid #C5352B;padding:8pt 10pt;margin:0 0 9pt}table{border-collapse:collapse;width:100%;font-size:9pt;line-height:1.24;margin-bottom:9pt}th{background:#002B4C;color:white;text-align:left}th,td{padding:5pt 6pt;vertical-align:top}tbody tr:nth-child(even){background:#EDF0F2}tr:last-child td{border-bottom:1px solid #C5CED4}figure{margin:0 0 8pt;text-align:center}figure img{max-width:100%;height:auto}figcaption{text-align:left;margin-top:4pt}.code{background:#EDF0F2;border:1px solid #C5CED4;padding:8pt;font-size:9pt;line-height:1.27;white-space:pre-wrap;overflow-wrap:anywhere;font-family:inherit}.missing{background:#EDF0F2;border:1px solid #B3BEC6;padding:20mm 5mm}.foot{position:absolute;bottom:10mm;left:19mm;right:19mm;border-top:1px solid #BAC5CD;padding-top:4mm;font-size:8pt;color:#566670;display:flex;justify-content:space-between}.draft{color:#C5352B;font-weight:bold;font-size:8pt}@media print{body{background:white}.page{margin:0}}'''
    out=['<!doctype html><html lang="en-GB"><head><meta charset="utf-8"><title>BR BBA R01 - Engineering Guide</title><style>'+css+'</style></head><body>']
    for i,pg in enumerate(pages,1):
        out += [f'<section class="page" id="page-{i}"><div class="brand">BR 3D MODELS / BBA R01 - OO 1:76.2</div><div class="accent"></div><h1>{esc(pg["title"])}</h1>']
        if draft:out += ['<p class="draft">LAYOUT PROOF - FINAL INPUTS PENDING</p>']
        for b in pg['blocks']:
            k=b['kind']
            if k in ['p','h','source','callout','code']:
                tag='h2' if k=='h' else 'pre' if k=='code' else 'p'
                content=linked_sources(b['text']) if k=='source' else esc(b['text'])
                out += [f'<{tag} class="{k}">{content}</{tag}>']
            elif k=='table':
                out+=['<table><thead><tr>'+''.join('<th>'+esc(x)+'</th>' for x in b['headers'])+'</tr></thead><tbody>']
                out+=['<tr>'+''.join('<td>'+esc(x)+'</td>' for x in row)+'</tr>' for row in b['rows']]
                out+=['</tbody></table>']
            elif k=='image':
                src='../views/'+b['name']+'.png'
                im=f'<img src="{src}" alt="{esc(b["caption"])}" style="max-height:{b["height_mm"]}mm">' if images.get(b['name']) else '<div class="missing">Final native illustration pending: '+esc(b['name'])+'</div>'
                out+=['<figure>'+im+'<figcaption>'+esc(b['caption'])+'</figcaption></figure>']
        out += [f'<div class="foot"><span>27 NOV 2026 | PHYSICAL TRIALS NOT RUN</span><span>{i:02d} / {len(pages):02d}</span></div></section>']
    out += ['</body></html>'];path.write_text('\n'.join(out))


def generate(root,allow_incomplete=False,output=None):
    root=Path(root).resolve();out=Path(output).resolve() if output else root/'docs';out.mkdir(parents=True,exist_ok=True)
    R=Records(root,allow_incomplete);fonts=register_fonts();pages,images,statuses=build_pages(R)
    # Final report can describe an actual FAIL, but cannot silently omit or stale-bind its evidence.
    issues=sorted(set(R.issues))
    if issues and not allow_incomplete:
        raise RuntimeError('Final report inputs not ready:\n'+'\n'.join(issues))
    draft=bool(issues)
    pdf=out/'BR_BBA_R01_Engineering_Guide.pdf';htmlpath=pdf.with_suffix('.html');txt=pdf.with_suffix('.txt')
    measurements=draw_pdf(pdf,pages,images,draft)
    master=text_blocks(pages);txt.write_text(master)
    write_html(htmlpath,pages,images,draft)
    assembly_path=out/'Manufacturing_and_Assembly.txt'
    mrefs=R.rows('references/manufacturing_sources.csv')
    assembly_source=assembly_text()+'\n'+'\n\n'.join('['+r['source_id']+'] '+r['title']+'\n'+r['author_date']+'\n'+r['url_or_local_reference']+'\nScope: '+r['examined_scope'] for r in mrefs)+'\n'
    assembly_path.write_text(assembly_source)
    reader=PdfReader(pdf);extracted='\n'.join(p.extract_text() or '' for p in reader.pages)
    expected_paras=[ascii_dashes(b['text']) for pg in pages for b in pg['blocks'] if b['kind'] in ['p','h','source','callout','code']]
    norm=lambda s:re.sub(r'\s+','',s).replace('\u00ad','')
    content_missing=[p[:100] for p in expected_paras if norm(p) not in norm(extracted)]
    report={'status':'PASS' if not issues and not content_missing and len(reader.pages)==len(pages) else 'NOT RUN' if draft and not content_missing else 'FAIL',
        'scope':'Shared-content generation, input hashes, page fit and PDF text integrity. Whole-page visual QA is a separate recorded check.',
        'draft':draft,'input_issues':issues,'native_sha256':R.native_hash,'inputs':R.inputs,'source_sha256':sha(__file__),
        'content_source_sha256':sha(Path(__file__).with_name('report_content.py')),'pages':len(reader.pages),'layout':measurements,
        'paragraph_count':len(expected_paras),'paragraphs_missing_from_pdf':content_missing,
        'same_content_model_pdf_html_text':True,'test_statuses':statuses,'fonts':fonts,
        'typography':'Nimbus Sans Regular/Bold embedded; Rail Alphabet unavailable; no Double Arrow used',
        'working_palette':{'blue':BLUE,'red':RED,'grey':GREY,'scope':'Document palette, not prototype colour matching'},
        'outputs':[{'file':str(p.relative_to(root)) if p.is_relative_to(root) else str(p),'sha256':sha(p),'bytes':p.stat().st_size} for p in [pdf,htmlpath,txt,assembly_path]],
        'visual_qa':'NOT RUN by this generator; render every page and inspect before delivery'}
    dest=root/'records/report_generation_qa.json' if not output else out/'report_generation_qa.json'
    dest.write_text(json.dumps(report,indent=2))
    (out/'BR_BBA_R01_Engineering_Guide_content.json').write_text(json.dumps(pages,indent=2,ensure_ascii=False))
    print(json.dumps({'status':report['status'],'draft':draft,'pages':len(reader.pages),'issues':issues,'content_missing':content_missing,'output':str(pdf)},indent=2))
    if content_missing:raise RuntimeError('PDF text-integrity check failed; see QA record')
    return report


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--root',type=Path,default=ROOT);ap.add_argument('--allow-incomplete',action='store_true');ap.add_argument('--output',type=Path)
    args=ap.parse_args();generate(args.root,args.allow_incomplete,args.output)
