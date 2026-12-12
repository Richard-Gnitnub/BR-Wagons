"""Read-only dependency, material-volume and ballast-space audit.

Run with: QT_QPA_PLATFORM=offscreen /usr/bin/python3 reports/inspect_parameter_dependencies.py
No document object is changed, recomputed or saved. Shape operations create only
temporary in-memory OCC geometry. Output files are confined to reports/.
"""
import csv
import hashlib
import json
import math
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

sys.path[:0] = ['/usr/lib/freecad/lib', '/usr/lib/freecad-python3/lib', '/usr/share/freecad/Mod']
import FreeCAD as App
import Part

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'reports'
NATIVE = ROOT / 'OTA_ExVDA_R01.FCStd'
MANIFEST = ROOT / 'verification/build_manifest.json'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def serial_value(value):
    result = {'text': str(value)}
    if hasattr(value, 'Value'):
        result['numeric_value'] = float(value.Value)
        result['unit'] = str(value.Unit)
    elif isinstance(value, (int, float)):
        result['numeric_value'] = float(value)
    return result


def bbox_values(box):
    return [float(v) for v in (box.XMin, box.YMin, box.ZMin, box.XMax, box.YMax, box.ZMax)]


def bbox_near(a, b, gap=0):
    return all(a[i] <= b[i+3]+gap and b[i] <= a[i+3]+gap for i in range(3))


