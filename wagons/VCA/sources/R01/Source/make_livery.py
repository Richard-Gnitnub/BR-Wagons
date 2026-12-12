"""Create the VCA 200480 finishing study at one SVG unit per model millimetre.

No FreeCAD dependency. Run with Python 3. This is a placement study, not final
transfer artwork. Text uses an approximate sans face; unreadable small text is
left open. The BR double-arrow path carries over from the existing VBB R02
asset as a graphic only. It is not evidence for another wagon's paint scheme.
"""
from pathlib import Path
from html import escape
import json
import math

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'livery'
OUT.mkdir(parents=True, exist_ok=True)
REC = ROOT / 'records'
REC.mkdir(parents=True, exist_ok=True)
SCALE = 76.2
LENGTH = 10211 / SCALE
PANEL_HEIGHT = 1994 / SCALE
FLOOR = 1194 / SCALE
CROWN = 3746 / SCALE
BAND_Z = 34.8
BAND_HEIGHT = PANEL_HEIGHT - (BAND_Z - FLOOR)
OPENING = 4876 / SCALE
DOOR_SPAN = OPENING + 1.3
WELL_BOTTOM = 6.1
WIDTH = 2692 / SCALE
RISE = 5.59
RADIUS = (WIDTH*WIDTH/4 + RISE*RISE)/(2*RISE)
BADGE = dict(x_mm=0.95, y_from_panel_top_mm=0.7, width_mm=30.0, height_mm=5.8)

