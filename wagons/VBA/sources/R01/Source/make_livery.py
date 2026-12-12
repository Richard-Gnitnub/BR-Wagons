#!/usr/bin/env python3
"""Regenerate the VBA R01 observed-side 1:1 vector artwork and placement PDF.

Run with the project Python: python3 source/make_livery.py
Requires fontTools and WeasyPrint. Nimbus Sans fonts are discovered through
fontconfig (fc-match); no font file or prototype photograph is redistributed.
All lettering in the delivered SVG is converted to vector outlines.
"""
from pathlib import Path
import json, subprocess, hashlib, html
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.boundsPen import BoundsPen
from weasyprint import HTML

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'livery';OUT.mkdir(parents=True,exist_ok=True)
SPAN=9766/76.2;HEIGHT=1994/76.2;FLOOR=1194/76.2
ARROW=[(203.1,289.5),(203.1,306.04),(154.68,306.04),(107.44,329.66),
(203.11,329.66),(203.11,346.2),(107.44,346.2),(170.04,372.18),
(127.52,372.18),(72.01,346.2),(23.59,346.2),(23.59,329.66),
(72.01,329.66),(119.25,306.04),(23.58,306.04),(23.58,289.5),
(119.25,289.5),(56.65,263.52),(99.17,263.52),(154.68,289.5)]
FONT_RECORD=[]
def glyphs(text,x,top,width,height,bold=False):
    family='Nimbus Sans:style='+('Bold' if bold else 'Regular')
    fp=subprocess.check_output(['fc-match','-f','%{file}',family],text=True).strip()
    if not fp or not Path(fp).exists() or not Path(fp).name.startswith('NimbusSans-'):raise RuntimeError('Nimbus Sans font unavailable; install it before regeneration')
    f=TTFont(fp);gs=f.getGlyphSet();cmap=f.getBestCmap();pen=SVGPathPen(gs);bp=BoundsPen(gs);advance=0
    for ch in text:
        gn=cmap[ord(ch)];g=gs[gn]
        g.draw(TransformPen(pen,(1,0,0,1,advance,0)))
        g.draw(TransformPen(bp,(1,0,0,1,advance,0)))
        advance+=g.width
    x0,y0,x1,y1=bp.bounds;sx=width/(x1-x0);sy=height/(y1-y0)
    # Font units have Y upwards, SVG has Y downwards.
    tr=f'matrix({sx:.9f},0,0,{-sy:.9f},{x-x0*sx:.9f},{HEIGHT-top+y1*sy:.9f})'
    FONT_RECORD.append({'text':text,'font_requested':family,'font_file_basename':Path(fp).name,
                        'font_sha256':hashlib.sha256(Path(fp).read_bytes()).hexdigest(),
                        'x_mm':x,'top_z_abovefloor_mm':top,'width_mm':width,'height_mm':height,
                        'typography_status':'Nimbus Sans approximation; exact Rail Alphabet not established'})
    return f'<path aria-label="{html.escape(text)}" d="{pen.getCommands()}" transform="{tr}" fill="#fff"/>'

arrowpoints=' '.join(f'{.8+(x-23.58)/179.53*9.2:.7f},{HEIGHT-25.92+(y-263.52)/108.66*(9.2*108.66/179.53):.7f}' for x,y in ARROW)
parts=[f'<g id="br-double-arrow"><polygon points="{arrowpoints}" fill="#fff"/></g>',
 f'<g id="railfreight-wordmark"><rect x="13.35" y="{HEIGHT-25.33:.8f}" width="16.95" height="5.35" fill="none" stroke="#fff" stroke-width="0.16"/>'+glyphs('Railfreight',14.10,24.40,15.45,3.25,True)+'</g>',
 f'<g id="number-panel"><rect x="13.49" y="{HEIGHT-9.05:.8f}" width="7.88" height="5.03" fill="none" stroke="#fff" stroke-width="0.11"/>'+glyphs('VBA',13.95,8.62,4.35,1.45)+glyphs('200586',13.95,5.95,7.05,1.38)+f'<line x1="13.49" y1="{HEIGHT-6.65:.8f}" x2="21.37" y2="{HEIGHT-6.65:.8f}" stroke="#fff" stroke-width="0.10"/></g>']
