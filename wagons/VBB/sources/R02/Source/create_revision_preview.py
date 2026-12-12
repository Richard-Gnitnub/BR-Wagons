"""Compose a true-geometry R01/R02 detail comparison and review preview.

The optional comparison needs the unchanged sibling R01 pack. It is purely a
rendering operation; neither native geometry nor manufacturing meshes change.
"""
from pathlib import Path
import json
from PIL import Image,ImageDraw
from render_vbb import render,stl,font

ROOT=Path(__file__).resolve().parents[1]
OLD=ROOT.parent/'VBB_R01'
PAPER='#f5f5f1';INK='#183445';BLUE='#005b7f'

def body(root):
    data=json.loads((root/'evidence'/'build_manifest.json').read_text())
    part=next(p for p in data['parts'] if p['id']=='01_BodyShell')
    return [(stl(root/part['assembly_stl']),(.67,.49,.35))]

def main():
    out=ROOT/'previews';out.mkdir(exist_ok=True)
    current=body(ROOT)
    if not (OLD/'evidence'/'build_manifest.json').exists():
        print('Comparison skipped: unchanged sibling R01 not available.');return
    previous=body(OLD)
    details=[]
    for items in (previous,current):
        details.append(render(items,(-.35,-1,.20),870,550,crop=[-53,12,-15,39]))
    compare=Image.new('RGB',(1800,710),PAPER);d=ImageDraw.Draw(compare)
    d.rectangle((0,0,1800,10),fill=BLUE)
    for x,title,im in zip((20,910),('R01 | first pass','R02 | revised fixings and handles'),details):
        d.text((x+20,34),title,font=font(27,True),fill=INK);compare.paste(im,(x,88))
    d.line((900,25,900,640),fill='#c0c9cc',width=2)
    d.text((38,658),'Same orthographic view and scale. Actual mesh geometry; photo-derived pattern and declared printing allowances.',font=font(19),fill=INK)
    compare.save(out/'detail_comparison.png')
    hero=Image.open(out/'assembled.png').convert('RGB').crop((0,86,1800,1036))
    preview=Image.new('RGB',(1800,1800),PAPER);d=ImageDraw.Draw(preview)
    d.rectangle((0,0,1800,12),fill=BLUE)
    d.text((38,34),'VBB R02 | revised native model',font=font(34,True),fill=INK)
    d.text((38,83),'OO / 1:76.2  |  R01 preserved  |  Resin visible detail and FDM functional parts',font=font(20),fill=INK)
    preview.paste(hero,(0,120));preview.paste(compare,(0,1080))
    preview.save(out/'revision_preview.png')
    print('Rendered comparison from unchanged R01 and final R02 meshes.',flush=True)

if __name__=='__main__':main()
