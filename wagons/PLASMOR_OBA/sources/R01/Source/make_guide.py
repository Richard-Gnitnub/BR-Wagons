#!/usr/bin/env python3
"""Build the illustrated Plasmor OBA construction and verification guide.

Editable narrative master: reports/guide_source.json (required source asset).
Dynamic tables read the current native manifest, research and explicit final
verification records. Candidate evidence is never promoted automatically.

python3 source/make_guide.py
python3 source/make_guide.py --require-figures

This script reads CAD-related files without modifying them. It embeds installed
Nimbus Sans Type 1 fonts, uses 10 pt body and 9 pt tables, and rejects page
content that would overflow. Run pdftoppm afterwards and inspect every page.
"""
from pathlib import Path
import argparse,collections,csv,hashlib,html,json,math,re,datetime
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import EmbeddedType1Face,Font
from reportlab.platypus import Paragraph,Table,TableStyle
from reportlab.lib.utils import ImageReader

ROOT=Path(__file__).resolve().parents[1]
BLUE=colors.HexColor('#004667');RED=colors.HexColor('#C34638');GREY=colors.HexColor('#E9EDED');INK=colors.HexColor('#22282B');MUTED=colors.HexColor('#526268')
PW,PH=A4;M=18*mm;W=PW-2*M

def load(p,default=None):return json.loads(Path(p).read_text()) if Path(p).exists() else default

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

REFS=[
 ('P01','Thomas Young. 110535, Cricklewood, 15 April 1989. Photograph inspected.','https://www.ltsv.com/rd/photo_view.php?id=52'),
 ('P02','BR OB001E Issue 1, page 16. Actual sheet inspected.','http://www.barrowmoremrg.co.uk/BRBDocuments/Book320Part03Dugdale01_Issue.pdf'),
 ('P03','BR OB001C Issue 1, page 7. Actual sheet inspected.','http://www.barrowmoremrg.co.uk/BRBDocuments/Book_320pt3_Issue.pdf'),
 ('P04','LTSV. 110535 individual number history.','https://www.ltsv.com/rd/number_detail.php?id=WA-110535'),
 ('P05','LTSV. OAA/OBA history and published-drawing lead.','https://www.ltsv.com/w_profile_026.php'),
 ('P06','LTSV Rail Data. OAA/OBA profile and exhibition context.','https://www.ltsv.com/rd/profile_detail.php?id=26'),
 ('P07','Paul Bartlett. Plasmor OBA gallery introduction; individual images not retrieved in this pass.','https://paulbartlett.zenfolio.com/obaplasmor'),
 ('P08','Paul Bartlett. Production OBA gallery introduction.','https://paulbartlett.zenfolio.com/broba'),
 ('P11','Didcot Railway Centre. Shildon batch record for 110711; comparator only.','https://didcotrailwaycentre.org.uk/article.php/275/no-110711-oba-open-wagon'),
 ('P12/P13','Drawing leads: Marsden, Rolling Stock Recognition 2; BR GA F-S-16931. Neither actual drawing inspected.','https://www.ltsv.com/w_profile_026.php'),
 ('L01','Dan Cross. Plasmor train at Ely, 23 September 1987; traffic comparator.','https://www.flickr.com/photos/24954888@N07/15700959315'),
 ('L02','Roger Varley. Heck block train, 17 May 1989; mixed conversion comparator.','https://www.flickr.com/photos/56249446@N06/34141751646/'),
 ('L03','Plasmor. Manufacturer history and Great Heck rail distribution.','https://www.plasmor.co.uk/media/jawdvro2/plasmorhistorytimelinev2.pdf'),
 ('L04','IGG railway modelling notes. Secondary lead: pack height/length/width; unverified for 110535.','https://igg.org.uk/rail/4-rstock/modpo.htm'),
 ('M01','Formlabs. Form Studio 1 product specification.','https://formlabs.com/uk/products/form-studio-1-complete-founders-edition/'),
 ('M02','Formlabs. Alpha Model Resin V1 product information.','https://formlabs.com/products/alpha-model-resin/?fl_pdp_static=true'),
 ('M03','Formlabs. Alpha Model Resin TDS, revision 28 September 2026.','https://formlabs.com/materials/tds/alpha-model-resin/'),
 ('M04','Formlabs. Form Studio Wash + Cure time settings.','https://formlabs.com/support/form-studio-wash-cure-time-settings/'),
 ('H01','Alan Gibson. Catalogue, nominal 4013 wheelset.','https://www.alangibsonworkshop.com/catalogue.pdf'),
 ('H02','ScaleLink. WPY54 bearing dimensions.','https://www.scalelink.co.uk/acatalog/Locomotive_Bogie___Tender__wagon___coach_wheels.html'),
 ('H03','Kadee. NEM coupling-head reference dimensions.','https://www.kadee.com/media/documents/NEM-362.pdf')]

