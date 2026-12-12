#!/usr/bin/env python3
"""Read the exported OTA 3MF bytes and compare every mesh with its actual STL.

This checker is independent of export_ota_meshes.py. It uses a streaming XML
parser, retains only the current object's vertices, and processes triangles
in batches. It checks Core/OPC structure, units, indices, finite coordinates,
counts, extents, positive volume, matching STL facets and separate build-item
layout. STL topology and native model/STEP validation remain separate checks.

Run after export: python3 check_3mf_ota_t01.py
Requires NumPy. Writes 3mf_checks_ota_t01.json; no input file is modified.
"""

import argparse
from array import array
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import struct
import xml.etree.ElementTree as ET
import zipfile

import numpy as np


CORE = 'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'
RELS = 'http://schemas.openxmlformats.org/package/2006/relationships'
CONTENT = 'http://schemas.openxmlformats.org/package/2006/content-types'
START_REL = 'http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel'
PRINT_REL = 'http://schemas.microsoft.com/3dmanufacturing/2013/01/printticket'
MODEL_CONTENT = 'application/vnd.ms-package.3dmanufacturing-3dmodel+xml'
RELS_CONTENT = 'application/vnd.openxmlformats-package.relationships+xml'
SPEC_URL = 'https://github.com/3MFConsortium/spec_core/blob/master/3MF%20Core%20Specification.md'
BATCH = 8192
SIZE_TOL_MM = 1e-4
FACET_TOL_MM = 2e-5
VOLUME_ABS_TOL_MM3 = 1e-5
VOLUME_REL_TOL = 1e-5


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


class STLReader:
    """Actual STL reader with bounded triangle batches; no topology audit."""

    def __init__(self, path):
        self.path = path
        with path.open('rb') as stream:
            header = stream.read(84)
        self.encoding = 'ascii'
        self.facets = None
        if len(header) == 84:
            count = struct.unpack_from('<I', header, 80)[0]
            if path.stat().st_size == 84 + count * 50:
                self.encoding = 'binary'
                self.count = count
                dtype = np.dtype([('normal', '<f4', (3,)),
                                  ('vertices', '<f4', (3, 3)), ('attribute', '<u2')])
                self.facets = np.memmap(path, dtype=dtype, mode='r', offset=84,
                                       shape=(count,))

    def batches(self):
        if self.facets is not None:
            for start in range(0, self.count, BATCH):
                yield np.asarray(self.facets['vertices'][start:start + BATCH], dtype=np.float64)
        else:
            numbers = []
            with self.path.open('rt', encoding='ascii') as stream:
                for line in stream:
                    fields = line.split()
                    if fields and fields[0].lower() == 'vertex':
                        require(len(fields) == 4, 'Malformed ASCII STL vertex')
                        numbers.extend(float(value) for value in fields[1:])
                        if len(numbers) == BATCH * 9:
                            yield np.asarray(numbers).reshape(-1, 3, 3)
                            numbers = []
            require(len(numbers) % 9 == 0, 'Incomplete ASCII STL triangle')
            if numbers:
                yield np.asarray(numbers).reshape(-1, 3, 3)

    def metrics(self):
        low, high = np.full(3, np.inf), np.full(3, -np.inf)
        count, volume = 0, 0.0
        for triangles in self.batches():
            require(np.isfinite(triangles).all(), 'Non-finite actual STL coordinates')
            count += len(triangles)
            low = np.minimum(low, triangles.min(axis=(0, 1)))
            high = np.maximum(high, triangles.max(axis=(0, 1)))
            volume += float(np.einsum('ij,ij->i', triangles[:, 0],
                                      np.cross(triangles[:, 1], triangles[:, 2])).sum() / 6)
        require(count > 0, 'Actual STL is empty')
        return {'triangles': count, 'bounds_mm': [low.tolist(), high.tolist()],
                'extent_mm': (high - low).tolist(), 'signed_volume_mm3': volume,
                'finite_coordinates': True, 'encoding': self.encoding}


