#!/usr/bin/env python3
"""Create Plasmor OBA registers from the delivered files, without opening CAD.

Reads actual FCStd XML, build/export manifests and independent verification.
Does not mutate native documents or donor files. No FreeCAD import is needed.
Run: python3 source/make_project_records.py
"""
from __future__ import annotations
import ast
import collections
import csv
import hashlib
import json
import re
import zipfile
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
DONOR = ROOT / 'baseline' / 'BR_OBA_R01'
PHOTO = 'https://www.ltsv.com/rd/photo_view.php?id=52'
DESIGN_C = 'http://www.barrowmoremrg.co.uk/BRBDocuments/Book_320pt3_Issue.pdf#page=7'
DESIGN_E = 'http://www.barrowmoremrg.co.uk/BRBDocuments/Book320Part03Dugdale01_Issue.pdf#page=16'
HISTORY = 'https://www.ltsv.com/rd/profile_detail.php?id=26'
OUTPUTS: list[Path] = []


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_json(path, default=None):
    return json.loads(Path(path).read_text()) if Path(path).exists() else default


def write_text(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip() + '\n')
    OUTPUTS.append(path)


def write_csv(path, rows):
    assert rows, str(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    OUTPUTS.append(path)


def document_xml(path):
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read('Document.xml'))
    types = {o.get('name'): o.get('type') for o in root.findall('./Objects/Object')}
    objects = {o.get('name'): o for o in root.findall('./ObjectData/Object')}
    return root, types, objects


def sheet_rows(objects, name):
    obj = objects[name]
    cells = {c.get('address'): c for c in obj.findall('./Properties/Property[@name="cells"]/Cells/Cell')}
    result = []
    for address, cell in cells.items():
        alias = cell.get('alias')
        if not alias:
            continue
        row = re.search(r'\d+$', address).group()
        def content(column):
            v = cells.get(column + row)
            return '' if v is None else v.get('content', '').removeprefix("'")
        result.append(dict(sheet=name, cell=address, alias=alias, native_content=cell.get('content', ''),
                           evidence=content('C'), meaning=content('D')))
    return result


def linked_object(objects, name):
    obj = objects[name]
    link = obj.find('./Properties/Property[@name="LinkedObject"]/XLink')
    return '' if link is None else link.get('name', '')


def numeric_value(expression, values):
    """Evaluate only simple spreadsheet arithmetic; no Python eval or imports."""
    text = str(expression).lstrip('=')
    text = re.sub(r'\b(?:mm|deg)\b', '', text).strip()
    tree = ast.parse(text, mode='eval')
    def walk(node):
        if isinstance(node, ast.Expression):
            return walk(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.Name) and node.id in values:
            return values[node.id]
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            return walk(node.operand) * (-1 if isinstance(node.op, ast.USub) else 1)
        if isinstance(node, ast.BinOp):
            a, b = walk(node.left), walk(node.right)
            if isinstance(node.op, ast.Add): return a + b
            if isinstance(node.op, ast.Sub): return a - b
            if isinstance(node.op, ast.Mult): return a * b
            if isinstance(node.op, ast.Div): return a / b
        raise ValueError('Unsupported or unresolved expression: ' + expression)
    return walk(tree)


def parameter_values(rows):
    todo = {r['alias']: r['native_content'] for r in rows}
    result = {}
    for _ in range(len(todo) + 1):
        changed = False
        for alias, value in list(todo.items()):
            try:
                result[alias] = numeric_value(value, result)
            except (ValueError, KeyError, SyntaxError, TypeError):
                continue
            del todo[alias]
            changed = True
        if not changed:
            break
    return result, todo


def part_scope(part):
    if part.get('reference'): return 'Reference only'
    if part.get('coupon'): return 'Fit/detail coupon'
    if part.get('optional') or part.get('option'): return 'Optional printable'
    return 'Empty-wagon printable'


def module(ident):
    if ident.startswith('Coupon_'): return 'Fit and detail coupons'
    if ident == 'Optional_Static_Door_Trestle': return 'Static display support'
    if ident.startswith('Load_'): return 'Removable loads'
    if ident.startswith('Wire_Spanset_'): return 'Conversion floor restraints'
    if ident.startswith('Extension_'): return 'Conversion end extensions'
    if ident.startswith('End_'): return 'Original end structures'
    if ident == 'Interior_Deck' or ident.startswith('Bolster_'): return 'Deck and internal fittings'
    if ident.startswith(('Door_', 'Optional_Door_')): return 'Dropside doors and hardware'
    if ident.startswith(('Post_', 'Wire_Lifting_')): return 'Stanchions and lifting handles'
    if ident.startswith(('HW_', 'RG_Carrier', 'RG_Suspension')): return 'Suspension, wheelsets and bearing carriers'
    if ident.startswith(('RG_NEM', 'RG_Buffer', 'Drawhook')): return 'Buffers and couplings'
    if ident.startswith(('RG_', 'Wire_Air', 'Air_Cock')): return 'Brake equipment and pipes'
    if ident.startswith(('Wire_End', 'Lamp_')): return 'End handholds and small fittings'
    if ident == 'Primary_Chassis' or ident.startswith(('Solebar_', 'Headstock_')): return 'Primary chassis and structural members'
    raise ValueError('Unclassified module: ' + ident)


