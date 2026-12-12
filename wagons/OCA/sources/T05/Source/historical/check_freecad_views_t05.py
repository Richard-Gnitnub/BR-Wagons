#!/usr/bin/env python3
"""Read-only reopen checks for the delivered T05 assembled/exploded documents.

Uses the baseline printed volumes in verification_t05.json and evaluates the
shared presentation offset function. It recomputes only in memory, never saves
CAD documents, and confirms their file hashes remain unchanged.
"""
import hashlib
import json
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

for module_path in ('/usr/lib/freecad-python3/lib', '/usr/lib/freecad/Mod'):
    if module_path not in sys.path:
        sys.path.append(module_path)
import FreeCAD as App

ROOT = Path(__file__).resolve().parent
manifest = json.loads((ROOT / 'build_manifest.json').read_text())
verification = json.loads((ROOT / 'verification_t05.json').read_text())
verified_volumes = {item['name']: item['volume_mm3']
                    for item in verification['printed_solids']}
presentation = {'manifest': manifest}
exec(compile((ROOT / 'presentation_common.py').read_text(),
             str(ROOT / 'presentation_common.py'), 'exec'), presentation)
expected_offset = presentation['exploded_offset']
printed_names = manifest['printed_parts']
reference_names = manifest['reference_parts']
source_names = printed_names + reference_names
expected_link_names = {'Exploded_' + name for name in source_names}
TOLERANCE = 1e-6


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def visibility_from_archive(path):
    with zipfile.ZipFile(path) as archive:
        present = 'GuiDocument.xml' in archive.namelist()
        if not present:
            return False, {}
        gui = ET.fromstring(archive.read('GuiDocument.xml'))
    visible = {}
    for provider in gui.iter('ViewProvider'):
        prop = provider.find("./Properties/Property[@name='Visibility']/Bool")
        if prop is not None:
            visible[provider.get('name')] = prop.get('value', '').lower() == 'true'
    return True, visible


