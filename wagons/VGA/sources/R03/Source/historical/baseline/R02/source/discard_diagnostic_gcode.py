#!/usr/bin/env python3
"""Remove only verified diagnostic G-code, retaining its hashes and review evidence.

Run after all required layer views have been generated and reviewed. No model,
export, profile, path cache or printer configuration is changed.
"""
import argparse
import hashlib
import json
from pathlib import Path


def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def discard(folder):
    folder=Path(folder)
    report=json.loads((folder/'slice_report.json').read_text())
    file=folder/'diagnostic.gcode'
    receipt=folder/'gcode_discard_record.json'
    if file.exists():
        actual=digest(file)
        if actual!=report['gcode']['sha256'] or file.stat().st_size!=report['gcode']['bytes']:
            raise RuntimeError('Refusing to remove unverified G-code: '+str(file))
        record={'file':file.name,'sha256':actual,'bytes':file.stat().st_size,
                'input_stl_sha256':report['input']['sha256'],
                'profile_sha256':report['profile_sha256'],
                'reason':'Diagnostic G-code only. Actual slice metrics, logs, profiles, selected extrusion paths and reviewed images are retained. No printer-ready machine code supplied.'}
        file.unlink();receipt.write_text(json.dumps(record,indent=2)+'\n')
    else:
        record=json.loads(receipt.read_text())
        if record['sha256']!=report['gcode']['sha256']:
            raise RuntimeError('Prior disposal record does not match slice report')
    return record


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1])
    args=parser.parse_args();root=args.root.resolve()
    manifest=json.loads((root/'parts_manifest.json').read_text())
    rows=[]
    for part in manifest['parts']+manifest['fit_coupons']:
        folder=root/'validation/slicing'/part['name']
        report=json.loads((folder/'slice_report.json').read_text())
        if digest(root/part['print_stl'])!=report['input']['sha256']:
            raise RuntimeError('Slice is stale: '+part['name'])
        rows.append({'name':part['name'],**discard(folder)})
    result={'count':len(rows),'bytes_removed':sum(r['bytes'] for r in rows),
            'all_expected_diagnostic_files_absent':all(not (root/'validation/slicing'/r['name']/'diagnostic.gcode').exists() for r in rows),
            'files':rows}
    (root/'validation/slicing/gcode_disposal.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='files'},indent=2))


if __name__=='__main__':main()
