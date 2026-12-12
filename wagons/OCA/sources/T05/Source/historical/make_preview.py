"""Compose a labelled technical preview from exact CAD renders only."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT=Path(__file__).resolve().parent
REG='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
BOLD='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
BG=(244,242,237); DARK=(32,40,42); MUTED=(91,98,98); RED=(126,48,32)

def font(size,bold=False): return ImageFont.truetype(BOLD if bold else REG,size)
def fit(canvas,path,box):
    src=Image.open(path).convert('RGBA')
    src.thumbnail((box[2]-box[0],box[3]-box[1]),Image.Resampling.LANCZOS)
    xy=(box[0]+(box[2]-box[0]-src.width)//2,box[1]+(box[3]-box[1]-src.height)//2)
    canvas.alpha_composite(src,xy)

def heading(draw,title,subtitle,width):
    draw.rectangle((0,0,width,14),fill=RED)
    draw.text((66,45),title,font=font(47,True),fill=DARK)
    draw.text((68,111),subtitle,font=font(24),fill=MUTED)

def main():
    image=Image.new('RGBA',(1800,1550),BG+(255,));d=ImageDraw.Draw(image)
    heading(d,'OCA  |  T05 body','OO 1:76.2  •  Native editable FreeCAD  •  Exact CAD geometry',1800)
    fit(image,ROOT/'render_assembled.png',(24,165,1776,1090))
    d.line((66,1095,1734,1095),fill=(199,198,191),width=2)
    d.text((68,1118),'THREE DROP DOORS PER SIDE',font=font(22,True),fill=RED)
    fit(image,ROOT/'render_side.png',(34,1150,1766,1480))
    d.text((68,1500),'Separate doors and posts  ·  Integrated framed ends  ·  Lift-out timber floor',font=font(22),fill=MUTED)
    image.convert('RGB').save(ROOT/'OCA_Wagon_T05_Preview.png')
    detail=Image.new('RGBA',(1800,1480),BG+(255,));d=ImageDraw.Draw(detail)
    heading(d,'OCA  |  Body detail','Drawing datums with source-led sections and photographic fittings',1800)
    fit(detail,ROOT/'render_door_detail.png',(35,180,1110,920))
    fit(detail,ROOT/'render_catch_detail.png',(1125,180,1765,660))
    d.text((1160,688),'UPPER PIN / CHAIN RELIEF',font=font(20,True),fill=RED)
    d.text((1160,726),'Inferred small dimensions;',font=font(21),fill=MUTED)
    d.text((1160,758),'editable native features.',font=font(21),fill=MUTED)
    d.line((65,930,1735,930),fill=(199,198,191),width=2)
    fit(detail,ROOT/'render_interior.png',(35,940,1320,1425))
    fit(detail,ROOT/'render_end.png',(1340,940,1765,1425))
    d.text((68,1430),'Timber-floor seams follow the supplied model; plank direction and spacing remain unconfirmed.',font=font(21),fill=MUTED)
    detail.convert('RGB').save(ROOT/'OCA_Wagon_T05_Detail.png')
    exploded=Image.new('RGBA',(1800,1540),BG+(255,));d=ImageDraw.Draw(exploded)
    heading(d,'OCA  |  Body assembly','Separate cosmetic components above the retained running gear',1800)
    fit(exploded,ROOT/'render_exploded.png',(30,165,1770,1480))
    d.text((68,1490),'Exploded positions show the parts; they do not demonstrate an assembly sequence.',font=font(22),fill=MUTED)
    exploded.convert('RGB').save(ROOT/'OCA_Wagon_T05_Exploded_Preview.png')
    print('T05_PREVIEWS_COMPOSED')

if __name__=='__main__': main()
