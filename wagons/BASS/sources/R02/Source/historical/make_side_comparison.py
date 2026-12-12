#!/usr/bin/env python3
"""Exact comparison layout of the exported R01/R02 CAD renders; no generated imagery."""
from pathlib import Path
import json,hashlib
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.lib import colors
from PIL import Image
ROOT=Path(__file__).resolve().parent
BEFORE=ROOT.parent/'Bass_ZDA_R01/renders/render_detail.png'
AFTER=ROOT/'renders/render_detail.png'
for n,f in [('NS','NimbusSans-Regular'),('NSB','NimbusSans-Bold')]:
    face=pdfmetrics.EmbeddedType1Face('/usr/share/fonts/type1/urw-base35/'+f+'.afm','/usr/share/fonts/X11/Type1/'+f+'.pfb')
    pdfmetrics.registerTypeFace(face);pdfmetrics.registerFont(pdfmetrics.Font(n,face.name,'WinAnsiEncoding'))
W,H=595.2756,841.8898;blue=colors.HexColor('#143348');grey=colors.HexColor('#51616B');red=colors.HexColor('#C3312F')
pdf=ROOT/'Bass_ZDA_R02_Side_Comparison.pdf';c=canvas.Canvas(str(pdf),pagesize=(W,H))
c.setTitle('Bass DC112006 - R01 and corrected R02 side detail');c.setAuthor('BR 3D Models')
c.setFillColor(blue);c.setFont('NSB',24);c.drawString(30,H-39,'Bass / side detail correction')
c.setFont('NS',10);c.setFillColor(grey);c.drawString(30,H-57,'OO 1:76.2  |  Actual exported geometry  |  Same detail camera')
for label,path,y,col in [('R01 - superseded side geometry',BEFORE,414,red),('R02 - corrected side geometry',AFTER,58,blue)]:
    c.setFont('NSB',12);c.setFillColor(col);c.drawString(30,y+329,label)
    im=Image.open(path);iw=535;ih=iw*im.height/im.width
    c.drawImage(str(path),30,y,width=iw,height=ih,mask='auto',preserveAspectRatio=True)
c.setFont('NS',8.5);c.setFillColor(grey);c.drawString(30,37,'R02: deeper open ribs, hinge/receiver relief, oval chains and the short pivoted brake crank.')
c.drawString(30,24,'Colour positions are illustrative. Exact small hardware dimensions remain estimates from photographs.')
c.save()
record={'type':'Exact technical comparison of two CAD mesh renders','before_file':str(BEFORE),'after_file':str(AFTER),'before_sha256':hashlib.sha256(BEFORE.read_bytes()).hexdigest(),'after_sha256':hashlib.sha256(AFTER.read_bytes()).hexdigest(),'geometry_changes_by_layout':'None; original render aspect ratios preserved','pdf':pdf.name}
(ROOT/'evidence/Side_Comparison_Provenance.json').write_text(json.dumps(record,indent=2));print(pdf)