def inspect_opc(package):
    names = package.namelist()
    require(len(names) == len(set(names)), 'Duplicate ZIP part names')
    require(package.testzip() is None, 'ZIP CRC integrity failure')
    require('[Content_Types].xml' in names and '_rels/.rels' in names,
            'Missing OPC content types or package relationships')
    for name in names:
        require('..' not in PurePosixPath(name).parts, 'Parent traversal in package part')
    types = ET.fromstring(package.read('[Content_Types].xml'))
    require(types.tag == '{' + CONTENT + '}Types', 'Wrong OPC content-types namespace')
    defaults, overrides = {}, {}
    for node in types:
        if node.tag == '{' + CONTENT + '}Default':
            defaults[node.attrib['Extension'].lower()] = node.attrib['ContentType']
        elif node.tag == '{' + CONTENT + '}Override':
            overrides[node.attrib['PartName']] = node.attrib['ContentType']
        else:
            raise ValueError('Unsupported OPC content-type element: ' + node.tag)
    root = ET.fromstring(package.read('_rels/.rels'))
    require(root.tag == '{' + RELS + '}Relationships', 'Wrong OPC relationship namespace')
    relationships = [dict(node.attrib) for node in root]
    starts = [item for item in relationships if item.get('Type') == START_REL]
    require(len(starts) == 1, 'Expected exactly one primary 3MF StartPart relationship')
    start = starts[0]
    require(start.get('TargetMode', 'Internal') != 'External', 'External model part')
    model_part = start['Target'].lstrip('/')
    require(model_part in names, 'StartPart target is absent')
    require('..' not in PurePosixPath(model_part).parts, 'Invalid model part target')
    content_type = overrides.get('/' + model_part,
                                 defaults.get(PurePosixPath(model_part).suffix.lstrip('.').lower()))
    require(content_type == MODEL_CONTENT, 'Model part has the wrong content type')
    require(defaults.get('rels') == RELS_CONTENT, 'Relationships content type is wrong')
    all_relationships = []
    for name in names:
        if name.endswith('.rels'):
            rel_root = ET.fromstring(package.read(name))
            require(rel_root.tag == '{' + RELS + '}Relationships',
                    'Wrong relationship namespace in ' + name)
            for node in rel_root:
                require(node.get('TargetMode', 'Internal') != 'External',
                        'External package relationship in ' + name)
                all_relationships.append({'part': name, **node.attrib})
    print_tickets = [item for item in all_relationships if item.get('Type') == PRINT_REL]
    expected_parts = {'[Content_Types].xml', '_rels/.rels', model_part}
    return {'parts': names, 'zip_crc_valid': True, 'model_part': model_part,
            'model_content_type': content_type, 'start_relationship': start,
            'all_relationships': all_relationships,
            'print_ticket_relationship_count': len(print_tickets),
            'additional_package_parts': sorted(set(names) - expected_parts)}


