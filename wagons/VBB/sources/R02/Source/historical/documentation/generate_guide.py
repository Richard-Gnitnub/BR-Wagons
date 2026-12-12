#!/usr/bin/env python3
"""Generate VBB R02 editable HTML and matching PDF from evidence-backed inputs.

Run with Python3 plus WeasyPrint and PyMuPDF. The HTML is self-contained and can
also be edited and printed directly. No font files or source photographs are
packaged. Guide-input status values must come from the final model evidence.
"""
from __future__ import annotations
import argparse,base64,hashlib,json,re,sys
from html import escape,unescape
from pathlib import Path

ROOT=Path(__file__).resolve().parent
BLUE='#004B73'; RED='#D8412F'; GREY='#EBEEEF'; INK='#111820'; MID='#53616B'

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def imgdata(p):
 p=Path(p);mime='image/svg+xml' if p.suffix=='.svg' else 'image/png'
 return f'data:{mime};base64,'+base64.b64encode(p.read_bytes()).decode()
def plain(s):return unescape(re.sub(r'<[^>]+>',' ',s))
def norm(s):return re.sub(r'\s+','',plain(s)).replace('\u00ad','')
def P(s,cls=''):return f'<p class="{cls}">{s}</p>'
def H(s):return '<h2>'+s+'</h2>'
def T(headers,rows,widths=None):
 col='' if not widths else '<colgroup>'+''.join(f'<col style="width:{w}%">' for w in widths)+'</colgroup>'
 return '<table>'+col+'<thead><tr>'+''.join('<th>'+x+'</th>' for x in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+str(x)+'</td>' for x in row)+'</tr>' for row in rows)+'</tbody></table>'
def C(title,text,red=False):return f'<aside class="{"open" if red else "note"}"><b>{title}</b> {text}</aside>'
def F(path,caption,height=60,required=False):
 p=Path(path)
 if not p.is_absolute():p=ROOT/p
 if not p.exists():
  if required:raise RuntimeError('Required figure missing: '+str(p))
  return f'<figure><div class="placeholder" style="height:{height}mm">Final model figure awaiting evidence</div><figcaption>{caption}</figcaption></figure>'
 return f'<figure><div class="picture" style="height:{height}mm"><img src="{imgdata(p)}" alt="{escape(plain(caption),quote=True)}"></div><figcaption>{caption}</figcaption></figure>'
def L(url,label):return f'<a href="{escape(url,quote=True)}">{escape(label)}</a>'
def Status(s):return f'<span class="status {s.lower().replace(" ","-")}">{escape(s)}</span>'

