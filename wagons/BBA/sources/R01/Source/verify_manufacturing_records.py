#!/usr/bin/env python3
"""Compare delivered manufacturing/provenance CSVs with actual export records.

This checks record consistency only. It does not validate a physical process,
fit, material or printer setting. It reads files and never changes native CAD.
"""
import argparse, csv, hashlib, json
from pathlib import Path


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def process(value): return 'BOUGHT' if value == 'METAL' else value


def run(root):
    root = Path(root).resolve()
    paths = ['records/component_manifest.json', 'records/export_manifest.json',
             'records/manufacturing_schedule.csv', 'records/component_provenance.csv']
    source = json.loads((root/paths[0]).read_text())
    exports = json.loads((root/paths[1]).read_text())
    schedules = list(csv.DictReader((root/paths[2]).open()))
    origins = list(csv.DictReader((root/paths[3]).open()))
    by_source = {r['id']: r for r in source}
    by_export = {r['id']: r for r in exports['parts']}
    by_schedule = {r['component_id']: r for r in schedules}
    by_origin = {r['component_id']: r for r in origins}
    issues = []
    if not (set(by_source)==set(by_export)==set(by_schedule)==set(by_origin)):
        issues.append('Component ID coverage differs')
    if len(schedules)!=len(by_schedule) or len(origins)!=len(by_origin):
        issues.append('Duplicate component record')
    checks = []
    for pid,s in by_source.items():
        e,m,o = by_export.get(pid),by_schedule.get(pid),by_origin.get(pid)
        local = []
        if not all([e,m,o]):
            checks.append({'id':pid,'status':'FAIL','issues':['Missing record']});continue
        if s['process']!=e['process'] or process(s['process'])!=m['process']:local.append('Process mismatch')
        if int(m['quantity'])!=int(s['quantity']) or int(o['quantity'])!=int(s['quantity']):local.append('Quantity mismatch')
        if m['native_object']!=s['object_name'] or o['native_object']!=s['object_name']:local.append('Definition name mismatch')
        if s.get('reference'):
            if e.get('stl') or e.get('three_mf'):local.append('Bought/formed reference exported as print part')
        else:
            if not e.get('stl') or not e.get('three_mf'):local.append('Missing printable export')
            if json.loads(m['print_rotation_steps_axis_xyz_degrees'])!=e.get('print_rotation_steps'):local.append('Candidate rotation differs from actual export')
            if int(e.get('print_quantity',-1))!=int(m['quantity']):local.append('Print quantity differs')
        p=root/o['component_source']
        if not p.exists() or sha(p)!=o['component_source_sha256']:local.append('Component source provenance hash changed')
        if o['donor_geometry_reused_unchanged']!='NONE' or o['donor_geometry_modified']!='NONE':local.append('Unexpected donor geometry reuse claim')
        if m['physical_print_assembly_paint_running']!='NOT RUN':local.append('Unsubstantiated physical completion')
        checks.append({'id':pid,'status':'PASS' if not local else 'FAIL','issues':local})
    issues += [r['id']+': '+', '.join(r['issues']) for r in checks if r['status']=='FAIL']
    result = {'status':'PASS' if not issues else 'FAIL',
              'scope':'Actual exported part process, quantity, rotations and source IDs agree with manufacturing/provenance records; not manufacturing acceptance.',
              'input_sha256':{p:sha(root/p) for p in paths},'checks':checks,'issues':issues,
              'declared_process_normalisation':{'METAL':'BOUGHT - physical metal deck mesh stock; reference envelope excluded from prints'},
              'component_definitions':len(source),'print_definitions':sum(bool(r.get('stl')) for r in exports['parts']),
              'physical_status':'NOT RUN','native_file_modified':False}
    (root/'records/manufacturing_export_consistency.json').write_text(json.dumps(result,indent=2))
    print(json.dumps({'status':result['status'],'definitions':len(source),'issues':issues},indent=2))
    return result


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1]);a=ap.parse_args()
    if run(a.root)['status']!='PASS':raise SystemExit(2)