def parse_model(package, model_part, stl_entries, root_directory):
    """Stream actual XML geometry; free parsed children as their events end."""
    objects, items, metadata, namespaces, errors = [], [], [], set(), []
    stack, current = [], None
    model_attributes = None
    resource_types = Counter()
    peak_vertices = 0
    required_containers = Counter()
    with package.open(model_part) as stream:
        events = ET.iterparse(stream, events=('start', 'end', 'start-ns'))
        for event, element in events:
            if event == 'start-ns':
                namespaces.add(element[1])
                continue
            local = element.tag.rsplit('}', 1)[-1]
            if event == 'start':
                stack.append(element)
                if len(stack) == 1:
                    require(element.tag == '{' + CORE + '}model', 'Wrong 3MF Core model namespace')
                    model_attributes = dict(element.attrib)
                    require(element.get('unit', 'millimeter') == 'millimeter',
                            'OTA model units must be millimeter')
                    require(not element.get('requiredextensions'), 'Unexpected required 3MF extension')
                if local in ('resources', 'build'):
                    required_containers[local] += 1
                if len(stack) >= 2 and stack[-2].tag == '{' + CORE + '}resources':
                    resource_types[local] += 1
                if local == 'object':
                    require(current is None, 'Unexpected nested object')
                    object_id = int(element.attrib['id'])
                    name = element.get('name', '')
                    require(object_id > 0, 'Invalid resource ID')
                    require(element.get('type', 'model') == 'model', 'Non-model build resource')
                    require(name in stl_entries, '3MF object absent from STL manifest: ' + name)
                    entry = stl_entries[name]
                    path = root_directory / 'STL' / entry['file']
                    stl = STLReader(path)
                    current = {'id': object_id, 'name': name, 'entry': entry, 'stl': stl,
                               'stl_metrics': stl.metrics(), 'vertex_buffer': array('d'),
                               'vertices': None, 'used': None, 'tri_batch': [],
                               'triangles': 0, 'volume': 0.0, 'max_facet_delta': 0.0,
                               'mesh_count': 0}
                elif local == 'mesh' and current is not None:
                    current['mesh_count'] += 1
                elif local == 'components':
                    raise ValueError('Expected direct mesh objects, not component assemblies')
                continue

            if local == 'vertex':
                require(current is not None, 'Vertex outside object')
                point = tuple(float(element.attrib[key]) for key in ('x', 'y', 'z'))
                require(all(math.isfinite(value) for value in point), 'Non-finite 3MF vertex')
                current['vertex_buffer'].extend(point)
            elif local == 'vertices':
                require(current is not None, 'Vertices outside object')
                vertices = np.frombuffer(current['vertex_buffer'], dtype=np.float64).reshape(-1, 3)
                require(len(vertices) > 0, 'Empty mesh vertex collection')
                current['vertices'] = vertices
                current['used'] = np.zeros(len(vertices), dtype=bool)
                peak_vertices = max(peak_vertices, len(vertices))
            elif local == 'triangle':
                require(current is not None and current['vertices'] is not None,
                        'Triangle appeared before vertices')
                face = tuple(int(element.attrib[key]) for key in ('v1', 'v2', 'v3'))
                require(min(face) >= 0 and max(face) < len(current['vertices']),
                        'Triangle references an invalid vertex index')
                require(len(set(face)) == 3, 'Triangle repeats a vertex index')
                current['tri_batch'].append(face)
                if len(current['tri_batch']) >= BATCH:
                    consume_triangles(current)
            elif local == 'triangles':
                consume_triangles(current)
            elif local == 'object':
                require(current is not None and current['mesh_count'] == 1,
                        'Each resource must contain exactly one direct mesh')
                objects.append(finish_object(current))
                current = None
            elif local == 'item':
                numbers = [float(value) for value in element.get(
                    'transform', '1 0 0 0 1 0 0 0 1 0 0 0').split()]
                require(len(numbers) == 12 and all(math.isfinite(value) for value in numbers),
                        'Invalid build-item transform')
                items.append({'object_id': int(element.attrib['objectid']),
                              'transform': numbers, 'printable': element.get('printable', '1')})
            elif local == 'metadata':
                metadata.append({'name': element.get('name', ''), 'text': element.text or ''})
            # Removing children avoids retaining millions of cleared elements.
            if len(stack) >= 2:
                stack[-2].remove(element)
            element.clear()
            stack.pop()
    require(required_containers == Counter({'resources': 1, 'build': 1}),
            'Expected one resources and one build container')
    require(resource_types == Counter({'object': len(objects)}),
            'Unexpected non-mesh resource types')
    require(len({item['id'] for item in objects}) == len(objects), 'Duplicate resource IDs')
    require(len({item['name'] for item in objects}) == len(objects), 'Duplicate object names')
    return {'model_attributes': model_attributes, 'namespaces': sorted(namespaces),
            'metadata': metadata, 'resource_types': dict(resource_types),
            'objects': objects, 'build_items': items,
            'peak_retained_object_vertices': peak_vertices,
            'triangle_batch_limit': BATCH, 'errors': errors}


def consume_triangles(current):
    if not current['tri_batch']:
        return
    faces = np.asarray(current['tri_batch'], dtype=np.int64)
    triangles = current['vertices'][faces]
    current['used'][faces.reshape(-1)] = True
    current['volume'] += float(np.einsum('ij,ij->i', triangles[:, 0],
                                       np.cross(triangles[:, 1], triangles[:, 2])).sum() / 6)
    start, stop = current['triangles'], current['triangles'] + len(faces)
    stl = current['stl']
    if stl.facets is not None:
        require(stop <= stl.count, '3MF has more triangles than its actual STL')
        actual = np.asarray(stl.facets['vertices'][start:stop], dtype=np.float64)
        current['max_facet_delta'] = max(current['max_facet_delta'],
                                         float(np.max(np.abs(triangles - actual))))
    current['triangles'] = stop
    current['tri_batch'].clear()


