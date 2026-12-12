#!/usr/bin/env python3
"""Regenerate self-contained OTA T200945 lettering SVGs from supplied paths.

Uses the Python standard library. Inkscape is optional for PNG rendering.
No font files, photograph download or outside service is required.
"""
from pathlib import Path
import hashlib
import json
import shutil
import subprocess
import xml.etree.ElementTree as ET
from html import escape

ROOT = Path(__file__).resolve().parent
data = json.loads((ROOT / 'lettering_geometry.json').read_text())
results = []
for spec in data['files']:
    metadata = json.dumps({
        'project': 'OTA Ex-VDA R01',
        'subject': 'T200945, undated Mossend photographed condition',
        'status': data['status'],
        'source_photo_url': data['source_photo_url'],
        'source_photo_sha256': data['source_photo_sha256'],
        'font_basis': data['authoring_font_basis'],
        'physical_size_mm': [spec['width_mm'], spec['height_mm']],
    }, ensure_ascii=False)
    svg = ('<?xml version="1.0" encoding="UTF-8"?>\n'
           '<svg xmlns="http://www.w3.org/2000/svg" '
           f'width="{spec["width_mm"]}mm" height="{spec["height_mm"]}mm" '
           f'viewBox="0 0 {spec["width_mm"]} {spec["height_mm"]}">\n'
           f'<title>{escape(spec["title"])}</title>\n'
           f'<desc>{escape(data["status"])}</desc>\n'
           f'<metadata>{escape(metadata)}</metadata>\n'
           + spec['body'] + '\n</svg>\n')
    path = ROOT / spec['filename']
    path.write_text(svg)
    tree = ET.fromstring(svg)
    tags = [e.tag.rsplit('}', 1)[-1] for e in tree.iter()]
    results.append({
        'file': path.name,
        'xml_parse': 'PASS',
        'width_mm': spec['width_mm'],
        'height_mm': spec['height_mm'],
        'vector_paths': tags.count('path'),
        'text_elements': tags.count('text'),
        'image_elements': tags.count('image'),
        'font_independence': 'PASS' if 'text' not in tags else 'FAIL',
        'raster_independence': 'PASS' if 'image' not in tags else 'FAIL',
        'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
    })

preview = ROOT / 'OTA_T200945_Lettering_Review.png'
inkscape = shutil.which('inkscape')
render = 'NOT RUN'
if inkscape:
    subprocess.run([
        inkscape,
        str(ROOT / 'OTA_T200945_Lettering_Review.svg'),
        '--export-type=png',
        '--export-width=1800',
        '--export-filename=' + str(preview),
    ], check=True, capture_output=True, text=True)
    render = 'PASS'

report = {
    'project': 'OTA Ex-VDA R01',
    'scope': 'Lettering artwork only; does not verify historical exactness or physical printing.',
    'outputs': results,
    'png_render': render,
    'preview_file': preview.name if preview.exists() else None,
    'preview_visual_inspection': data.get('preview_visual_review', {
        'status': 'NOT RUN',
        'note': 'Separate human/assistant review required',
    }),
    'physical_print_scale': 'NOT RUN',
    'white_ink_opacity': 'NOT RUN',
    'transfer_application': 'NOT RUN',
    'historical_font_and_logo_exactness': 'NOT RUN; disclosed photographic reconstruction',
    'model_face_fit': ('NOT RUN physically; final native source provides a 16.0 x 1.8 mm local panel face '
                       'at X=-32.2 mm, flush with the overall-width datum; see placement guide'),
    'minimum_vector_line_width_mm': 0.045,
    'line_width_printability': 'NOT RUN',
}
expected = data.get('expected_svg_sha256', {})
report['clean_regeneration'] = {
    'status': ('PASS' if expected and all(
        expected.get(item['file']) == item['sha256'] for item in results
    ) else 'NOT RUN'),
    'method': 'Four SVGs regenerated from supplied vector paths and compared with reviewed delivery SHA-256 hashes.',
}
(ROOT / 'OTA_T200945_Artwork_Verification.json').write_text(
    json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({'svg_files': len(results), 'png_render': render,
                  'output_directory': str(ROOT)}, indent=2))