record = {
  'revision': 'VCA R01', 'research_date': '2026-11-25',
  'selected_identity': 'Production VCA geometry; surviving ADC 200480 used as a photographic reference',
  'selected_condition': 'Surviving weathered Railfreight red/grey finish on a departmental/preserved wagon at NRM York; not a verified revenue-service condition',
  'photograph_date': '2010-09-15', 'photograph_time_local': '13:55:00',
  'revenue_service_date': {'status':'OPEN', 'note':'No earlier dated revenue-service red/grey photograph recovered. Do not assign an invented 1980s date.'},
  'literal_speedlink_branding': {'status':'NOT SUBSTANTIATED', 'note':'Examined actual VCA photographs show BR double-arrow and Railfreight. Speedlink traffic use does not establish the wordmark.'},
  'original_diagram_priority': 'VC010D, original BR Book 320 sheet, part lot 3832; its own historical diagram annotation takes priority over supporting website captions.',
  'sources': [
    {'id':'P-L02','author':'Hugh Llewelyn','title':'VCA No.200480',
     'url':'https://www.flickr.com/photos/camperdown/32549294347/',
     'image_url':'https://live.staticflickr.com/7886/32549294347_93036efd7e_h.jpg',
     'original_image_url':'https://live.staticflickr.com/7886/32549294347_ce431620d0_o.jpg',
     'licence_page':'https://commons.wikimedia.org/wiki/File:VCA_No.200480.jpg',
     'licence':'CC BY-SA 2.0','licence_url':'https://creativecommons.org/licenses/by-sa/2.0/',
     'direct_coverage':'One side, oblique right-hand end, edge/partial roof and visible running gear.',
     'caption_corrections':'Caption says No.200180 and later VDA; these are not adopted. Visible wagon number is 200480 with a faded ADC prefix. Caption 1/272 is superseded by original BR sheet.',
     'departmental_qualification':'Full-resolution crop supports reading ADC before 200480. The 2010 condition is not presented as revenue service. Departmental alterations have not been proved absent.'},
    {'id':'P-L01','author':'Paul Bartlett','url':'https://paulbartlett.zenfolio.com/vca/h3acdb62b',
     'date':'1980-04-11','location':'Warrington','identity':'VCA 200359',
     'role':'Same-design first-batch comparator in original brown; not livery evidence for 200480.'},
    {'id':'S-NGS','url':'https://files.ekmcdn.com/dec4p0d/resources/other/kit-75-br-vca-van.pdf',
     'role':'Supporting modelling reference for colour names and broad marking arrangement; not dimensional authority.'}
  ],
  'marking_evidence': [
    {'mark':'BR double-arrow and Railfreight','status':'DIRECT PHOTO','position':'Top left fixed panel of photographed side','oo_estimate':BADGE,
     'uncertainty_mm':0.6,'font_status':'Nimbus Sans/Arial approximation; exact Rail Alphabet outlines not established for production transfers.'},
    {'mark':'TOPS code area','status':'PARTLY LEGIBLE; VC visible, full current code unresolved','position':'Between the two left-door operating wells, lower half','letter_cap_height_mm_estimate':1.3,'sheet_action':'Number and TOPS box left blank for a confirmed revenue-service scheme.'},
    {'mark':'ADC 200480','status':'DIRECT PHOTO, WORN','position':'Below left-door data area','letter_cap_height_mm_estimate':1.3,'sheet_action':'Not silently reduced to 200480. No number printed on production reconstruction.'},
    {'mark':'Tiny load, tare, maintenance and warning text','status':'UNRESOLVED','action':'Not invented on sheet; leave final transfer selection open.'},
    {'mark':'Reverse side markings','status':'INFERRED','action':'Rotated same-layout illustration only; no direct opposing-side photograph.'},
    {'mark':'Opposite end colour/fittings','status':'INFERRED','action':'Same finish illustrated; actual dated opposing end not observed.'}
  ],
  'paint': {
    'red_band_lower_edge_z_mm': BAND_Z,
    'red_band_boundary_relative_panel_height': (BAND_Z-FLOOR)/PANEL_HEIGHT,
    'red_band_boundary_status':'PHOTOGRAPHIC ESTIMATE',
    'colour_names_source':'NGS supporting reference: flame red and rail grey, dark roof, black chassis.',
    'screen_colours': {'red':'#a94332','grey':'#8e948f','roof':'#4b4c48','chassis':'#242627'},
    'qualification':'Screen colours are illustrative and not calibrated BR paint specifications. Sheet is a clean production-layout reconstruction informed by a departmental survivor. Number/data remain blank and it is not an exact 2010 replica.'
  },
  'scale_sheet': {'units':'mm','scale':'1:76.2','paper_mm':[297,210],
    'side_frame_length_mm':LENGTH,'doorway_height_mm':PANEL_HEIGHT,
    'operating_well_guide_mm':{'width':3.8,'height':6.8,'bottom_above_floor':WELL_BOTTOM,'status':'Aligned to native model; within photographic estimate, not a documented works dimension'},
    'print_setting':'Actual size / 100%; verify 50 mm scale bar','production_decal_status':'PLACEMENT STUDY ONLY'},
  'body_trace': 'photo_trace/vca_photo_trace.json',
  'unresolved': ['Literal Speedlink markings','Earlier revenue-service date for selected finish',
    'Both sides/ends in selected dated condition','Exact tiny text and transfer font',
    'Exact fastening types and complete counts']
}
(REC/'livery_record.json').write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8')

svg = ['<?xml version="1.0" encoding="UTF-8"?>',
  '<svg xmlns="http://www.w3.org/2000/svg" width="297mm" height="210mm" viewBox="0 0 297 210">',
  '<title>VCA—OO livery and lettering placement study</title>',
  '<desc>One SVG unit is one model millimetre. Clean production-layout reconstruction informed by Hugh Llewelyn’s photograph of departmental survivor ADC 200480 at York, 15 September 2010. Reverse side and opposite end are inferred. Number and TOPS details remain blank. No literal Speedlink markings substantiated. Approximate lettering, not certified decal artwork.</desc>',
  '<rect width="297" height="210" fill="#fbfaf6"/>',
  '<rect width="297" height="2" fill="#a94332"/>',
  '<g font-family="Nimbus Sans,Arial,DejaVu Sans,sans-serif" fill="#20282b">']

def text(x,y,content,size=2.7,**kw):
    attrs=' '.join(f'{k.replace("_","-")}="{escape(str(v))}"' for k,v in kw.items())
    svg.append(f'<text x="{x:.4f}" y="{y:.4f}" font-size="{size:.3f}" {attrs}>{escape(content)}</text>')

def rect(x,y,w,h,fill='none',stroke='#4b5457',sw=.12):
    svg.append(f'<rect x="{x:.4f}" y="{y:.4f}" width="{w:.4f}" height="{h:.4f}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')