def evidence_and_interface(part):
    """Separate photographic/design compatibility from exact donor geometry."""
    ident = part['id']
    sources = 'P01; P02; P03; P05; P06 (research/sources.json)'
    if ident.startswith('Coupon_'):
        new = ident in ('Coupon_Extension_Sockets', 'Coupon_Extension_Pegs', 'Coupon_Load_Locators', 'Coupon_Extension_Sections')
        return ('Model engineering; no prototype-equivalence claim',
                'New conversion fit/detail coupon.' if new else 'Retained donor coupon tests model manufacturing interfaces; its geometry is not wagon prototype evidence.',
                part['description'],
                'Physical coupon results NOT RUN; a retained coupon does not qualify a new end, load or resin setting.',
                'source/body.py; source/build_plasmor.py; source/conversion.py')
    if ident == 'Primary_Chassis':
        return ('Compatible published datums; concealed geometry is model engineering',
                'Inspected OB001C and OB001E sheets agree on principal underframe datums. The rigid plate, rails, crossmembers, ballast recess and fixing access are inherited model engineering, not a surveyed steel underframe.',
                'OBA_UF_R01 frame, deck fixing, carrier and coupling axes retained unchanged.',
                'A common wheelbase alone does not prove the individual hidden structure; concealed sections and actual hardware fits remain provisional.', sources)
    if ident.startswith(('Solebar_', 'Headstock_')):
        return ('Conditional Shildon continuity',
                'Published C/E datums and Shildon wooden-door family support reuse. Square stops and bangers follow the production donor; per-door offsets were traced from 110678, not verified on 110535.',
                'Retained door slots, end tongues, buffer and air-port interfaces.',
                'Exact channel sections, opposite-side fittings and concealed crossmember geometry remain inherited inference.', sources)
    if ident.startswith('End_'):
        return ('Photographed original-end retention; concealed joint new',
                '110535 retains rounded original end shoulders beneath the narrower flat extension. Donor framing details and unobserved inner face remain conditional family interpretation.',
                'Original lower tongues and datums unchanged; two concealed upper socket bosses per end accept new extension pegs. See OBA_PLASMOR_END_R01.',
                'Two ends share the same master; the far end is not independently documented. Socket blocks are manufacturing additions, not prototype brackets.', sources)
    if ident.startswith('Extension_'):
        return ('Photographic conversion silhouette; inferred sections and attachment',
                '110535 photo trace supports a narrower rectangular top and four upper reinforcement stations with unequal overlaps. Height, width, local sections and hidden face are inferred; no later PNA extension copied.',
                'New OBA_PLASMOR_END_R01 twin-peg interface; original lower end interface retained.',
                'Approximately +/-1.5 mm model-scale inference uncertainty; 0.25 mm caps and 0.32 mm webs require coupons. Far-end identity is a continuity assumption.', 'P01; P02; research/selection.json; source/conversion.py')
    if ident.startswith(('Door_', 'Optional_Door_')):
        optional = ident.startswith('Optional_')
        return ('Conditional retained wooden-door geometry',
                '110535 photograph confirms retained wooden dropside doors. Five-plank construction and near-equal Shildon panels are represented; inherited individual hinge/stop fractions were traced from 110678.',
                'Tongue-free L2 substitute for supported static study; do not fit with normal Door_L2.' if optional else 'Retained positive-location tongues and separate paintable/replacement doors; hinges are static.',
                'Exact 110535 hardware offsets, catches and opposite-side arrangement are not individually confirmed. Static lowered-door pose is not a documented unloading scene.' if optional else 'Exact 110535 hardware offsets, catches and opposite-side arrangement remain unconfirmed; native equality is not historical acceptance.', sources)
    if ident.startswith(('Post_', 'Wire_Lifting_')):
        return ('Conditional telescopic-stanchion family continuity',
                'Production OBA telescopic stanchions and lifting handles are a documented family feature. Retention is plausible on the wooden-door conversion; actual travel restrictions after end extension are not established.',
                'Retained post sockets and removable inner posts; lifting hoops travel with the inner posts. Remove all six inner posts/hoops before deck service.',
                'Solid resin inner posts are static representations. Physical retention, strength and working movement NOT RUN.', sources)
    if ident == 'Interior_Deck':
        return ('Replaceable provisional interior; design-level floor loops evidenced',
                'OB001E specifies floor securing loops for Spanset straps. It does not locate or count them. No dated empty 110535 interior resolves timber floor details or six-turnover-bolster retention.',
                'Existing deck envelope and four fixing axes retained. Added sixteen wire bores for eight loops and eight model-only load-location sockets; see OBA_PLASMOR_DECK_R01.',
                'Floor pitch, six recesses/pivots and bolster retention remain donor continuity assumptions. Deck, bolsters and loops lift as one service module after inner-post removal.', sources)
    if ident.startswith('Bolster_'):
        return ('Historical retention unresolved',
                'Six turnover bolsters are documented for the production OBA family; their retention, removal or alteration on 110535 is not established. Stowed donor timbers remain separate replaceable parts.',
                'Retained open-top pivot seats. BolsterLift is a removal-study offset only.',
                'Geometry reused unchanged does not establish that this wagon retained all six bolsters in April 1989. Stations, recesses and pivot details are inferred.', sources)
    if ident.startswith('Wire_Spanset_'):
        return ('Existence supported at design level; layout provisional',
                'OB001E notes floor securing loops for Spanset straps. Eight positions and this loop form are a provisional model layout, not a recovered conversion drawing.',
                'New paired 0.35 mm bores per loop; 0.25 mm brass wire; eight independently replaceable references move with the deck.',
                'Do not print. Wire forming and fit NOT RUN. Quantity, stations, rise and fastening are not photographically confirmed.', 'P02; source/conversion.py; artwork/wire_template_record.json')
    if ident.startswith('Load_'):
        low = ident.startswith('Load_Low_')
        return ('Representative load interpretation' if low else 'Selected dated visible silhouette; hidden packing provisional',
                'Representative lower option supported by Plasmor block traffic, not a dated consignment on 110535.' if low else '110535 exhibition photo shows two elevated grey-block groups. Exact pack dimensions, count, block orientation, hidden lower tiers and restraint routes remain unresolved.',
                'Four deck-supported feet and locating pins per bank share OBA_PLASMOR_DECK_R01; remove vertically; no load carried by doors or fine posts.',
                'Open underside, shell, feet and pins are model engineering. Local measured sections are 0.705/0.725 mm on opposite scored sides and 0.700 mm at roof seams. PLAS-ENG-001 accepts the 0.020 mm side difference as a digital design deviation; original nominal/symmetry FAIL remains recorded. Pale upper appearance does not establish wrapping material. Actual weight, cured strength and load fit NOT RUN.', 'P01; research/load_livery_findings.json; source/conversion.py; records/load_shell_section_disposition.json; records/load_shell_actual_sections.json')
    if ident == 'Optional_Static_Door_Trestle':
        return ('Display equipment; no prototype claim',
                'A new model-only support makes the inherited non-working lowered-door arrangement reviewable. No detailed dated 110535 unloading photograph was found.',
                'Place beneath the tongue-free L2 alternative; add soft packing after physical trial. Remove from running configuration.',
                'Physical stability and contact fit NOT RUN. This does not establish a working door or miniature unloading mechanism.', 'source/conversion.py; source/configurations.py')
    if ident.startswith('HW_'):
        return ('Bought hardware envelope; not prototype or printable part',
                'Inherited catalogue candidates: Gibson 4013 12 mm OO wheelsets and ScaleLink WPY54 cups. Dimensions represent nominal modelling hardware, not a measured sample or exact prototype wheelset.',
                'Retained removable carrier seats. Model 12 mm wheel controls axle height; body and buffer datums remain independent.',
                'Do not print. Actual tread/flange/back-to-back, pinpoint ends, internal cup cones and end float remain unmeasured.', 'baseline/BR_OBA_R01/source/runninggear.py; reports/hardware_and_materials_plasmor.csv')
    if ident.startswith('RG_Carrier_'):
        return ('Functional model interface; no prototype shape claim',
                'Exact donor geometry and independent structural load path retained. Carrier geometry is manufactured model engineering separate from cosmetic suspension.',
                'OBA_UF_R01 carrier fixing and bearing seats unchanged; lower with wheelset and bearings after deck access and fastener removal.',
                'Cured/printed bearing seats, screw retention and bought hardware have not been physically qualified.', 'baseline/BR_OBA_R01/reports/family_interfaces.txt; source/runninggear.py')
    if ident.startswith('RG_Suspension_'):
        return ('Conditional Shildon suspension continuity',
                'BR design and Shildon family evidence support friction-link/parabolic suspension. Donor four-leaf sections and links use later preserved 110711 comparison, not detailed 1989 evidence for 110535.',
                'Separate cosmetic module; mounting pads retained; wheel loads remain on functional carriers.',
                'Fine leaf thickness, four-leaf representation, hidden hangers and circular approximation to spring curves remain inferred. Printing and durability NOT RUN.', sources)
    if ident.startswith('RG_Buffer_'):
        return ('Published buffer family and datums; fine shape conditional',
                'Inspected C/E design sheets support the self-contained buffer family, spacing, height and principal projection. Fine donor heads and bodies remain the production-family interpretation.',
                'Retained 1.80 mm peg in 2.10 mm nominal hole: 0.15 mm RADIAL clearance.',
                'Fixed resin representation; no sprung-buffer performance claimed. Dated individual condition and cured fit remain unmeasured.', sources)
    if ident.startswith('RG_NEM'):
        return ('Model coupling interface; no prototype shape claim',
                'Retained serviceable NEM cassette/spacer is a model engineering component. The bought Kadee 20 candidate and normative aperture do not prove installed geometry.',
                'OBA_UF_R01 pivot, pocket, spacer and total vertical gap unchanged; remove downwards after undoing pivot fastener.',
                'Knuckle height, actual head envelope, swing, coupling forces and physical running NOT RUN.', 'baseline/BR_OBA_R01/reports/family_interfaces.txt; reports/hardware_and_materials_plasmor.csv')
    if ident.startswith(('Wire_End_', 'Lamp_', 'Drawhook_')):
        return ('Conditional retained end fitting',
                'Generic production end fitting retained; visible original end continuity supports the method, but precise 110535 positions, unobserved end and later-comparison details are not all confirmed.',
                'Original independent wire bores or fitting positions retained; no added relocation inferred from a later PNA.',
                'Wire references must be formed from metal. Resin handhold alternatives, functional screw-link coupling and unseen notices are not claimed.', sources)
    if ident.startswith(('RG_', 'Air_Cock_', 'Wire_Air_')):
        return ('Brake family supported; detailed layout conditional',
                'C/E sheets support the disc/air-brake family. Donor brake equipment uses independently placed reservoir, cylinder, distributor and unequal handbrake sides, preserving model asymmetry.',
                'Retained independent locations and air-main route; no conversion-specific geometry copied from another wagon type.',
                'Hidden pipe routes, exact valve/cylinder types, linkages and opposite-side detail remain inferred. A matching donor solid does not resolve them.', sources)
    raise ValueError('Missing evidence case: ' + ident)


