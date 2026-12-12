#!/usr/bin/env python3
"""Rebuild the seven-page VEA Vanwide R02 comparison and practical guide.

Usage: python3 build_comparison_report.py --root /path/to/VEA_Vanwide_R02
Optional --workspace supplies the original research tree on the first run.
Later runs use only retained guide/assets, previews and evidence in the pack.
No CAD files are edited. Missing renders/validation remain explicitly pending.
"""
from __future__ import annotations
import argparse, html, io, json, math, shutil
from pathlib import Path
from datetime import datetime
from PIL import Image
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, Table, TableStyle

W,H=A4; M=42; CW=W-2*M; TOTAL_PAGES=7
BLUE=colors.HexColor('#003B5C'); RED=colors.HexColor('#C53236')
INK=colors.HexColor('#1B2931'); GREY=colors.HexColor('#52636C')
PALE=colors.HexColor('#EEF2F4'); LINE=colors.HexColor('#CBD4D9')
AMBER=colors.HexColor('#906322'); WHITE=colors.white
SOURCES=[
 ('S1','BR vehicle diagrams VE001B issue 3 and VE001D issue 1, Book 320, PDF pp52-53. Original BRB; digital copy J. D. Faulkner / Barrowmore MRG.','http://www.barrowmoremrg.co.uk/BRBDocuments/Book320part4Issue.pdf'),
 ('S2','John Dedman, VEA 230079, Salisbury, 9 April 1987. Linked reference only; photograph not reproduced.','https://www.flickr.com/photos/johndedman/53480103577'),
 ('S3','Steve Jones, VEA 230038, Duddeston, March 1983. Linked reference only; photograph not reproduced.','https://www.modelrailways.co.uk/directory/vehicledetails/3142985/vea_vanwide_van'),
 ('S4','Hugh Llewelyn, preserved Vanwide B783739. Wikimedia Commons; CC BY-SA 2.0. Cropped and annotated for shared body details.','https://commons.wikimedia.org/wiki/File:217_No.B783739.jpg'),
 ('S5','Hugh Llewelyn, preserved Vanwide B783717. Wikimedia Commons; CC BY-SA 2.0. Cropped for shared body details.','https://commons.wikimedia.org/wiki/File:217_No.B783717_-_32693874097.jpg'),
]

def read_json(p,default):
    try:return json.loads(p.read_text())
    except (FileNotFoundError,json.JSONDecodeError):return default

def clean(s):
    return str(s).replace('\u2011','-').replace('\u2013','-').replace('\u2014',' - ').replace('\u2212','-').replace('\u00a0',' ')
def esc(s):return html.escape(clean(s))

def register_fonts():
    result={}
    for key,suffix in [('Report','Regular'),('Report-Bold','Bold'),('Report-Italic','Italic'),('Report-BoldItalic','BoldItalic')]:
        afm=Path('/usr/share/fonts/type1/urw-base35')/f'NimbusSans-{suffix}.afm'
        pfb=Path('/usr/share/fonts/X11/Type1')/f'NimbusSans-{suffix}.pfb'
        if afm.exists() and pfb.exists():
            face=pdfmetrics.EmbeddedType1Face(str(afm),str(pfb));pdfmetrics.registerTypeFace(face)
            pdfmetrics.registerFont(pdfmetrics.Font(key,face.name,'WinAnsiEncoding'));result[key]=face.name
        else:
            names={'Regular':'Regular','Bold':'Bold','Italic':'Italic','BoldItalic':'BoldItalic'}
            ttf=Path('/usr/share/fonts/truetype/liberation')/f'LiberationSans-{names[suffix]}.ttf'
            pdfmetrics.registerFont(TTFont(key,str(ttf)));result[key]='Liberation Sans '+suffix
    pdfmetrics.registerFontFamily('Report',normal='Report',bold='Report-Bold',italic='Report-Italic',boldItalic='Report-BoldItalic')
    return result

