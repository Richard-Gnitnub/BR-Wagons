from pathlib import Path
import json, csv, math
p=Path(__file__).parent
stations=[-60.1,-47.4,-31.7,-17.0,-3.6,10.1,22.6,36.0,49.6,61.1]
pixels=[254,332,426,512,589,666,735,807,879,939]
source='https://ukrailwaypics.smugmug.com/UKRailRollingstock/Z-Tops-codes/ZCA/ZCA-Seahorse/i-BGwf2Hx/A'
rec={
 'title':'Seahorse DC112040 photographic geometry study',
 'scale':76.2, 'units':'mm', 'status':'INFERRED geometry; supporting reconstruction, not a works drawing',
 'reference':{'photographer':'Martyn Read','vehicle':'DC112040','location':'Bristol East','date':'2007-07-24','gallery_url':'https://ukrailwaypics.smugmug.com/UKRailRollingstock/Z-Tops-codes/ZCA/ZCA-Seahorse','photo_url':source,'image_size_px':[1024,768]},
 'method':'Ten upright centres manually identified. Approximate one-dimensional projective fit used end corners x198/980 and axlebox centres x373/831. Axlebox/end parallax and manual selection prevent exact rectification. Original end top and buffer height anchor the separate close-up height estimate.',
 'projective_fit':{'forward_u':'(a*X+b)/(c*X+1)','a':6.115827373495707,'b':609.4940522354776,'c':0.0007715219081313999,'anchors':[['body_end_A',-68.4908,198],['axle_A',-41.4698,373],['axle_B',41.4698,831],['body_end_B',68.4908,980]],'largest_anchor_residual_px':5.37},
 'factual_anchors':{'prototype_wheelbase':6320,'prototype_inside_body_length':10438,'prototype_over_headstocks':10450,'prototype_original_end_height_above_rail':2203,'prototype_floor_height_above_rail':1298,'prototype_buffer_height':1060,'source':'BR OC001A Issue1, Lot4014, as separately audited in OCA T05 baseline'},
 'side_ribs':{'count_intermediate':10,'bays':11,'x_model':stations,'picked_image_x':pixels,'uncertainty_model_plus_minus':1.5,'count_confidence':'high on this photographed side','other_side':'not directly inspected; matching arrangement is an explicit model inference'},
 'side_top_above_rail':{'value':23.5,'uncertainty_plus_minus':0.8,'category':'photo inference'},
 'side_height_above_finished_floor':{'value':6.5,'uncertainty_plus_minus':0.8,'category':'rounded model choice consistent with photographs'},
 'post_below_bottom_rail':{'value':2.1,'uncertainty_plus_minus':0.6,'category':'photo proportion from centre close-up'},
 'post_face_width':{'value':1.0,'uncertainty_plus_minus':0.25,'category':'photo proportion'},
 'top_rail_vertical_depth':{'value':0.5,'uncertainty_plus_minus':0.15,'category':'photo proportion'},
 'bottom_rail_vertical_depth':{'value':0.8,'uncertainty_plus_minus':0.2,'category':'photo proportion'},
 'handbrake':{'x_model':12.2,'uncertainty_x_plus_minus':1.5,'visible_envelope_longitudinal':3.5,'visible_envelope_height':7.0,'z_min':8.5,'z_max':15.5,'notes':'White painted operating handle/frame alongside dark slotted or toothed ratchet. Do not label it an access ladder. Photograph supports visible envelope, not hidden linkage detail.'},
 'not_established':['Original side sheet thickness','Hidden welds and stiffener cross-sections','Floor construction/finish','Exact far-side brake arrangement','Full underfloor air/disc brake linkage','Buffer stroke and exact manufacturer type','Detailed dimensioned Seahorse manufacturing drawing'],
 'delivery_note':'No standalone photographer image included. Original analytical linework and landmark data only.'
}
(p/'Seahorse_Photo_Geometry.json').write_text(json.dumps(rec,indent=2)+'\n')
with (p/'Seahorse_Rib_Landmarks.csv').open('w',newline='') as f:
 w=csv.writer(f);w.writerow(['rib','image_x_px','model_x_mm','model_x_uncertainty_plus_minus_mm','evidence'])
 for i,(px,x) in enumerate(zip(pixels,stations),1):w.writerow([i,px,x,1.5,'Martyn Read DC112040 24 July2007; approximate rectification'])