CLEARANCE = {
    'JointClearance': 'PER SIDE', 'PostFitClearance': 'PER SIDE',
    'BearingBoreAllowance': 'DIAMETRAL', 'BearingFlangeAllowance': 'DIAMETRAL',
    'BearingFlangeDepthClearance': 'TOTAL AXIAL', 'BearingAxialFloat': 'TOTAL AXIAL',
    'NEMPivotGap': 'TOTAL VERTICAL', 'ExtensionJointGap': 'TOTAL VERTICAL',
    'ExtensionJointClearance': 'RADIAL', 'ExtensionSocketExtraDepth': 'TOTAL AXIAL',
    'LoadLocationClearance': 'RADIAL', 'LoadPackGap': 'TOTAL GAP',
    'PlankGap': 'TOTAL GROOVE WIDTH', 'LoadJointWidth': 'TOTAL GROOVE WIDTH',
    'DeckScrewClearance': 'HOLE DIAMETER; 0.20 mm DIAMETRAL over nominal M1.6',
    'MountClearanceDiameter': 'HOLE DIAMETER; 0.20 mm DIAMETRAL over nominal M1.6',
    'WireHoleDiameter': 'HOLE DIAMETER; wire + 0.10 mm DIAMETRAL relief',
    'AnchorInsertion': 'TOTAL INSERTION; bore has 0.10 mm DIAMETRAL relief',
    'LoadPinInsertion': 'TOTAL INSERTION; bottom has 0.10 mm TOTAL AXIAL relief',
}


def make_parameters(root_xml, objects, manifest):
    rows = sheet_rows(objects, 'Parameters')
    metadata = sheet_rows(objects, 'Metadata')
    aliases = {r['alias'] for r in rows}
    manifest_rows = {r[0]: r for r in manifest['parameters']}
    values, unresolved = parameter_values(rows)
    direct = collections.defaultdict(list)
    for obj in root_xml.findall('./ObjectData/Object'):
        for ex in obj.findall('./Properties/Property[@name="ExpressionEngine"]/ExpressionEngine/Expression'):
            for a in set(re.findall(r'\bParameters\.([A-Za-z][A-Za-z0-9_]*)', ex.get('expression', ''))):
                direct[a].append(obj.get('name') + ':' + ex.get('path', ''))
    deps = {r['alias']: sorted(set(re.findall(r'\b[A-Za-z][A-Za-z0-9_]*\b', r['native_content'])) & aliases) for r in rows}
    def reachable(alias, visited=None):
        visited = set() if visited is None else visited
        if alias in visited: return False
        visited.add(alias)
        if direct[alias]: return True
        return any(reachable(other, visited) for other, inputs in deps.items() if alias in inputs)
    output = []
    for r in rows + metadata:
        a = r['alias']
        is_meta = r['sheet'] == 'Metadata'
        native = r['native_content'].removeprefix("'")
        unit = 'mm'
        if a in ('LoadingDoorAngle', 'HandbrakeSlope'): unit = 'degree'
        if a in ('Scale', 'Explode') or re.fullmatch(r'Door\d+(Hinge|Stop)(Left|Right)', a): unit = 'dimensionless'
        if a in ('Prototype', 'OriginalDesign', 'ConversionDesign'): unit = 'identifier/text'
        inputs = [] if is_meta else deps[a]
        has_geometry = False if is_meta else reachable(a)
        analysis = a == 'CouplerPullingFaceReach' and not is_meta
        if is_meta or not (has_geometry or analysis): role = 'Informational'
        elif inputs: role = 'Derived'
        else: role = 'Driving'
        effects = 'Informational metadata; ordinary recompute does not use this value for native geometry.' if is_meta else (
            'Separate curve-assessment input; no native-solid consumer. Run the assessment after editing.' if analysis else
            'Native geometry or presentation expressions consume this value directly or through derived cells.' if has_geometry else
            'No native expression consumer or derived descendant found; do not claim geometry changes on recompute.')
        if a.startswith('Door') and ('Hinge' in a or 'Stop' in a) and a != 'DoorHingeDiameter':
            effects += ' Per-door fractions come from donor 110678, not verified on selected 110535.'
        if a.startswith('Bolster') or a in ('FloorPlankPitch', 'FloorWidth'):
            effects += ' Floor/bolster retention and local geometry remain provisional for 110535.'
        if a in ('OverallHeight', 'PublishedOverallWidth'):
            effects += ' Original-end/maximum-fittings datum must not be confused with extended top/body-face width.'
        if a == 'Scale': effects += ' Editing scale does not rescale the model.'
        if a in ('LoadShell', 'LoadJointDepth', 'LoadJointWidth'):
            effects += ' The native nominal note is retained verbatim. Actual local probes found 0.705 mm negative-Y scored side, 0.725 mm positive-Y side and 0.700 mm roof seams. Accepted digital deviation PLAS-ENG-001 is in records/load_shell_section_disposition.json; the original nominal/symmetry FAIL is retained. These samples do not prove a global minimum wall or physical strength.'
        initial = manifest_rows.get(a, [a, native])[1]
        numeric = values.get(a, '') if not is_meta else ''
        output.append(dict(Sheet=r['sheet'], Cell=r['cell'], Alias=a, Role=role, Units=unit,
                           Initial_value_or_expression=initial, Native_saved_content=native,
                           Resolved_numeric_value=numeric, Dependencies='; '.join(inputs),
                           Native_expression_consumers=len(direct[a]) if not is_meta else 0,
                           Has_native_geometry_or_presentation_descendant=has_geometry,
                           Clearance_convention=CLEARANCE.get(a, 'NOT APPLICABLE: dimension, position, angle or proportion'),
                           Evidence=r['evidence'], Meaning_from_native_sheet=r['meaning'], Model_effect_or_limit=effects))
    write_csv(ROOT/'reports/parameter_inventory_with_roles.csv', output)
    write_csv(ROOT/'reports/informational_metadata_inventory.csv', [r for r in output if r['Role'] == 'Informational'])
    return values, output, unresolved