art='\n'.join(parts)
meta={'title':'VBA R01 observed-side white transfer artwork','wagon':'200586','condition':'Stewarts Lane Depot, 10 April 1988',
      'date_discrepancy':'Newer LTSV photo 24 gives 10 April 1988; original family article gives 12 April 1988.',
      'source':'https://www.ltsv.com/rd/photo_view.php?id=24','scale':76.2,
      'dimensions_mm':[SPAN,HEIGHT],'coordinate_origin':'Left edge of calibrated doorway plane; SVG Y downward from doorway top.',
      'warning':'Observed side only. White vector paths on transparent canvas. Not tested as a printed transfer. No unreadable weights/stencils supplied.'}
svg=f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="{SPAN:.8f}mm" height="{HEIGHT:.8f}mm" viewBox="0 0 {SPAN:.8f} {HEIGHT:.8f}">
<title>VBA 200586 observed-side livery artwork — OO 1:76.2</title>
<desc>White vector outlines on transparent background. Print at 100 percent, not fit-to-page. Canvas equals calibrated 9,766 × 1,994 mm prototype doorway run. Lettering positions inferred from Thomas Young's photograph, LTSV photo 24. Actual paint shades, opposite-side lettering and small unreadable stencils remain unverified.</desc>
<metadata>{html.escape(json.dumps(meta))}</metadata>
{art}
</svg>'''
(OUT/'VBA_R01_Observed_Side.svg').write_text(svg)
# The proof contains no source photography. Guide lines are not transfer artwork.
def guide_svg():
    ribs=''.join(f'<line x1="0" y1="{HEIGHT-z:.7f}" x2="{SPAN:.7f}" y2="{HEIGHT-z:.7f}" stroke="#5b655f" stroke-width="0.10"/>' for z in [23.27,19.97,16.66,13.51,10.35,7.19,4.02])
    handles=''.join(f'<rect x="{x-1.775:.7f}" y="{HEIGHT-12.9:.7f}" width="3.55" height="5.6" fill="none" stroke="#36413e" stroke-width="0.14"/>' for x in [11.12,30.51,49.59])
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {SPAN} {HEIGHT}" width="{SPAN}mm" height="{HEIGHT}mm"><rect width="{SPAN}" height="{HEIGHT}" fill="#8c948a"/><rect width="{SPAN}" height="{HEIGHT-19.97}" fill="#ad4a3b"/>{ribs}<line x1="{SPAN/2}" y1="0" x2="{SPAN/2}" y2="{HEIGHT}" stroke="#36413e" stroke-width=".18"/>{handles}{art}</svg>'
proof=guide_svg();(OUT/'VBA_R01_Placement_Proof.svg').write_text(proof)
record={
 'project':'VBA R01','prototype':'VBA 200586','nominal_date':'1988-04-10','location':'Stewarts Lane Depot',
 'photographer':'Thomas Young','date_discrepancy':meta['date_discrepancy'],
 'scale':76.2,'observed_side':'Side L; observer-facing side in selected photograph. Lettering supplied for this side only.',
 'artwork_file':'VBA_R01_Observed_Side.svg','artwork_canvas_mm':{'width':SPAN,'height':HEIGHT},
 'units':'millimetres','svg_path_fill':'white','svg_background':'transparent','text_as_outlines':True,
 'datum':{'x':'from left edge of calibrated door run','z':'above floor','native_x':'x minus 64.081365','native_z':'z plus 15.669291'},
 'paint':{'redgrey_boundary_z_abovefloor_mm':19.97,'redgrey_boundary_z_ARL_mm':FLOOR+19.97,
          'proof_red':'#ad4a3b','proof_grey':'#8c948a','colour_status':'visual working approximations; scheme observed, paint shade not calibrated'},
 'eaves_paint':{'observation':'Continuous warm red/orange separation between dark roof and dark upper door runner in LTSV photo 24','colour':'Body red is an inference; scan exposure does not establish an exact shade','nominal_visible_depth_mm':0.9,'estimated_uncertainty_mm':0.4,'render_z_ARL_mm':[42.46010498687664,43.36010498687664],'location':'Upper portion of existing vertical eaves hem, immediately above dark runner; broad curved roof remains dark','reverse_eaves':'Inferred continuation; not independently photographed','native_viewport':'Schematic solid dark roof colour; full paint treatment appears in external renders only','physical_painting':'NOT RUN'},
 'markings':[
 {'item':'BR double arrow','x_mm':.8,'top_z_mm':25.92,'width_mm':9.2,'height_mm':9.2*108.66/179.53,'ratio':179.53/108.66,'source':'Preserved VBB R02 polygon derived from Wikimedia BR black logo; target position from photo trace'},
 {'item':'Railfreight border','x_mm':13.35,'top_z_mm':25.33,'width_mm':16.95,'height_mm':5.35,'stroke_mm':.16},
 {'item':'Railfreight wording','x_mm':14.10,'top_z_mm':24.40,'width_mm':15.45,'height_mm':3.25},
 {'item':'VBA 200586 number-panel border','x_mm':13.49,'top_z_mm':9.05,'width_mm':7.88,'height_mm':5.03,'stroke_mm':.11},
 {'item':'VBA','x_mm':13.95,'top_z_mm':8.62,'width_mm':4.35,'height_mm':1.45},
 {'item':'200586','x_mm':13.95,'top_z_mm':5.95,'width_mm':7.05,'height_mm':1.38}],
 'fonts':FONT_RECORD,
 'uncertainty_mm':{'logo_x':1,'logo_z':.6,'number_panel_x':.8,'number_panel_z':.6,'colour_boundary_z':.6},
 'deliberate_adjustments':['0.16 mm wordmark border and 0.11 mm number-panel border are practical artwork selections within scan precision.','Nimbus Sans substitutes for unverified prototype lettering. No exact Rail Alphabet claim.','Illegible small weight, maintenance and right-hand data-panel lettering omitted.','Only observed-side artwork generated; reverse lettering not mirrored as fact.'],
 'speedlink_lettering':'None; photograph supports Railfreight branding, not literal Speedlink wording.',
 'sources':[{'title':'LTSV photo 24, exact wagon and dated appearance','url':'https://www.ltsv.com/rd/photo_view.php?id=24'},
 {'title':'Larger labelled primary photo','url':'https://www.ltsv.com/rd/photos_large/0/24L.jpg'},
 {'title':'Original caption giving 12 April 1988','url':'https://www.ltsv.com/w_profile_027.php'},
 {'title':'Original BR VB003F diagram, PDF page 36; tracing calibration','url':'http://www.barrowmoremrg.co.uk/BRBDocuments/Book320part4Issue.pdf'},
 {'title':'Proportional BR symbol provenance, preserved through VBB R02','url':'https://commons.wikimedia.org/wiki/File:British_Rail_-_black_logo.svg'}],
 'verification':{'svg_units_dimensions':'Checked by generator assertions','fonts':'All actual lettering outlined; no external font dependency in SVG','PDF_render':'See livery_verification.json for the inspected delivery hashes; rerender and reinspect after regeneration','decal_print':'NOT RUN','white_ink_coverage':'NOT RUN','physical_fit_and_application':'NOT RUN'},
 'rights':'Source photographs not redistributed. Fonts converted to document outlines; font files not bundled.'}
(OUT/'livery_record.json').write_text(json.dumps(record,indent=2))
rows=[['BR double arrow','0.80','25.92','9.20 ×5.57'],['Railfreight border','13.35','25.33','16.95 ×5.35'],['Railfreight wording','14.10','24.40','15.45 ×3.25'],['Number-panel border','13.49','9.05','7.88 ×5.03'],['VBA','13.95','8.62','4.35 ×1.45'],['200586','13.95','5.95','7.05 ×1.38']]
tr=''.join('<tr>'+''.join('<td>'+v+'</td>' for v in r)+'</tr>' for r in rows)
css='''@page{size:A4;margin:17mm 16mm 17mm;@bottom-left{content:"BR 3D Models  /  VBA R01";font:8pt "Nimbus Sans";color:#52616b;}@bottom-right{content:counter(page)" / 2";font:8pt "Nimbus Sans";color:#52616b;}}
body{font:10pt/1.34 "Nimbus Sans",sans-serif;color:#263438;margin:0}h1{font-size:25pt;line-height:1.04;color:#003b5c;margin:2mm 0 5mm}h2{font-size:14pt;color:#003b5c;margin:6mm 0 2mm}p{margin:2.8mm 0}section{break-after:page}section:last-child{break-after:auto}.kicker{font-size:9pt;letter-spacing:1.4px;font-weight:bold;color:#ad4a3b}.sub{font-size:12pt;line-height:1.3}.note{padding:3mm;background:#e9eeef;border-left:1mm solid #003b5c;margin:4mm 0}.small{font-size:8.4pt;line-height:1.32}.proofwide{width:178mm;margin:5mm 0 1mm}.proofwide svg{width:178mm;height:auto}.actual{width:128.16273mm;margin:5mm auto 2mm}.actual svg{width:128.16273mm;height:26.16798mm}table{border-collapse:collapse;width:100%;font-size:9pt;margin:4mm 0}th{background:#003b5c;color:white;text-align:left;padding:2mm}td{padding:2.1mm;border-bottom:.2mm solid #c9d0d2}tr:nth-child(even)td{background:#f0f3f3}a{color:#003b5c;text-decoration:none}.source{font-size:8.5pt;margin:3mm 0}.ruler{width:50mm;height:3mm;border:0 solid #263438;border-top-width:.3mm;border-left-width:.3mm;border-right-width:.3mm;margin:6mm auto 0}.rulerlabel{text-align:center;font-size:8pt;margin-top:1mm}ul{padding-left:5mm;margin:3mm 0}li{margin-bottom:2mm}'''
page1=f'''<section><div class="kicker">VBA 200586 / OO 1:76.2 / OBSERVED SIDE</div><h1>Railfreight livery<br>and placement</h1><p class="sub">Stewarts Lane Depot, 10 April 1988<br>Thomas Young photograph, LTSV photo 24</p><div class="note"><b>Date record.</b> The newer dedicated photo record and labelled image give 10 April 1988. The original family article gives 12 April 1988. This project follows the newer record and retains the discrepancy.</div><div class="proofwide">{proof}</div><p class="small">Placement proof enlarged to 178mm across the calibrated door run. Colours are working approximations. Ribs and handle outlines provide alignment references; they do not appear in the transfer artwork.</p><h2>Model placement coordinates</h2><p>Measure X from the left edge of the calibrated doorway run, and Z upwards from the floor. Positions refer to the photographed side. The native model uses X = table X −64.081mm and Z = table Z +15.669mm.</p><table><thead><tr><th>Marking</th><th>Left X / mm</th><th>Top Z / mm</th><th>Width × height / mm</th></tr></thead><tbody>{tr}</tbody></table><p><b>Paint boundary:</b> the red upper band meets grey approximately 19.97mm above the floor, or 35.64mm above rail. The selected photograph supports red on the visible end and a dark roof/underframe.</p><p class="small"><b>Eaves painting:</b> pick out the narrow lip immediately above the dark upper door runner in body red, nominally 0.9 mm deep (estimated uncertainty ±0.4 mm). The photograph shows a warm red/orange separation; body-red paint and exact depth remain inferences. Keep the broad curved roof and lower runner dark. The opposite eaves is an inferred continuation. Native FreeCAD views use schematic solid roof colouring; external renders show this paint treatment.</p><p class="small">Positions come from a manual four-point photographic trace calibrated to 9,766×1,994mm. Estimated uncertainty: logos ±1.0mm longitudinally and ±0.6mm vertically; number panel ±0.8mm and ±0.6mm. These are image-based estimates, not original lettering dimensions.</p></section>'''
page2=f'''<section><div class="kicker">VBA R01 / ARTWORK AND APPLICATION</div><h1>One-to-one proof</h1><p>The coloured proof below uses the SVG's exact physical dimensions:<br><b>{SPAN:.5f}×{HEIGHT:.5f}mm</b>. Print this PDF at 100% and check the ruler before using it as an alignment guide.</p><div class="actual">{proof}</div><div class="ruler"></div><div class="rulerlabel">50mm check at 100% print size</div><h2>What the SVG contains</h2><p><b>VBA_R01_Observed_Side.svg</b> contains white vector outlines on a transparent canvas: the proportional BR double arrow, boxed Railfreight wordmark, and the legible VBA/200586 number panel. Fonts have been outlined. The coloured placement proof is a separate file.</p><ul><li>The arrow retains the donor symbol's 179.53:108.66 aspect ratio. Its 9.2mm width sets its 5.57mm height.</li><li>Nimbus Sans is a practical lettering substitute. The exact period lettering font and paint specification have not been established.</li><li>Unclear weight, maintenance and right-hand data-panel lettering is omitted. No literal Speedlink wording is supplied.</li><li>Only observed-side lettering is included. The opposite side's detailed marking arrangement remains open.</li></ul><div class="note"><b>Manufacture status: NOT RUN.</b> White-ink transfer printing, opacity, carrier-film handling, adhesion, cured paint compatibility and final placement have not been tested. Ordinary colour printers generally do not print white ink; select a suitable transfer process before the trial.</div><h2>Sources and trace record</h2><p class="source"><b>Primary appearance:</b> <a href="https://www.ltsv.com/rd/photo_view.php?id=24">LTSV photo 24 — VBA-F 200586, Thomas Young</a>. The larger labelled image gives 10 April 1988 and VB003F. <a href="https://www.ltsv.com/w_profile_027.php">Original family article</a> retains the 12 April caption.</p><p class="source"><b>Calibration:</b> original BR VB003F issue 3, ex diagram 1/286, <a href="http://www.barrowmoremrg.co.uk/BRBDocuments/Book320part4Issue.pdf">Book 320 part 4, PDF page 36</a>. Quantitative landmarks and uncertainties are retained in records/photo_trace_200586.json.</p><p class="source"><b>BR symbol:</b> proportional geometry carried forward from VBB R02; <a href="https://commons.wikimedia.org/wiki/File:British_Rail_-_black_logo.svg">Wikimedia Commons source</a>. No source photograph or font file is redistributed.</p><p class="small">Regenerate with <b>python3 source/make_livery.py</b>. The generator requires fontTools, WeasyPrint and locally installed Nimbus Sans fonts. Read livery_record.json for exact artwork coordinates and qualification.</p></section>'''
# Improve readability of the compact source literal without altering units.
htmltext=f'<!doctype html><html><head><meta charset="utf-8"><title>VBA R01 Livery Placement</title><style>{css}</style></head><body>{page1}{page2}</body></html>'
# Format unit symbols in text nodes; preserve SVG attributes and CSS units.
import re
chunks=re.split(r'(<[^>]+>)',htmltext)
for i in range(0,len(chunks),2):
    chunks[i]=re.sub(r'(?<=\d)mm\b',' mm',chunks[i])
    chunks[i]=chunks[i].replace('×',' × ')
htmltext=''.join(chunks)
htmltext=re.sub(r'<style>.*?</style>',lambda m:'<style>'+css+'</style>',htmltext,flags=re.S)
(OUT/'VBA_R01_Livery_Placement.html').write_text(htmltext)
HTML(string=htmltext,base_url=str(OUT)).write_pdf(str(OUT/'VBA_R01_Livery_Placement.pdf'))
assert 128<SPAN<129 and 26<HEIGHT<27
assert abs(9.2/(9.2*108.66/179.53)-179.53/108.66)<1e-12
print(json.dumps({'svg':'VBA_R01_Observed_Side.svg','pdf':'VBA_R01_Livery_Placement.pdf','canvas_mm':[SPAN,HEIGHT],'fonts_outlined':len(FONT_RECORD)},indent=2))