class Report:
    def __init__(self,root,ws):
        self.root=root;self.ws=ws;self.assets=root/'guide/assets';self.assets.mkdir(parents=True,exist_ok=True)
        self.out=root/'guide/VEA_Vanwide_R02_Comparison.pdf';self.fonts=register_fonts()
        self.final=read_json(root/'evidence/final_validation.json',{})
        self.tests={x.get('name'):x for x in self.final.get('tests',[])}
        self.metrics=read_json(root/'evidence/cad_build_metrics.json',{})
        self.ends=read_json(root/'evidence/research_ends.json',{}) or (read_json(ws/'work/r02/research_ends.json',{}) if ws else {})
        self.sides=read_json(root/'evidence/research_side_roof.json',{}) or (read_json(ws/'work/r02/research_side_roof.json',{}) if ws else {})
        self.ready=bool(self.final.get('tests'));self.complete=self.final.get('complete') is True
        self.pending=[];self.used=[];self.layout=[];self.page=0
        self.prepare_assets()
        self.c=canvas.Canvas(str(self.out),pagesize=A4,pageCompression=1)
        self.c.setTitle('VEA Vanwide R02 - Prototype comparison and practical guide')
        self.c.setAuthor('BR 3D Models');self.c.setSubject('OO 1:76.2 finescale refinement against BR diagrams and photographic evidence')
        self.c.setCreator('BR 3D Models / ReportLab comparison generator')

    def prepare_assets(self):
        copies=[
         ('work/r02/B783739_doors_crop.png','B783739_door_detail_CC_BY_SA_2.jpg','S4'),
         ('work/r02/B783739_end_inspection.jpg','B783739_end_detail_CC_BY_SA_2.jpg','S4'),
         ('work/r02/B783717_diagonal_crop.png','B783717_diagonal_detail_CC_BY_SA_2.jpg','S5'),
        ]
        credits=[]
        for src,dest,sid in copies:
            source=self.ws/src if self.ws else None;target=self.assets/dest
            if source and source.exists():
                im=Image.open(source).convert('RGB');im.save(target,quality=93,subsampling=0)
            credits.append({'file':dest,'source_id':sid,'source_url':next(row[2] for row in SOURCES if row[0]==sid),'photographer':'Hugh Llewelyn','licence':'CC BY-SA 2.0','licence_url':'https://creativecommons.org/licenses/by-sa/2.0/','changes':'Cropped; numbered technical annotations may be overlaid in the PDF. Image adaptation remains CC BY-SA 2.0.'})
        trace=self.ws/'work/r02/VE001B_end_trace.png' if self.ws else None
        if trace and trace.exists():shutil.copy2(trace,self.assets/'VE001B_end_trace.png')
        for n in ['research_ends.json','research_side_roof.json']:
            q=self.ws/'work/r02'/n if self.ws else None
            if q and q.exists():
                (self.root/'evidence').mkdir(parents=True,exist_ok=True)
                shutil.copy2(q,self.root/'evidence'/n)
        for view in ['side_detail','end_detail','underframe_detail','fullside']:
            baseline=self.ws/'work/r02/before_previews'/f'VEA_Vanwide_R01_{view}.png' if self.ws else None
            if baseline and baseline.exists():shutil.copy2(baseline,self.assets/baseline.name)
        baseline_settings=self.ws/'work/r02/before_previews/render_settings.json' if self.ws else None
        if baseline_settings and baseline_settings.exists():shutil.copy2(baseline_settings,self.assets/'R01_comparison_render_settings.json')
        (self.assets/'asset_credits.json').write_text(json.dumps(credits,indent=2))

    def p(self,s,x,y,w=CW,size=9.6,lead=None,bold=False,col=INK,after=6):
        sty=ParagraphStyle('text',fontName='Report-Bold' if bold else 'Report',fontSize=size,leading=lead or size*1.27,textColor=col,alignment=TA_LEFT,splitLongWords=True)
        q=Paragraph(clean(s),sty);_,h=q.wrap(w,H)
        if y-h<47:raise RuntimeError(f'Page {self.page} overflow at {y-h:.1f}: {s[:80]}')
        q.drawOn(self.c,x,y-h);self.layout.append({'page':self.page,'kind':'paragraph','bounds':[x,y-h,x+w,y],'text':clean(s)[:100]})
        return y-h-after
    def label(self,s,x,y,size=8,col=GREY):
        self.c.setFont('Report-Bold',size);self.c.setFillColor(col);self.c.drawString(x,y,clean(s))
    def header(self,kicker,title,sub=''):
        self.page+=1;self.c.setFillColor(WHITE);self.c.rect(0,0,W,H,fill=1,stroke=0)
        self.c.setFillColor(BLUE);self.c.rect(M,H-37,CW,5,fill=1,stroke=0)
        self.label('BR 3D MODELS  /  VEA VANWIDE',M,H-25,7.5,BLUE)
        self.c.setFont('Report',7.5);self.c.drawRightString(W-M,H-25,'R02  /  COMPARISON AND GUIDE')
        self.label(kicker.upper(),M,H-60,8,RED)
        y=self.p(title,M,H-72,size=24,lead=27,bold=True,after=8)
        if sub:y=self.p(sub,M,y,size=9.5,col=GREY,after=12)
        return y
    def end(self):
        self.c.setStrokeColor(LINE);self.c.setLineWidth(.5);self.c.line(M,39,W-M,39)
        self.label('24 NOVEMBER 2026  /  OO 1:76.2',M,25,7.3)
        self.c.setFont('Report',7.3);self.c.setFillColor(GREY);self.c.drawRightString(W-M,25,f'{self.page} / {TOTAL_PAGES}')
        self.c.showPage()
    def section(self,s,y,x=M,w=CW):
        self.c.setStrokeColor(LINE);self.c.setLineWidth(.5);self.c.line(x,y,x+w,y)
        return self.p(s,x,y-9,w,size=11.6,bold=True,after=7)
    def box(self,title,body,x,y,w=CW):
        sty=ParagraphStyle('box',fontName='Report',fontSize=9.3,leading=12.1,textColor=INK)
        q=Paragraph('<b>'+esc(title)+'</b><br/>'+clean(body),sty);_,h=q.wrap(w-24,H);h+=20
        if y-h<47:raise RuntimeError('Box overflow')
        self.c.setFillColor(PALE);self.c.rect(x,y-h,w,h,fill=1,stroke=0);self.c.setFillColor(BLUE);self.c.rect(x,y-h,3,h,fill=1,stroke=0)
        q.drawOn(self.c,x+12,y-h+10);return y-h-10
    def table(self,rows,widths,x,y,header=True,size=8.5,lead=10.7,pad=5):
        data=[]
        for i,row in enumerate(rows):
            sty=ParagraphStyle('cell',fontName='Report-Bold' if i==0 and header else 'Report',fontSize=size,leading=lead,textColor=WHITE if i==0 and header else INK)
            data.append([Paragraph(esc(v).replace('\n','<br/>'),sty) for v in row])
        t=Table(data,colWidths=widths,hAlign='LEFT');cmd=[('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),pad),('RIGHTPADDING',(0,0),(-1,-1),pad),('TOPPADDING',(0,0),(-1,-1),pad),('BOTTOMPADDING',(0,0),(-1,-1),pad),('LINEBELOW',(0,0),(-1,-1),.35,LINE)]
        if header:cmd.append(('BACKGROUND',(0,0),(-1,0),BLUE))
        for i in range(1,len(rows)):
            if i%2:cmd.append(('BACKGROUND',(0,i),(-1,i),PALE))
        t.setStyle(TableStyle(cmd));_,h=t.wrap(sum(widths),H)
        if y-h<47:raise RuntimeError(f'Page {self.page} table overflow, bottom={y-h}')
        t.drawOn(self.c,x,y-h);return y-h-8
    def pic(self,path,x,y,w,h,crop=None,pending='Image not yet generated'):
        if path and Path(path).exists():
            path=Path(path);im=Image.open(path).convert('RGB')
            if crop:
                iw,ih=im.size;im=im.crop(tuple(int(a*b) for a,b in zip(crop,(iw,ih,iw,ih))))
            iw,ih=im.size;s=min(w/iw,h/ih);dw=iw*s;dh=ih*s;xx=x+(w-dw)/2;yy=y-h+(h-dh)/2
            # Retain full-resolution originals in assets/previews; embed compact
            # 300 ppi, high-quality figure images in the reading PDF.
            im.thumbnail((max(1,math.ceil(dw*300/72)),max(1,math.ceil(dh*300/72))),Image.Resampling.LANCZOS)
            encoded=io.BytesIO();im.save(encoded,format='JPEG',quality=95,subsampling=0);encoded.seek(0)
            self.c.drawImage(ImageReader(encoded),xx,yy,width=dw,height=dh)
            self.used.append(str(path));return (xx,yy,dw,dh)
        self.pending.append(pending);self.c.setFillColor(PALE);self.c.rect(x,y-h,w,h,fill=1,stroke=0)
        self.p(esc(pending),x+14,y-h/2+12,w-28,size=10,bold=True,col=GREY)
        return None
    def render(self,view,version=2):
        if version==1:
            retained=self.assets/f'VEA_Vanwide_R01_{view}.png'
            if retained.exists():return retained
        rr=self.root if version==2 else self.root.parent/'VEA_Vanwide_R01'
        for n in [f'VEA_Vanwide_R0{version}_{view}.png',f'R0{version}_{view}.png']:
            p=rr/'previews'/n
            if p.exists():return p
        return None
    def caption(self,s,x,y,w=CW):return self.p(s,x,y,w,size=8.1,lead=10.4,col=GREY,after=8)
    def num(self,n,x,y):
        self.c.setFillColor(RED);self.c.circle(x,y,8,fill=1,stroke=0);self.c.setFont('Report-Bold',8);self.c.setFillColor(WHITE);self.c.drawCentredString(x,y-2.7,str(n))

    def page1(self):
        y=self.header('01 / Scope','VEA Vanwide','R02 refines the visible construction against BR diagrams and prototype photographs.')
        y=self.p('The accepted R01 envelope remains the starting point. This revision concentrates on the shapes that make a fine-scale Vanwide convincing: recessed door pressings, bent handles, thin raised straps, pressed end ribs, the bonnet ventilators and smaller roof-edge fittings.',M,y,size=10.3,lead=13.6)
        overview=self.render('overview')
        self.pic(overview,M,y,CW,282,pending='R02 overview render pending. This report generator will insert the final geometry render when it is available.')
        y-=290
        y=self.caption('<b>Figure 1.</b> '+('Actual R02 assembly from the native model. Display materials illustrate the geometry; physical printing remains untested.' if overview else 'R02 assembly render pending. The final native-geometry image will replace this placeholder.'),M,y)
        y=self.section('What the evidence changes',y)
        rows=[['Area','Correction','Evidence'],['Doors and sides','Recessed pockets, longer bent grips, raised diagonal straps and divided corner plates.','1983/1987 VEA views [S2-S3]; shared-body close-ups [S4-S5].'],['Ends','Broader pressed ribs, a wider and deeper bonnet, arch fasteners and a continuous lap fixing line.','BR VE001B [S1], VEA photographs [S2-S3], body close-ups [S4].'],['Roof and running gear','Retain the main analytical roof; refine its fascia/strips and the visible underframe fittings.','Dimension labels [S1]; photographic interpretation.']]
        y=self.table(rows,[88,254,CW-342],M,y)
        if self.complete:
            st='The R02 validation record is available. Its results and the checks still not run appear on page 6.'
        elif self.ready:
            st='The R02 validation record is still being completed. Page 6 shows only the checks recorded so far; remaining entries are marked explicitly.'
        else:st='R02 CAD/export verification has not yet been recorded in this report build. Page 6 separates this pending evidence from the completed reference comparison.'
        self.box('Reading the comparison',st+' All dimensions below are model millimetres unless stated otherwise. Small details inferred from photographs retain explicit uncertainty.',M,y)
        self.end()

    def page2(self):
        y=self.header('02 / Evidence and dimensions','Keep dimensions and interpretation distinct','Printed BR dimensions govern the main datums. Photographs govern visible construction and the selected condition.')
        y=self.table([['Evidence level','Use in this revision'],['1. Printed BR labels [S1]','70.000 over headstocks; 40.000 wheelbase; 86.273 over buffers; 33.990 over fittings; 47.283 rail-to-crown. These anchors remain unchanged.'],['2. Revenue-era VEA photographs [S2-S3]','Confirm the doors, straps, bonnet form, corrugation count and condition-dependent fittings.'],['3. Unlabelled drawing traces','Estimate positions and proportions. The scanned overview sheets are not detailed fabrication drawings.'],['4. Preserved original-body photographs [S4-S5]','Resolve shared body construction. They do not establish VEA brake equipment, suspension or buffer fittings.'],['5. Supplied TT mesh','Useful appearance reference and part inventory; never automatic dimensional or topological authority.']],[155,CW-155],M,y)
        y=self.section('R01 and the adopted R02 detail settings',y)
        rows=[['Feature','R01','R02 setting','Basis / uncertainty'],['Door pressing','Raised open frame','4.4 x 2.35; recess 0.28','Photographs; width about +/-0.35, height +/-0.25.'],['Pull-handle height','3.0 straight grip','4.20 upper / 4.05 lower; bent ends','Wire envelopes; tabs extend further. Photo estimate +/-0.3.'],['Diagonal side detail','0.22 incised line','1.0-wide raised strap','Photo form secure; relief 0.12 is a print allowance.'],['Rivet / bolt heads','0.28 diameter','0.24 diameter; relief about 0.07-0.14','Model indications; counts and sections remain approximate.'],['End rib footprint','0.64 high','0.94 high; 0.44 crown','Drawing trace about 0.89; uncertainty about +/-0.12.'],['End rib full span','29.64','28.8','Unlabelled trace; about +/-0.3.'],['End lap centre Z','30.29','29.75','Diagram/photo reconciliation; about +/-0.5.'],['Bonnet width / depth','9.2 / 2.0','10.5 / 2.8','Width +/-0.7; depth +/-0.6.'],['Upper runner fascia','0.42 high','0.90 high; effective projection 0.18','Photo estimate, adjusted for the accepted roof joint.'],['Brake shoes','Wheel-adjacent blocks absent','8 curved blocks; width 1.2; tread gap 0.35','Photo proportions; bought-wheel clearance is provisional.'],['Handbrake lever','Round 0.48 rod; falling slope','Flat 0.40 blade; rising slope','VEA photographic form. Guide has 8 x 0.40 holes.']]
        y=self.table(rows,[112,99,113,CW-324],M,y)
        y=self.p('The retained plain-body width, 31.496 mm, and roof skin span, 33.071 mm, remain inferred from the drawing and photographs. Their approximate uncertainty is +/-0.66 and +/-0.52 mm respectively; neither is presented as a printed BR dimension.',M,y,size=9.2,col=GREY)
        self.p('These are reconstruction settings, not claimed full-size survey measurements. The evidence record retains the raw trace coordinates and alternative estimates. A smaller mesh deflection improves exported curves; it cannot correct an inaccurate underlying shape.',M,y,size=9.2,col=GREY)
        self.end()

    def page3(self):
        y=self.header('03 / Side-body evidence','The door fittings need their own shapes','The licensed close-ups resolve forms that are only partly visible in the 1983 and 1987 VEA photographs.')
        image_y=y; iw=310; ih=300
        b=self.pic(self.assets/'B783739_door_detail_CC_BY_SA_2.jpg',M,image_y,iw,ih)
        if b:
            xx,yy,ww,hh=b
            for n,rx,ry in [(1,.88,.57),(2,.22,.56),(3,.85,.94)]:self.num(n,xx+rx*ww,yy+ry*hh)
        tx=M+iw+14;tw=CW-iw-14;ty=image_y
        for title,body in [('1  Pressed pockets','The rectangular fittings are shallow closed-bottom recesses with rounded corners and a fine lip. R01 represented them as proud open frames.'),('2  Bent pull handles','Longer grips and curved elbows replace abrupt straight feet. Small end tabs provide a believable attachment to the door.'),('3  Operating rods','Compact bearings and outward end cranks matter more than increasing every fastener. Their approximate placement follows the VEA era photographs.')]:
            ty=self.p(title,tx,ty,tw,size=10.5,bold=True,col=BLUE,after=5);ty=self.p(body,tx,ty,tw,size=9.3,lead=12.1,after=12)
        y=image_y-ih-6;y=self.caption('<b>Figure 2.</b> B783739, photographed by Hugh Llewelyn [S4]. Cropped; numbered annotations added. This original Vanwide body corroborates the door forms seen on the VEA references. Image adaptation: CC BY-SA 2.0.',M,y)
        y=self.section('Raised strips and the corner splice',y)
        ph=180;pw=118;b=self.pic(self.assets/'B783717_diagonal_detail_CC_BY_SA_2.jpg',M,y,pw,ph)
        tx=M+pw+17;tw=CW-pw-17
        yy=self.p('The diagonal is a thin flat raised strap, with a sparse sequence of fasteners. The corner is formed from pieces that meet near the end-sheet lap; it is not one uninterrupted taper.',tx,y,tw,size=9.5)
        yy=self.p('R02 uses a 1.0 mm strap and about 0.12 mm effective relief. The return at the corner follows the adopted 29.75 mm lap height. These reliefs are modelling decisions intended to retain the visible form after painting.',tx,yy,tw,size=9.5)
        yy=self.box('Shared body evidence only','The preserved donors retain vacuum-era running gear. No donor axleboxes, springs, brake equipment or buffers are treated as VEA construction evidence.',tx,yy,tw)
        self.caption('<b>Figure 3.</b> B783717 detail, Hugh Llewelyn [S5], cropped; CC BY-SA 2.0. Damage, paint loss and roof sag are not copied into the model.',M,y-ph-6)
        self.end()

    def draw_trace(self,x,y,w,h):
        # Readable report-specific vector rendering of the independent end trace.
        sx=(w-66)/34.0;sz=(h-34)/36.0;s=min(sx,sz);ox=x+28+17*s;oy=y-h+18-12*s
        def q(a,b):return ox+a*s,oy+b*s
        c=self.c;c.setLineWidth(.8);c.setStrokeColor(GREY)
        for a,b,aa,bb in [(-15.748,41.55,-15.748,16),(-15.748,16,15.748,16),(15.748,16,15.748,41.55)]:c.line(*q(a,b),*q(aa,bb))
        pts=self.ends.get('roof_trace_points_model_YZ_mm',[])
        if pts:
            path=c.beginPath();path.moveTo(*q(*pts[0]))
            for a,b in pts[1:]:path.lineTo(*q(a,b))
            c.setStrokeColor(BLUE);c.setLineWidth(1.1);c.drawPath(path)
        for row in self.ends.get('row_placement_comparison',[]):
            z=row['diagram_trace_z_mm'];c.setStrokeColor(BLUE);c.setFillColor(PALE)
            spans=[(-14.3,14.3)] if 'split' not in row['feature'] else [(-14.3,-5.6),(5.6,14.3)]
            for a,b in spans:
                xx,yy=q(a,z-.44);c.roundRect(xx,yy,(b-a)*s,.88*s,.44*s,stroke=1,fill=1)
        c.setStrokeColor(RED);c.setLineWidth(1);xx,yy=q(-5.25,39.2);c.rect(xx,yy,10.5*s,6.3*s,stroke=1,fill=0)
        c.line(*q(-15.75,29.75),*q(15.75,29.75))
        c.setStrokeColor(GREY);c.setLineWidth(.7);xx,yy=q(-16.14,12.4);c.rect(xx,yy,32.28*s,3.6*s,stroke=1,fill=0)
        for a in [-1714/152.4,1714/152.4]:c.circle(*q(a,1048/76.2),330/152.4*s,stroke=1,fill=0)
        for z,t in [(47.283,'47.283'),(29.75,'29.75'),(16,'16.0')]:
            px,py=q(-16.7,z);c.line(px-3,py,px+1,py);c.setFont('Report',7.3);c.setFillColor(GREY);c.drawRightString(px-5,py-2.3,t)
        for z,t in [(40.6,'3 split'),(34.3,'5 full'),(23,'8 lower')]:
            px,py=q(16.5,z);c.setFont('Report',7.4);c.setFillColor(BLUE);c.drawString(px+2,py,t)
        self.label('OWN TRACE / OO mm',x+20,y+3,7.5,BLUE)

    def page4(self):
        y=self.header('04 / End evidence','Pressed ribs and an open-bottom bonnet','The 16-row pattern remains. R02 changes the profile, proportions and attachment detail.')
        ph=410;pw=165
        self.pic(self.assets/'B783739_end_detail_CC_BY_SA_2.jpg',M,y,pw,ph)
        self.draw_trace(M+pw+20,y,CW-pw-20,355)
        self.caption('<b>Figure 5.</b> Own trace of VE001B [S1]. Exact crown datum; approximate unlabelled detail. Horizontal and vertical scan scales differ slightly. This is not a fabrication drawing.',M+pw+20,y-364,CW-pw-20)
        y-=ph+6;y=self.caption('<b>Figure 4.</b> B783739 end, Hugh Llewelyn [S4], cropped; CC BY-SA 2.0. The broad shoulders, bonnet cheeks, open mouth and curved gable fixing line agree with the VEA era views [S2-S3].',M,y)
        y=self.table([['Retain','Refine','Do not add'],['8 lower, 5 full upper and 3 split upper rows. Main roof crown and analytical arc.','Wider pressed-rib footprint; 10.5 mm bonnet; continuous lap fixings and arch fasteners.','The diagram label board is absent from 230079 in 1987. Leave its lower corrugations uninterrupted.']],[CW/3]*3,M,y)
        self.p('The bonnet depth and sheet relief remain photographic estimates. R02 uses native capsule lofts for the ribs and a hollow hood for the ventilator. It retains the corrected end-wall aperture, so the opening does not cut through the visible hood face.',M,y,size=9.4)
        self.end()

    def page5(self):
        y=self.header('05 / Actual geometry','Compare the rebuilt details','Actual model geometry rendered with matched orthographic cameras and neutral materials.')
        gap=14;pw=(CW-gap)/2;ph=160
        self.label('R01 / ACCEPTED BASELINE',M,y,8,BLUE);self.label('R02 / REFINED END',M+pw+gap,y,8,BLUE);y-=10
        baseline=self.render('end_detail',1)
        self.pic(baseline or self.render('end',1),M,y,pw,ph,crop=None if baseline else (.28,.055,.72,.65),pending='R01 end render unavailable')
        end_detail=self.render('end_detail');self.pic(end_detail or self.render('end'),M+pw+gap,y,pw,ph,crop=None if end_detail else (.28,.055,.72,.65),pending='R02 end detail render pending')
        y-=ph+5;y=self.caption('<b>Figure 6.</b> Matched orthographic end views from the actual R01 and R02 geometry, using the same camera and neutral materials. Compare the broader pressed ribs, bonnet proportions and additional fixing lines. Dimensions are on page 2.',M,y)
        y=self.section('Door and side detail',y)
        self.label('R01 / ACCEPTED BASELINE',M,y,8,BLUE);self.label('R02 / REFINED SIDE',M+pw+gap,y,8,BLUE);y-=10
        self.pic(self.render('side_detail',1),M,y,pw,ph,pending='R01 side detail render unavailable')
        detail=self.render('side_detail') or self.render('side')
        self.pic(detail,M+pw+gap,y,pw,ph,pending='R02 side detail render pending')
        y-=ph+5;y=self.caption('<b>Figure 7.</b> Matched side details. Closed-bottom rounded pockets, longer bent grips and thin raised straps replace the simplified R01 features. The closed door representation remains structural; it is not a working sliding mechanism.',M,y)
        y=self.section('Visible underframe fittings',y)
        self.label('R01 / ACCEPTED BASELINE',M,y,8,BLUE);self.label('R02 / REFINED GEAR',M+pw+gap,y,8,BLUE);y-=10
        self.pic(self.render('underframe_detail',1),M,y,pw,145,crop=(0,.10,1,.87),pending='R01 underframe detail render unavailable')
        self.pic(self.render('underframe_detail'),M+pw+gap,y,pw,145,crop=(0,.10,1,.87),pending='R02 underframe detail render pending')
        y-=150
        self.caption('<b>Figure 8.</b> Matched underframe views; body and roof hidden in both. R02 adds curved brake blocks, opened guards, shaped axleboxes and rising flat levers. The hidden air equipment remains a simplified representation.',M,y)
        self.end()

    def page7(self):
        y=self.header('07 / Practical model guide','Print, assemble and edit','Construction and verification standard: BR 3D Modelling Reference Pack R01. Model release: VEA Vanwide R02.')
        gap=18;pw=(CW-gap)/2;rx=M+pw+gap;top=y
        ly=self.p('Ten printed pieces',M,top,pw,size=12,bold=True,col=BLUE)
        ly=self.table([['Source definition','Qty'],['BodyShell','1'],['Roof','1'],['Underframe','1'],['RG_Suspension_RH / LH','1 each'],['RG_Air_Brake_Tray','1'],['Hydraulic_Buffer','4']],[pw-42,42],M,ly,size=8.3,lead=10.4,pad=4)
        ly=self.p('Seven definitions supply the ten pieces. Buy two OO metal wheelsets of nominal 12.5 mm tread diameter, matching brass bearings and fine screw couplings. Form the hoses from 0.35 mm wire. Measure bought parts before committing to a full print.',M,ly,pw,size=8.8,lead=11.4,after=9)
        ly=self.p('The job brief assumes a Form Studio 1 with Alpha Model resin at 50 micrometre layers. Actual resin selection remains unconfirmed; use its current PreForm profile.',M,ly,pw,size=8.6,lead=11.0,after=9)
        ly=self.section('Assembly order',ly,x=M,w=pw)
        for text in [
            '<b>1.</b> Clean and cure for the chosen resin. Trial the bearing cups and wheelsets in the handed suspension units; check axle length and free rotation.',
            '<b>2.</b> Attach both suspension units and the air-brake tray to the underframe. Check that it sits squarely and the brake shoes clear the wheels.',
            '<b>3.</b> Fit the body, four buffers, bought couplings and wire hoses. Check coupling swing and wheel clearance.',
            '<b>4.</b> Complete paint and transfers, then fit the separate roof. Keep the roof removable for the first fit and running trials.'
        ]:ly=self.p(text,M,ly,pw,size=8.7,lead=11.2,after=6)
        ly=self.p('<b>Release allowances:</b> body wall 0.9; radial roof 0.8; structural floor 1.5; joint clearance 0.15 per side. The 0.28-deep pockets leave about 0.62 mm of the nominal side skin locally. These values require a cured fit/detail trial.',M,ly,pw,size=8.6,lead=11.0)
        ly=self.p('Treat the detailed underframe as a <b>resin part</b>: it now includes 0.40 mm handbrake blades and 0.40 mm guide holes. The open body and separate roof and gear retain access for support removal.',M,ly,pw,size=8.6,lead=11.0)

        ry=self.p('Native FreeCAD controls',rx,top,pw,size=12,bold=True,col=BLUE)
        ry=self.p('Open <b>CAD/VEA_Vanwide_R02.FCStd</b>, save a working copy and edit <b>Parameters</b>. Change one value, recompute, then inspect the tree and both linked arrangements. No external Python is needed for ordinary native editing.',rx,ry,pw,size=8.8,lead=11.4)
        checks={str(p.get('parameter','')):p for p in self.final.get('parameter_checks',[]) if isinstance(p,dict)}
        planned=[('WallThickness','0.9'),('RoofThickness','0.8'),('Wheelbase','40'),('BearingBore','2.0'),('JointClearance','0.15'),('ExplodeGap','16'),('PocketDepth','0.28'),('CorrugationRelief','0.29'),('BonnetWidth','10.5'),('BonnetProjection','2.8'),('HandleDiameter','0.32'),('BrakeShoeClearance','0.35')]
        rows=[['Control','mm','Edit check']]
        for name,base in planned:
            p=checks.get(name,{})
            rows.append([name,base,p.get('status','Not recorded')])
        ry=self.table(rows,[pw*.50,pw*.15,pw*.35],rx,ry,size=8.0,lead=10.2,pad=4)
        ry=self.p('Edit-check status comes from the R02 validation JSON. Trial values demonstrate an edit and restoration; they do not define an alternative prototype. The complete observations remain in that record.',rx,ry,pw,size=8.4,lead=10.8)
        ry=self.p('Prototype anchors and fixed detail placements require review before any new wagon variant. <b>Wheelbase</b> is retained as a demonstrated control; the release stays at the BR 40.000 mm datum.',rx,ry,pw,size=8.5,lead=11.0)
        ry=self.section('Export and prepare',ry,x=rx,w=pw)
        ry=self.p('Export a source definition, not an exploded link. STL units are millimetres; print the buffer four times. The component STEP has seven definitions; the assembled STEP has ten placed printed solids. Bought wheelset references are excluded. FCStd is the editable master.',rx,ry,pw,size=8.7,lead=11.2)
        ry=self.p('Export targets: 0.005 mm absolute linear deflection and 2 degrees angular deflection. These are meshing requests, not measured maximum-error certificates.',rx,ry,pw,size=8.5,lead=11.0)
        ry=self.p('Use <b>source/export_step.py</b> for STEP exchange. The helper retains curve data and reparameterises reservoir cap surfaces without changing their physical geometry.',rx,ry,pw,size=8.5,lead=11.0)
        y=min(ly,ry)-5
        self.box('Digital release; physical qualification remains open','Prepare the actual resin in PreForm, inspect supports and islands, and keep drainage paths open. The fine handles, bearing interfaces and roof joint need a first print, wash/cure, fit and running trial. No successful slice or physical manufacture is claimed.',M,y)
        self.end()

    def page6(self):
        y=self.header('06 / Verification and limits','What the evidence proves','CAD, exported geometry, slicing and physical manufacture are recorded separately.')
        names=[('Native solids and sketches',['Native component solids','Native sketches']),('Geometry and assembly',['Principal dimensions','Assembly interference']),('Skin sections and roof',['Selected skin sections','Analytical roof']),('R02 fittings and wheel gaps',['R02 reference-detail geometry','R02 bought-wheel and brake clearance']),('Native edits and links',['Representative edits and links']),('Save / reopen and GUI data',['Save close reopen recompute','Saved GUI-property persistence']),('Actual STL / STEP',['Actual STL reimport','Actual STEP reimport']),('Actual geometry visual review',['Actual geometry visual review']),('Native OpenGL viewport',['FreeCAD OpenGL visual inspection']),('PreForm slicing',['PreForm slicing']),('Physical print / running',['Physical manufacture and running'])]
        rows=[['Check','R02 recorded status','Evidence scope']]
        for label,checks in names:
            found=[self.tests[x] for x in checks if x in self.tests]
            if not found:status='NOT YET RECORDED';detail='No corresponding R02 test entry available at this report build.'
            else:
                ss=[x.get('status','NOT RUN') for x in found]
                missing=[n for n in checks if n not in self.tests]
                status='FAIL' if 'FAIL' in ss else ('PARTLY RECORDED' if missing else 'NOT RUN' if 'NOT RUN' in ss else 'PASS' if all(x=='PASS' for x in ss) else ' / '.join(sorted(set(ss))))
                detail='; '.join(x.get('name','') for x in found)+'.'
                if missing:detail+=' Missing: '+', '.join(missing)+'.'
            rows.append([label,status,detail])
        y=self.table(rows,[132,111,CW-243],M,y)
        y=self.p('Small rib sections, bonnet projection and exact fastener counts remain inferred. Running-gear proportions follow the photographs; the six-leaf spring packs and provisional bearing interfaces retain R01 datums. Hidden air equipment and pipe routing remain simplified and inferred.',M,y,size=9.2,lead=11.8)
        y=self.p('The opposite-side handbrake orientation is retained from R01 because no matched survey of both sides is available. Bought wheel and bearing dimensions still need confirmation. No CAD or mesh result proves that fine handles survive support removal, curing or use.',M,y,size=9.2,lead=11.8)
        y=self.p('Skin measurements cover selected sections, not a certified global minimum. Full mesh self-intersection certification remains incomplete. The hosted OpenGL context is unavailable; visual review uses independent CPU renders of the actual geometry, including page 5.',M,y,size=9.2,lead=11.8)
        if not self.ready:y=self.box('Verification pending','This is a comparison-report build before the R02 final validation record is available. Rerun after the final CAD, exports and renders are produced.',M,y)
        y=self.section('Sources and image reuse',y)
        for sid,desc,url in SOURCES:
            y=self.p(f'<b>[{sid}]</b> {esc(desc)} <link href="{html.escape(url,quote=True)}" color="#003B5C"><u>Open source</u></link>',M,y,size=8.2,lead=10.3,after=5)
        y=self.p('<b>Photograph licence.</b> Figures 2-4 are cropped/annotated adaptations of Hugh Llewelyn photographs, licensed under <link href="https://creativecommons.org/licenses/by-sa/2.0/" color="#003B5C"><u>Creative Commons Attribution-ShareAlike 2.0</u></link>. Those image adaptations remain under that licence. No all-rights VEA photograph is reproduced. The source URLs and adaptation details accompany the figure assets.',M,y,size=8.2,lead=10.3)
        self.p('<b>Document design.</b> Nimbus Sans is the practical font fallback; Rail Alphabet is not claimed. Working colours: blue #003B5C, red #C53236 and grey #EEF2F4; these are document colours, not definitive paint matches. The actual builder source and evidence JSON retain the editable research and reproduction record.',M,y,size=7.8,lead=9.8,col=GREY)
        self.end()

    def build(self):
        for f in [self.page1,self.page2,self.page3,self.page4,self.page5,self.page6,self.page7]:f()
        self.c.save()
        if not self.complete:self.pending.append('R02 final validation record not complete')
        record={'report':str(self.out),'pages':self.page,'fonts':self.fonts,'working_palette':{'blue':'#003B5C','red':'#C53236','grey':'#EEF2F4'},'figure_embedding':{'maximum_ppi':300,'jpeg_quality':95,'full_resolution_files_retained':True},'R02_validation_available':self.ready,'R02_validation_complete':self.complete,'pending':sorted(set(self.pending)),'images_used':self.used,'source_registry':SOURCES,'photo_licence':'https://creativecommons.org/licenses/by-sa/2.0/','layout_elements':len(self.layout),'note':'Rendering/visual review of this PDF is a separate report-publication check; it does not validate CAD or physical printing.'}
        (self.root/'guide/comparison_build_record.json').write_text(json.dumps(record,indent=2))
        print(json.dumps({k:record[k] for k in ['report','pages','fonts','R02_validation_available','R02_validation_complete','pending']},indent=2))

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--root',type=Path,required=True,help='Extracted VEA_Vanwide_R02 pack directory');ap.add_argument('--workspace',type=Path,help='Optional first-build research workspace; not required for pack reproduction');a=ap.parse_args();Report(a.root.resolve(),a.workspace.resolve() if a.workspace else None).build()
if __name__=='__main__':main()