def make_provenance(manifest, donor_manifest, comparison, objects, donor_objects, types, binding, native_hash, donor_hash):
    donors = {p['id']: p for p in donor_manifest['parts']}
    tests = {p['id']: p for p in comparison['parts']}
    rows = []
    for p in manifest['parts']:
        ident, obj = p['id'], p['object_name']
        base, test = donors.get(ident), tests[ident]
        compatibility, evidence, interface, limits, sources = evidence_and_interface(p)
        rows.append(dict(Component_ID=ident, Module=module(ident), Use_scope=part_scope(p),
            Geometry_classification=test['classification'], Current_native_object=obj, Current_native_type=types[obj],
            Current_direct_link_target=linked_object(objects, obj), Current_authoring_master=p.get('master', ''),
            Source_release='BR OBA R01' if base else 'New BR Plasmor OBA R01 definition',
            Donor_source_part_ID=base['id'] if base else 'NOT APPLICABLE',
            Donor_source_object=base['object_name'] if base else 'NOT APPLICABLE',
            Donor_direct_link_target=linked_object(donor_objects, base['object_name']) if base else 'NOT APPLICABLE',
            Donor_authoring_master=base.get('master', '') if base else 'NOT APPLICABLE',
            Inspected_donor_FCStd_SHA256=donor_hash,
            Geometry_source_file='baseline/BR_OBA_R01/BR_OBA_R01.FCStd' if base else 'BR_Plasmor_OBA_R01.FCStd',
            Geometry_source_file_SHA256=donor_hash if base else native_hash,
            Independent_geometry_report='records/independent_donor_candidate01.json',
            Tested_candidate_SHA256=comparison['new_sha256'],
            Delivered_native_SHA256=native_hash, Delivered_geometry_binding=binding,
            BRep_symmetric_difference_mm3=test.get('symmetric_difference_mm3', 'NOT APPLICABLE'),
            Prototype_compatibility_status=compatibility, Prototype_compatibility_evidence=evidence,
            Interface_changes=interface, Consequential_limits=limits, Evidence_sources=sources,
            Method_provenance='Stock native-feature and link methods inherited through BR OBA R01 and its inspected Railfreight donors; method reuse is not prototype-geometry acceptance.',
            Proposed_manufacturing_process='DO NOT PRINT: buy/form metal' if p.get('reference') else p['process'],
            Raw_manifest_process=p['process'], Physical_manufacturing_acceptance='NOT RUN'))
    write_csv(ROOT/'reports/component_provenance_and_compatibility.csv', rows)
    return rows


def make_indices(manifest, exports, readback, types, objects, native_hash):
    all_exports = {p['id']: p for p in exports.get('parts', []) + exports.get('references', [])}
    readback_rows = {}
    for kind in ('stl', 'assembled_meshes', 'reference_meshes', 'step', 'three_mf'):
        for row in readback.get(kind, []): readback_rows[row['file']] = row
    def status(path):
        if not path: return 'NOT APPLICABLE'
        check = readback_rows.get(path)
        if check is None: return 'NOT RUN'
        if not (ROOT/path).is_file() or check.get('sha256') != sha(ROOT/path):
            return 'NOT RUN for current file hash'
        return check.get('status', check.get('xml_readback', 'NOT RUN'))
    layouts = collections.defaultdict(list)
    for layout in exports.get('layouts', []):
        for item in layout['items']: layouts[item['id']].append(layout['file'])
    configurations = collections.defaultdict(list)
    for cfg in manifest['configurations']:
        for item in cfg['items']: configurations[item['source_id']].append(cfg['name'] + ':' + item['link'])
    rows = []
    for p in manifest['parts']:
        ident = p['id']; ex = all_exports.get(ident, {})
        fitted = part_scope(p) in ('Empty-wagon printable', 'Reference only')
        step, stl = ex.get('step', ''), ex.get('stl', '')
        rows.append(dict(Part_ID=ident, Native_object=p['object_name'], Native_type=types[p['object_name']],
            Direct_link_target=linked_object(objects, p['object_name']), Authoring_master=p.get('master', ''),
            Module=module(ident), Use_scope=part_scope(p), Quantity_for_empty_wagon=1 if fitted else 0,
            Quantity_in_optional_set=1 if part_scope(p) == 'Optional printable' else 0,
            Manufacture='DO NOT PRINT' if p.get('reference') else p['process'], Description=p['description'],
            Empty_assembly_link='A_' + ident if fitted else '', Exploded_link='E_' + ident if fitted else '',
            Other_configuration_links='; '.join(configurations[ident]), STEP=step,
            STEP_SHA256=ex.get('step_sha256', ''), STEP_readback=status(step),
            Manufacturing_STL=stl, STL_SHA256=ex.get('stl_sha256', ''), STL_readback=status(stl),
            Assembled_reference_mesh=ex.get('assembled_stl', ''), Geometry_only_3MF='; '.join(layouts[ident]),
            Print_orientation_axis_angle=json.dumps(ex.get('print_rotation_axis_angle', [])),
            Print_translation_mm=json.dumps(ex.get('print_translation_mm', [])),
            Print_envelope_mm=json.dumps(ex.get('actual_print_bbox_mm', [])),
            Print_orientation_reason=ex.get('orientation_reason', 'Reference only; no manufacturing placement'),
            Support_and_slicer_acceptance='NOT RUN; geometry layouts contain no supports or machine settings',
            Current_native_SHA256=native_hash))
    write_csv(ROOT/'reports/part_index.csv', rows)
    assembly = []
    normal = [p['id'] for p in manifest['parts'] if part_scope(p) in ('Empty-wagon printable', 'Reference only')]
    native_configs = [dict(name='Assembled', group='Assembled', ids=normal,
                          scope='Complete empty wagon, including bought and wire references'),
                     dict(name='Exploded', group='Exploded', ids=normal,
                          scope='Same source definitions as empty wagon; offsets are presentation only')]
    for cfg in manifest['configurations']:
        native_configs.append(dict(name=cfg['name'], group=cfg['group'], ids=[r['source_id'] for r in cfg['items']], scope=cfg.get('acceptance', '')))
    for cfg in native_configs:
        assembly.append(dict(Kind='Native linked configuration', Name=cfg['name'], File='BR_Plasmor_OBA_R01.FCStd',
            Native_group=cfg['group'], Part_count=len(cfg['ids']), Part_IDs='; '.join(cfg['ids']),
            Scope=cfg['scope'], File_SHA256=native_hash, Readback_status='See independent native/configuration reports',
            Units='mm', Process_or_support_status='Physical arrangement NOT RUN'))
    for a in exports.get('steps', []):
        assembly.append(dict(Kind='Assembly STEP', Name=Path(a['file']).stem, File=a['file'], Native_group='',
            Part_count=len(a['ids']), Part_IDs='; '.join(a['ids']), Scope=a['scope'],
            File_SHA256=sha(ROOT/a['file']), Readback_status=status(a['file']), Units='mm', Process_or_support_status='Exchange geometry; references marked where included'))
    for a in exports.get('layouts', []):
        assembly.append(dict(Kind='Geometry-only 3MF', Name=Path(a['file']).stem, File=a['file'], Native_group='',
            Part_count=len(a['items']), Part_IDs='; '.join(r['id'] for r in a['items']),
            Scope=a['scope'], File_SHA256=sha(ROOT/a['file']), Readback_status=status(a['file']), Units='mm',
            Process_or_support_status=f"{a['process']}; envelope {a['bed_mm']}; edge allowance {a['edge_allowance_per_side_mm']} mm PER SIDE; support/brim reservation {a['part_support_or_brim_margin_per_side_mm']} mm PER SIDE; part gap {a['part_gap_total_mm']} mm TOTAL; support-height allowance {a['support_height_allowance_mm']} mm; slicing/supports NOT RUN"))
    write_csv(ROOT/'reports/assembly_index.csv', assembly)
    return rows, assembly