FINAL_PATHS=[('Native solids / links','records/independent_native_final.json'),('Ordinary edits / reopen','records/independent_edits_final.json'),('Donor geometry / preservation','records/independent_donor_final.json'),('Service removal paths','records/independent_service_final.json'),('Clean source regeneration','records/independent_regeneration_final.json'),('Exporter readback','records/export_readback.json'),('Independent STEP/STL','records/independent_exports_final.json'),('Independent 3MF','records/independent_3mf_final.json'),('Saved CAD views','records/view_configuration.json'),('End trace comparison','reports/end_comparison.json')]

def data_context(root):
 manifest=load(root/'records/build_manifest.json',{'parts':[],'parameters':[],'configurations':[]})
 native=root/manifest.get('native_file','BR_Plasmor_OBA_R01.FCStd')
 dh=sha(native) if native.exists() else ''
 selected=load(root/'records/guide_verification_input.json',{})
 entries=selected.get('entries',[]) if isinstance(selected,dict) else []
 paths=[(e.get('label',e.get('name','Check')),e.get('path','')) for e in entries] if entries else FINAL_PATHS
 records={};checks=[]
 for label,path in paths:
  rec=load(root/path) if path else None;records[path]=rec
  status=(rec.get('status') or rec.get('overall_status') or rec.get('overall') or 'NOT RUN') if rec else 'NOT RUN'
  if isinstance(status,bool):status='PASS' if status else 'FAIL'
  if isinstance(status,dict):status='See report'
  # A record with a captured native checksum must refer to the delivered file.
  seen=next((rec.get(k) for k in ['native_sha256','input_sha256','delivered_sha256','delivered_native_sha256','new_sha256'] if rec and rec.get(k)),None)
  if seen and dh and seen!=dh:status='NOT RUN (stale)'
  checks.append((label,str(status),path))
 parts=manifest['parts'];params={r[0]:r[1] for r in manifest['parameters']}
 counts=collections.Counter('coupon' if r.get('coupon') else 'bought/reference' if r.get('reference') else 'load option' if r.get('load') else 'optional' if r.get('optional') else 'fitted printable' for r in parts)
 donor=load(root/'records/independent_donor_final.json');donor_data=donor;extra_inputs=[]
 if donor and donor.get('raw_report'):
  raw=donor['raw_report'];raw_path=root/raw.get('path','');bound=donor.get('delivered_native_sha256')==dh
  if bound and donor.get('status')=='PASS' and raw_path.is_file() and sha(raw_path)==raw.get('sha256'):
   donor_data=load(raw_path);extra_inputs.append(raw['path'])
  else:donor_data=None
 donorcounts=collections.Counter(r.get('classification','UNCLASSIFIED') for r in donor_data.get('parts',[])) if donor_data else {}
 edits=load(root/'records/independent_edits_final.json')
 if edits and (edits.get('native_sha256') or edits.get('delivered_native_sha256'))==dh:
  trials=edits.get('tests',[]);direct=edits.get('direct_final_trial_count');adopted=edits.get('adopted_trial_count')
  edit_summary=f"{edits.get('status','See report')}; {len(trials)} completed parameter trials"
  if direct is not None and adopted is not None:edit_summary+=f' ({direct} direct on the final file; {adopted} explicitly adopted through hashed geometry/native-control proof)'
 else:edit_summary='NOT RUN for the current delivered hash until final edit evidence is selected'
 export=load(root/'records/export_manifest.json',{})
 curve=load(root/'records/curve_assessment.json',{})
 context={'root':root,'manifest':manifest,'native_sha':dh,'parts':parts,'params':params,'counts':counts,'checks':checks,'records':records,'donor':donor,'donor_counts':donorcounts,'curve':curve,'export':export,'extra_inputs':extra_inputs}
 context['tokens']={
  'count_summary':f"{len(parts)} component-register rows; {len(manifest['parameters'])} parameter entries. Categories: "+', '.join(f'{v} {k}' for k,v in sorted(counts.items()))+'.',
  'edit_summary':edit_summary,
  'runtime_summary':'FreeCAD '+('.'.join(str(v) for v in manifest.get('runtime',[])[:3]) if isinstance(manifest.get('runtime'),list) else str(manifest.get('runtime','see runtime record')))+' / OpenCASCADE '+str(manifest.get('occ','see runtime record')),
  'verification_qualification':selected.get('qualification','') if isinstance(selected,dict) else '',
  'export_summary':'Read the current print-orientation and export manifests for actual component layouts, support allowances and readback status.',
  'curve_summary':curve.get('conclusion') or curve.get('summary') or ('Geometric calculation '+curve.get('geometric_calculation','NOT RUN')+'. Two identical rigid wagons on level, constant-radius track; bought coupling articulation and track tolerances are unverified.'),
  'guide_status':'the current recorded digital checks and the outstanding physical programme'}
 return context


