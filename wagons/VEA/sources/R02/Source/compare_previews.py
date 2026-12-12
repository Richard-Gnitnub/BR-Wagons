"""Compose exact R01/R02 CAD renders for a technical comparison plate."""
from pathlib import Path
import argparse
from PIL import Image,ImageDraw,ImageFont
p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=Path(__file__).resolve().parent.parent);a=p.parse_args();root=a.root
w=2400; margin=44; gap=24; col=(w-2*margin-gap)//2; imgh=round(col*.7)
h=150+2*(imgh+56)+68
out=Image.new('RGB',(w,h),'#f5f7f8');d=ImageDraw.Draw(out)
fontroot=Path('/usr/share/fonts/truetype/dejavu')
def font(n,bold=False):return ImageFont.truetype(str(fontroot/('DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf')),n)
d.rectangle((0,0,w,100),fill='#003b5c');d.rectangle((margin,27,margin+10,75),fill='#c53236')
d.text((margin+30,24),'VEA VANWIDE  |  R01 TO R02',font=font(38,True),fill='white')
y=123
for view,label in [('side_detail','DOOR AND SIDE DETAIL'),('end_detail','END PROFILE AND PRESSINGS')]:
 for c,(version,name) in enumerate([('R01','R01  /  ACCEPTED BASELINE'),('R02','R02  /  REFINED MODEL')]):
  x=margin+c*(col+gap)
  d.text((x,y),name+'  —  '+label,font=font(20,True),fill='#003b5c')
  file=(root/'guide/assets'/f'VEA_Vanwide_R01_{view}.png') if version=='R01' else (root/'previews'/f'VEA_Vanwide_R02_{view}.png')
  im=Image.open(file).convert('RGB').resize((col,imgh),Image.Resampling.LANCZOS)
  out.paste(im,(x,y+35))
 y+=imgh+56
d.text((margin,y+7),'Actual native CAD geometry. Matched cameras and materials; display colours are for inspection.',font=font(22),fill='#52636c')
file=root/'previews/VEA_Vanwide_R02_comparison.png';out.save(file)
print(str(file))
