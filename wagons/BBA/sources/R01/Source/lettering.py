#!/usr/bin/env python3
"""Regenerate BBA R01 vector-only lettering sheets.

Requires Python 3 and fontTools, plus DejaVu Sans (regular). No font is embedded
in the resulting SVGs and no network access is used. All visible lettering is
converted to editable vector paths. Run from any directory:
    python source/lettering.py
or supply --font /absolute/path/DejaVuSans.ttf and --output /path/to/artwork.

These are evidence-qualified artwork sheets, not accepted 1988 transfers.
"""
import argparse
import hashlib
import html
from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.boundsPen import BoundsPen

HERE = Path(__file__).resolve().parent
P = argparse.ArgumentParser(description=__doc__)
P.add_argument('--font', type=Path, default=Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'))
P.add_argument('--output', type=Path, default=HERE.parent/'artwork')
ARGS = P.parse_args()
if not ARGS.font.is_file():
    raise SystemExit('DejaVuSans.ttf not found; use --font with an installed DejaVu Sans regular font.')
FONT = TTFont(ARGS.font)
GLYPHS = FONT.getGlyphSet()
CMAP = FONT.getBestCmap()
METRICS = FONT['hmtx'].metrics
BP = BoundsPen(GLYPHS)
GLYPHS[CMAP[ord('H')]].draw(BP)
CAP = BP.bounds[3]
INK = '#20272D'
RED = '#B52E2A'
DARK = '#222324'
GREY = '#65727A'
LINE = '#D3DADD'

class Sheet:
    def __init__(self, title, desc):
        self.items = [f'<svg xmlns="http://www.w3.org/2000/svg" width="297mm" height="210mm" viewBox="0 0 297 210" role="img">',
            '<title>'+html.escape(title)+'</title>', '<desc>'+html.escape(desc)+'</desc>',
            '<metadata>BR BBA R01; vector outlines from DejaVu Sans; no exact BR typography claim. Coordinates in millimetres. Historical 1987–89 individual condition unverified.</metadata>',
            '<rect width="297" height="210" fill="white"/>']
    def rect(self,x,y,w,h,fill='none',stroke=None,sw=.3,**attrs):
        extra=' '.join(k.replace('_','-')+'="'+html.escape(str(v))+'"' for k,v in attrs.items())
        self.items.append(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" fill="{fill}" stroke="{stroke or "none"}" stroke-width="{sw:g}" {extra}/>')
    def line(self,x1,y1,x2,y2,col=LINE,sw=.3):
        self.items.append(f'<line x1="{x1:g}" y1="{y1:g}" x2="{x2:g}" y2="{y2:g}" stroke="{col}" stroke-width="{sw:g}"/>')
    def poly(self, pts, fill, stroke=None, sw=.2):
        ss=' '.join(f'{x:g},{y:g}' for x,y in pts)
        self.items.append(f'<polygon points="{ss}" fill="{fill}" stroke="{stroke or "none"}" stroke-width="{sw:g}"/>')
    def circle(self,x,y,r,fill,stroke=None,sw=.2):
        self.items.append(f'<circle cx="{x:g}" cy="{y:g}" r="{r:g}" fill="{fill}" stroke="{stroke or "none"}" stroke-width="{sw:g}"/>')
    def text(self, x, baseline, cap, text, fill=INK, ident=None):
        scale=cap/CAP
        opening=f'<g transform="translate({x:g} {baseline:g}) scale({scale:.9f} {-scale:.9f})" fill="{fill}" aria-label="{html.escape(text)}"'
        if ident: opening+=' id="'+html.escape(ident)+'"'
        self.items.append(opening+'>')
        advance=0
        for ch in text:
            name=CMAP.get(ord(ch),'.notdef')
            pen=SVGPathPen(GLYPHS)
            GLYPHS[name].draw(pen)
            data=pen.getCommands()
            if data:self.items.append(f'<path d="{data}" transform="translate({advance} 0)"/>')
            advance+=METRICS[name][0]
        self.items.append('</g>')
        return advance*scale
    def paragraph(self,x,y,lines,cap=2.4,leading=4.2,fill=GREY):
        for row in lines:
            self.text(x,y,cap,row,fill)
            y+=leading
        return y
    def header(self, line1, line2):
        self.text(15,22,5,line1)
        self.rect(15,28,267,1.2,RED)
        self.text(15,36,2.6,line2,RED)
    def footer(self, label):
        self.line(15,193,282,193)
        self.text(15,202,2.2,label,GREY)
        self.line(237,201,277,201,INK,.35)
        self.line(237,199.5,237,202.5,INK,.35)
        self.line(277,199.5,277,202.5,INK,.35)
        self.text(244,198,1.8,'40 mm at 100%',GREY)
    def save(self,path):
        path.write_text('\n'.join(self.items+['</svg>'])+'\n',encoding='utf-8')

def arrow(s,x,y,width,colour):
    """Own simplified opposing-arrow symbol; deliberately not traced BR artwork."""
    a=width/10
    for pts in [[(0,1),(7,1),(5,0),(6,0),(10,2),(6,4),(5,4),(7,3),(0,3)],
                [(10,5),(3,5),(5,4),(4,4),(0,6),(4,8),(5,8),(3,7),(10,7)]]:
        s.poly([(x+u*a,y+v*a) for u,v in pts],colour)

ARGS.output.mkdir(parents=True,exist_ok=True)
confirmed=Sheet('BR BBA R01 — confirmed identity content',
    'BBA and 910570 are confirmed by the caption to the 9 September 1980 photograph. Typeface, scale and position are candidate artwork only. No 1987–89 individual placement has been accepted.')
confirmed.header('BR BBA R01 / IDENTITY CONTENT','CONTENT CONFIRMED IN A 1980 CAPTION; PLACEMENT AND TYPOGRAPHY NOT APPROVED')
confirmed.text(15,49,3,'Candidate actual-size outlines')
confirmed.rect(15,55,50,30,'#F6F8F9',LINE)
confirmed.text(24,66,.8,'BBA',INK,'Identity_BBA_Actual_Size_Candidate')
confirmed.text(24,68.2,.9,'910570',INK,'Identity_910570_Actual_Size_Candidate')
confirmed.text(19,79,1.8,'0.8 / 0.9 mm cap heights',GREY)
confirmed.text(82,49,3,'Enlarged inspection preview')
confirmed.text(82,67,10,'BBA')
confirmed.text(82,84,12,'910570')
confirmed.paragraph(15,97,[
    'Only the class and number content is confirmed. The caption identifies 910570 at Ebbw Junction,',
    '9 September 1980. The small displayed photograph does not establish a complete readable marking panel.',
    'Black outlines are shown for legibility. Transfer colour, font, size and position remain provisional.'
])
confirmed.line(15,112,282,112)
confirmed.text(15,122,3.2,'Evidence and use')
confirmed.paragraph(15,132,[
    'Source: Paul Bartlett photograph, reproduced at https://www.ltsv.com/w_profile_001.php .',
    'Source ID: BARTLETT-910570-1980. The photographer caption is the number evidence.',
    'No identified photograph of this wagon in 1987–89 was directly examined.',
    'DejaVu Sans outlines provide editable generic lettering. They are not claimed as exact BR lettering.',
    'Do not add a design code, load/tare values, maintenance date or opposite-side marks from this sheet.',
    'Use Lettering_Placement_Candidates.csv only as a provisional layout aid; it is not a placement approval.'
])
confirmed.rect(15,164,267,17,'#FCF1EF')
confirmed.text(20,171.5,2.6,'HISTORICAL ACCEPTANCE: OPEN',RED)
confirmed.text(20,177,2.3,'BBA / 910570 content can be retained; the requested late-1980s scheme still needs dated evidence.',INK)
confirmed.footer('BR BBA R01 · vector paths · identity content only')
confirmed.save(ARGS.output/'Confirmed_Identity_Content.svg')

provisional=Sheet('BR BBA R01 — provisional livery sheet',
    'A deliberately provisional black/red presentation and one candidate side layout. No late-1980s individual livery acceptance. Opposite side and both end marking fields are blank because they are undocumented. Drawn schematic, not a calibrated photographic overlay.')
provisional.header('BR BBA R01 / PROVISIONAL LIVERY','1987–89 CONDITION OF 910570 NOT VERIFIED — DO NOT TREAT AS AN APPROVED TRANSFER SHEET')
provisional.rect(15,43,20,10,DARK)
provisional.rect(150,43,20,10,RED)
provisional.text(39,47,2.5,'Dark frame: #222324')
provisional.text(174,47,2.5,'Red ends: #B52E2A')
provisional.text(39,52,2.0,'Display reference; no exact paint match',GREY)
provisional.text(174,52,2.0,'Display reference; no exact paint match',GREY)
provisional.text(15,64,3,'Candidate Side L — photographed side handedness unresolved')
provisional.paragraph(15,71,[
    'Own approximate Railfreight wordmark and arrow symbol; generic outlines, not traced official artwork.',
    'The number block and logo coordinates are engineering layout choices, with no calibrated photo measurement.'
],cap=2.2,leading=4.0)

# 1:1 model-size side placement schematic. Native CAD is the geometry authority.
cx=148.5; rail=127.5; sf=76.2
def xy(x,z):return (cx+x,rail-z)
lower=[(-100,920/sf),(-6770/sf,1120/sf),(-4300/sf,1120/sf),(-2600/sf,735/sf),(2600/sf,735/sf),(4300/sf,1120/sf),(6770/sf,1120/sf),(100,920/sf)]
provisional.poly([xy(x,z) for x,z in lower]+[xy(100,1380/sf),xy(-100,1380/sf)],DARK)
for sign in [-1,1]:
    end=sign*100
    inner=end-sign*(304/sf)
    provisional.poly([xy(end,1380/sf),xy(inner,1380/sf),xy(end-sign*(150/sf),2490/sf),xy(end,2490/sf)],RED)
    for ax in [-1000/sf,1000/sf]:
        provisional.circle(cx+sign*(11126/sf/2)+ax,rail-6.25,6.25,'#555B60',INK,.2)
        provisional.circle(cx+sign*(11126/sf/2)+ax,rail-6.25,3.9,'#B8BEC1',INK,.15)
    h=1054/sf
    provisional.line(cx+end,rail-h,cx+end+sign*620/sf,rail-h,INK,.65)
    provisional.line(cx+end+sign*620/sf,rail-h-3,cx+end+sign*620/sf,rail-h+3,INK,.65)
provisional.line(36,rail,261,rail,LINE,.3)
provisional.text(cx-28,rail-13.7,.8,'BBA','white','Provisional_SideL_BBA')
provisional.text(cx-28,rail-12.45,.9,'910570','white','Provisional_SideL_910570')
arrow(provisional,cx+5,rail-15.2,3.5,'white')
provisional.text(cx+9.4,rail-14.2,1.25,'Railfreight','white','Provisional_SideL_Railfreight')
provisional.text(37,134,2.1,'Placement schematic at model size; not a calibrated photo overlay or a substitute for the native model.',GREY)

for x,width,title in [(15,130,'SIDE R / NO MARKINGS ACCEPTED'),(152,62,'END A / BLANK'),(221,61,'END B / BLANK')]:
    provisional.rect(x,143,width,35,'#F6F8F9',LINE)
    provisional.text(x+4,150,2.1,title)
    if title.startswith('SIDE'):
        provisional.rect(x+7,158,width-14,5,DARK)
        provisional.rect(x+7,155,2,8,RED)
        provisional.rect(x+width-9,155,2,8,RED)
        provisional.text(x+6,172,1.9,'No copied or mirrored lettering',GREY)
    else:
        provisional.poly([(x+22,164),(x+22,154),(x+28,154),(x+28,159),(x+34,159),(x+34,154),(x+40,154),(x+40,164)],RED)
        provisional.text(x+5,172,1.9,'No invented end legends',GREY)
provisional.text(15,186,2.0,'BB001B / BB001F, load/tare, warning and maintenance panels are withheld. Historical evidence must decide them.',RED)
provisional.footer('BR BBA R01 · all target-period artwork provisional')
provisional.save(ARGS.output/'Provisional_Livery_Sheet.svg')

version = next((n.toUnicode() for n in FONT['name'].names if n.nameID==5), 'version not reported')
font_hash=hashlib.sha256(ARGS.font.read_bytes()).hexdigest()
(ARGS.output/'FONT_AND_ARTWORK_NOTE.txt').write_text(
    'BR BBA R01 — vector artwork provenance\n\n'
    'All visible text in Confirmed_Identity_Content.svg and Provisional_Livery_Sheet.svg\n'
    'is stored as editable vector paths; no external font is required for display or printing.\n'
    'Generator: source/lettering.py. Python dependency: fontTools.\n'
    'Font used: DejaVu Sans regular; '+version+'.\n'
    'Input font SHA-256: '+font_hash+'\n'
    'The font file is not bundled. Install DejaVu Sans or pass --font to regenerate.\n'
    'DejaVu is based on Bitstream Vera; see the installed font licence for terms.\n\n'
    'No claim is made that DejaVu Sans reproduces the precise British Rail lettering.\n'
    'The approximate Railfreight wordmark and opposing-arrow symbol are newly drawn\n'
    'presentation artwork, not traced official masters. They remain provisional.\n'
    'The project does not grant a trademark licence.\n\n'
    'Print the page at 100% without fit-to-page if using the 40 mm scale bar.\n'
    'Candidate identity cap heights are 0.8 mm (BBA) and 0.9 mm (910570); these\n'
    'sizes are layout choices. Confirmed content does not approve position, size,\n'
    'colour, typography or the 1987–89 condition. Undocumented sides/ends stay blank.\n'
    'Artwork groups carry readable aria-labels in the XML as well as path geometry.\n',encoding='utf-8')
print('Wrote two vector-only SVG sheets and font/artwork note to',ARGS.output)