def line(x1,y1,x2,y2,stroke='#545e62',sw=.12,dash=None):
    d=f' stroke-dasharray="{dash}"' if dash else ''
    svg.append(f'<path d="M{x1:.4f},{y1:.4f} L{x2:.4f},{y2:.4f}" fill="none" stroke="{stroke}" stroke-width="{sw}"{d}/>')

def br_arrow(x,y,w,h):
    # VBB R02 graphic source; original viewBox23.62,16.53,179.5,108.7.
    path='m203.1 289.5v16.54h-48.42l-47.24 23.62h95.67v16.54h-95.67l62.6 25.98h-42.52l-55.51-25.98h-48.42v-16.54h48.42l47.24-23.62h-95.67v-16.54h95.67l-62.6-25.98h42.52l55.51 25.98 48.42-1e-3z'
    svg.append(f'<g transform="translate({x},{y}) scale({w/179.5},{h/108.7}) translate(-23.62,-263.53)"><path d="{path}" fill="#fffef5"/></g>')

def side(x,y,label,inferred=False):
    text(x,y-4,label,3.25,font_weight='bold')
    rect(x,y,LENGTH,PANEL_HEIGHT,'#8e948f')
    rect(x,y,LENGTH,BAND_HEIGHT,'#a94332',stroke='none',sw=0)
    # Borders and fine subdivisions are guidance, not part of decal artwork.
    joints=[0,(LENGTH-DOOR_SPAN)/2,LENGTH/2,(LENGTH+DOOR_SPAN)/2,LENGTH]
    for left,right in zip(joints[:-1],joints[1:]):
        for f in (.25,.5,.75):
            xx=x+left+(right-left)*f
            line(xx,y+.2,xx,y+PANEL_HEIGHT-.2,'#6b7472',.07)
    for k in range(8):
        yy=y+PANEL_HEIGHT*(1-(.045+.12*k))
        line(x+.15,yy,x+LENGTH-.15,yy,'#616b67',.10)
    for j in joints:line(x+j,y,x+j,y+PANEL_HEIGHT,'#38423f',.18)
    for leaf_start in ((LENGTH-DOOR_SPAN)/2,LENGTH/2):
        for f in (.14,.74):
            cx=x+leaf_start+DOOR_SPAN/2*f
            rect(cx-1.9,y+PANEL_HEIGHT-WELL_BOTTOM-6.8,3.8,6.8,'#737a75','#474f4c',.13)
            line(cx+1.45,y+PANEL_HEIGHT-WELL_BOTTOM-.4,cx+1.45,y+PANEL_HEIGHT-WELL_BOTTOM-6.4,'#d7dad2',.2)
            line(cx-1.6,y+PANEL_HEIGHT-WELL_BOTTOM-1.0,cx+1.4,y+PANEL_HEIGHT-WELL_BOTTOM-1.0,'#d7dad2',.25)
    bx=x+BADGE['x_mm'];by=y+BADGE['y_from_panel_top_mm']
    rect(bx,by,8,5.8,'none','#fffef5',.12)
    br_arrow(bx+.6,by+.6,6.8,4.6)
    rect(bx+8.3,by,21.7,5.8,'none','#fffef5',.12)
    text(bx+8.8,by+4.65,'Railfreight',5.8,fill='#fffef5',textLength='20.6',lengthAdjust='spacingAndGlyphs')
    # An analytical boundary only: the2010 photo has a faded ADC prefix.
    # Do not silently erase that prefix and print a fictitious revenue livery.
    tx=x+(LENGTH-DOOR_SPAN)/2+11.7
    ty=y+PANEL_HEIGHT-8.4
    svg.append(f'<rect x="{tx-.5}" y="{ty-1.7}" width="8.6" height="4.5" fill="none" stroke="#343b4a" stroke-width=".1" stroke-dasharray=".5 .3"/>')
    line(x,y+PANEL_HEIGHT+4,x+LENGTH,y+PANEL_HEIGHT+4,sw=.15)
    line(x,y+PANEL_HEIGHT+2.5,x,y+PANEL_HEIGHT+5.5)
    line(x+LENGTH,y+PANEL_HEIGHT+2.5,x+LENGTH,y+PANEL_HEIGHT+5.5)
    text(x+LENGTH/2,y+PANEL_HEIGHT+8,f'{LENGTH:.3f} mm over headstocks',2.6,text_anchor='middle')
    text(x,y+PANEL_HEIGHT+12,'Opposing layout inferred; not photographed.' if inferred else 'Number/data reserved. Dotted box is guidance, not a decal.',2.65)