def main():
    before = sha(NATIVE)
    manifest_hash = sha(MANIFEST)
    manifest = json.loads(MANIFEST.read_text())
    doc = App.openDocument(str(NATIVE))
    sheet = doc.Parameters
    alias_rows = []
    aliases = set()
    cells = {}
    for row_index, row in enumerate(manifest['rows'], 2):
        name, source_value, evidence, meaning = row
        cell = 'B' + str(row_index)
        observed_alias = sheet.getAlias(cell)
        if observed_alias != name:
            raise ValueError('Manifest/saved sheet mismatch: %s %s %s' % (cell, name, observed_alias))
        aliases.add(name)
        cells[cell] = name
        alias_rows.append(dict(row=row_index, cell=cell, alias=name,
                               saved_contents=sheet.getContents(cell),
                               value=serial_value(getattr(sheet, name)),
                               source_value=source_value, evidence=evidence, meaning=meaning))

    def mentioned_aliases(expression):
        # Current saved expressions use Parameters.alias; sheet formulas use
        # bare aliases. Whole identifiers also recognise saved cell references.
        identifiers = set(re.findall(r'\b[A-Za-z_][A-Za-z_0-9]*\b', str(expression)))
        return (identifiers & aliases) | {cells[t] for t in identifiers if t in cells}

    sheet_dependencies = {}
    for row in alias_rows:
        deps = mentioned_aliases(row['saved_contents']) - {row['alias']}
        sheet_dependencies[row['alias']] = deps
        row['formula_dependencies'] = sorted(deps)
        row['is_derived_formula'] = bool(deps)

    def expand(initial):
        used = set(initial)
        todo = list(initial)
        while todo:
            alias = todo.pop()
            for dependency in sheet_dependencies.get(alias, set()):
                if dependency not in used:
                    used.add(dependency)
                    todo.append(dependency)
        return used

    object_expressions = {}
    global_consumers = defaultdict(list)
    for obj in doc.Objects:
        if obj is sheet:
            continue
        expressions = []
        for prop, expression in getattr(obj, 'ExpressionEngine', []):
            used = mentioned_aliases(expression)
            expressions.append({'property': prop, 'expression': str(expression), 'aliases': sorted(used)})
            for alias in used:
                global_consumers[alias].append({'object': obj.Name, 'property': prop, 'expression': str(expression)})
        object_expressions[obj.Name] = expressions

    dependency_cache = {}

    def geometric_ancestors(obj):
        # STOP at the sheet: taking all its formulas would incorrectly make
        # every alias appear to drive every component.
        if obj.Name in dependency_cache:
            return dependency_cache[obj.Name]
        visited = set()
        stack = [obj]
        while stack:
            node = stack.pop()
            if node is sheet or node.TypeId == 'Spreadsheet::Sheet' or node.Name in visited:
                continue
            visited.add(node.Name)
            stack.extend(child for child in node.OutList if child is not sheet)
        dependency_cache[obj.Name] = visited
        return visited

    target_records = []
    used_by_alias = defaultdict(lambda: defaultdict(set))
    direct_by_alias = defaultdict(lambda: defaultdict(set))

    def add_target(name, obj, category, presentation_only=False):
        nodes = {obj.Name} if presentation_only else geometric_ancestors(obj)
        direct = set()
        consumers = []
        for node in sorted(nodes):
            for expression in object_expressions.get(node, []):
                direct.update(expression['aliases'])
                if expression['aliases']:
                    consumers.append({'object': node, **expression})
        expanded = expand(direct)
        for alias in expanded:
            used_by_alias[alias][category].add(name)
        for alias in direct:
            direct_by_alias[alias][category].add(name)
        target_records.append({'target': name, 'object': obj.Name, 'category': category,
                               'ancestor_count_excluding_sheet': len(nodes),
                               'direct_aliases': sorted(direct), 'all_aliases_including_sheet_formulas': sorted(expanded),
                               'expression_consumers': consumers})

    known_objects = set()
    for part in manifest['parts']:
        obj = doc.getObject(part['object_name'])
        if obj is None:
            raise ValueError('Missing final object: ' + part['object_name'])
        category = 'coupon' if part.get('coupon') else ('load_option' if part.get('option') else
                   ('hardware_reference' if part.get('reference') else 'printed_vehicle'))
        add_target(part['id'], obj, category)
        known_objects.add(obj.Name)
    for obj in doc.BoughtComponents.Group:
        if obj.Name not in known_objects and hasattr(obj, 'Shape') and not obj.Shape.isNull():
            add_target(obj.Name, obj, 'hardware_reference')
    for obj in doc.LoadReferences.Group:
        if hasattr(obj, 'Shape') and not obj.Shape.isNull():
            add_target(obj.Name, obj, 'load_reference')
    for group in (doc.Assembled, doc.Exploded):
        for obj in group.Group:
            add_target(obj.Name, obj, 'presentation', presentation_only=True)

    class_counts = Counter()
    for row in alias_rows:
        name = row['alias']
        scopes = used_by_alias[name]
        if scopes.get('printed_vehicle'):
            classification = 'DERIVED_VEHICLE_GEOMETRY' if row['is_derived_formula'] else 'DRIVING_VEHICLE_GEOMETRY'
        elif scopes.get('load_option'):
            classification = 'DERIVED_LOAD_OPTION_GEOMETRY' if row['is_derived_formula'] else 'DRIVING_LOAD_OPTION_GEOMETRY'
        elif scopes.get('coupon'):
            classification = 'COUPON_ONLY'
        elif scopes.get('hardware_reference') or scopes.get('load_reference'):
            classification = 'REFERENCE_GEOMETRY_ONLY'
        elif scopes.get('presentation'):
            classification = 'PRESENTATION_ONLY'
        elif global_consumers.get(name):
            classification = 'UNCONNECTED_CONSTRUCTION_ONLY'
        else:
            classification = 'UNUSED_METADATA'
        row['classification'] = classification
        row['target_counts'] = {k: len(v) for k, v in sorted(scopes.items())}
        row['targets_including_indirect_formula_effects'] = {k: sorted(v) for k, v in sorted(scopes.items())}
        row['targets_with_direct_expression_reference'] = {k: sorted(v) for k, v in sorted(direct_by_alias[name].items())}
        row['global_expression_consumers_including_unconnected_construction'] = global_consumers.get(name, [])
        class_counts[classification] += 1

    fixed = [
        {'item': 'Scale', 'value': 76.2, 'status': 'FIXED SOURCE CONFIGURATION',
         'meaning': 'Many prototype conversions use literal76.2. No saved Scale alias drives a global rescale.'},
        {'item': 'Stanchion count', 'value': '8 on each side', 'status': 'FIXED TOPOLOGY',
         'meaning': 'Individual positions are live. Editing a position does not create/delete stanchions; far side is inferred.'},
        {'item': 'End intermediate-rib count', 'value': 'EndA1; EndB2', 'status': 'FIXED TOPOLOGY WITH LIVE POSITIONS',
         'meaning': 'EndIntermediateA/B1/B2 move the respective ribs. EndA is the visible one-rib reconstruction with occlusion uncertainty; EndB retains two type-inferred ribs.'},
        {'item': 'Deck joint count', 'value': '24 cuts per half deck', 'status': 'FIXED TOPOLOGY',
         'meaning': 'Pitch/depth are live but the number of cuts is fixed; bounded edits need reinspection.'},
        {'item': 'Underfloor model stiffeners', 'value': '5; X=-59,-31,0,31,59mm', 'status': 'FIXED SOURCE LOCATIONS',
         'meaning': 'These engineering additions are not a complete surveyed prototype crossmember schedule.'},
        {'item': 'Near-side reel count', 'value': 8, 'status': 'FIXED TOPOLOGY',
         'meaning': 'Each ReelXL station is live; unseen far-side reels are not generated.'},
        {'item': 'Load reference', 'value': '4 groups ×4layers ×5 cylinders', 'status': 'FIXED TOPOLOGY WITH LIVE HEIGHT',
         'meaning': 'LoadHeight now changes layer spacing; it changes reference cylinders, not fabricated logs.'},
        {'item': 'Leaf-pack detail count', 'value': '11 illustrative leaves', 'status': 'FIXED SOURCE COUNT',
         'meaning': 'Several dimensions are live; exact prototype leaf count and shape remain inference.'},
        {'item': 'Local fixed detail', 'value': 'Some rib stations, fixings, eye sizes, margins and bracket coordinates',
         'status': 'EDITABLE NATIVE FEATURES / FIXED SOURCE CONFIGURATION',
         'meaning': 'Not every native dimension is promoted to the parameter sheet. Editing stock features is possible but source regeneration restores source constants.'},
    ]
    inventory = {'project': 'OTA Ex-VDA R01', 'time_utc': datetime.now(timezone.utc).isoformat(),
                 'method': 'Read saved native graph OutList and actual ExpressionEngine; stop at Spreadsheet, expand only named aliases/cells in consumed sheet formulas. Inspect final manifest objects, coupons, load options/references and presentation separately.',
                 'native_sha256_at_open': before, 'manifest_sha256': manifest_hash,
                 'build_source_sha256': sha(ROOT / 'source/build_ota.py'),
                 'freecad_version': App.Version(), 'native_object_count': len(doc.Objects),
                 'manifest_part_count': len(manifest['parts']), 'alias_count': len(alias_rows),
                 'classification_counts': dict(class_counts), 'aliases': alias_rows,
                 'fixed_source_configuration': fixed,
                 'limits': ['Dependency is evidence of a live expression path; it does not prove monotonic movement or a safe arbitrary edit range.',
                            'Some expressions can include a parameter in a cancelling or zero-multiplier term; ordinary recompute edit trials belong in the verification report.',
                            'Presented colours, evidence strings, source URLs and prototype notes are metadata, not geometry drivers.',
                            'No parameters were changed during this audit.']}
    (OUT / 'parameter_dependency_inventory.json').write_text(json.dumps(inventory, indent=2) + '\n')
    # Store complete expression evidence separately, keeping the main inventory readable.
    (OUT / 'parameter_dependency_paths.json').write_text(json.dumps(target_records, indent=2) + '\n')
    with (OUT / 'parameter_dependency_inventory.csv').open('w', newline='') as handle:
        writer = csv.writer(handle)
        writer.writerow(['cell', 'alias', 'saved_value', 'saved_formula_or_literal', 'formula_dependencies',
                         'classification', 'vehicle_part_count', 'option_part_count', 'coupon_count',
                         'hardware_reference_count', 'load_reference_count', 'presentation_count',
                         'vehicle_parts', 'evidence', 'meaning'])
        for row in alias_rows:
            counts = row['target_counts']
            writer.writerow([row['cell'], row['alias'], row['value']['text'], row['saved_contents'],
                             '; '.join(row['formula_dependencies']), row['classification'],
                             *[counts.get(k, 0) for k in ('printed_vehicle', 'load_option', 'coupon', 'hardware_reference', 'load_reference', 'presentation')],
                             '; '.join(row['targets_including_indirect_formula_effects'].get('printed_vehicle', [])),
                             row['evidence'], row['meaning']])

    mass_parts = []
    mass_totals = defaultdict(lambda: defaultdict(float))
    obstacles = {}
    for part in manifest['parts']:
        obj = doc.getObject(part['object_name'])
        shape = obj.Shape
        category = 'coupon' if part.get('coupon') else ('load_option' if part.get('option') else
                   ('hardware_reference' if part.get('reference') else 'printed_vehicle'))
        process = part['process'].lower()
        volume = float(shape.Volume)
        mass_parts.append({'id': part['id'], 'object': obj.Name, 'category': category, 'process': process,
                           'native_volume_mm3': volume, 'native_valid': shape.isValid(),
                           'native_solids': len(shape.Solids),
                           'difference_from_manifest_mm3': volume-part.get('volume_mm3', volume)})
        if category != 'hardware_reference':
            mass_totals[category][process] += volume
        if category in ('printed_vehicle', 'hardware_reference'):
            obstacles[obj.Name] = (part['id'], shape, category)
    for obj in doc.BoughtComponents.Group:
        if hasattr(obj, 'Shape') and not obj.Shape.isNull() and obj.Name not in obstacles:
            obstacles[obj.Name] = (obj.Name, obj.Shape, 'hardware_reference')
    estimates = {}
    for category, volumes in mass_totals.items():
        resin_cc = volumes.get('resin', 0)/1000
        fdm_cc = volumes.get('fdm', 0)/1000
        estimates[category] = {'resin_volume_cm3': resin_cc, 'fdm_volume_cm3': fdm_cc,
                               'resin_mass_g_range': [resin_cc*1.15, resin_cc*1.25],
                               'PLA_mass_g_if_solid': fdm_cc*1.24,
                               'combined_print_mass_g_range': [resin_cc*1.15+fdm_cc*1.24, resin_cc*1.25+fdm_cc*1.24]}

    floor_z = float(sheet.FloorHeight.Value-sheet.FloorThickness.Value)
    ballast_top = floor_z-0.10
    ballast_records = []
    for sign_x in (-1, 1):
        for sign_y in (-1, 1):
            xmin, xmax = (-30., -0.8) if sign_x < 0 else (0.8, 30.)
            ymin, ymax = (-13., -5.75) if sign_y < 0 else (5.75, 13.)
            bounds = [xmin, ymin, ballast_top-2., xmax, ymax, ballast_top]
            box = Part.makeBox(xmax-xmin, ymax-ymin, 2., App.Vector(*bounds[:3]))
            collisions = []
            nearest = []
            for name, (ident, shape, category) in obstacles.items():
                bb = bbox_values(shape.BoundBox)
                if bbox_near(bounds, bb):
                    common = box.common(shape)
                    volume = float(common.Volume) if not common.isNull() else 0.
                    if volume > 1e-7:
                        collisions.append({'part': ident, 'object': name, 'intersection_mm3': volume})
                if bbox_near(bounds, bb, 2.):
                    nearest.append({'part': ident, 'distance_mm': float(box.distToShape(shape)[0]), 'category': category})
            crossmember_distance = min(box.distToShape(doc.getObject('OTA_FrameCrossmember'+str(i)).Shape)[0] for i in range(5))
            centre = [(xmin+xmax)/2, (ymin+ymax)/2, ballast_top-1.]
            ballast_records.append({'id': ('A' if sign_x < 0 else 'B')+('L' if sign_y < 0 else 'R'),
                                    'clear_envelope_bounds_mm': bounds,
                                    'clear_envelope_size_mm': [xmax-xmin, ymax-ymin, 2.],
                                    'envelope_volume_mm3': float(box.Volume),
                                    'native_intersection_check': 'PASS' if not collisions else 'FAIL',
                                    'collisions': collisions, 'nearest_geometry': sorted(nearest, key=lambda r:r['distance_mm'])[:5],
                                    'min_distance_to_underfloor_crossmembers_mm': float(crossmember_distance),
                                    'suggested_strip_size_mm': [28., 7., 2.], 'suggested_strip_centre_mm': centre,
                                    'steel_mass_g_at_assumed7_85': 28*7*2/1000*7.85})
    mass_report = {'project': 'OTA Ex-VDA R01', 'native_sha256_at_open': before,
                   'build_source_sha256': sha(ROOT / 'source/build_ota.py'),
                   'status': 'NATIVE VOLUME AND STATIC SPACE CALCULATIONS; physical mass/fit/retention NOT RUN',
                   'method': 'Read actual saved component Shape.Volume once per manifest part; exclude hardware references, coupons and load options from empty-wagon printed mass. Temporary candidate boxes checked by native Boolean intersection against all actual printed vehicle parts and bought references, including wire and wheel envelopes.',
                   'density_assumptions_g_per_cm3': {'cured_resin_range': [1.15,1.25], 'solid_PLA':1.24, 'steel_strip':7.85},
                   'parts': mass_parts, 'totals_by_category': estimates,
                   'brass_core_optional_estimate': {'count':16, 'diameter_mm':0.6, 'trimmed_length_mm_assumption':26.5,
                        'density_g_per_cm3_assumption':8.5, 'mass_g':16*math.pi*0.3**2*26.5/1000*8.5,
                        'status':'Assumed cut length/material; actual cores unweighed. Cut to actual cured bore and clear eye.'},
                   'ballast': {'proposal':'Four symmetric adhesive-bonded flat strips on accessible underfloor bays; no cavity, printed retainer or fitted ballast is claimed.',
                               'floor_underside_z_mm': floor_z, 'adhesive_gap_mm':0.10,
                               'envelopes':ballast_records,
                               'four_suggested_28x7x2_strips_mass_g':4*28*7*2/1000*7.85,
                               'four_strips_mass_g_by_thickness_mm':{str(t):4*28*7*t/1000*7.85 for t in (.5,1.,1.5,2.)},
                               'warnings':['Clearance applies only to the saved, assembled nominal geometry and existing inferred wire routing.',
                                           'Actual bought hardware, extra pipework, adhesive fillets and access tools must be checked before installation.',
                                           'Steel grade/density, adhesive strength, physical dimensions and final wagon balance are unverified.',
                                           'There is no required40g standard. Weigh the complete empty model and add only the ballast justified by running trials.']},
                   'unweighed':['Two wheelsets','Four bearings','Eight chosen fixings','Working couplings','Wire/hose','Paint, transfers and adhesive','Actual printed parts','Optional physical timber load'],
                   'interpretation':'Full-solid PLA volume is a material-volume estimate, not a slicer consumption claim; real infill/supports and density can differ. Resin supports/waste/coupons are not part of assembled mass. Hardware-envelope volume is not used to invent bought hardware weights.'}
    (OUT / 'mass_and_ballast_assessment.json').write_text(json.dumps(mass_report, indent=2) + '\n')
    with (OUT / 'native_component_volumes.csv').open('w', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(mass_parts[0]))
        writer.writeheader()
        writer.writerows(mass_parts)

    unused = [r['alias'] for r in alias_rows if r['classification']=='UNUSED_METADATA']
    unconnected = [r['alias'] for r in alias_rows if r['classification']=='UNCONNECTED_CONSTRUCTION_ONLY']
    reference_only = [r['alias'] for r in alias_rows if r['classification']=='REFERENCE_GEOMETRY_ONLY']
    other = [r['alias']+': '+r['classification'] for r in alias_rows if r['classification'] in ('PRESENTATION_ONLY','COUPON_ONLY','DRIVING_LOAD_OPTION_GEOMETRY','DERIVED_LOAD_OPTION_GEOMETRY')]
    lines = ['OTA EX-VDA R01 — PARAMETER USAGE AND MATERIAL ASSESSMENT', '',
             'Read-only audit of the saved native document; no parameters changed and no FCStd saved.',
             'Native objects: %d; manifest parts: %d; sheet aliases: %d.' % (len(doc.Objects),len(manifest['parts']),len(alias_rows)), '',
             'PARAMETER CLASSES']
    lines += ['%s: %d' % (k,v) for k,v in sorted(class_counts.items())]
    lines += ['', 'DRIVING_VEHICLE_GEOMETRY cells feed at least one final printable wagon component through actual native expressions/dependencies. DERIVED_VEHICLE_GEOMETRY cells compute intermediate sizes; normally edit their inputs. The CSV identifies every affected component, including indirect sheet-formula dependencies.',
              'A live dependency does not prove every conceivable edit safe. Fixed topology includes eight stanchions per side, 24 joints per deck half and five model floor stiffeners. Some local dimensions remain in editable native stock features rather than sheet controls. Scale 1:76.2 is fixed source configuration, not a global scale slider.', '',
              'PRESENTATION: Explode changes linked presentation placements only. Component definition shapes remain the export source. Assembled links use zero offset even though their expressions mention Explode.',
              'REFERENCE ONLY: '+(', '.join(reference_only) or 'None')+'. These affect displayed bought/load reference geometry, not final printable wagon geometry.',
              'OTHER SPECIAL SCOPES: '+('; '.join(other) or 'None')+'.',
              'UNCONNECTED CONSTRUCTION ONLY: '+(', '.join(unconnected) or 'None')+'. Expressions remain on unused construction objects; editing them does not alter final delivered parts.',
              ('UNUSED METADATA: '+', '.join(unused)+'. These values have no live expression path to final geometry, options, coupons or presentation; do not advertise them as shape controls.' if unused else 'UNUSED METADATA: None. The two unconnected construction controls listed above still do not change the final parts.'), '',
              'MATERIAL VOLUME AND MASS']
    for category,e in estimates.items():
        lo,hi=e['combined_print_mass_g_range']
        label = {'printed_vehicle':'Empty wagon printed parts', 'coupon':'Trial coupons', 'load_option':'Optional load trays'}[category]
        mass_text = '%.3f g' % lo if abs(hi-lo)<1e-8 else '%.3f–%.3f g' % (lo,hi)
        lines.append('%s: resin %.6f cm³; FDM %.6f cm³; estimated printed mass %s.' % (label,e['resin_volume_cm3'],e['fdm_volume_cm3'],mass_text))
    lines += ['Assumptions: cured resin 1.15–1.25 g/cm³ and solid PLA 1.24 g/cm³. These are provisional density assumptions, not material certificates. Empty-wagon values exclude load, coupons, hardware, paint and glue. Do not derive real bought-part weight from reference shapes. Sixteen assumed 0.60 × 26.5 mm brass cores add about %.3f g at 8.5 g/cm³; trim to the actual post.' % mass_report['brass_core_optional_estimate']['mass_g'], '',
              'CONCEALED BALLAST OPTION',
              'Four clear nominal underfloor envelopes: X [−30, −0.8] or [0.8, 30], Y [−13, −5.75] or [5.75, 13], Z [%.6f, %.6f]. Each measures 29.2 × 7.25 × 2.0 mm. Its upper face leaves 0.10 mm for adhesive below the FDM floor.' % (ballast_top-2,ballast_top),
              'Static native intersections against all printed vehicle parts and reference hardware/wire: '+', '.join(r['id']+' '+r['native_intersection_check'] for r in ballast_records)+'.',
              'Choose smaller 28 × 7 mm strips centred in these envelopes. Four 2 mm steel strips would add 12.309 g at assumed 7.85 g/cm³; four 1 mm strips add 6.154 g, and four 0.5 mm strips add 3.077 g. Locate them symmetrically and select the thickness after weighing the complete empty model. Bond retention, actual material weight, extra wire routes and physical access remain NOT RUN.',
              'This is a checked empty-space provision, not a modelled pocket or fitted/retained ballast. The optional 40 g initial trial target is not a standard or acceptance requirement.', '',
              'REPRODUCE',
              'QT_QPA_PLATFORM=offscreen /usr/bin/python3 reports/inspect_parameter_dependencies.py',
              'The script reads OTA_ExVDA_R01.FCStd and verification/build_manifest.json; outputs only reports. parameter_dependency_paths.json preserves the expression evidence. native_component_volumes.csv lists actual saved source-part volumes. mass_and_ballast_assessment.json records candidate bounds and collision results.', '',
              'Physical printing, cleaning, curing, fit, measured mass, adhesive retention, balance and track running: NOT RUN.']
    App.closeDocument(doc.Name)
    after = sha(NATIVE)
    inventory['native_sha256_after_close'] = after
    inventory['native_file_unchanged_during_audit'] = before == after
    (OUT / 'parameter_dependency_inventory.json').write_text(json.dumps(inventory, indent=2) + '\n')
    lines += ['', 'Native SHA256 at open: '+before, 'Native SHA256 after close: '+after,
              'Native file unchanged during audit: '+str(before==after)]
    (OUT / 'parameter_usage_and_mass_notes.txt').write_text('\n'.join(lines)+'\n')
    print('CLASSIFICATIONS',dict(class_counts),flush=True)
    print('UNUSED',unused,flush=True)
    print('UNCONNECTED',unconnected,flush=True)
    print('REFERENCE_ONLY',reference_only,flush=True)
    print('MASS',estimates,flush=True)
    print('BALLAST',[(r['id'],r['native_intersection_check'],r['collisions']) for r in ballast_records],flush=True)
    print('NATIVE_UNCHANGED',before==after,flush=True)


if __name__ == '__main__':
    main()