def check_document(filename):
    path = ROOT / filename
    digest_before = sha256(path)
    print('OPEN ' + filename, flush=True)
    document = App.openDocument(str(path))
    try:
        document.recompute()
        print('REOPENED_AND_RECOMPUTED ' + filename, flush=True)
        links = [obj for obj in document.Objects if obj.TypeId == 'App::Link']
        gui_present, visible = visibility_from_archive(path)
        is_exploded = filename.endswith('_Exploded.FCStd')
        printed = []
        for name in printed_names:
            obj = document.getObject(name)
            if obj is None:
                printed.append({'name': name, 'present': False, 'pass': False})
                continue
            shape = obj.Shape
            item = {'name': name, 'present': True, 'valid': shape.isValid(),
                    'solids': len(shape.Solids), 'volume_mm3': shape.Volume,
                    'verified_volume_mm3': verified_volumes.get(name)}
            item['volume_difference_mm3'] = (shape.Volume - verified_volumes[name]
                                             if name in verified_volumes else None)
            item['pass'] = (not shape.isNull() and item['valid'] and item['solids'] == 1
                            and item['volume_difference_mm3'] is not None
                            and abs(item['volume_difference_mm3']) < TOLERANCE)
            printed.append(item)
        link_results = []
        for name in source_names:
            link = document.getObject('Exploded_' + name)
            source = document.getObject(name)
            if link is None or source is None:
                link_results.append({'source': name, 'present': False, 'pass': False})
                continue
            offset = tuple(float(value) for value in expected_offset(name))
            sbb, lbb = source.Shape.BoundBox, link.Shape.BoundBox
            measured = (lbb.XMin - sbb.XMin, lbb.YMin - sbb.YMin, lbb.ZMin - sbb.ZMin)
            maximum_offsets = (lbb.XMax - sbb.XMax, lbb.YMax - sbb.YMax, lbb.ZMax - sbb.ZMax)
            offset_error = max(abs(actual - expected)
                for values in (measured, maximum_offsets)
                for actual, expected in zip(values, offset))
            placement = link.LinkPlacement.Base
            placement_values = (placement.x, placement.y, placement.z)
            placement_error = max(abs(actual - expected)
                for actual, expected in zip(placement_values, offset))
            linked = getattr(link, 'LinkedObject', None)
            linked_name = getattr(linked, 'Name', None)
            item = {'source': name, 'link': link.Name, 'present': True,
                    'linked_object': linked_name, 'valid': link.Shape.isValid(),
                    'solids': len(link.Shape.Solids), 'expected_offset_mm': offset,
                    'measured_bounds_offset_mm': measured,
                    'link_placement_mm': placement_values,
                    'maximum_offset_error_mm': offset_error,
                    'link_transform': bool(link.LinkTransform),
                    'volume_difference_from_source_mm3': link.Shape.Volume - source.Shape.Volume}
            item['pass'] = (item['valid'] and item['solids'] == 1 and linked_name == name
                            and item['link_transform'] and offset_error < TOLERANCE
                            and placement_error < TOLERANCE
                            and abs(item['volume_difference_from_source_mm3']) < TOLERANCE)
            link_results.append(item)
        visibility_checks = {
            'printed_group': visible.get('PrintedParts') == (not is_exploded),
            'bought_reference_group': visible.get('BoughtReference') == (not is_exploded),
            'exploded_group': visible.get('ExplodedView') == is_exploded,
            'all_source_parts': all(visible.get(name) == (not is_exploded) for name in source_names),
            'all_exploded_links': all(visible.get(name) == is_exploded for name in expected_link_names),
            'legacy_calibration_hidden': visible.get('Calibration') is False,
            'legacy_coupon_hidden': visible.get('BearingFitCoupon') is False,
        }
        memberships = {}
        for group_name, expected in [('PrintedParts', set(printed_names)),
                                     ('BoughtReference', set(reference_names)),
                                     ('ExplodedView', expected_link_names)]:
            group = document.getObject(group_name)
            actual = {obj.Name for obj in group.Group} if group else set()
            memberships[group_name] = {'count': len(actual), 'matches_manifest': actual == expected}
        errors = [{'name': obj.Name, 'state': list(obj.State)}
                  for obj in document.Objects
                  if any(str(state) in ('Invalid', 'Error', 'RecomputeFailed') for state in obj.State)]
        actual_link_names = {obj.Name for obj in links}
        report = {
            'printed_part_count': len(printed), 'expected_printed_count': 22,
            'printed_solids': printed,
            'printed_solids_valid_and_match_verified_volumes': all(item['pass'] for item in printed),
            'native_link_count': len(links), 'expected_native_link_count': 43,
            'native_link_names_match_manifest': actual_link_names == expected_link_names,
            'native_links': link_results, 'all_native_links_pass': all(item['pass'] for item in link_results),
            'body_only_explosion': all(tuple(expected_offset(name)) == (0, 0, 0)
                for name in source_names if name not in manifest['body_parts']),
            'gui_metadata_present': gui_present, 'saved_visibility_checks': visibility_checks,
            'group_membership': memberships, 'native_feature_errors': errors,
            'sha256_before': digest_before,
        }
    finally:
        App.closeDocument(document.Name)
    report['sha256_after'] = sha256(path)
    report['source_file_unchanged'] = report['sha256_after'] == digest_before
    report['PASS'] = (len(printed_names) == 22 and len(source_names) == 43
        and report['printed_solids_valid_and_match_verified_volumes']
        and len(links) == 43 and report['native_link_names_match_manifest']
        and report['all_native_links_pass'] and report['body_only_explosion']
        and gui_present and all(visibility_checks.values())
        and all(item['matches_manifest'] for item in memberships.values())
        and not errors and report['source_file_unchanged'])
    print('CHECKED ' + filename + ' ' + ('PASS' if report['PASS'] else 'FAIL'), flush=True)
    return report


report = {'scope': 'Read-only reopening, geometry, native links and saved view visibility; no CAD files saved.',
          'volume_reference': 'verification_t05.json: printed_solids baseline',
          'offset_reference': 'presentation_common.py: exploded_offset',
          'tolerance_mm_and_mm3': TOLERANCE, 'documents': {}}
for filename in ('OCA_Wagon_T05.FCStd', 'OCA_Wagon_T05_Exploded.FCStd'):
    report['documents'][filename] = check_document(filename)
    (ROOT / 'view_checks_t05.json').write_text(json.dumps(report, indent=2) + '\n')
report['PASS'] = all(item['PASS'] for item in report['documents'].values())
(ROOT / 'view_checks_t05.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps({'PASS': report['PASS'], 'documents': {
    name: {'PASS': item['PASS'], 'printed_part_count': item['printed_part_count'],
           'native_link_count': item['native_link_count'],
           'feature_errors': len(item['native_feature_errors']),
           'files_unchanged': item['source_file_unchanged']}
    for name, item in report['documents'].items()}}, indent=2), flush=True)
sys.exit(0 if report['PASS'] else 1)