def finish_object(current):
    vertices = current['vertices']
    require(vertices is not None and current['triangles'] > 0, 'Empty 3MF mesh')
    used_vertices = vertices[current['used']]
    low, high = used_vertices.min(axis=0), used_vertices.max(axis=0)
    extent = high - low
    stl, entry = current['stl_metrics'], current['entry']
    volume = current['volume']
    volume_delta = volume - stl['signed_volume_mm3']
    volume_tolerance = max(VOLUME_ABS_TOL_MM3,
                           abs(stl['signed_volume_mm3']) * VOLUME_REL_TOL)
    count_match = current['triangles'] == stl['triangles'] == int(entry['triangles'])
    stl_size_delta = extent - np.asarray(stl['extent_mm'])
    manifest_size_delta = extent - np.asarray(entry['bounds_mm'])
    bounds_match = bool(np.max(np.abs(stl_size_delta)) <= SIZE_TOL_MM and
                        np.max(np.abs(manifest_size_delta)) <= SIZE_TOL_MM)
    facet_checked = current['stl'].facets is not None
    facet_match = current['max_facet_delta'] <= FACET_TOL_MM if facet_checked else None
    unused = int((~current['used']).sum())
    passed = (count_match and bounds_match and volume > 0 and
              stl['signed_volume_mm3'] > 0 and abs(volume_delta) <= volume_tolerance and
              facet_match is not False and unused == 0)
    return {'id': current['id'], 'name': current['name'], 'stl_file': entry['file'],
            'vertices': len(vertices), 'unused_vertices': unused,
            'triangles': current['triangles'], 'finite_coordinates': True,
            'vertex_indices_valid': True,
            'triangle_counts_match_actual_stl_and_manifest': count_match,
            'bounds_mm': [low.tolist(), high.tolist()], 'extent_mm': extent.tolist(),
            'stl_extent_delta_mm': stl_size_delta.tolist(),
            'manifest_extent_delta_mm': manifest_size_delta.tolist(),
            'extents_match': bounds_match,
            'signed_volume_mm3': volume, 'positive_volume': volume > 0,
            'actual_stl': stl, 'volume_delta_mm3': volume_delta,
            'volume_tolerance_mm3': volume_tolerance,
            'ordered_stl_facets_compared': facet_checked,
            'maximum_ordered_facet_coordinate_difference_mm': current['max_facet_delta'] if facet_checked else None,
            'ordered_stl_facets_match': facet_match,
            'pass': bool(passed)}


