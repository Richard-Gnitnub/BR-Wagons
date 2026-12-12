#!/usr/bin/env python3
"""Read-only audit of saved FCStd expressions; no FreeCAD, build or recompute.

Reads the actual Document.xml ExpressionEngine and Spreadsheet cell formulae.
Usage: python3 source/audit_parameter_use.py [--master FILE] [--report FILE]
"""
import argparse
import collections
import datetime
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
import zipfile


def audit(master):
    before = hashlib.sha256(master.read_bytes()).hexdigest()
    with zipfile.ZipFile(master) as archive:
        root = ET.fromstring(archive.read('Document.xml'))
    objects = {o.get('name'): o for o in root.findall('./ObjectData/Object')}
    types = {o.get('name'): o.get('type') for o in root.findall('./Objects/Object')}
    sheet = objects['Parameters']
    cells = {c.get('address'): dict(c.attrib)
             for c in sheet.findall('./Properties/Property/Cells/Cell')}
    aliases = {c['alias']: c for c in cells.values() if c.get('alias')}
    cell_alias = {c['address']: a for a, c in aliases.items()}
    uses = {a: [] for a in aliases}
    dependencies = {a: set() for a in aliases}
    dependants = {a: set() for a in aliases}
    expressions = 0
    unresolved = []
    for name, obj in objects.items():
        for ex in obj.findall('./Properties/Property/ExpressionEngine/Expression'):
            expressions += 1
            expression = ex.get('expression', '')
            path = ex.get('path', '')
            for token in set(re.findall(r'Parameters\.([A-Za-z][A-Za-z0-9_]*)', expression)):
                alias = token if token in aliases else cell_alias.get(token)
                if not alias:
                    unresolved.append({'object': name, 'property': path, 'token': token})
                    continue
                role = ('PRESENTATION' if types.get(name) == 'App::Link' and 'LinkPlacement' in path
                        else 'PAINT_FACE_ONLY' if name == 'PaintUpperRegion'
                        else 'GEOMETRY')
                uses[alias].append({'object': name, 'property': path,
                                    'expression': expression, 'role': role})
    for alias, cell in aliases.items():
        formula = cell.get('content', '')
        if formula.startswith('='):
            for token in set(re.findall(r'\b[A-Za-z][A-Za-z0-9_]*\b', formula.replace('$', ''))):
                dep = token if token in aliases else cell_alias.get(token)
                if dep:
                    dependencies[alias].add(dep)
                    dependants[dep].add(alias)

    rows = []
    for alias, cell in aliases.items():
        downstream, todo = set(), list(dependants[alias])
        while todo:
            derived = todo.pop()
            if derived not in downstream:
                downstream.add(derived)
                todo.extend(dependants[derived])
        effective = uses[alias] + [u for d in sorted(downstream) for u in uses[d]]
        roles = sorted({u['role'] for u in effective})
        category = ('RECORD_ONLY' if not effective else 'DERIVED' if dependencies[alias]
                    else 'GEOMETRY' if 'GEOMETRY' in roles
                    else 'PRESENTATION' if roles == ['PRESENTATION']
                    else 'PAINT_FACE_ONLY' if roles == ['PAINT_FACE_ONLY'] else 'MIXED')
        targets = collections.defaultdict(list)
        for u in uses[alias]:
            targets[u['object']].append(u['property'])
        r = re.search(r'\d+$', cell['address']).group()
        rows.append({'alias': alias, 'cell': cell['address'], 'saved_content': cell['content'],
                     'saved_evidence': cells.get('C' + r, {}).get('content', '').lstrip("'"),
                     'saved_meaning': cells.get('D' + r, {}).get('content', '').lstrip("'"),
                     'category': category, 'effective_roles': roles,
                     'derived_from': sorted(dependencies[alias]),
                     'direct_derived_dependants': sorted(dependants[alias]),
                     'transitive_derived_dependants': sorted(downstream),
                     'direct_native_expression_count': len(uses[alias]),
                     'effective_native_reference_count': len(effective),
                     'direct_native_targets': [{'object': n, 'properties': sorted(set(p))}
                                               for n, p in sorted(targets.items())],
                     'example_native_expressions': uses[alias][:3]})
    after = hashlib.sha256(master.read_bytes()).hexdigest()
    return {'schema': 'VAA-saved-native-parameter-use-1', 'master': str(master.resolve()),
            'master_sha256_before': before, 'master_sha256_after': after,
            'method': 'Read saved Document.xml ExpressionEngine entries and Spreadsheet alias/cell formulae directly from the FCStd ZIP. Resolve direct and transitive sheet dependencies. No build source text scan, document opening, recompute, parameter edits or save.',
            'object_count': len(objects), 'native_expression_count': expressions,
            'alias_count': len(aliases),
            'category_counts': dict(collections.Counter(r['category'] for r in rows)),
            'record_only_aliases': [r['alias'] for r in rows if r['category'] == 'RECORD_ONLY'],
            'active_only_through_derived_cells': [r['alias'] for r in rows
                if not r['direct_native_expression_count'] and r['effective_native_reference_count']],
            'category_meanings': {
                'GEOMETRY': 'Observed expression binding to native shape/construction properties, directly or through a derived cell. This does not independently prove every edit range or geometric effect.',
                'DERIVED': 'Spreadsheet formula calculated from other aliases, with downstream native uses. Preserve its formula when editing its input controls.',
                'PRESENTATION': 'Only App::Link placement expressions; no source component dimension binding.',
                'PAINT_FACE_ONLY': 'Only the native paint-region partition tool. The source unites upper/lower portions without refining the paint boundary; this changes face subdivision rather than intended solid dimensions.',
                'RECORD_ONLY': 'No direct native ExpressionEngine reference and no effective route through a derived cell. Editing it does not drive ordinary native geometry recompute.'},
            'qualifications': [
                'Static dependency audit only; no new parameter perturbation tests. The five measured edit/restore trials are recorded separately in native_verification.json.',
                'Geometry includes native construction operands, coupons and bought-hardware envelope shapes. A reference alone does not prove useful sensitivity, a valid large edit, topology changes or safe manufacture.',
                'Fixed-topology counts and positions created by source loops are not made variable by this audit.',
                'Scale is a record: model-unit dimensions were converted and stored explicitly. Editing Scale alone does not rescale the assembly.',
                'RailfreightBandBottom moves the paint-face partition; this audit does not prove automatic reassignment of stored per-face display colours after a new boundary edit.',
                'A record-only dimension may still document a wire option or omitted donor detail; no effect is inferred from its label.'
            ], 'unresolved_parameter_references': unresolved, 'parameters': rows,
            'status': 'PASS' if before == after and not unresolved else 'FAIL'}


if __name__ == '__main__':
    base = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--master', type=Path, default=base / 'VAA_R01.FCStd')
    parser.add_argument('--report', type=Path, default=base / 'records/parameter_behaviour_record.json')
    args = parser.parse_args()
    report = audit(args.master)
    report['source_sha256'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    report['audited_utc'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({k: report[k] for k in ['status', 'alias_count', 'category_counts',
          'record_only_aliases', 'active_only_through_derived_cells']}, indent=2))
    raise SystemExit(0 if report['status'] == 'PASS' else 1)
