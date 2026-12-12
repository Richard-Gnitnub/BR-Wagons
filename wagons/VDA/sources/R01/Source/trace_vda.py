"""Analytical trace from inspected primary photographs; does not redistribute photographs."""
import json, math, numpy as np
from pathlib import Path
root=Path(__file__).resolve().parents[1]/"evidence"
root.mkdir(parents=True,exist_ok=True)
# Raw observations at 1024 x 554, manually read from Gavin Judd's dated broadside.
pts={
 'side_plane_top_left':[123,149], 'side_plane_top_right':[893,155],
 'side_plane_bottom_right':[891,301], 'side_plane_bottom_left':[120,298],
 'near_axle_hub':[275,353], 'far_axle_hub':[749,353],
 'left_cupboard_pair_join':[224,225], 'left_slider_frame':[327,225],
 'sliding_centre_join':[516,225], 'right_slider_frame':[707,225],
 'right_cupboard_pair_join':[800,225],
 'left_cupboard_well_centre':[248,260], 'left_sliding_well_centre':[384,260],
 'right_sliding_well_centre':[655,260], 'right_cupboard_well_centre':[826,264],
 'handbrake_pivot_estimate':[532,323], 'handbrake_guide':[728,323],
 'handbrake_grip_end':[751,324],
}
src=np.array([pts[k] for k in ['side_plane_top_left','side_plane_top_right','side_plane_bottom_right','side_plane_bottom_left']],float)
dst=np.array([[0,1989],[10156,1989],[10156,0],[0,0]],float)
A=[];b=[]
for (x,y),(u,v) in zip(src,dst):
 A.extend([[x,y,1,0,0,0,-u*x,-u*y],[0,0,0,x,y,1,-v*x,-v*y]])
 b.extend([u,v])
h=np.r_[np.linalg.solve(A,b),1].reshape(3,3)
def project(p):
 q=h@np.array([*p,1]);return [round(float(q[0]/q[2]),1), round(float(q[1]/q[2]),1)]
