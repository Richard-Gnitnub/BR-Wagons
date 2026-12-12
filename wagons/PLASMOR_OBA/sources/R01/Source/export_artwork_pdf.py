#!/usr/bin/env python3
"""Export the three supplied vector artwork sheets as original-size PDFs.

Requires the Inkscape command-line executable. This does not alter SVG geometry
or certify physical printer scaling. Print at 100 percent and measure the bar.
The artwork dimensions and PDF page dimensions should be visually reviewed
after regenerating, as with the delivered records/artwork_pdf_* reports.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    root = args.root.resolve()
    records = []
    for name in ('BR_Plasmor_OBA_R01_Decals_1to1',
                 'BR_Plasmor_OBA_R01_Wire_Templates_1to1',
                 'BR_Plasmor_OBA_R01_Livery_Placement'):
        source = root / 'artwork' / (name + '.svg')
        target = source.with_suffix('.pdf')
        process = subprocess.run(['inkscape', str(source), '--export-type=pdf',
                                  '--export-filename=' + str(target)],
                                 capture_output=True, text=True)
        records.append({'source': source.relative_to(root).as_posix(),
                        'pdf': target.relative_to(root).as_posix(),
                        'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
                        'pdf_sha256': hashlib.sha256(target.read_bytes()).hexdigest() if target.exists() else None,
                        'returncode': process.returncode, 'stdout': process.stdout, 'stderr': process.stderr,
                        'status': 'PASS' if process.returncode == 0 and target.exists() else 'FAIL'})
    result = {'status': 'PASS' if all(r['status'] == 'PASS' for r in records) else 'FAIL',
              'method': 'Inkscape SVG-to-PDF export; artwork is unchanged. Actual page dimensions and visual checks recorded separately.',
              'files': records}
    (root / 'records' / 'artwork_pdf_export.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({'status': result['status'], 'files': len(records)}))
    return 0 if result['status'] == 'PASS' else 2


if __name__ == '__main__':
    raise SystemExit(main())