def make_interfaces(v, binding):
    f = lambda name: f'{v[name]:.6f}'
    text = f'''BR PLASMOR OBA R01 — OBA FAMILY INTERFACE SPECIFICATION
Revision: OBA_UF_R01 retained, plus OBA_PLASMOR_END_R01 and OBA_PLASMOR_DECK_R01.
Units: model millimetres. Scale: 1:76.2. Selected condition: 110535, 15 April 1989.

AUTHORITY AND SCOPE
The delivered native component definitions and Parameters sheet govern geometry.
This document records compatible donor interfaces and explicit conversion changes.
It does not amend or accept the preserved BR OBA R01 release. Exact reuse concerns
geometry only; the component register states the separate historical evidence.
Delivered-to-tested geometry identity: {binding}.
Sources: records/build_manifest.json; actual native XML; source/body.py,
source/runninggear.py and source/conversion.py; independent service records.

DATUMS AND PUBLISHED VALUES
X is longitudinal; Y transverse; Z above rail top. Origin is vehicle centre at
rail top. End A is negative X and photographed Side L is assigned negative Y.
FrameLength {f('FrameLength')}; Wheelbase {f('Wheelbase')};
DeckHeight {f('DeckHeight')}; BufferHeight {f('BufferHeight')}.
These use BR metric design values 10450, 6320, 1288 and 1050 mm respectively.
Nominal imperial captions are separate rounded descriptions, not replacements
for those metric dimensions. Original top {f('OverallHeight')} above rail comes
from 2616 mm; extended top {f('ExtendedEndHeight')} is photographic inference.
BodyWidth {f('BodyWidth')} is an inherited body-face estimate. The published
2674 mm maximum overall width includes fittings and is informational metadata.
InsideLength {f('InsideLength')}; FloorLength {f('FloorLength')};
FloorWidth {f('FloorWidth')}; EndPosition +/-{f('EndPosition')}.
The preserved resin end thickness places the outside panel faces approximately
0.356299 mm beyond each headstock face; original external framing adds 0.65 mm.
This is a model-thickness allowance preserving internal length, not a prototype
increase. No global shrinkage correction has been applied.

OBA_UF_R01 — STRUCTURE AND BEARINGS, RETAINED
The rigid chassis carries running and load forces without relying on doors,
extended ends or block loads. Cosmetic suspension is a separate module.
Axle stations X = +/-Wheelbase/2; axle centre Z = WheelDiameter/2 = {v['WheelDiameter']/2:.6f}.
Model wheel diameter {f('WheelDiameter')} is the unmeasured bought-hardware
candidate. Prototype 952 mm scales to 12.493438 mm. Body/buffer datums remain
independent of the chosen model wheel diameter.
Four carrier axes: X = axle station + {f('CarrierFixOffsetX')}; Y = +/-{f('CarrierFixY')}.
Bearing mouth separation {f('BearingMouthSpacing')} TOTAL across the wagon.
WPY54 nominal body diameter {f('BearingBodyDiameter')}, depth {f('BearingBodyDepth')};
flange diameter {f('BearingFlangeDiameter')}, thickness {f('BearingFlangeDepth')}.
Body allowance {f('BearingBoreAllowance')} DIAMETRAL, giving bore
{v['BearingBodyDiameter']+v['BearingBoreAllowance']:.6f} diameter and half that
allowance radially. Flange allowance {f('BearingFlangeAllowance')} DIAMETRAL,
giving counterbore {v['BearingFlangeDiameter']+v['BearingFlangeAllowance']:.6f} diameter.
Counterbore depth relief {f('BearingFlangeDepthClearance')} TOTAL AXIAL.
Reference-cone axle end float {f('BearingAxialFloat')} TOTAL, not per bearing.
Actual bearing cones, axle tips and fitted span remain unmeasured.
Carrier pilot diameter {f('CarrierPilotDiameter')}; frame clearance diameter
{f('MountClearanceDiameter')} for nominal M1.6. Screw length/head geometry must
be selected from measured hardware. Carrier, cups and wheelset lower together
after deck access and fastener removal; clear the wagon from the rails first.

OBA_UF_R01 — BODY, DOORS AND STANCHIONS, RETAINED
Deck fastening axes X = +/-{f('DeckFixX')}, Y = +/-{f('DeckFixY')}.
General JointClearance {f('JointClearance')} PER SIDE; PostFitClearance
{f('PostFitClearance')} PER SIDE. A symmetrical slot is larger than its tongue
by twice the stated per-side allowance in the relevant axis.
Two end tongues per end: width {f('EndTabWidth')}, depth {f('EndTabDepth')},
insertion {f('EndTabHeight')}; transverse centres +/-{f('EndTabY')}.
Lower end tongues, frame sockets and original end height are unchanged by the
conversion. Small inner root blocks are model strengthening, not proved steelwork.
Closed-door concealed tongues are 1.15 x 0.65 mm in 1.45 x 0.95 mm slots:
0.15 mm PER SIDE in both horizontal axes. DoorHeight {f('DoorHeight')},
DoorPanelWidth {f('DoorPanelWidth')}, DoorPitch {f('DoorPitch')}.
These are separate paintable doors. Hinges, catches and square stops are static.
Per-door hinge/stop offsets were traced from donor wagon 110678; they are not
individually verified for 110535. Opposite-side fittings remain conditional.
Six replaceable inner posts have width {f('InnerStanchionWidth')}; caps
{f('StanchionCapWidth')} x {f('StanchionCapDepth')}. Their two nominal
{f('WireHoleDiameter')} holes have 0.10 mm DIAMETRAL relief over
{f('WireDiameter')} wire, equivalent to 0.05 mm RADIAL relief. The enlarged
caps obstruct deck removal when fitted. Keep all six inner posts removable.
Stowed turnover timbers retain the donor open-top pivot seats (0.68 mm slot
width, 0.85 mm axial seat extent). Six-bolster retention, stations and recesses
are provisional for this conversion. BolsterLift is a removal offset only.

OBA_PLASMOR_END_R01 — NEW UPPER END INTERFACE
The original rounded end is retained below a separate flat-topped extension.
Width {f('ExtensionWidth')}; extended top {f('ExtendedEndHeight')} above rail;
increase over original top {v['ExtendedEndHeight']-v['OverallHeight']:.6f}.
The photographed outline, four channel positions and unequal overlaps support
the interpretation. Steel gauges, hidden faces, welds and exact attachments
remain unresolved. End B uses the same master as End A by continuity inference.
Each extension has two concealed vertical pegs, diameter
{f('ExtensionSpigotDiameter')}, at local X = -0.90 and Y = +/-EndTabY.
The new socket bosses sit on the inner face of the original end. These are
model joints, not claimed prototype attachment hardware.
Socket diameter = peg diameter + 2 x ExtensionJointClearance:
{v['ExtensionSpigotDiameter']+2*v['ExtensionJointClearance']:.6f} diameter.
Clearance {f('ExtensionJointClearance')} RADIAL =
{2*v['ExtensionJointClearance']:.6f} DIAMETRAL.
Peg insertion below old top {f('ExtensionSpigotLength')}; effective socket
depth below old top {v['ExtensionSpigotLength']+v['ExtensionSocketExtraDepth']:.6f};
bottom allowance {f('ExtensionSocketExtraDepth')} TOTAL AXIAL.
The boolean drill tool overruns the old top by 0.20 mm; that overrun is not
extra usable socket depth. The panel joint gap is {f('ExtensionJointGap')}
TOTAL VERTICAL. Locate and dry-fit before glue; coupon acceptance is NOT RUN.
Original end-to-chassis tongues, door interfaces and overall original-end
datum remain unchanged. End fit does not certify added extension durability.

OBA_PLASMOR_DECK_R01 — FLOOR LOOPS AND LOAD LOCATION
The deck remains an independent removable part with all original frame mounts.
Added floor equipment uses eight separate brass loop references, four each side:
X = (-1.5, -0.5, 0.5, 1.5) x DoorPitch; Y = +/-{f('AnchorLoopY')}.
OB001E explicitly mentions Spanset floor securing loops but does not establish
their number, stations, gauge, loop form or attachment. This layout is provisional.
Each loop has two legs: SIXTEEN wire holes in total. Wire diameter
{f('AnchorWireDiameter')}; hole diameter {v['AnchorWireDiameter']+.10:.6f};
0.10 mm DIAMETRAL = 0.05 mm RADIAL relief. Leg centres
{f('AnchorLoopSpacing')}; outside width {v['AnchorLoopSpacing']+v['AnchorWireDiameter']:.6f}.
Crown centre is {f('AnchorLoopRise')} above floor, outer crown
{v['AnchorLoopRise']+v['AnchorWireDiameter']/2:.6f} above floor. Leg insertion
{f('AnchorInsertion')}; bore bottom is 0.10 mm lower, a TOTAL AXIAL relief.
Sharp CAD elbows show a nominal envelope; form smooth real bends with springback.
Loops and the six stowed bolsters remain with the deck during removal.

Eight separate model-only load sockets support two load banks. Per bank, four
feet/pins use X = bank centre +/-{f('LoadFootX')}, Y = +/-{f('LoadFootY')}.
Bank centres X = +/-{f('LoadBankCentreX')}. Thus socket X stations are
-60, -20, +20 and +60 mm at this release, each with two Y positions.
Pin diameter {f('LoadPinDiameter')}; socket diameter
{v['LoadPinDiameter']+2*v['LoadLocationClearance']:.6f}; clearance
{f('LoadLocationClearance')} RADIAL = {2*v['LoadLocationClearance']:.6f} DIAMETRAL.
Pin insertion {f('LoadPinInsertion')}; usable socket depth below floor
{v['LoadPinInsertion']+.10:.6f}; bottom allowance 0.10 mm TOTAL AXIAL.
The boolean tool overruns the floor by 0.05 mm; this does not increase usable
depth. The nominal local deck residual below a load socket is
{v['DeckThickness']-v['LoadPinInsertion']-.10:.6f} before other local cuts.
Each shell has four connected support feet contacting the rigid deck. The
block load does not rest on doors, stanchions, delicate end detail or wire loops.
The open underside permits cleaning/drainage access; supports and curing still
require actual PreForm preparation. High and low banks share these locators.
Pack sizes, block arrangement, bands and hidden supports remain provisional.

COUPLINGS AND BUFFERS, RETAINED
Buffer centres {f('BufferSpacing')} apart, height {f('BufferHeight')}; nominal
head diameter {f('BufferHeadDiameter')}. Peg diameter {f('BufferPegDiameter')}
and 2.10 mm mating hole give 0.15 mm RADIAL / 0.30 mm DIAMETRAL clearance.
NEM aperture roof {f('NEMApertureRoofZ')} above rail, width
{f('NEMApertureWidth')}, height {f('NEMApertureHeight')}, length
{f('NEMPocketLength')}. Roof, aperture centre and knuckle centre are different
datums. Pivot setback {f('NEMPivotSetback')}, pocket-front setback
{f('NEMPocketFrontSetback')}; pivot gap {f('NEMPivotGap')} TOTAL VERTICAL.
The round fixed spacer nominally clears the pocket rear by 0.10 mm RADIAL.
Kadee reach {f('CouplerPullingFaceReach')} is a separate curve-analysis input;
it does not substitute for measuring the complete bought coupling envelope.

REQUIRED SERVICE SEQUENCE AND DIGITAL LIMITS
Remove block banks vertically. Remove all six inner stanchions with their
lifting hoops. Undo deck fasteners and lift deck, bolsters and floor loops as
one module. Ends and extensions can remain fitted in the tested sequence.
The deck-first sequence with inner posts fitted deliberately fails the recorded
diagnostic; do not conceal this clash by gluing posts or forcing the floor.
Remove carrier fixings through the opened deck, then lower each axle's wheelset,
two cups and two carriers together. Coupling modules withdraw downward after
pivot fastener removal. The wagon must be supported clear of the rails.
Independent service checks use exact native intersections at recorded sampled
positions and pass the documented sequences. Continuous swept-volume proof,
screwdriver/finger access and physical servicing are NOT RUN. Inspect the
per-path reports for sample spacing and omitted components.

FINE SECTIONS AND MANUFACTURING ACCEPTANCE
There is no unconditional global minimum-wall claim. In particular, the new
extension channel caps/top capping are 0.25 mm, upper and overlap webs 0.32 mm,
and panel web {f('ExtensionThickness')}. Inherited original end caps are
0.28 mm; solebar flanges {f('SolebarFlange')}; suspension leaves
{f('SpringLeafThickness')} at {f('SpringLeafPitch')} pitch leave only
{v['SpringLeafPitch']-v['SpringLeafThickness']:.6f} nominal visual separation.
These are supported fine features and unqualified thin-section candidates.
Door web {f('DoorThickness')}, scored grooves {f('PlankGrooveDepth')}; floor
web {f('DeckThickness')} leaves {v['DeckThickness']-v['BolsterThickness']:.6f}
nominal material below a bolster recess. Local intersections, holes and joints
must be assessed separately from these nominal sections.
Load shell {f('LoadShell')} minus scored depth {f('LoadJointDepth')} leaves
{v['LoadShell']-v['LoadJointDepth']:.6f} by nominal arithmetic. Actual independent
section probes measured 0.705 mm at the negative-Y scored side, 0.725 mm at
the positive-Y side and 0.700 mm at roof seams. R01 retains the 0.020 mm side
difference as accepted digital design deviation PLAS-ENG-001. The original
equal-side nominal/symmetry expectations remain FAIL; they were not relabelled.
See records/load_shell_actual_sections.json and
records/load_shell_section_disposition.json. The original failed suite is
records/development_history/load_shell_sections_candidate02.json.
These local samples are not a global wall-thickness or cured-strength proof.
Use all fourteen fit/detail coupons, including four new conversion coupons.
Form Studio 1 / Alpha Model V1 starts with 50-micrometre trials and a
30-micrometre coupon comparison. Printing, supports, cleaning, cure, fit,
paint, transfer application, durability and running remain NOT RUN.

CONFIGURATIONS AND EXPORT IDENTITY
Assembled and Exploded use identical same-document definitions. RaisedStanchions
and StaticLoading are static studies; the latter substitutes one tongue-free
L2 door and adds a separate trestle with soft packing. No working mechanism or
specific unloading scene is claimed. ExhibitionLoad and RepresentativeLowLoad
reuse the same empty-wagon definitions and their respective load-bank masters.
Export source definitions once per part ID. References are not resin print jobs.
3MF files are geometry layouts with reserved support space, not prepared slicer
jobs. The part and assembly indices record actual exported files and IDs.

OPEN HISTORICAL ITEMS
Do not use later PNA/PLAS, mesh-door or POA parts to fill these gaps. Retention of
six bolsters, precise floor loop stations, hidden brake routing, door-fitting
offsets, far-end construction and unreadable markings remain separately logged.
Method reuse and digital fit do not close those historical questions.
'''
    write_text(ROOT/'reports/family_interfaces.txt', text)


