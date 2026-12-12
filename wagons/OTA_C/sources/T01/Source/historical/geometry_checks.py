#!/usr/bin/env python3
"""Reusable read-only native geometry checks for the OTA conversion.
Extracted from the verified OCA T05 helpers; no OCA test suite runs on import.
"""

import argparse
import hashlib
import importlib.util
import itertools
import json
import math
from pathlib import Path
import shutil
import sys
import time
import traceback

for module_path in ('/usr/lib/freecad-python3/lib', '/usr/lib/freecad/Mod'):
    if module_path not in sys.path:
        sys.path.append(module_path)
import FreeCAD as App
import Part
import MeshPart


DIM_TOL = 1e-5
VOLUME_TOL = 1e-6

def log(message):
    print(time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime()) +
          ' UTC ' + message, flush=True)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def number(value):
    return float(value.Value if hasattr(value, 'Value') else value)


def parameter(doc, alias):
    return number(doc.Parameters.evalExpression('Parameters.' + alias))


def bounds(shape):
    box = shape.BoundBox
    return {axis + bound: float(getattr(box, axis + bound))
            for axis in 'XYZ' for bound in ('Min', 'Max', 'Length')}


def native_errors(doc):
    errors = []
    for obj in doc.Objects:
        states = [str(state) for state in obj.State]
        if any(any(word in state.lower() for word in ('invalid', 'error', 'failed'))
               for state in states):
            item = {'name': obj.Name, 'type': obj.TypeId, 'states': states}
            if hasattr(obj, 'getStatusString'):
                try:
                    item['status'] = obj.getStatusString()
                except Exception:
                    pass
            errors.append(item)
    return errors


def solid_record(doc, name):
    obj = doc.getObject(name)
    if obj is None or not hasattr(obj, 'Shape'):
        return {'name': name, 'pass': False, 'error': 'Missing native shape'}
    shape = obj.Shape
    item = {'name': name, 'type': obj.TypeId, 'null': shape.isNull()}
    if not item['null']:
        item.update(valid=shape.isValid(), shape_type=shape.ShapeType,
                    solids=len(shape.Solids), shells=len(shape.Shells),
                    faces=len(shape.Faces),
                    volume_mm3=float(shape.Volume), bounds_mm=bounds(shape))
        item['one_solid_without_extra_faces'] = (
            item['solids'] == 1 and len(shape.Faces) == len(shape.Solids[0].Faces))
    item['pass'] = (not item['null'] and item['valid'] and
                    item['one_solid_without_extra_faces'] and item['volume_mm3'] > VOLUME_TOL)
    return item


def bbox_positive_overlap(shape_a, shape_b):
    a, b = shape_a.BoundBox, shape_b.BoundBox
    return all(min(getattr(a, axis + 'Max'), getattr(b, axis + 'Max')) -
               max(getattr(a, axis + 'Min'), getattr(b, axis + 'Min')) > 1e-8
               for axis in 'XYZ')


def intersection_audit(doc, body_names, printed_names, reference_names):
    """Every new-body pair and each new-body/other-final pair, once only."""
    body = set(body_names)
    final = list(dict.fromkeys(printed_names + reference_names))
    pairs = [(a, b) for a, b in itertools.combinations(final, 2)
             if a in body or b in body]
    result = {'scope': 'At least one member is a new body/floor final part.',
              'positive_volume_tolerance_mm3': VOLUME_TOL,
              'candidate_pairs': len(pairs), 'bounding_box_rejections': 0,
              'boolean_pairs': 0, 'positive_intersections': [],
              'zero_volume_or_numerical_contacts': [], 'errors': []}
    for name_a, name_b in pairs:
        a, b = doc.getObject(name_a), doc.getObject(name_b)
        if a is None or b is None or not hasattr(a, 'Shape') or not hasattr(b, 'Shape'):
            result['errors'].append({'parts': [name_a, name_b],
                                     'error': 'Missing final shape'})
            continue
        if not bbox_positive_overlap(a.Shape, b.Shape):
            result['bounding_box_rejections'] += 1
            continue
        result['boolean_pairs'] += 1
        try:
            common = a.Shape.common(b.Shape)
            volume = float(common.Volume) if not common.isNull() else 0.0
            item = {'parts': [name_a, name_b], 'volume_mm3': volume,
                    'bought_hardware_involved': name_a in reference_names or
                                                name_b in reference_names}
            if volume > VOLUME_TOL:
                item['intersection_bounds_mm'] = bounds(common)
                result['positive_intersections'].append(item)
                log('POSITIVE INTERSECTION %s / %s: %.9g mm3' %
                    (name_a, name_b, volume))
            else:
                result['zero_volume_or_numerical_contacts'].append(item)
        except Exception as exc:
            result['errors'].append({'parts': [name_a, name_b], 'error': str(exc)})
    result['pass'] = not result['positive_intersections'] and not result['errors']
    return result


def deck_hardware_audit(doc):
    """Only the six screw/head interfaces changed by the recessed T05 deck."""
    names = ['FixedBoltReferenceL', 'FixedBoltReferenceR'] + [
        'SideframeBoltReference' + end + side for end in ('A', 'B') for side in ('L', 'R')]
    expected_top = parameter(doc, 'StructuralDeckTop')
    frame = doc.getObject('MainFrame')
    checks = []
    for name in names:
        bolt = doc.getObject(name)
        if bolt is None:
            checks.append({'name': name, 'pass': False, 'error': 'Missing bolt reference'})
            continue
        common = frame.Shape.common(bolt.Shape)
        overlap = float(common.Volume) if not common.isNull() else 0.0
        actual_top = float(bolt.Shape.BoundBox.ZMax)
        checks.append({'name': name, 'mainframe_overlap_mm3': overlap,
                       'actual_bolt_top_mm': actual_top,
                       'expected_structural_deck_top_mm': expected_top,
                       'height_error_mm': actual_top - expected_top,
                       'pass': overlap <= VOLUME_TOL and
                               abs(actual_top - expected_top) <= DIM_TOL})
    return {'scope': 'Only changed T05 recessed-deck countersinks and six flush bolt heads.',
            'checks': checks, 'pass': all(item['pass'] for item in checks)}