S=7.8; cx=640.; rail=444.
def X(x):return cx+S*x
def Z(z):return rail-S*z
svg=['<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="975" viewBox="0 0 1280 780">','<rect width="1280" height="780" fill="#f8fafb"/>','<style>text{font-family:DejaVu Sans,Arial,sans-serif;fill:#18303f} .label{font-size:16px}.small{font-size:14px}.dim{stroke:#52778b;stroke-width:1.3;fill:none}.cad{stroke:#264655;stroke-width:1.6;fill:#e1ebed}.ref{stroke:#78939e;stroke-width:1.2;fill:none;stroke-dasharray:6,4}</style>','<text x="54" y="52" font-size="28" font-weight="bold">SEAHORSE · PHOTOGRAPHIC GEOMETRY STUDY</text>','<text x="54" y="81" class="label">DC112040 · Bristol East · 24 July 2007 · OO 1:76.2</text>','<text x="54" y="111" class="small">Original analytical linework. Appearance estimates support the native model; they are not surveyed dimensions.</text>']
def line(x1,z1,x2,z2,cls='cad'):
 svg.append(f'<line x1="{X(x1):.2f}" y1="{Z(z1):.2f}" x2="{X(x2):.2f}" y2="{Z(z2):.2f}" class="{cls}"/>')
def rect(x,z,w,h,fill='#e1ebed'):
 svg.append(f'<rect x="{X(x):.2f}" y="{Z(z+h):.2f}" width="{S*w:.2f}" height="{S*h:.2f}" fill="{fill}" stroke="#264655" stroke-width="1.4"/>')
# Context underframe is deliberately schematic, labelled inherited below.
rect(-68.49,11.8,136.98,4.2,'#edf1f2')
for x in [-41.47,41.47]:
 svg.append(f'<circle cx="{X(x):.2f}" cy="{Z(6):.2f}" r="{S*6:.2f}" class="ref"/>')
 line(x-9,11.2,x,10.1,'ref');line(x,10.1,x+9,11.2,'ref')
 line(x,-1.5,x,17,'ref')
rect(-68.49,17.034,136.98,6.5)
for x in stations:
 rect(x-.5,14.93,1.0,8.60,'#bacdd3')
rect(-68.49,23.034,136.98,.5,'#9cb6bf')
rect(-68.49,16.23,136.98,.8,'#bfd0d5')
for x in [-68.49,68.49]:
 rect(x-.6,10.6,1.2,18.31,'#c3d4da')
for x in [-74.2,68.49]:rect(x,13.41,5.7,1.,'#bfd0d5')
# Handbrake envelope, no invented mechanism.
rect(10.45,8.5,3.5,7.0,'#ffffff')
line(10.95,9,10.95,15);line(13.45,9,13.45,15)
for z in [9.3,11.1,13.0]:line(10.95,z,13.45,z)
line(-77,0,77,0,'dim')
# Heights and annotation arrows
svg.append(f'<text x="54" y="174" class="label" font-weight="bold">TEN INTERMEDIATE POSTS · ELEVEN BAYS</text>')
svg.append(f'<text x="54" y="196" class="small">Post locations follow the photograph; longitudinal uncertainty ±1.5 mm.</text>')
svg.append(f'<text x="874" y="174" class="label">End top: 28.91 mm [A]</text>')
svg.append(f'<text x="874" y="198" class="label">Side top: ≈23.5 ±0.8 mm [P]</text>')
svg.append(f'<text x="874" y="222" class="label">Floor top: 17.03 mm [A]</text>')
# Main drawing dimension line
for x in [-68.49,68.49]:line(x,-5.0,x,-8,'dim')
line(-68.49,-7,68.49,-7,'dim')
svg.append(f'<text x="640" y="{Z(-10):.1f}" text-anchor="middle" class="label">136.98 mm between inner end faces [A]</text>')
# Handbrake label
svg.append(f'<path d="M {X(13.95):.1f} {Z(8.5):.1f} L 800 454 L 1088 454" class="dim"/>')
svg.append('<text x="806" y="478" class="small">Visible handbrake fitting: X≈+12.2 mm [P]</text>')
svg.append('<text x="54" y="554" class="label" font-weight="bold">WHAT THE PHOTOGRAPHS SUPPORT</text>')
for i,t in enumerate(['Low fixed sides, original tall ends, external vertical ribs and continuous upper/bottom rails.', 'Rib face width ≈1.0 mm; upper rail depth ≈0.5 mm; bottom rail depth ≈0.8 mm [P].', 'Ribs continue about 2.1 mm below the side bottom rail [P]. White fitting is a handbrake assembly.', 'Side sheet thickness, hidden joints, floor finish and far-side linkage remain unresolved.']):
 svg.append(f'<text x="54" y="{584+27*i}" class="label">{t}</text>')
svg.append('<line x1="54" y1="691" x2="1226" y2="691" stroke="#b7c9d0"/>')
svg.append('<text x="54" y="718" class="small">[A] Inherited BR OC001A drawing anchor. [P] Photographic inference from Martyn Read’s DC112040 views.</text>')
svg.append('<text x="54" y="744" class="small">Underframe and wheel outlines are schematic context. Numerical landmark record supplies the trace method and limits.</text></svg>')
(p/'Seahorse_Photo_Geometry.svg').write_text('\n'.join(svg))
try:
 import cairosvg
 cairosvg.svg2png(url=str(p/'Seahorse_Photo_Geometry.svg'),write_to=str(p/'Seahorse_Photo_Geometry.png'))
except ImportError:pass
print(p)