def make_fixed_detail_register(v):
    records = [
        ('Extension channel cap and top capping', .25, 'THICKNESS', 'source/conversion.py', 'Supported fine resin section; no universal minimum-wall claim', 'Coupon_Extension_Sections'),
        ('Extension upper/overlap web', .32, 'THICKNESS', 'source/conversion.py', 'Distinct from thinner 0.25 mm cap; hidden section inferred', 'Coupon_Extension_Sections'),
        ('Original end rib cap', .28, 'THICKNESS', 'source/body.py', 'Inherited manufacturing section, not measured prototype gauge', 'Coupon_Thin_Sections'),
        ('Door catch handle transverse section', .25, 'THICKNESS', 'source/body.py', 'Supported fine detail; cured strength unknown', 'Coupon_Thin_Sections'),
        ('Air-cock handle section', .25, 'THICKNESS', 'source/details.py', 'Supported fine detail; replace if fragile', 'Coupon_Thin_Sections'),
        ('Door bolt relief', .12, 'SURFACE RELIEF', 'source/body.py', 'Raised detail is not a freestanding wall', 'Coupon_Hinge_Detail'),
        ('Door tongue fit, each horizontal axis', .15, 'PER SIDE', 'source/body.py', '1.15 x 0.65 tongue in 1.45 x 0.95 slot; 0.30 total', 'Coupon_Door_Joints'),
        ('Buffer peg fit', .15, 'RADIAL', 'source/body.py; source/runninggear.py', '1.80 peg / 2.10 bore; 0.30 diametral', 'Coupon_End_Joints plus actual buffer trial'),
        ('Nominal lifting/end wire hole relief', .10, 'DIAMETRAL', 'source/body.py', '0.35 wire / 0.45 hole; 0.05 radial', 'Coupon_Wire_Fits'),
        ('Floor loop wire hole relief', .10, 'DIAMETRAL', 'source/conversion.py', '0.25 wire / 0.35 hole; 0.05 radial; sixteen holes', 'Coupon_Wire_Fits plus actual floor-loop trial'),
        ('Floor loop bore bottom relief', .10, 'TOTAL AXIAL', 'source/conversion.py', '0.45 insertion / 0.55 depth below deck', 'Actual floor-loop trial'),
        ('Air main/hose socket relief', .10, 'DIAMETRAL', 'source/details.py', '0.55 wire / 0.65 socket; 0.05 radial', 'Coupon_Wire_Fits plus actual air-cock trial'),
        ('Load locator bottom relief', .10, 'TOTAL AXIAL', 'source/conversion.py', '0.60 insertion / 0.70 usable depth below deck', 'Coupon_Load_Locators plus actual load'),
        ('NEM spacer/pocket rear relief', .10, 'RADIAL', 'source/runninggear.py', 'Round spacer keeps nominal radial clearance through yaw', 'Coupon_Actual_NEM_Pocket'),
        ('Spring interleaf visual gap', v['SpringLeafPitch']-v['SpringLeafThickness'], 'TOTAL GAP', 'source/runninggear.py', 'Fine visual separation, not a working sprung mechanism', 'Coupon_Thin_Sections plus suspension print'),
        ('Bolster pivot seat width', .68, 'SLOT WIDTH', 'source/body.py', 'Open-top removal seat; historical geometry inferred', 'Coupon_Bolster_Interfaces'),
        ('Bolster pivot seat axial extent', .85, 'TOTAL AXIAL EXTENT', 'source/body.py', 'Open-top removal seat; historical geometry inferred', 'Coupon_Bolster_Interfaces'),
        ('Negative-Y scored load side', .705, 'MEASURED LOCAL THICKNESS', 'records/load_shell_actual_sections.json', 'Accepted digital deviation PLAS-ENG-001; original equal-side nominal expectation remains FAIL; not a global minimum', 'Actual load section and strength trial'),
        ('Positive-Y scored load side', .725, 'MEASURED LOCAL THICKNESS', 'records/load_shell_actual_sections.json', 'Opposite side differs by 0.020 mm; no physical strength acceptance', 'Actual load section and strength trial'),
        ('Load roof seam', .700, 'MEASURED LOCAL THICKNESS', 'records/load_shell_actual_sections.json', 'Sampled roof seam only; no global minimum-wall proof', 'Actual load cleaning, curing and strength trial'),
    ]
    write_csv(ROOT/'reports/fixed_detail_and_clearance_register.csv', [dict(Feature=a, Nominal_model_mm=b,
        Convention=c, Source=d, Limitation=e, Coupon_or_trial=f, Physical_acceptance='NOT RUN') for a,b,c,d,e,f in records])