def fmt(v,n=3):
 try:return f'{float(v):.{n}f}'
 except Exception:return str(v)

def tables(ctx):
 p=ctx['params'];native=ctx['native_sha'];checks=ctx['checks'];d=ctx['donor'];dc=ctx['donor_counts'];parts=ctx['parts']
 ts={}
 ts['acceptance']=(['Evidence layer','What this release establishes'],[[ 'Historical','Dated visible state; extension scale, interior and hidden detail remain qualified.'],['Digital','Only the specific checks reported on page 16 and in the final machine records.'],['Physical','Printing, assembly, durability, paint/transfer use and running: NOT RUN.']],[.24,.76])
 titles=['Selection and dated condition','Dimensions and datums','Extended ends','Empty interior','Underframe / hardware','Donor compatibility','Native editing','Block loads','Manufacturing','Clearances / coupons','Assembly','Servicing / static pose','Livery','Digital / curves','Physical / delivery','Sources']
 ts['contents']=(['Page','Section','Page','Section'],[[str(i+3),titles[i],str(i+11),titles[i+8]] for i in range(8)],[.08,.42,.08,.42])
 ts['identity']=(['Item','Selected evidence'],[['Number / builder','110535 / BR Shildon'],['Lot / original batch','3930 / 110501-110800'],['Build period','Individual record: 1978; batch: 1978-79'],['Original design','OB001C by batch association'],['Selected date / place','15 April 1989 / Cricklewood Depot'],['Conversion chronology','Completed by this date; exact date and works unresolved'],['Selected state','Wooden-door Plasmor conversion; exhibition load visible'],['Suffix / design','Photo metadata OBA-M / OB001E; BR sheet OBA-N']],[.29,.71])
 dims=[('Headstocks',10450,p.get('FrameLength'),'BR metric'),('Wheelbase',6320,p.get('Wheelbase'),'BR metric'),('Inside length',10390,10390/76.2,'BR metric'),('Buffers',11490,11490/76.2,'BR metric'),('Original top',2616,p.get('OverallHeight'),'BR metric'),('Deck height',1288,p.get('DeckHeight'),'BR metric'),('Maximum width',2674,2674/76.2,'Envelope reference'),('Body face width',2540,p.get('BodyWidth'),'Inherited estimate'),('Extension rise',5.4*76.2,5.4,'Photo inference'),('Extended top',2616+5.4*76.2,2616/76.2+5.4,'Derived inference')]
 ts['dimensions']=(['Dimension','Prototype mm','Model mm','Basis'],[[a,fmt(b,1),fmt(c),z] for a,b,c,z in dims],[.28,.20,.19,.33])
 ts['end_geometry']=(['Control','Nominal model mm','Scope'],[['Extension width','28.0','About ±1.5 mm inference'],['Rise above original top','5.4','About ±1 mm trace range'],['Inner / outer channels','±7.3 / ±12.9','Positions inferred'],['Overlap inner / outer','1.4 / 3.7','Below original top seam'],['Panel web / seam gap','0.75 / 0.10','Manufacture / total gap']],[.37,.24,.39])
 ts['hardware']=(['Item','Nominal candidate','Quantity'],[['Wheelsets','Alan Gibson 4013; 12 mm / 26 mm axle','2'],['Bearings','ScaleLink WPY54; 2.00 x 2.25 mm body','4'],['Coupling heads','Kadee No.20; 11.68 mm reference reach','2'],['Fixings','M1.6; lengths/head forms unmeasured','10'],['Ballast','Measured steel/brass strip; reversible','1']],[.24,.63,.13])
 reuse=', '.join(f'{v} {k.lower()}' for k,v in sorted(dc.items())) if dc else 'NOT RUN: final donor comparison not yet selected'
 ts['donor_summary']=(['Record','Result / location'],[['Original native SHA-256','d13443a8dd6d81a6fe823f239d66f4c17fd3a43451b8c7c8d2d24461322eef77'],['Inspected donor','BR OBA R01; original wagon 110678'],['Current geometric classification',reuse],['Component-level evidence','reports/component_provenance_and_compatibility.csv; final independent donor record']],[.30,.70])
 ts['compatibility_groups']=(['Component family','Treatment','Qualification'],[['Chassis / running gear','Retained geometry','Dated family compatibility and hardware trials still apply'],['Original End A / B','Modified','Concealed extension sockets; original shoulders retained'],['Interior deck','Modified','Load sockets and provisional strap-loop bores'],['Extensions','New','Photographic geometry; separate positive-location joints'],['Load banks / loops','New','Modular interpretation; no hidden layout certainty'],['New coupons / trestle','New','Manufacturing / static-display aids']],[.28,.20,.52])
 ts['controls']=(['Parameter or group','Effect / edit boundary'],[['FrameLength / Wheelbase','Published chassis datums; keep a coherent dimensional set.'],['ExtendedEndHeight','Initial expression OverallHeight + 5.4 mm; change the added rise.'],['ExtensionWidth / rib controls','Upper profile and four channel positions; keep shoulders and joint clear.'],['ExtensionJointClearance','Radial peg allowance; recheck sockets and coupons.'],['LoadPackLength / Width / Height','Provisional pack proportions; verify supports, posts and removal.'],['LoadLocationClearance','Radial pin clearance; socket diameter grows by twice the value.'],['Bearing / NEM controls','Measured hardware fit; do not move normative rail datums casually.'],['Explode / RaisedPostExtension','Presentation offsets; not mechanism qualification.'],['LoadingDoorAngle','Separate static door pose, requiring its support.']],[.40,.60])
 ts['loads']=(['Option','Evidence class','What is provisional'],[['Exhibition banks','Selected dated visible load','Hidden courses, pack count, supports and dimensions'],['Lower banks','Representative traffic','Specific 110535 consignment and arrangement'],['Empty wagon','Complete independent model','Floor/bolster details and loop locations']],[.25,.29,.46])
 ts['manufacturing']=(['Process','Recovered candidate','Acceptance'],[['Visible resin parts','Formlabs Form Studio 1; 200 x 125 x 235 mm; 35 micrometre XY pixel pitch','Actual print/fit NOT RUN'],['Resin / layers','Alpha Model Resin V1; 50 micrometre initial, 30 micrometre comparison','No shrinkage factor established'],['Resin preparation','Actual PreForm profile; inspect supports, wash and cure access','No prepared slicer job'],['Concealed FDM','Bambu X1C; 256 mm cube; unfilled PLA trial','Cooling/fit/durability NOT RUN']],[.26,.52,.22])
 layout_rows=[]
 for proc in ['resin','fdm']:
  layouts=[q for q in ctx['export'].get('layouts',[]) if q.get('process')==proc]
  if layouts:
   q=layouts[0]
   layout_rows.append([proc.upper(),str(len(layouts)),fmt(q.get('edge_allowance_per_side_mm'),1),fmt(q.get('part_support_or_brim_margin_per_side_mm'),1),fmt(q.get('part_gap_total_mm'),1),fmt(q.get('support_height_allowance_mm'),1)])
  else:layout_rows.append([proc.upper(),'NOT RUN','-','-','-','-'])
 ts['layout_allowances']=(['Process','Layouts','Bed edge mm per side','Support/brim mm per side','Part gap mm total','Support lift mm'],layout_rows,[.14,.12,.19,.21,.17,.17])
 ts['fits']=(['Interface','Nominal allowance','Meaning'],[['Body / floor joints','0.15 mm','Per side'],['Post socket','0.15 mm','Per side'],['Extension peg socket','0.15 mm','Radial; +0.30 mm diameter'],['Extension seam','0.10 mm','Total vertical gap'],['Peg socket bottom','0.30 mm','Total axial relief'],['Load socket','0.15 mm','Radial; +0.30 mm diameter'],['Wire holes','0.10 mm','Diametral over nominal wire'],['Coupling pivot gap','0.15 mm','Total vertical gap']],[.36,.25,.39])
 coupons=[r['id'] for r in parts if r.get('coupon')]
 ts['coupons']=(['Coupon family','Purpose'],[['Extension sockets / pegs / sections','New concealed joint; supported channels; seam and thin web.'],['Load locators','New bank pins and deck sockets.'],['Bearing / actual carrier / actual NEM','Retained hardware interfaces still require real parts.'],['Door / hinge / post / wire / bolster','Detail survival and inherited removable joints.'],['Thin sections','Support removal, cleaning, cure and handling.']],[.42,.58])
 ts['assembly']=(['Step','Operation','Check before proceeding'],[['1','Measure hardware; print coupons.','Record cured/cooled fit and material/profile.'],['2','Build rigid chassis, ballast and visible beams.','Flatness; ballast retained; fixing access clear.'],['3','Fit bearings/carriers and trial wheelsets.','Free rotation, alignment and screw access.'],['4','Trial coupling spacers and pivot cassettes.','Height, yaw and measured head envelope.'],['5','Fit brake equipment and wire routes.','Preserve asymmetric layout and moving clearance.'],['6','Fit original ends and separate extensions.','Shoulders, seam, peg seating and removal.'],['7','Install doors, outer posts and removable deck.','Tongues, catches and deck fasteners accessible.'],['8','Fit bolsters, removable inner posts and wires.','Do not lock the deck under permanent post heads.'],['9','Paint, add supported markings, trial loads.','No paint in fits; support load only on deck.']],[.07,.43,.50])
 service=next((s for l,s,pth in checks if 'service' in l.lower()),'NOT RUN')
 ts['service']=(['Check','Current recorded scope'],[['Load withdrawal','Vertical removal; independently supported banks'],['Deck removal','Inner posts/hoops first, then deck with bolsters and loop wires'],['Wheelset access','Carriers and axle lowered after deck removal'],['Coupling access','Release pivot and remove cassette through documented path'],['Final service verifier',service],['Physical tool / hand access','NOT RUN']],[.30,.70])
 ts['livery']=(['Artwork','Supported use','Unresolved'],[['Near-end flash','Observed pale panel and red symbol','Exact size, tiny wording and far end'],['Pale separator','Observed visible side and corner returns','Exact width and reverse-side layout'],['110535 / OBA spares','Verified identity only','Painted location and precise typeface'],['Other branding / notices','Omitted where unreadable','No invented logo, tare/capacity or maintenance text']],[.26,.34,.40])
 ts['verification']=(['Check','Status'],[[l,s] for l,s,pth in checks],[.65,.35])
 # Only the delivered curve report supplies assessed overhang/coupling values.
 curve=ctx['curve'];rows=[]
 for q in curve.get('results',[]):
  rows.append([str(q['radius_mm']),fmt(q['centre_inward_sweep_mm']),fmt(q['body_end_centre_outward_sweep_mm']),fmt(q['axle_attack_angle_deg'],2),fmt(q['coupler_yaw_each_deg'],2),fmt(q['conservative_inner_buffer_edge_gap_mm'])])
 if not rows:rows=[['NOT RUN']*6]
 ts['curves']=(['Radius mm','Centre in mm','End-axis out mm','Axle angle deg','Coupler yaw deg','Buffer edge gap mm'],rows,[.14,.17,.19,.16,.17,.17])
 ts['physical']=(['Trial','Record / acceptance purpose','Status'],[['Fit coupons','Material/profile, cured dimensions and measured hardware','NOT RUN'],['Detail / full parts','Warp, thin sections, cleaning, cure, handling','NOT RUN'],['Assembly / service','All complete removal paths with real tools','NOT RUN'],['Paint / transfers','Adhesion, solvent compatibility, scale and readability','NOT RUN'],['Empty running','Gauge, couplings, curves, turnouts and propelling','NOT RUN'],['Loaded running','Mass, deck support, envelope and repeat trials','NOT RUN'],['Static pose','Trestle stability, door retention and post support','NOT RUN']],[.26,.54,.20])
 ts['delivery']=(['File family','Purpose'],[['FCStd and source','Editable native model; clean rebuild route'],['STEP / STL','Assembly and individual manufacturing components'],['3MF layouts','Geometry only; no supports or machine job'],['Views / artwork / wire templates','Inspection, paint placement and workshop references'],['Reports / registers','Evidence, parameters, compatibility and outstanding tests'],['SHA256SUMS','Exact packaged-file identity']],[.34,.66])
 return ts