def pages(d,draft):
 assets=ROOT/'assets'; fig=d.get('figures',{}); validation=d.get('validation_rows',[])
 assert draft or (validation and d.get('final_evidence_ready') and d.get('evidence_fingerprints') and all(r[1] != 'PENDING' for r in validation)),'Final report requires final R02 evidence and no pending result rows.'
 p=[]
 # 1: the revised brief and consequential changes.
 changes=[
 ['Roof section','Rise 5.90 → 5.40; hem drop 1.44 → 1.94. Production drawing and end photograph replace the experimental-only profile.'],
 ['Doors and fixings','Seven fixing columns per leaf; dense top/middle/bottom rows. Shafts sit inside the wells; longer cranked latches replace short slabs.'],
 ['Ends','Paired roof-fascia heads and staggered corner fixings. High stops move down; lamp irons move inboard and lower.'],
 ['Running gear','Longer, correctly directed handbrakes; slimmer buffer barrels, rounded axleboxes, headstock fixings, lower V brackets and bought coupling references.']]
 p.append({'id':'brief','title':'VBB van','subtitle':'R02 · prototype detail review','cover':True,'blocks':[
 P('24 November 2026 · BR 3d Models · OO / 1:76.2','eyebrow'),
 F(fig.get('hero',assets/'awaiting_hero.png'),'<b>Figure 1.</b> R02 assembled geometry rendered from the revised exported meshes. Component colours aid inspection; this is not a numbered livery reconstruction.',74,not draft),
 P('<b>Selected subject.</b> An unnumbered production Lot 3726 VBB in through-vacuum-pipe condition, with closed doors. The governing construction standard remains BR 3D Modelling Reference Pack R01. R02 preserves the accepted R01 files as a separate revision.'),
 T(['R01 → R02','Change established by the fresh review'],changes,[24,76]),
 P('The principal published dimensions remain unchanged. This second pass found omissions and local placement errors that the first broad feature inventory missed. It re-examined the actual diagrams and three later VBA photographs of former VBBs. [S1-S5]'),
 C('Evidence boundary.','Photo-derived placement and repeated fixing patterns have stated uncertainty. Later running-gear condition and original VBB pipe routing remain qualified. The model has not been resin-sliced or physically tested.'),
 '<nav><span><a href="#geometry">02 Dimensions</a></span><span><a href="#details">03 Details</a></span><span><a href="#assembly">04 Model / assembly</a></span><span><a href="#verification">05 Verification</a></span><span><a href="#sources">06 Sources</a></span></nav>'
 ]})
 # 2: governing dimensions, semantics and independent roof comparison.
 dims=[['Headstocks / buffer faces','10,211 / 11,251','134.003 / 147.651'],['Wheelbase / roof width','6,325 / 2,692','83.005 / 35.328'],['Crown / floor above rail','3,746 / 1,194','49.160 / 15.669'],['Buffer height / spacing','1,054 / 1,714','13.832 / 22.493'],['Inside length / width','9,766 / 2,521','128.163 / 33.084'],['Each clear doorway','4,807 × 1,994','63.084 × 26.168'],['Wheel / buffer head','952 / 457','12.493 / 5.997']]
 p.append({'id':'geometry','title':'Dimensions and roof evidence','blocks':[
 P('Production sheet VB003K supplies the governing metric envelope and later block-brake / FAT 4 UIC condition. BR 1/257 corroborates body dimensions and door mechanisms; its Lot 3696 experimental disc brakes are excluded. Conversion is prototype millimetres ÷ 76.2. [S1,S2]'),
 T(['Dimension or datum','Published prototype mm','OO target mm'],dims,[40,30,30]),
 F(assets/'roof_profile_comparison.png','<b>Figure 2.</b> Independent production-drawing and rectified end-photo traces support the flatter R02 roof. Traces are aligned to their fitted centre and the published crown for shape comparison. The band is a working ±0.3 mm source estimate, not a measured manufacturing tolerance. [S2,S4]',69,True),
 P('<b>Roof decision.</b> Set the circular-arc rise to 5.40 mm and hem drop to 1.94 mm, retaining crown 49.160 mm and width 35.328 mm. The raw photographic crown closes within 0.21 mm of the published height. Projecting posts, fascia depth and endpoint choice limit the trace; the curve remains an approximation.'),
 C('Read dimension labels literally.','Inside length is not outside body length; a clear doorway is not closed-leaf width. Subtracting two clear openings from inside length does not determine the centre seal. The 0.50 mm meeting strip is retained. The closed shell interior is functional geometry and is not a scale reconstruction of the load space.'),
 P('Plain wall outer width 34.2 mm remains inferred; external fittings extend beyond it. DoorSpan uses the 128.163 mm inside-length datum as a modelling reference, qualified by the photographs. The selected bought wheel is nominal 12.5 mm. Wall thickness, relief sizes and locating clearances are manufacturing choices; neither drawing line thickness nor photographic pixels establish material gauge.','small')
 ]})
 # 3: specific visible body findings, with numerical defaults and limits.
 detailrows=[
 ['Side fixing fields','7 columns per leaf at 10/20/35/50/65/80/90%; 24 nominal vertical sites at 1.05 mm pitch.','One obscured site regularised; phase about ±0.4 mm. Top/middle/bottom rows use 1.0 mm pitch.'],
 ['Operating latches','Shaft axes 20/50/80% of left leaf. Wells 3.8 × 6.2; shaft 0.45 inside their right edge.','Well centre is 1.45 mm left of shaft. Source positions about ±1 mm; bent lever form remains simplified.'],
 ['Roof fascia','4 paired groups per end, centres ±14.9 / ±5.95 across the end; 0.85 pair spacing.','Observed spacing 0.68–0.97 mm; symmetric regularisation. Other end inferred.'],
 ['Corner fixings','6 close pairs, alternating with 5 singles, on each end corner strip.','Heights follow the visible near corner; exact face assignment and hidden repeats are inferred.'],
 ['Stops and lamp irons','Stop: 14.0–15.6 above floor. Lamp backplate: 0.8–2.5 above floor, 6.1 off centre.','Lamp lies opposite the high stop. Approximate placement ±0.4 mm; reverse end inferred.']]
 p.append({'id':'details','title':'Fixings, handles and end fittings','blocks':[
 F(assets/'door_detail_layout.svg','<b>Figure 3.</b> Reviewed closed-door layout. Red identifies the shaft and cranked latch within each well. Additional dotted columns are fixing lines, not seven new structural ribs. [S1,S3,S4]',57,True),
 T(['Feature','R02 modelling default (mm)','Evidence limit'],detailrows,[20,43,37]),
 P('R01 used only 20 isolated side heads per side and positioned the latch shaft outside its well. The new native fixing fields reproduce the observed density. To avoid fragile slivers at well edges, complete heads whose centres lie within a 0.20 mm guard of the nominal wells are omitted. The 24 vertical and 63 horizontal sites are nominal counts before suppression; 1,360 side circles remain in the native profiles. Dense horizontal rows occur only at top, middle and bottom.'),
 C('Measured layout, printable relief.','Side-head diameter 0.22 mm, end-head diameter 0.32 mm and nominal relief 0.10 mm are explicit resin-detail choices. Paint and corrosion prevent a complete surveyed count or reliable identification of every head as a rivet or bolt.'),
 P('<b>Retained after recheck:</b> seven intermediate horizontal ribs / eight courses; three operating wells on the left leaf and one outer grab on the right; plain ends without glazing, vents, corrugations or ladders. Unverified roof bow-end strips remain omitted. Roof-end fastener pairs are a separate, visible feature.'),
 P('Individual source pixels, perspective transforms, staggered corner heights, no-change findings and uncertainty are recorded in evidence/refinement_audit/BODY_DETAIL_AUDIT_R02.json and end_fasteners_measured.json. No original photograph is reproduced here.','small')
 ]})
 # 4: native use and practical assembly, with no stale R01 test claims.
 partrows=[['Visible assembly','20 resin','Body, roof, frame faces, suspension, buffers and brake fittings.'],['Functional assembly','5 FDM','Floor and four replaceable bearing blocks.'],['Separate references','2 coupons; 4 metal','Bearing/detail trials; two wire routes and two bought screw couplings.']]
 controls=d.get('control_rows',[['Native edits','Pending','R02 recompute tests await the saved master.']])
 p.append({'id':'assembly','title':'Native model and assembly','blocks':[
 F(fig.get('exploded',assets/'awaiting_exploded.png'),'<b>Figure 4.</b> R02 exploded view. Both arrangements link the same physical source definitions in VBB_R02.FCStd.',57,not draft),
 P(d.get('native_summary','The master uses native FreeCAD features, parameter expressions and App::Link arrangements. Ordinary recompute does not need the supplied construction script. New heads use editable native sketch/extrusion fields. R02 validation is pending.')),
 T(['Group','Count / process','Role'],partrows,[24,23,53]),
 T(['Control or trial','Baseline → trial','Observed result'],controls,[28,25,47]),
 P('<b>Assembly.</b> Print coupons and measure bought hardware. Fit wheelsets and bearings to the four blocks; secure each through the floor with one M1.6 screw. Bond visible underframe parts to their seats. Fit four M1.6 nuts from above into the body bosses, then retain the floor with four screws from below. Add buffers, bought couplings and formed wire pipes. Leave the roof removable for bearing-screw and nut access.'),
 C('Manufacturing starting point.','Visible parts: Form Studio 1 / Alpha Model Resin V1 / 50 µm trial. [S7] Functional parts: X1C / proposed 0.4 mm nozzle / 0.12 mm PLA trial. Installed nozzle and material are unverified. Body 0.90, radial roof 0.80, supported hem 0.25, joint clearance 0.15 per side. Measure cured coupons before committing the shell.'),
 P('Edit Parameters in a saved copy and allow recompute to finish: the two detailed body trials took 71–76 seconds here, hardware dependent. Inspect both linked arrangements, then re-export after edits. Display: 0.01% deviation / 5°. Fine mesh export: 0.005 mm absolute / 2°, Relative=False. Detailed hardware sizes, screw access and reproduction steps are in README_START_HERE.txt.','small')
 ]})
 # 5: actual verification and remaining prototype/physical limits.
 valrows=[[r[0],Status(r[1]),r[2]] for r in validation] or [['R02 saved model and exports',Status('PENDING'),'Rebuild and independent verification are not yet complete.']]
 p.append({'id':'verification','title':'Verification and open checks','blocks':[
 P(d.get('validation_intro','The source review is complete. R02 native, export and representative edit checks remain pending; R01 passes are not transferred to this revision.')),
 T(['Check','Status','Evidence or scope'],valrows,[28,17,55]),
 F(assets/'handbrake_guide.png','<b>Figure 5.</b> The 42 mm pivot-to-grip lever follows 200260: local pivot +16, guide +52, grip +58 mm. Vans 200280 and 200292 show an inboard guide; its cause remains unresolved. The reverse-side control is a declared inference. [S3-S5]',66,True),
 C('Remaining prototype uncertainty.','Both sides and ends of one original-period VBB are unavailable. Later VBA brake details and low V brackets are carried into the selected model with that qualification; original pipe routing, hose handedness, exact spring leaf count and obscured fastener sites remain inferred.',True),
 P('<b>First-print checks.</b> Review every resin layer and support/island arrangement in PreForm, then print, wash, cure and measure the detail/joint coupon. Confirm bearing and fastener fits, roof seating, screw lengths and axle freedom with bought hardware. Check coupling height, buffer clearance and running through the layout’s tightest curve before final assembly.'),
 P(d.get('evidence_note','The detailed R02 records will accompany the final files. No physical fit or running result is implied by a CAD or mesh pass.'),'small')
 ]})
 # 6: primary source trail and document control.
 refs=[
 ('S1','BR diagram 1/257, 45 ton GLW covered goods van','http://www.barrowmoremrg.co.uk/BRBDocuments/BRFreight1Issue.pdf','PDF page 220. Experimental Lot 3696 / 200240–249. Body labels and shaft/well relation; disc-brake detail excluded.'),
 ('S2','BR VB003K, issue 1, ex 1/257','http://www.barrowmoremrg.co.uk/BRBDocuments/Book320part4Issue.pdf','PDF page 39. Production Lot 3726 in later VBA condition. Metric envelope, production roof graphic and block-brake / FAT 4 UIC evidence.'),
 ('S3','200260 at Westbury, 30 October 2006','https://ukrailwaypics.smugmug.com/UKRailRollingstock/V-Tops-codes/VBA-vans/i-chwkp8c/A','Martyn Read archive. Near-broadside body, latch and handbrake comparison; later VBA condition.'),
 ('S4','VBA 200280, Tom Smith photograph','https://ukrailwaypics.smugmug.com/UKRailRollingstock/V-Tops-codes/VBA-vans/i-hBWLRPJ/A','Date not supplied. Clearest available fastener/end view; independently rectified end and side planes. Host credits Tom Smith and records permission for its publication.'),
 ('S5','200292 at Bescot, 22 February 2004','https://ukrailwaypics.smugmug.com/UKRailRollingstock/V-Tops-codes/VBA-vans/i-JtTbwP4/A','Martyn Read archive. Corroborating door arrangement and visible handbrake variant.'),
 ('S6','LTSV Rail Data: VBB and van-family profile','https://www.ltsv.com/rd/profile_detail.php?id=27','Through-vacuum-pipe history and recoding to VBA. Supporting design record: https://www.ltsv.com/rd/design_detail.php?id=DBWN-VB003K.'),
 ('S7','Formlabs: Form Studio 1 and material selection','https://formlabs.com/blog/announcing-form-studio-1/','See also '+L('https://formlabs.com/support/Choosing-the-Right-Material/','material guidance')+'. Model Resin / 50 µm remains a trial brief. Published build volume: 200 × 125 × 235 mm.'),
 ('S8','Paul Bartlett: BR COV AB collection','https://paulbartlett.zenfolio.com/brvaa','Requested collection. Indexed text was accessible; photographs were blocked by Cloudflare and were not inspected.'),
 ('S9','BR 3D Modelling Reference Pack R01','', '22 November 2026. Native construction, meaningful recompute controls, connected views and separately evidenced geometry/export/slicing/physical checks.'),
 ('S10','British Rail Double Arrow vector','https://commons.wikimedia.org/wiki/File:British_Rail_-_black_logo.svg','Tobyclifton redraw from the identity manual; Commons lists expired Crown copyright/public domain. Proportions retained, colour adapted.')]
 p.append({'id':'sources','title':'Sources and document control','blocks':[
 ''.join(P('<b>['+a+'] '+(L(c,b) if c else b)+'.</b> '+e,'reference') for a,b,c,e in refs),
 H('Document production record'),
 P('R02 reports the fresh prototype review and its consequential changes. R01 remains separately preserved. The native FCStd is the editable geometric authority; STEP is exchange geometry and STL/3MF are manufacturing representations. The full audits retain coordinates and qualifications that this short guide summarises.'),
 P('The Corporate Modern Image layout uses embedded Nimbus Sans Regular and Bold; Rail Alphabet was unavailable. Working colours: blue #004B73, red #D8412F and grey #EBEEEF, not paint specifications. This independent modelling study does not imply official British Rail endorsement.'),
 P('Editable, self-contained HTML produces the matching PDF. Text, tables, links, fonts and all six rendered pages are checked. Figures are our analytical illustrations and CAD renders; no source photographs are redistributed.','small'),
 P('Report revision R02 · 24 November 2026 · '+d.get('document_status','Internal draft awaiting final R02 model evidence.'),'small')
 ]})
 return p