tr={k:project(v) for k,v in pts.items() if 'axle' not in k and 'handbrake' not in k}
record={
 'subject':'BR VDA 210283, Bridgend, 1 December 1988; Gavin Judd photograph hosted by Martyn Read',
 'primary_url':'https://ukrailwaypics.smugmug.com/UKRailRollingstock/V-Tops-codes/VDA-vans/i-7Vt5HSC',
 'caption_source_feed':'https://ukrailwaypics.smugmug.com/hack/feed.mg?Type=gallery&Data=16905968_wc7SfS&format=rss200',
 'image_filename':'VDA_210283_Brigend_011288_GavinJudd-XL.jpg', 'image_size_px':[1024,554],
 'measurement_method':'Manual point selection. Four-point homography removes broadside skew, calibrated to known 10156 inside length and 1989 clear door height. Plane corners approximate boundaries; frame/overlap is unresolved, so this is a proportion check only. Wheel hubs provide independent local horizontal check.',
 'raw_observations_px':pts,
 'source_point_uncertainty_px':{'hard_edges':2,'handle_centres':3,'handbrake_pivot':8},
 'homography_px_to_mm_relative_to_left_bottom':h.tolist(),
 'rectified_observations_mm':tr,
 'independent_scale_mm_per_pixel_from_wheelbase':round(6320/(749-275),6),
 'documented_dimensions_mm':{
  'over_buffers':11250,'over_headstocks':10210,'wheelbase':6320,'inside_length':10156,'inside_width':2520,
  'overall_width':2692,'rail_to_floor':1199,'total_height':3745,'clear_door_height':1989,
  'central_doorway_width':4978,'each_cupboard_doorway_width':2486,'buffer_centre_height':1041,
  'buffer_centres':1740,'buffer_head_diameter':457,'wheel_diameter':860,'journal_centres':2070},
 'documented_source':'BR vehicle diagram VD001A, Issue 3, ex diagram 1/264 (allocated), GA F-A1-7832, Book320part4Issue.pdf PDF page 47, Barrowmore MRG facsimile.',
 'photo_comparison':{
  'central_opening_fraction_from_outer_frames':round((tr['right_slider_frame'][0]-tr['left_slider_frame'][0])/10156,4),
  'documented_central_opening_fraction':round(4978/10156,4),
  'conclusion':'Photo supports central opening approximately half the body and hinged pair at each end. Apparent end-quarter asymmetry includes perspective, corner identification, frame overlap and scan distortion; do not override dimensioned BR openings using this trace.',
 },
 'confirmed_visible_inventory':{
  'door_leaves_one_side':6,'sliding_leaves_one_side':2,'hinged_leaves_one_side':4,
  'operating_wells_one_side':4,'horizontal_intermediate_strips':7,
  'cupboard_well_position':'Right leaf of each pair, beside meeting stile, as viewed in selected side photograph.',
  'sliding_well_position':'Outer quarter of each sliding leaf, opposed handle orientation.',
  'branding':'White boxed double arrow and boxed Railfreight on upper left cupboard pair; TOPS/number panel on left sliding leaf; red upper band and grey lower side; red end posts; dark roof.',
  'handbrake_guide':'Towards right axle on photographed side, not centrally beneath body.'},
 'supplementary_type_evidence':{
  '200955_20070413':'Martyn Read photographs show round-headed side fixings; one internal vertical seam/fixing row per narrow leaf, three per wide sliding leaf; curved operating quadrant in cupboard wells; two end framing intermediate posts, two horizontal rails; round hydraulic buffer heads on four-bolt rectangular bases; lamp iron on left end panel and air hose to right of hook.',
  'scope':'200955 is Ashford lot3855, not chosen Shildon lot3908 wagon. It corroborates VD001A family construction; individual detail transfer to 210283 remains inference.',
  'not_confirmed':'Opposite side and either full end of 210283; hidden brake cylinders, calipers and pipe routing; exact fixing counts/types; roof seam count; small stencil text; per-wagon build day.'},
 'roof_profile_estimate':{'source':'Original BR diagram end elevation pixel trace, separately scaled X/Y to avoid scan aspect distortion.',
  'rail_y_px':1025,'crown_y_px':514,'roof_outer_eave_y_px':578,
  'eave_height_mm':round((1025-578)/(1025-514)*3745,1),'eave_height_uncertainty_mm':30,
  'curve':'Circular approximation only; radius not dimensioned in BR diagram.'},
}
(root/'VDA_210283_trace.json').write_text(json.dumps(record,indent=2))
# An original technical elevation based on documented openings; no photo reproduction.
W=1200; H=480; x0=70; y0=165; sx=1060/11250; sideL=10210; bodyx=x0+(11250-sideL)/2*sx; bodyw=sideL*sx; panelh=1989*sx
bottom=360; top=bottom-panelh; cup=2486*sx; gap=(sideL-(2486*2+4978))*sx/4; central=4978*sx
parts=[]
def line(x1,y1,x2,y2,colour='#111',width=1):parts.append(f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{colour}" stroke-width="{width}"/>')
def txt(x,y,t,size=14,anchor='start'):parts.append(f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" text-anchor="{anchor}" fill="#17212b">{t}</text>')
def rect(x,y,w,h,fill,stroke='#222'):parts.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" fill="{fill}" stroke="{stroke}"/>')
parts.append('<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="480" viewBox="0 0 1200 480"><rect width="1200" height="480" fill="white"/><g font-family="DejaVu Sans, sans-serif">')
txt(40,35,'VDA 210283 — body layout and evidence check',24);txt(40,60,'1 December 1988, Bridgend | Diagram VD001A dimensions; photo confirms layout',14)
rect(bodyx,top-45,bodyw,45,'#45484a');rect(bodyx,top,bodyw,panelh,'#9a9fa1');rect(bodyx,top,bodyw,panelh*0.25,'#bb4248')
# Door geometry, with proportional frames distributed to agree overall documented width.
xs=[bodyx+gap]; xs += [xs[0]+cup/2,xs[0]+cup];xs += [xs[-1]+gap+central/2,xs[-1]+gap+central];xs += [xs[-1]+gap+cup/2,xs[-1]+gap+cup]
for x in xs:line(x,top,x,bottom,'#232b30',2)
for j in range(1,8):line(bodyx,top+panelh*j/8,bodyx+bodyw,top+panelh*j/8,'#646b6f',1)
# Operating wells located schematically by photo positions; all are non-dimensional.
for frac in [0.166,0.341,0.694,0.916]:rect(bodyx+bodyw*frac-14,bottom-60,28,32,'#333b42');line(bodyx+bodyw*frac-8,bottom-44,bodyx+bodyw*frac+10,bottom-44,'#f4f4f4',3)
rect(bodyx,bottom,bodyw,22,'#282c30')
for x in [x0+(11250-6320)/2*sx,x0+(11250+6320)/2*sx]:parts.append(f'<circle cx="{x}" cy="409" r="33" fill="#292c2e"/>');parts.append(f'<circle cx="{x}" cy="409" r="7" fill="#d6c57b"/>')
txt(bodyx+10,top-57,'Cupboard pair: 2486 mm',13);txt(bodyx+bodyw/2,top-57,'Central doorway: 4978 mm',13,'middle');txt(bodyx+bodyw-10,top-57,'Cupboard pair: 2486 mm',13,'end')
txt(40,465,'Documented widths govern. Fittings shown schematically; opposite side and both ends of 210283 remain partly inferred.',13)
parts.append('</g></svg>');(root/'VDA_210283_trace.svg').write_text('\n'.join(parts))
print('wrote trace JSON and original analytical SVG')
print(json.dumps(record['photo_comparison'],indent=2))