def geometry_adoption_chain(final_hash, compared_hash, ids):
    """Follow explicit independent saved-file identity checks, not timestamps."""
    edges = []
    for path in sorted((ROOT/'records').glob('*adoption.json')):
        report = read_json(path, {})
        if report.get('status') != 'PASS':
            continue
        parts = report.get('parts', [])
        if {p.get('id') for p in parts} != set(ids) or any(p.get('status') != 'PASS' for p in parts):
            continue
        if report.get('unexpected_native_semantic_changes'):
            continue
        if report.get('changed_native_signatures'):
            continue
        if report.get('final_sha256') and report.get('tested_snapshot_sha256'):
            edges.append((report['final_sha256'], report['tested_snapshot_sha256'], path))
    queue = [(final_hash, [])]
    visited = set()
    while queue:
        current, chain = queue.pop(0)
        if current == compared_hash:
            return chain
        if current in visited:
            continue
        visited.add(current)
        for final, tested, path in edges:
            if final == current:
                queue.append((tested, chain + [path]))
    return None


def main():
    native = ROOT/'BR_Plasmor_OBA_R01.FCStd'
    donor_native = DONOR/'BR_OBA_R01.FCStd'
    native_hash, donor_hash = sha(native), sha(donor_native)
    manifest = read_json(ROOT/'records/build_manifest.json')
    donor_manifest = read_json(DONOR/'records/build_manifest.json')
    comparison = read_json(ROOT/'records/independent_donor_candidate01.json')
    exports = read_json(ROOT/'records/export_manifest.json', {})
    readback = read_json(ROOT/'records/export_readback.json', {})
    assert comparison and manifest and donor_manifest, 'Required comparison/manifests absent'
    expected_printable = {p['id'] for p in manifest['parts'] if not p.get('reference')}
    expected_references = {p['id'] for p in manifest['parts'] if p.get('reference')}
    assert exports.get('finished_utc') and {p['id'] for p in exports.get('parts', [])} == expected_printable and {p['id'] for p in exports.get('references', [])} == expected_references, 'Export manifest is absent/incomplete or still being written; rerun after export completion'
    assert donor_hash == comparison['donor_sha256'], 'Donor differs from independently compared release'
    ids = [p['id'] for p in manifest['parts']]
    assert len(ids) == len(set(ids)), 'Duplicate part IDs'
    assert set(ids) == {p['id'] for p in comparison['parts']}, 'Comparator part set differs'
    adoption_paths = geometry_adoption_chain(native_hash, comparison['new_sha256'], ids)
    if native_hash == comparison['new_sha256']:
        binding = 'PASS: delivered native is the tested comparison snapshot'
    elif adoption_paths:
        binding = 'PASS: ' + ' -> '.join(p.name for p in adoption_paths) + ' binds delivered geometry and remaining native controls to tested snapshot; declared metadata relocation is separate'
    else:
        binding = 'NOT RUN for this exact delivered file hash; comparison applies to its named tested snapshot'
    xml, types, objects = document_xml(native)
    _, _, donor_objects = document_xml(donor_native)
    values, parameter_rows, unresolved = make_parameters(xml, objects, manifest)
    assert not unresolved, 'Unresolved numeric Parameters: ' + str(unresolved)
    assert {r['Alias'] for r in parameter_rows if r['Sheet'] == 'Parameters'} == {r[0] for r in manifest['parameters']}, 'Native/manifest parameter aliases differ'
    provenance = make_provenance(manifest, donor_manifest, comparison, objects, donor_objects, types, binding, native_hash, donor_hash)
    part_rows, assembly_rows = make_indices(manifest, exports, readback, types, objects, native_hash)
    make_interfaces(values, binding)
    make_fixed_detail_register(values)
    categories = collections.Counter(r['Geometry_classification'] for r in provenance)
    scopes = collections.Counter(r['Use_scope'] for r in provenance)
    scope_categories = {scope: dict(collections.Counter(r['Geometry_classification'] for r in provenance if r['Use_scope'] == scope)) for scope in scopes}
    roles = collections.Counter(r['Role'] for r in parameter_rows)
    export_binding = ('PASS' if exports.get('source_hashes', {}).get('native_fcstd') == native_hash and
                      exports.get('source_hashes', {}).get('build_manifest') == sha(ROOT/'records/build_manifest.json') else 'NOT RUN for current native/manifest hashes')
    readback_binding = ('PASS' if readback.get('source_hashes') == exports.get('source_hashes') and readback.get('status') == 'PASS' and readback.get('finished_utc') else 'NOT RUN for current export source hashes')
    report = f'''BR PLASMOR OBA R01 — PART, ASSEMBLY AND PROVENANCE INDEX

{len(ids)}-component release inventory is generated from the actual manifest; totals:
{json.dumps(dict(scopes), indent=2)}
Geometry classification against preserved BR OBA R01:
{json.dumps(dict(categories), indent=2)}
Classification within each use category:
{json.dumps(scope_categories, indent=2)}

The empty wagon uses {scopes['Empty-wagon printable']} printable definitions plus
{scopes['Reference only']} bought/wire references. Coupons and optional load/display
parts are not extra fitted pieces. High and low load banks are alternatives.
The static L2 door replaces Door_L2; it is not added beside the closed door.

Native donor: baseline/BR_OBA_R01/BR_OBA_R01.FCStd
Donor SHA-256: {donor_hash}
Delivered native SHA-256: {native_hash}
Delivered geometry binding: {binding}
Current export/native identity binding: {export_binding}
Independent export-readback identity binding: {readback_binding}
Source manifests and exact-object records are retained in records/ and baseline/.

component_provenance_and_compatibility.csv gives one row per actual component,
including exact donor part ID, native object, direct link target, authoring master,
release hash, numerical geometry result and separate prototype compatibility.
The {categories['REUSED UNCHANGED']} unchanged solids do not prove that every hidden detail belongs on 110535.
Changed donor parts: {', '.join(r['Component_ID'] for r in provenance if r['Geometry_classification'] == 'MODIFIED')}. Added conversion
geometry is independent; no later PNA or POA geometry is substituted.

part_index.csv maps all {len(part_rows)} IDs to native objects, configuration links,
STEP, manufacturing STL, assembled reference meshes and geometry-only 3MF layouts.
The export manifest contains {len(exports.get('parts', []))} printable instances,
{len(exports.get('references', []))} references, {len(exports.get('steps', []))} assembly
STEPs and {len(exports.get('layouts', []))} 3MF layouts. References have no printable
STL route. The complete assembly STEP includes reference geometry and is labelled.
assembly_index.csv lists {len(assembly_rows)} native/exchange/layout arrangements with
explicit part IDs and scope. All export coordinates and sizes use millimetres.

parameter_inventory_with_roles.csv lists the live Parameters and Metadata cells,
with saved contents, resolved numeric values, roles, units, consumers and limits.
Role totals: {json.dumps(dict(roles), sort_keys=True)}.
Derived cells depend on other aliases. Literal negative coordinates remain
driving values even though FreeCAD stores them with an equals sign. Metadata is
informational; changing Scale alone does not rescale the model. Coupler reach
drives separate curve analysis and does not alter a native solid by recompute.

family_interfaces.txt retains OBA_UF_R01 where compatible and issues explicit
OBA_PLASMOR_END_R01 and OBA_PLASMOR_DECK_R01 revisions. The fixed-detail register
records supported thin sections and allowances that are stock native feature
dimensions rather than spreadsheet aliases. No blanket minimum-wall claim is made.

These records are generated with standard Python by:
python3 source/make_project_records.py
This command reads existing delivered files. It does not rebuild or change CAD,
rerun geometric checks, prepare slicer supports, or qualify physical manufacture.
Independent results remain in their original named reports; any source change
requires the affected checks to be rerun. Printing, assembly, paint, transfers,
durability and running are NOT RUN.
'''
    write_text(ROOT/'reports/part_and_assembly_index.txt', report)
    inputs = [native, donor_native, ROOT/'records/build_manifest.json', DONOR/'records/build_manifest.json',
              ROOT/'records/independent_donor_candidate01.json', ROOT/'records/export_manifest.json', ROOT/'records/export_readback.json']
    inputs += adoption_paths or []
    for name in ('load_shell_actual_sections.json', 'load_shell_section_disposition.json', 'development_history/load_shell_sections_candidate02.json'):
        path = ROOT/'records'/name
        if path.exists(): inputs.append(path)
    result = dict(project='BR_Plasmor_OBA_R01', generated_by='source/make_project_records.py',
        scope='Document/manifest cross-reference generation, not an independent geometry or physical verification',
        input_sha256={str(p.relative_to(ROOT)):sha(p) for p in inputs},
        geometry_binding=binding, export_identity_binding=export_binding, export_readback_identity_binding=readback_binding,
        part_count=len(ids), geometry_counts=dict(categories), use_counts=dict(scopes),
        scope_geometry_counts=scope_categories, parameter_rows=len(parameter_rows), parameter_roles=dict(roles),
        output_sha256={str(p.relative_to(ROOT)):sha(p) for p in OUTPUTS},
        consistency_checks={'unique_part_ids':'PASS', 'comparator_part_set':'PASS', 'donor_hash_matches_comparator':'PASS',
                            'native_parameter_arithmetic':'PASS', 'source_object_names_present':'PASS',
                            'native_parameter_aliases_match_manifest':'PASS',
                            'complete_export_part_and_reference_sets':'PASS',
                            'informational_values_separate_from_parameters': 'PASS' if not any(r['Sheet']=='Parameters' and r['Role']=='Informational' for r in parameter_rows) else 'FAIL'},
        physical_acceptance='NOT RUN')
    (ROOT/'records/project_record_generation.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps({k:result[k] for k in ('part_count','geometry_counts','use_counts','parameter_rows','parameter_roles','geometry_binding','export_identity_binding')}, indent=2))


if __name__ == '__main__':
    main()