def end(x,y,label,inferred=False):
    text(x,y-4,label,2.8,font_weight='bold')
    height=CROWN-FLOOR
    svg.append(f'<path d="M{x:.4f},{y+RISE:.4f} A{RADIUS:.4f},{RADIUS:.4f} 0 0 1 {x+WIDTH:.4f},{y+RISE:.4f} V{y+height:.4f} H{x:.4f} Z" fill="#a94332" stroke="#4c5557" stroke-width="0.15"/>')
    svg.append(f'<path d="M{x:.4f},{y+RISE:.4f} A{RADIUS:.4f},{RADIUS:.4f} 0 0 1 {x+WIDTH:.4f},{y+RISE:.4f}" fill="none" stroke="#4b4c48" stroke-width=".8"/>')
    text(x,y+height+5,'Colour inferred' if inferred else 'Colour photographed',2.3)
    text(x,y+height+8,'Local fittings omitted',2.3)

text(12,12,'VCA | Livery and lettering placement',5.3,font_weight='bold')
text(12,18,'OO 1:76.2 · one SVG unit = one model millimetre · print at actual size',3.0)
text(12,24,'Reference: ADC 200480 at York, 15 September 2010 · production-layout reconstruction',3.0)
side(12,37,'Photographed paint positions | Railfreight',False)
side(12,96,'Reverse side | inferred arrangement',True)
end(178,38,'Photographed end',False)
end(237,38,'Opposite end',True)

text(178,96,'Marking status',3.5,font_weight='bold')
for i,t in enumerate([
  'Literal Speedlink lettering: NOT SUBSTANTIATED.',
  'BR double-arrow + Railfreight: photographed.',
  'Branding box: about30 ×5.8mm overall.',
  'Lettering face is an approximation.',
  'Photographed number: faded ADC 200480.',
  'Tiny load/tare/maintenance text: unresolved.',
  'Revenue number/data left blank pending evidence.',
]):text(178,102+4.4*i,t.replace('about30','about 30').replace('×5.8',' × 5.8').replace('about1.3','about 1.3'),2.65)

text(12,151,'Finishing notes',3.4,font_weight='bold')
for i,t in enumerate([
  'Upper band and plain ends: flame red. Lower sides: rail grey. Roof: dark grey. Chassis: black.',
  'Colour names follow the NGS supporting reference. Display swatches are not calibrated BR paint specifications.',
  'Band boundary is estimated at Z34.8mm above rail; exact brush line and weathering vary in the photograph.',
  'The source is a departmental/preserved survivor. The drawing does not establish a pristine 1980s condition.',
  'Reverse side, opposite end and revenue-service lettering remain open; the dated2010 condition is not reproduced.',
]):text(12,157+4.4*i,t.replace('Z34.8mm','Z 34.8 mm').replace('dated2010','dated 2010'),2.7)

line(12,191,62,191,sw=.35)
for xx in (12,62):line(xx,189,xx,193,sw=.25)
text(12,196,'50 mm print check',2.6)
text(80,190,'Placement study; not certified decal artwork.',2.8,font_weight='bold')
text(80,195,'Source: Hugh Llewelyn, VCA No.200480, Flickr 32549294347. Full URLs and licence in livery_record.json.',2.4)
text(80,199,'Geometry and boxes are analytical estimates; no Speedlink wording has been invented.',2.4)
svg.extend(['</g>','</svg>'])
(OUT/'VCA_200480_Livery_Placement.svg').write_text('\n'.join(svg)+'\n',encoding='utf-8')
print(OUT/'VCA_200480_Livery_Placement.svg')
print(REC/'livery_record.json')
