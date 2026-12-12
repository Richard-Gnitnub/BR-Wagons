#!/usr/bin/env python3
"""Compose labelled views; no image reconstruction or geometry alteration."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'images'
font_path = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
font = ImageFont.truetype(font_path, 36)
small = ImageFont.truetype(font_path, 27)
views = [
    ('TTA_R01_Side_L.png', 'Side L | view from -Y'),
    ('TTA_R01_Side_R.png', 'Side R | view from +Y'),
    ('TTA_R01_End_A_Access.png', 'End A | access ladders'),
    ('TTA_R01_End_B_Plain.png', 'End B | plain tank end'),
    ('TTA_R01_Top.png', 'Top | asymmetric access and fittings'),
    ('TTA_R01_Underside.png', 'Underside | running gear and discharge'),
]
width, cellw, cellh = 2200, 1100, 720
sheet = Image.new('RGB', (width, 3 * cellh + 90), 'white')
draw = ImageDraw.Draw(sheet)
draw.text((24, 18), 'TTA TT077A / CAIB 55503 / R01', font=font, fill='#183142')
draw.text((24, 56), 'Rendered from native CAD occurrence meshes. Wheelsets shown as bought-part references.', font=small, fill='#52606a')
for i, (filename, label) in enumerate(views):
    x, y = (i % 2) * cellw, 90 + (i // 2) * cellh
    draw.text((x + 24, y + 12), label, font=font, fill='#183142')
    im = Image.open(OUT / filename).convert('RGB')
    im.thumbnail((cellw - 30, cellh - 70), Image.Resampling.LANCZOS)
    sheet.paste(im, (x + (cellw - im.width) // 2, y + 60 + (cellh - 70 - im.height) // 2))
sheet.save(OUT / 'TTA_R01_Orthographic_Review.png')

detail = Image.new('RGB', (2200, 1000), 'white')
draw = ImageDraw.Draw(detail)
for i, (filename, label) in enumerate([
    ('TTA_R01_Access_Detail.png', 'Access end / tank joint / suspension'),
    ('TTA_R01_Roof_Detail.png', 'Roof walkway / main lid / fittings'),
]):
    x = i * 1100
    draw.text((x + 22, 20), label, font=font, fill='#183142')
    im = Image.open(OUT / filename).convert('RGB')
    im.thumbnail((1080, 920), Image.Resampling.LANCZOS)
    detail.paste(im, (x + (1100-im.width)//2, 65 + (920-im.height)//2))
detail.save(OUT / 'TTA_R01_Detail_Review.png')
print('View sheets saved.')