def fonts():
 mapping={};dis=[]
 for weight in ['Regular','Bold']:
  afm=Path('/usr/share/fonts/type1/urw-base35/NimbusSans-'+weight+'.afm');pfb=Path('/usr/share/fonts/X11/Type1/NimbusSans-'+weight+'.pfb')
  if not afm.exists() or not pfb.exists():raise RuntimeError('Verified Nimbus Sans font assets unavailable: '+weight)
  face=EmbeddedType1Face(str(afm),str(pfb));pdfmetrics.registerTypeFace(face);name='Plasmor'+weight;pdfmetrics.registerFont(Font(name,face.name,'WinAnsiEncoding'));mapping[weight]=name;dis.append(face.name)
 pdfmetrics.registerFontFamily(mapping['Regular'],normal=mapping['Regular'],bold=mapping['Bold'],italic=mapping['Regular'],boldItalic=mapping['Bold'])
 return mapping,dis

class Guide:
 def __init__(self,path,root,source,ctx,strict):
  self.path=path;self.root=root;self.source=source;self.ctx=ctx;self.strict=strict;self.font,self.font_names=fonts();self.c=canvas.Canvas(str(path),pagesize=A4,pageCompression=1,invariant=1,initialFontName=self.font['Regular'],lang='en-GB')
  self.c.setTitle('BR Plasmor OBA R01 - Construction and Verification');self.c.setAuthor('BR 3D Models');self.c.setSubject('110535, Cricklewood, 15 April 1989; OO 1:76.2')
  f=self.font
  self.styles={'body':ParagraphStyle('body',fontName=f['Regular'],fontSize=10,leading=12.4,textColor=INK,spaceAfter=6),
    'table':ParagraphStyle('table',fontName=f['Regular'],fontSize=9,leading=11,textColor=INK),
    'th':ParagraphStyle('th',fontName=f['Bold'],fontSize=9,leading=11,textColor=colors.white),
    'sub':ParagraphStyle('sub',fontName=f['Bold'],fontSize=12.5,leading=15,textColor=BLUE),
    'caption':ParagraphStyle('caption',fontName=f['Regular'],fontSize=8.5,leading=10.5,textColor=MUTED),
    'ref':ParagraphStyle('ref',fontName=f['Regular'],fontSize=8,leading=9.6,textColor=INK,splitLongWords=True),
    'cover_title':ParagraphStyle('cover_title',fontName=f['Bold'],fontSize=32,leading=36,textColor=BLUE)}
  self.missing=[];self.image_inputs=[];self.pages=[];self.tables=tables(ctx);self.inventory=collections.Counter()
 def replace(self,t):
  for k,v in self.ctx['tokens'].items():t=t.replace('{{'+k+'}}',str(v))
  return t
 def check(self,height):
  if self.y-height<19*mm:raise RuntimeError(f'Page {self.page_num} ({self.page_title}) overflows by {19*mm-(self.y-height):.1f} pt; move content, do not shrink text.')
 def para(self,t,style='body',space=6,x=None,width=None):
  text=self.replace(t);p=Paragraph(text,self.styles[style]);w=W if width is None else width;_,height=p.wrap(w,PH);self.check(height+space);p.drawOn(self.c,M if x is None else x,self.y-height);self.y-=height+space;self.inventory['paragraphs']+=1;return height
 def page(self,num,title,cover=False):
  self.page_num=num;self.page_title=title;c=self.c
  c.setFillColor(BLUE);c.rect(0,PH-11*mm,PW,11*mm,fill=1,stroke=0)
  c.setFillColor(colors.white);c.setFont(self.font['Bold'],8);c.drawString(M,PH-7.4*mm,'BR 3D Models / Plasmor OBA R01')
  c.setFont(self.font['Regular'],8);c.drawRightString(PW-M,PH-7.4*mm,'15 April 1989 condition')
  c.setStrokeColor(BLUE);c.setLineWidth(.65);c.line(M,15*mm,PW-M,15*mm)
  c.setFillColor(MUTED);c.setFont(self.font['Regular'],7.5);c.drawString(M,10.5*mm,'R01 | 27 November 2026 | Construction and verification');c.drawRightString(PW-M,10.5*mm,f'{num:02d} / {len(self.source["pages"]):02d}')
  c.bookmarkPage('page'+str(num));c.addOutlineEntry(title,'page'+str(num),level=0,closed=False)
  self.y=PH-23*mm
  if cover:self.para(title,'cover_title',12)
  else:
   c.setFillColor(RED);c.setFont(self.font['Bold'],24);c.drawString(M,self.y-2,str(num-2).zfill(2) if num>=3 else 'R01')
   c.setFillColor(BLUE);c.setFont(self.font['Bold'],18);c.drawString(M+19*mm,self.y,title)
   self.y-=11*mm
  self.inventory['headings']+=1
 def note(self,text):
  p=Paragraph(self.replace(text),self.styles['body']);_,height=p.wrap(W-16,PH);self.check(height+19)
  self.c.setFillColor(GREY);self.c.rect(M,self.y-height-12,W,height+12,fill=1,stroke=0);self.c.setFillColor(RED);self.c.rect(M,self.y-height-12,2.5,height+12,fill=1,stroke=0)
  p.drawOn(self.c,M+8,self.y-height-6);self.y-=height+19;self.inventory['paragraphs']+=1
 def table(self,name):
  head,rows,ratios=self.tables[name];data=[[Paragraph(html.escape(str(x)),self.styles['th']) for x in head]]
  data += [[Paragraph(html.escape(str(x)),self.styles['table']) for x in row] for row in rows]
  widths=[W*r/sum(ratios) for r in ratios]
  t=Table(data,colWidths=widths,hAlign='LEFT')
  t.setStyle(TableStyle([('FONTNAME',(0,0),(-1,-1),self.font['Regular']),('BACKGROUND',(0,0),(-1,0),BLUE),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#F1F3F1')]),('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),4),('BOTTOMPADDING',(0,0),(-1,-1),4),('LEFTPADDING',(0,0),(-1,-1),5),('RIGHTPADDING',(0,0),(-1,-1),5),('LINEBELOW',(0,0),(-1,0),.5,BLUE),('LINEBELOW',(0,1),(-1,-1),.25,colors.HexColor('#CDD4D3'))]))
  _,ht=t.wrap(W,PH);self.check(ht+8);t.drawOn(self.c,M,self.y-ht);self.y-=ht+8;self.inventory['tables']+=1;self.inventory['table_rows']+=len(rows)
 def image(self,path,caption,height,x=None,width=None):
  x=M if x is None else x;width=W if width is None else width;ht=height*mm;f=self.root/path;top=self.y
  self.check(ht+12)
  if f.exists():
   reader=ImageReader(str(f));iw,ih=reader.getSize();scale=min(width/iw,ht/ih);dw,dh=iw*scale,ih*scale
   self.c.drawImage(reader,x+(width-dw)/2,top-dh,width=dw,height=dh,mask='auto');self.image_inputs.append({'path':path,'sha256':sha(f)})
  else:
   self.missing.append(path)
   if self.strict:raise FileNotFoundError('Required final figure absent: '+path)
   self.c.setFillColor(GREY);self.c.rect(x,top-ht,width,ht,fill=1,stroke=0);self.c.setFillColor(MUTED);self.c.setFont(self.font['Regular'],10);self.c.drawString(x+8,top-20,'NOT RUN: figure not yet available')
  self.y-=ht+4;self.para(caption,'caption',7,x,width);self.inventory['figures']+=1
 def image_pair(self,b):
  top=self.y;ww=(W-10)/2;ends=[]
  for j in range(2):
   self.y=top;self.image(b['paths'][j],b['captions'][j],b['height_mm'],M+j*(ww+10),ww);ends.append(self.y)
  self.y=min(ends)
 def refs(self):
  top=self.y;ww=(W-14)/2;ends=[]
  for col,rows in enumerate([REFS[:10],REFS[10:]]):
   self.y=top
   for tag,desc,url in rows:
    text='<b>'+html.escape(tag)+'</b> '+html.escape(desc)+'<br/><link href="'+html.escape(url,quote=True)+'" color="#004667">'+html.escape(url)+'</link>'
    self.para(text,'ref',5,M+col*(ww+14),ww)
   ends.append(self.y)
  self.y=min(ends);self.inventory['references']=len(REFS)
 def build(self):
  for i,page in enumerate(self.source['pages'],1):
   self.page(i,page['title'],page.get('cover',False))
   if page.get('subtitle'):self.para(page['subtitle'],'sub',14)
   for b in page['blocks']:
    k=b['kind']
    if k=='paragraph':self.para(b['text'])
    elif k=='subhead':self.y-=2;self.para(b['text'],'sub',6)
    elif k=='note':self.note(b['text'])
    elif k=='table':self.table(b['name'])
    elif k=='image':self.image(b['path'],b['caption'],b['height_mm'])
    elif k=='image_pair':self.image_pair(b)
    elif k=='references':self.refs()
    else:raise ValueError(k)
   self.pages.append({'page':i,'title':page['title'],'bottom_content_y_pt':round(self.y,2),'clear_bottom_margin_mm':round(self.y/mm,2)})
   self.c.showPage()
  self.c.save()

def main():
 a=argparse.ArgumentParser(description=__doc__);a.add_argument('--root',type=Path,default=ROOT);a.add_argument('--require-figures',action='store_true');q=a.parse_args();root=q.root.resolve()
 source_path=root/'reports/guide_source.json';source_path.parent.mkdir(parents=True,exist_ok=True)
 if not source_path.exists():raise FileNotFoundError('Required editable guide master is missing: '+str(source_path))
 source=load(source_path);ctx=data_context(root);out=root/'BR_Plasmor_OBA_R01_Construction_and_Verification.pdf'
 g=Guide(out,root,source,ctx,q.require_figures);g.build()
 inputs=['records/independent_edit_JointClearance_final.json','records/build_manifest.json','records/export_manifest.json','records/curve_assessment.json','reports/end_comparison.json','records/end_actual_geometry.json','research/end_trace.json','research/selection.json','research/sources.json','research/uncertainty_register.csv','research/formlabs_profile_check.json','research/load_livery_findings.json','records/guide_verification_input.json']+[p for _,_,p in ctx['checks']]+ctx.get('extra_inputs',[])
 record={'status':'BUILT - VISUAL REVIEW REQUIRED','date_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'pdf':out.name,'pdf_sha256':sha(out),'source_sha256':sha(source_path),'builder_sha256':sha(Path(__file__)),'native_sha256':ctx['native_sha'],'pages':g.pages,'page_count':len(g.pages),'font_families':g.font_names,'font_embedding':'Installed Nimbus Sans Type 1; no Rail Alphabet substitution claim','styles':{'body_pt':10,'table_pt':9,'caption_pt':8.5,'reference_pt':8},'working_palette':['#004667','#C34638','#E9EDED','#22282B'],'identity_asset':'No logo; disciplined British Rail colour/type/grid system','inventory':dict(g.inventory),'missing_images':g.missing,'image_inputs':g.image_inputs,'input_hashes':{p:sha(root/p) for p in inputs if (root/p).exists()},'verification_table':ctx['checks'],'physical_acceptance':'NOT RUN'}
 (root/'reports/guide_build_record.json').write_text(json.dumps(record,indent=2)+'\n')
 print(json.dumps({'pdf':out.name,'pages':len(g.pages),'missing_images':len(g.missing),'sha256':record['pdf_sha256'],'min_content_margin_mm':min(p['clear_bottom_margin_mm'] for p in g.pages)}))
if __name__=='__main__':main()
