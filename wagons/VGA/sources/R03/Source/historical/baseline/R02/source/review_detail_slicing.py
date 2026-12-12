#!/usr/bin/env python3
"""Plot selected R02 detail features from actual current-STL slice paths.

Targets are explicit print-frame coordinates, with source-feature evidence in
the target JSON. No smoothing, interpolation or synthetic toolpaths are used.
"""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import numpy as np
from slice_vga import preview_layers


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--targets', type=Path, required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    targets = json.loads(args.targets.read_text())['targets']
    manifest = json.loads((root / 'parts_manifest.json').read_text())
    parts = {r['name']: r for r in manifest['parts'] + manifest['fit_coupons']}
    requested = defaultdict(list)
    for target in targets:
        requested[target['name']].append(target['requested_z_mm'])
    reports = {}
    for name, heights in requested.items():
        folder = root / 'validation/slicing' / name
        report = json.loads((folder / 'slice_report.json').read_text())
        actual_hash = hashlib.sha256((root / parts[name]['print_stl']).read_bytes()).hexdigest()
        if not actual_hash == parts[name]['print_sha256'] == report['input']['sha256']:
            raise RuntimeError('Stale detail slice for ' + name)
        gc = folder / 'diagnostic.gcode'
        if hashlib.sha256(gc.read_bytes()).hexdigest() != report['gcode']['sha256']:
            raise RuntimeError('Stale diagnostic G-code for ' + name)
        report['layer_preview'] = preview_layers(gc, folder, report, heights)
        (folder / 'slice_report.json').write_text(json.dumps(report, indent=2) + '\n')
        reports[name] = report
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.collections import LineCollection
    rows = (len(targets) + 1) // 2
    fig, axes = plt.subplots(rows, 2, figsize=(12, 3.7 * rows), squeeze=False)
    records = []
    for ax, target in zip(axes.flat, targets):
        name = target['name']; report = reports[name]
        z = min(report['gcode']['model_z_heights_mm'], key=lambda h: abs(h-target['requested_z_mm']))
        file = root / 'validation/slicing' / name / f'layer_{z:.2f}mm_paths.npz'
        data = np.load(file)
        paths = data['segments_xy_local']; roles = data['roles']
        colours = []
        for role in roles:
            role = str(role).lower()
            colours.append('#bc8a44' if 'support' in role else '#b8c1c6' if ('skirt' in role or 'brim' in role) else '#00646d' if 'external' in role else '#229da5' if 'perimeter' in role else '#627286')
        ax.add_collection(LineCollection(paths, colors=colours, linewidths=.8))
        lo = paths.min(axis=(0,1)); hi = paths.max(axis=(0,1)); pad = np.maximum((hi-lo)*.05, .3)
        ax.set_xlim(target.get('xlim', [lo[0]-pad[0], hi[0]+pad[0]]))
        ax.set_ylim(target.get('ylim', [lo[1]-pad[1], hi[1]+pad[1]]))
        ax.set_aspect('equal', adjustable='box'); ax.grid(alpha=.15)
        ax.set_xlabel('Print X / mm'); ax.set_ylabel('Print Y / mm')
        ax.set_title(target['title'] + f'\n{name} | actual print Z {z:.2f} mm', fontsize=10)
        records.append({**target, 'actual_z_mm': z, 'input_stl_sha256': report['input']['sha256'], 'source_gcode_sha256': report['gcode']['sha256'], 'cache': str(file.relative_to(root))})
    for ax in list(axes.flat)[len(targets):]:
        ax.set_visible(False)
    fig.suptitle('VGA R02 — finer detail in actual sliced layers', fontsize=16)
    fig.text(.5, .015, 'Teal: model walls  •  Slate: infill  •  Ochre: supports  •  Grey: brim\nActual extrusion centrelines; line display widths are illustrative. Physical detail survival remains untested.', ha='center', fontsize=9)
    fig.tight_layout(rect=[0, .06, 1, .96], h_pad=2)
    image = root / 'previews/r02_slicing_details.png'
    fig.savefig(image, dpi=180); plt.close(fig)
    result = {'source': 'Actual diagnostic G-code from exact-current R02 print exports', 'features': records,
              'image': str(image.relative_to(root)), 'image_sha256': hashlib.sha256(image.read_bytes()).hexdigest(),
              'visual_review_required': True, 'physical_tested': False}
    (root / 'validation/slicing/r02_detail_layer_manifest.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({'features': len(records), 'image': str(image)}, indent=2))


if __name__ == '__main__':
    main()