def layout_audit(model, manifest):
    objects = {obj['id']: obj for obj in model['objects']}
    items = model['build_items']
    require(Counter(item['object_id'] for item in items) == Counter(objects.keys()),
            'Build must reference every resource exactly once')
    plate = manifest.get('geometry_only_3mf', {}).get('working_plate_mm', [250, 250])
    placed = []
    for item in items:
        obj = objects[item['object_id']]
        linear = np.asarray(item['transform'][:9]).reshape(3, 3)
        translation = np.asarray(item['transform'][9:])
        require(np.allclose(linear, np.eye(3), atol=1e-12, rtol=0),
                'Unexpected scale/rotation in the shelf layout')
        require(item['printable'] not in ('0', 'false'), 'Non-printable build item')
        low, high = np.asarray(obj['bounds_mm']) + translation
        placed.append({'name': obj['name'], 'object_id': obj['id'],
                       'translation_mm': translation.tolist(),
                       'bounds_mm': [low.tolist(), high.tolist()],
                       'on_z_zero': bool(abs(low[2]) <= SIZE_TOL_MM),
                       'within_declared_working_square': bool(
                           min(low[:2]) >= -SIZE_TOL_MM and
                           high[0] <= plate[0] + SIZE_TOL_MM and
                           high[1] <= plate[1] + SIZE_TOL_MM)})
    minimum_gap, overlaps = math.inf, []
    for index, first in enumerate(placed):
        alo, ahi = np.asarray(first['bounds_mm'])
        for second in placed[index + 1:]:
            blo, bhi = np.asarray(second['bounds_mm'])
            gap_x = max(alo[0] - bhi[0], blo[0] - ahi[0], 0.0)
            gap_y = max(alo[1] - bhi[1], blo[1] - ahi[1], 0.0)
            gap = math.hypot(gap_x, gap_y)
            minimum_gap = min(minimum_gap, gap)
            if gap <= SIZE_TOL_MM:
                overlaps.append([first['name'], second['name']])
    all_low = np.min([item['bounds_mm'][0] for item in placed], axis=0)
    all_high = np.max([item['bounds_mm'][1] for item in placed], axis=0)
    passed = (not overlaps and all(item['on_z_zero'] and item['within_declared_working_square']
                                  for item in placed))
    return {'items': placed, 'build_item_count': len(placed),
            'declared_working_square_mm': plate,
            'overall_layout_bounds_mm': [all_low.tolist(), all_high.tolist()],
            'minimum_xy_bounding_rectangle_gap_mm': minimum_gap if math.isfinite(minimum_gap) else None,
            'overlapping_or_touching_xy_boxes': overlaps,
            'all_parts_on_z_zero': all(item['on_z_zero'] for item in placed),
            'separate_geometry_layout': not overlaps, 'pass': bool(passed)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument('--3mf', dest='three_mf', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    report = {'created_utc': datetime.now(timezone.utc).isoformat(),
              'specification_source': SPEC_URL,
              'inspection': 'ZIP bytes and streamed model XML; actual companion STL bytes.',
              'size_tolerance_mm': SIZE_TOL_MM, 'facet_coordinate_tolerance_mm': FACET_TOL_MM,
              'volume_absolute_tolerance_mm3': VOLUME_ABS_TOL_MM3,
              'volume_relative_tolerance': VOLUME_REL_TOL,
              'native_geometry_checked_here': False, 'stl_topology_checked_here': False,
              'slicer_import_tested': False, 'physical_print_tested': False,
              'input_files_modified': False}
    try:
        manifest_path = args.root / 'build_manifest.json'
        manifest = json.loads(manifest_path.read_text())
        entries = {entry['name']: entry for entry in manifest['stl_exports']}
        require(len(entries) == len(manifest['stl_exports']), 'Duplicate manifest STL names')
        file = args.three_mf or args.root / manifest['geometry_only_3mf']['file']
        report.update({'file': file.name, 'sha256': sha256_file(file),
                       'manifest_sha256': sha256_file(manifest_path)})
        with zipfile.ZipFile(file, 'r') as package:
            opc = inspect_opc(package)
            report['opc'] = opc
            model = parse_model(package, opc['model_part'], entries, args.root)
            report['model'] = model
        require({obj['name'] for obj in model['objects']} == set(entries),
                '3MF object set differs from actual export manifest')
        layout = layout_audit(model, manifest)
        report['layout'] = layout
        allowed_namespaces = {CORE, 'http://www.w3.org/XML/1998/namespace'}
        allowed_metadata = {'Title', 'Designer', 'Description', 'Copyright',
                            'LicenseTerms', 'Rating', 'CreationDate', 'ModificationDate'}
        only_geometry = (not opc['additional_package_parts'] and
                         opc['print_ticket_relationship_count'] == 0 and
                         set(model['namespaces']).issubset(allowed_namespaces) and
                         all(item['name'] in allowed_metadata for item in model['metadata']))
        report['geometry_only'] = {
            'confirmed_from_package_contents': only_geometry,
            'printer_filament_process_or_support_profile_found': not only_geometry,
            'interpretation': ('A Core mesh layout for slicer import. The declared working square '
                               'does not constitute a printer profile or a completed print setup.')}
        passed = (all(obj['pass'] for obj in model['objects']) and layout['pass'] and only_geometry)
        report['summary'] = {'object_count': len(model['objects']),
                             'triangle_count': sum(obj['triangles'] for obj in model['objects']),
                             'all_object_comparisons_pass': all(obj['pass'] for obj in model['objects']),
                             'layout_pass': layout['pass'], 'geometry_only': only_geometry,
                             'pass': bool(passed)}
    except (OSError, ValueError, KeyError, ET.ParseError, zipfile.BadZipFile) as error:
        report['error'] = type(error).__name__ + ': ' + str(error)
        report['summary'] = {'pass': False}
    output = args.output or args.root / '3mf_checks_ota_t01.json'
    output.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report['summary'], indent=2))
    if 'error' in report:
        print(report['error'])
    return 0 if report['summary']['pass'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