def main():
 a=argparse.ArgumentParser();a.add_argument('--inputs',default=str(ROOT/'guide_inputs.json'));a.add_argument('--draft',action='store_true');a.add_argument('--no-pdf',action='store_true');o=a.parse_args()
 d=json.loads(Path(o.inputs).read_text())
 if not o.draft:
  for name,expected in d.get('evidence_fingerprints',{}).items():
   if sha(ROOT.parent/name)!=expected:raise RuntimeError('Evidence changed: '+name)
 ps=pages(d,o.draft)
 logo=(ROOT/'assets/BR_Double_Arrow.svg').read_text().split('?>')[-1]
 css=f'''@page{{size:A4;margin:0}}*{{box-sizing:border-box}}html{{background:#dfe3e6}}body{{margin:0;font-family:"Nimbus Sans",Helvetica,Arial,sans-serif;color:{INK};font-size:10.1pt;line-height:1.23}}.sheet{{width:210mm;height:297mm;position:relative;background:white;margin:7mm auto;padding:13mm 19mm 21mm;break-after:page;overflow:hidden}}.sheet:last-child{{break-after:auto}}header{{display:flex;justify-content:space-between;border-bottom:1.1mm solid {BLUE};padding-bottom:2.7mm;font-size:8pt;margin-bottom:5mm}}h1{{font-size:20pt;line-height:1.08;color:{BLUE};margin:0 0 4mm}}.cover h1{{font-size:32pt;margin-right:30mm;margin-bottom:1.5mm}}.subtitle{{font-size:14pt;color:{INK};margin-bottom:2mm}}.symbol{{position:absolute;right:19mm;top:30mm;width:25mm}}.symbol svg{{width:100%;height:auto}}h2{{font-size:12.6pt;line-height:1.18;color:{BLUE};margin:3mm 0 1.5mm}}p{{margin:0 0 2mm}}.small{{font-size:8.6pt;line-height:1.23}}.eyebrow{{font-size:9pt;color:{MID};margin-bottom:2mm}}table{{width:100%;border-collapse:collapse;font-size:9.1pt;line-height:1.2;margin:0 0 2.6mm;table-layout:fixed}}th,td{{vertical-align:top;padding:1.4mm 1.5mm;border-bottom:.25pt solid #d3d8da;overflow-wrap:anywhere}}th{{background:{BLUE};color:white;text-align:left;font-weight:bold}}tr:nth-child(even){{background:{GREY}}}tr{{break-inside:avoid}}figure{{margin:0 0 2.5mm}}.picture{{display:flex;align-items:center;justify-content:center}}.picture img{{max-width:100%;max-height:100%;width:auto;height:auto;object-fit:contain}}figcaption{{font-size:8.5pt;line-height:1.2;color:{MID};margin-top:1mm}}.columns{{display:flex;gap:4%;align-items:flex-start}}.columns>div{{min-width:0}}aside{{font-size:9.1pt;line-height:1.22;background:{GREY};border-left:2pt solid {BLUE};padding:2.4mm 3mm;margin:1mm 0 2.5mm}}aside.open{{border-color:{RED}}}footer{{position:absolute;left:19mm;right:19mm;bottom:10mm;border-top:.4pt solid {BLUE};padding-top:2mm;font-size:7.6pt;color:{MID};display:flex;justify-content:space-between}}a{{color:{BLUE};text-decoration:none}}nav{{display:flex;justify-content:space-between;font-size:8.5pt;border-top:.4pt solid #ccc;padding-top:2mm}}ol{{padding-left:4.5mm;margin:1mm 0 2.5mm}}li{{margin-bottom:1.6mm}}.status{{font-weight:bold;font-size:8.5pt;color:{BLUE}}}.not-run,.fail{{color:{RED}}}.reference{{font-size:9pt;line-height:1.22;margin-bottom:2.7mm}}.placeholder{{display:flex;align-items:center;justify-content:center;background:{GREY};color:{RED};font-weight:bold}}.draft{{position:absolute;right:19mm;top:21mm;font-size:8pt;color:{RED};font-weight:bold}}@media print{{html{{background:white}}.sheet{{margin:0}}}}'''
 out=['<!doctype html><html lang="en-GB"><head><meta charset="utf-8"><meta name="author" content="BR 3d Models"><title>VBB R02 engineering and assembly guide</title><style>'+css+'</style></head><body>']
 for i,p in enumerate(ps,1):
  out.append(f'<section id="{p["id"]}" class="sheet {"cover" if p.get("cover") else ""}"><header><span>BR 3d Models / VBB van</span><span>Engineering study · R02</span></header>')
  if o.draft:out.append('<div class="draft">INTERNAL DRAFT - awaiting final evidence</div>')
  if p.get('cover'):out.append('<div class="symbol">'+logo+'</div>')
  out.append('<h1>'+p['title']+'</h1>')
  if p.get('subtitle'):out.append('<p class="subtitle">'+p['subtitle']+'</p>')
  out+=p['blocks'];out.append(f'<footer><span>VBB R02 · 24 November 2026</span><span>{i:02d} /06</span></footer></section>')
 out.append('</body></html>')
 stem='VBB_R02_Engineering_Guide'+('_DRAFT' if o.draft else '')
 html=ROOT/(stem+'.html');html.write_text('\n'.join(out))
 content='\n'.join(p['title']+'\n'+'\n'.join(p['blocks']) for p in ps)
 audit={'draft':o.draft,'html_sha256':sha(html),'expected_pages':6,'figures':5,'tables':6,'font_families':['Nimbus Sans Regular','Nimbus Sans Bold'],'font_substitution':'Rail Alphabet unavailable; declared Nimbus Sans fallback.','identity_mode':'British Rail Corporate Modern Image','working_colours':{'blue':BLUE,'red':RED,'grey':GREY},'change_log':['R02: fresh prototype review, production roof comparison, dense fixing fields, handed latch corrections and revised running-gear detail; R01 preserved.'],'content_integrity':'Single HTML source exported directly to PDF; no rewriting stage.','source_assets':['BR Double Arrow vector, Tobyclifton / Wikimedia Commons','Own production roof comparison, reviewed door layout and handbrake comparison','Final model renders'], 'source_photographs_included':False}
 audit['evidence_fingerprints']=d.get('evidence_fingerprints',{})
 audit['figure_fingerprints']={name:sha(ROOT/path if not Path(path).is_absolute() else path) for name,path in d.get('figures',{}).items() if (ROOT/path if not Path(path).is_absolute() else Path(path)).exists()}
 (ROOT/'guide_content.json').write_text(json.dumps(ps,indent=2))
 if not o.no_pdf:
  from weasyprint import HTML
  pdf=ROOT/(stem+'.pdf');HTML(filename=str(html)).write_pdf(str(pdf))
  import fitz
  doc=fitz.open(pdf);texts=[p.get_text() for p in doc];audit['page_count']=len(doc);audit['pdf_sha256']=sha(pdf)
  blocks=[]
  for p in ps:
   for b in p['blocks']:
    # text in images is excluded; captions and body content are checked.
    clean=re.sub(r'<img[^>]*>','',b);clean=re.sub(r'<div class="picture".*?</div>','',clean,flags=re.S)
    for frag in re.findall(r'<(?:p|li|td|th|figcaption|aside)[^>]*>(.*?)</(?:p|li|td|th|figcaption|aside)>',clean,re.S):
     if plain(frag).strip():blocks.append(plain(frag).strip())
  alltext=norm(''.join(texts));missing=[s for s in blocks if norm(s) not in alltext]
  audit['missing_text_blocks']=missing;audit['content_check_pass']=len(doc)==6 and not missing
  audit['hyperlinks']=sum(len(p.get_links()) for p in doc)
  audit['internal_contents_links']=sum(link['kind'] in (1,4) for p in doc for link in p.get_links())
  audit['bookmarks']=doc.get_toc()
  audit['contents_destinations_valid']=[x.get('page') for x in doc[0].get_links() if x['kind'] in (1,4)]==[1,2,3,4,5]
  font_xrefs=sorted({x[0] for p in doc for x in p.get_fonts()})
  audit['pdf_fonts']=[{'name':doc.extract_font(x)[0],'embedded_bytes':len(doc.extract_font(x)[3])} for x in font_xrefs]
  audit['fonts_embedded']=all(x['embedded_bytes']>0 for x in audit['pdf_fonts'])
  audit['pages_text_words']=[len(t.split()) for t in texts]
  if len(doc)!=6:raise RuntimeError('Unexpected PDF page count '+str(len(doc)))
  if missing:print('MISSING TEXT BLOCKS:',json.dumps(missing,indent=2))
 (ROOT/'guide_document_audit.json').write_text(json.dumps(audit,indent=2));print(json.dumps(audit,indent=2))
if __name__=='__main__':main()
