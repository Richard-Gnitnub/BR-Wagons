"""Write a 1:1 cutting template for the bought deck mesh."""
import argparse
import csv
import json
from pathlib import Path


def build(root):
    parameters={row['alias']:row['evaluated_value'] for row in csv.DictReader(
        (root/'records'/'dimensions_parameters.csv').open())}
    def mm(name):
        return float(parameters[name].split()[0])
    length=mm('DeckPitch')-mm('DeckRibWidth')-2*mm('MeshSideGap')
    width=mm('FrameWidth')-2.4-2*mm('MeshSideGap')
    data=json.loads((root/'records'/'native_manifest.json').read_text())
    qty=next(part['quantity'] for part in data['components'] if part['id']=='etched_deck_mesh')
    template=['<svg xmlns="http://www.w3.org/2000/svg" width="178mm" height="82mm" viewBox="0 0 178 82">',
              '<title>BAA 900276 etched mesh cutting template</title>',
              '<desc>1 to 1 cutting outlines. Check printer scale before use.</desc>',
              '<g fill="#191b20" font-family="sans-serif">',
              '<text x="8" y="10" font-size="4.2">BAA 900276 | Etched deck mesh</text>',
              f'<text x="8" y="17" font-size="3.2">{qty} pieces at {width:.2f} × {length:.2f} mm. Print at 100%.</text>',
              '<text x="8" y="74" font-size="3">25 mm reference line</text>',
              '</g><g fill="none" stroke="#18202b" stroke-width=".08">',
              '<path d="M8 78h25 M8 77v2 M33 77v2"/>' ]
    for i in range(qty):
        row,col=divmod(i,5)
        template.append(f'<rect x="{8+col*33:.2f}" y="{22+row*4.5:.2f}" width="{width:.4f}" height="{length:.4f}"/>')
    template+=['</g>','</svg>']
    (root/'artwork'/'BAA_Etched_Deck_Mesh_Cutting_Template.svg').write_text('\n'.join(template)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1])
    build(p.parse_args().root)
