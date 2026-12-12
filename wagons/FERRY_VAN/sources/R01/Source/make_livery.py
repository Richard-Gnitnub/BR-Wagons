#!/usr/bin/env python3
"""Generate the B787148 observed-side artwork and photographic trace record.

Run: python3 source/make_livery.py
Build dependencies: numpy, fontTools, fontconfig/Nimbus Sans, Inkscape CLI.
The delivered SVG contains outlines and needs no fonts to display or print.
The photograph is not required for regeneration and is not redistributed.
Only the observed side is supplied. Transfer manufacture is NOT RUN.
"""
from pathlib import Path
import hashlib
import html
import json
import subprocess
import numpy as np
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.boundsPen import BoundsPen

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'livery'
REC = ROOT / 'records'
OUT.mkdir(exist_ok=True)
REC.mkdir(exist_ok=True)
SCALE = 76.2
LENGTH = 12776.0 / SCALE
FLOOR = 1243.0 / SCALE
EAVE = 45.5
HEIGHT = EAVE - FLOOR
PHOTO_URL = 'https://www.flickr.com/photos/15038/34457318012/'
PHOTO_SIZE = [2048, 1365]
# Manual selections on the original 2048 x 1365 displayed image. Corners refer
# to the outside visible side plane, not a separately measured floor length.
PHOTO_CORNERS = [[318, 629], [1748, 615], [1754, 859], [318, 873]]
MODEL_CORNERS = [[0, 0], [LENGTH, 0], [LENGTH, HEIGHT], [0, HEIGHT]]

def homography(src, dst):
    rows, vals = [], []
    for (x,y),(u,v) in zip(src,dst):
        rows += [[x,y,1,0,0,0,-u*x,-u*y], [0,0,0,x,y,1,-v*x,-v*y]]
        vals += [u,v]
    return np.r_[np.linalg.solve(np.asarray(rows),np.asarray(vals)),1].reshape(3,3)

H = homography(PHOTO_CORNERS, MODEL_CORNERS)
def pt(x,y):
    p = H @ np.array([x,y,1.0]); return (float(p[0]/p[2]),float(p[1]/p[2]))
def box(x0,y0,x1,y1):
    pts = np.array([pt(x0,y0),pt(x1,y0),pt(x1,y1),pt(x0,y1)])
    lo,hi = pts.min(axis=0),pts.max(axis=0)
    return dict(x=float(lo[0]),y=float(lo[1]),width=float(hi[0]-lo[0]),height=float(hi[1]-lo[1]))

# The proportional BR symbol is preserved from VBA R01 / VBB R02, where it
# was derived from the public British Rail black-logo SVG. Only its target
# size/position changes. It is not stretched separately along either axis.
ARROW = [(203.1,289.5),(203.1,306.04),(154.68,306.04),(107.44,329.66),
         (203.11,329.66),(203.11,346.2),(107.44,346.2),(170.04,372.18),
         (127.52,372.18),(72.01,346.2),(23.59,346.2),(23.59,329.66),
         (72.01,329.66),(119.25,306.04),(23.58,306.04),(23.58,289.5),
         (119.25,289.5),(56.65,263.52),(99.17,263.52),(154.68,289.5)]
FONT_RECORD=[]
def glyphs(text, b, bold=False):
    family='Nimbus Sans:style='+('Bold' if bold else 'Regular')
    fp=subprocess.check_output(['fc-match','-f','%{file}',family],text=True).strip()
    if not Path(fp).name.startswith('NimbusSans-'):
        raise RuntimeError('Nimbus Sans is required to reproduce the supplied approximate lettering.')
    font=TTFont(fp); gs=font.getGlyphSet(); cmap=font.getBestCmap()
    pen=SVGPathPen(gs); bounds=BoundsPen(gs); advance=0
    for ch in text:
        g=gs[cmap[ord(ch)]]
        g.draw(TransformPen(pen,(1,0,0,1,advance,0)))
        g.draw(TransformPen(bounds,(1,0,0,1,advance,0)))
        advance+=g.width
    x0,y0,x1,y1=bounds.bounds
    sx=b['width']/(x1-x0);sy=b['height']/(y1-y0)
    tr=f"matrix({sx:.10f},0,0,{-sy:.10f},{b['x']-x0*sx:.10f},{b['y']+y1*sy:.10f})"
    FONT_RECORD.append(dict(text=text, font=family, font_basename=Path(fp).name,
                            font_sha256=hashlib.sha256(Path(fp).read_bytes()).hexdigest(),
                            placement_mm=b, status='Approximate substitute; not authenticated Rail Alphabet'))
    return f'<path aria-label="{html.escape(text)}" d="{pen.getCommands()}" transform="{tr}" fill="white"/>'

def rect(b, stroke='white', width=.12, fill='none'):
    return (f'<rect x="{b["x"]:.8f}" y="{b["y"]:.8f}" width="{b["width"]:.8f}" '
            f'height="{b["height"]:.8f}" fill="{fill}" stroke="{stroke}" stroke-width="{width}"/>')

arrow_box=box(834,657,912,702)
word_box=box(920,655,1095,700)
arrow_mark=box(842,661,905,696)
# Preserve the donor symbol's width:height ratio; centre vertically in its
# manually traced target rectangle. Photo measurement supports this fit.
aw=arrow_mark['width']; ah=aw*108.66/179.53
ax=arrow_mark['x']; ay=arrow_mark['y']+(arrow_mark['height']-ah)/2
arrowpoints=' '.join(f'{ax+(x-23.58)/179.53*aw:.8f},{ay+(y-263.52)/108.66*ah:.8f}' for x,y in ARROW)
parts=[f'<g id="boxed-double-arrow">{rect(arrow_box)}<polygon points="{arrowpoints}" fill="white"/></g>',
       f'<g id="boxed-railfreight">{rect(word_box)}'+glyphs('Railfreight',box(931,661,1084,695),True)+'</g>',
       '<g id="observed-left-identification">'+glyphs('BRITISH  RAIL',box(421,769,508,780),True)+
       glyphs('VJX',box(425,816,453,827),True)+glyphs('25t',box(423,830,444,840))+
       glyphs('B787148',box(421,842,478,853),True)+'</g>']
data_boxes=[box(1608,830,1655,850),box(1669,827,1716,849)]
parts.append('<g id="right-data-panel-boundaries-only">'+''.join(rect(b,width=.09) for b in data_boxes)+'</g>')
art='\n'.join(parts)
boundary_y=float(np.mean([pt(400,710)[1],pt(1000,704)[1],pt(1700,698)[1]]))
boundary_z=EAVE-boundary_y
metadata={
    'project':'BR Ferry Van R01', 'wagon':'B787148', 'TOPS_observed':'VJX',
    'date':'1986-06-28', 'location':'Willesden South West Sidings',
    'photographer':'Flickr user 15038', 'source':PHOTO_URL,
    'source_title_discrepancy':'Caption title says VJK; the painted stencil reads VJX.',
    'scale':SCALE, 'canvas_mm':[LENGTH,HEIGHT],
    'coordinate_datum':'X from left outer body edge in photographed view; SVG Y downward from inferred eave. Native X = SVG X - LENGTH/2; native Z = EAVE - SVG Y.',
    'scope':'Observed side only; unobserved reverse-side markings are not supplied.',
    'limits':'Body width calibration and eave are design inputs. Trace does not independently validate them. Loaded traffic or active-vs-stored status on this date is not established.'}
desc=('White vector outline artwork on transparent canvas. Observed side of VJX B787148 at '
      'Willesden on 28 June 1986. No opposite-side copy, no International or Speedlink wording, '
      'no invented illegible weight or maintenance text. Nimbus Sans is a disclosed approximation. '
      'Print at actual size; physical transfer printing and application NOT RUN.')
svg=(f'<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" '
     f'width="{LENGTH:.8f}mm" height="{HEIGHT:.8f}mm" viewBox="0 0 {LENGTH:.8f} {HEIGHT:.8f}">\n'
     f'<title>B787148, 28 June 1986 — observed-side artwork</title><desc>{desc}</desc>\n'
     f'<metadata>{html.escape(json.dumps(metadata))}</metadata>\n{art}\n</svg>')
(OUT/'BR_Ferry_Van_R01_B787148_Observed_Side.svg').write_text(svg)

# A separate placement proof: colours are painting approximations, not
# calibrated paint specifications. Structure provides registration only.
guides=[]
for x in [318,406,533,622,745,805,1258,1312,1439,1542,1664,1752]:
    a=pt(x,630);b=pt(x,860)
    guides.append(f'<path d="M{a[0]:.5f},{a[1]:.5f} L{b[0]:.5f},{b[1]:.5f}" stroke="#4b5354" stroke-width=".18"/>')
for x0,y0,x1,y1 in [(330,865,403,644),(546,864,621,642),(752,861,806,638),
                    (1258,637,1320,850),(1438,635,1536,851),(1660,634,1747,849)]:
    a,b=pt(x0,y0),pt(x1,y1)
    guides.append(f'<path d="M{a[0]:.5f},{a[1]:.5f} L{b[0]:.5f},{b[1]:.5f}" stroke="#4b5354" stroke-width=".3"/>')
for v in [(412,649,532,705),(627,646,741,703),(1320,642,1435,698),(1546,640,1661,696)]:
    b=box(*v);guides.append(rect(b,stroke='#5d5352',width=.18))
    x,y,w,h=b['x'],b['y'],b['width'],b['height']
    guides.append(f'<path d="M{x},{y} l{w},{h} M{x+w},{y} l{-w},{h}" stroke="#5d5352" stroke-width=".18"/>')
patches=''.join(rect(dict(x=b['x']-.7,y=b['y']-.45,width=b['width']+1.4,height=b['height']+.9),stroke='none',fill='#953d32') for b in data_boxes)
proof=(f'<svg xmlns="http://www.w3.org/2000/svg" width="{LENGTH:.8f}mm" height="{HEIGHT:.8f}mm" '
       f'viewBox="0 0 {LENGTH:.8f} {HEIGHT:.8f}"><title>B787148 observed-side placement proof</title>'
       f'<desc>Body structure is registration guidance; paint colours approximate. {desc}</desc>'
       f'<rect width="{LENGTH}" height="{HEIGHT}" fill="#7a8689"/>'
       f'<rect width="{LENGTH}" height="{boundary_y:.8f}" fill="#a74638"/>'
       +patches+''.join(guides)+art+'</svg>')
(OUT/'BR_Ferry_Van_R01_B787148_Placement_Proof.svg').write_text(proof)

landmarks={
 'upper_body_left':[318,629], 'upper_body_right':[1748,615],
 'lower_body_left':[318,873], 'lower_body_right':[1754,859],
 'door_left_mid':[805,748], 'door_right_mid':[1258,744],
 'ventilator_centres':[[472,677],[683,674],[1377,670],[1603,668]],
 'ventilator_handle_centres':[[470,802],[688,797],[1384,792],[1601,790]],
 # Rechecked on enlarged photographs: the centre of each hole, not the
 # midpoint of its yellow mounting strap. No independent dimension implied.
 'securing_lug_centres':[[448,901],[733,897],[1338,892],[1623,889]],
 'door_lock_shaft_top':[791,736], 'door_lock_shaft_bottom':[791,846],
 'door_operating_handle_end':[852,812],
 'door_upper_runner_left':[777,627], 'door_upper_runner_right':[1662,617],
 'label_holder_centre':[657,844],
 'redgrey_boundary_points':[[400,710],[1000,704],[1700,698]],
 'logo_arrow_box_corners':[[834,657],[912,702]],
 'logo_wordmark_box_corners':[[920,655],[1095,700]],
}
trace={
 'source':metadata, 'photo_resolution_px':PHOTO_SIZE,
 'rectification':'Manual four-point homography of broadside body plane; no camera/lens calibration. Approximate tracing, not a calibrated model-image camera overlay.',
 'calibration_inputs':{'body_exterior_span_mm':LENGTH,'body_exterior_basis':'12776 mm over headstocks from later BR VJ002A; adopted exterior body span is an engineering inference.',
                       'floor_height_mm':FLOOR,'eave_height_mm':EAVE,'eave_basis':'Drawing/photo inference chosen by modeller; not an independently published dimension.'},
 'photo_corner_pixels':PHOTO_CORNERS,'model_corner_coordinates_mm':MODEL_CORNERS,
 'homography_photo_to_model':H.tolist(),'landmarks_pixels':landmarks,
 'feature_values_mm':{'redgrey_boundary_above_rail':boundary_z,'redgrey_boundary_below_eave':boundary_y,
                      'door_leaf_left_x_from_body_left':pt(805,748)[0],
                      'door_leaf_right_x_from_body_left':pt(1258,744)[0],
                      'ventilator_centres_x':[pt(x,y)[0] for x,y in landmarks['ventilator_centres']],
                      'securing_lug_hole_centres_native_x_z':[[pt(x,y)[0]-LENGTH/2,EAVE-pt(x,y)[1]] for x,y in landmarks['securing_lug_centres']]},
 'estimated_trace_uncertainty_mm':{'logo_position_x':.8,'logo_position_z':.5,'boundary_z':.6,'fine_feature_positions':.7},
 'adopted_frame_interpretation':{'solebar_web_depth_mm':2.0,'eye_height_above_rail_mm':12.9,
                                'estimated_uncertainty_mm':.7,
                                'basis':'Photographic inference from the existing body-plane calibration, not a published or independent measured frame section.',
                                'eye_vertical_adoption':'A common 12.9 mm eye-height control regularises the 12.83–12.97 mm traced values within image uncertainty.',
                                'reverse_side':'Family construction inference; no yellow paint asserted without a reverse-side photograph.'},
 'limitations':['Calibration inputs are not independent photographic measurements.',
                'Foreground Freightliner flats obscure wheelsets, suspension, brakes and most underframe.',
                'The visible plane is offset by ribs, door depth and projecting fittings; one homography cannot remove their parallax.',
                'Neither end face nor opposite side is documented by this view.',
                'Photo grain and scanning do not resolve every fastener or the tiny tare/maintenance text.']}
(REC/'photo_trace_B787148.json').write_text(json.dumps(trace,indent=2))

record=dict(metadata)
record.update({
 'painting':{'redgrey_boundary_z_above_rail_mm':boundary_z,'boundary_estimated_uncertainty_mm':.6,
             'proof_red':'#a74638','proof_grey':'#7a8689','paint_colour_status':'Visual approximations; no colour calibration or original paint specification established.',
             'observed_side_securing_lugs':'Four yellow straps/eyes visible. Their colour is not copied onto the unobserved reverse side.',
             'observed_door_grip':'Main long Side L grip has a light metal/white appearance; exact coating is not established.',
             'ends':'Selected image does not show either end face. Full red end on same-family photo is a family inference, not evidence of this wagon on this date.'},
 'markings':{'boxed_arrow':arrow_box,'arrow_symbol':dict(x=ax,y=ay,width=aw,height=ah),
             'boxed_Railfreight':word_box,'right_data_panel_boundaries':data_boxes},
 'fonts':FONT_RECORD,
 'unsupported_text_omitted':['Tare digits after 25t','Tiny continental or maintenance data','No Railfreight International wording','No literal Speedlink wording','No reverse-side duplicated markings'],
 'datum_to_native':{'x':'SVG X - 83.8320209974','z':'45.5 - SVG Y','side':'Observed side; caller assigns its signed Y plane.'},
 'physical_status':{'transfer_printing':'NOT RUN','white_ink_opacity':'NOT RUN','paint_adhesion':'NOT RUN','transfer_application':'NOT RUN'},
 'provenance':[{'asset':'BR proportional arrow polygon','disposition':'Reused unchanged shape, resized uniformly','source':'VBA R01 source/make_livery.py; inherited from VBB R02','original_url':'https://commons.wikimedia.org/wiki/File:British_Rail_-_black_logo.svg'},
               {'asset':'Observed-side artwork layout','disposition':'New','source':PHOTO_URL}],
 'rights':'Photographs and font files are not redistributed. SVG lettering is outlined.'})
(OUT/'livery_record.json').write_text(json.dumps(record,indent=2))

for name,dpi in [('BR_Ferry_Van_R01_B787148_Observed_Side',600),('BR_Ferry_Van_R01_B787148_Placement_Proof',300)]:
    subprocess.run(['inkscape',str(OUT/(name+'.svg')),'--export-type=png','--export-dpi='+str(dpi),
                    '--export-filename='+str(OUT/(name+'.png'))],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)

assert len(FONT_RECORD)==5
assert abs(aw/ah-179.53/108.66)<1e-8
assert 0<boundary_y<HEIGHT
print(json.dumps({'canvas_mm':[LENGTH,HEIGHT],'boundary_z_mm':boundary_z,
                  'arrow_box':arrow_box,'word_box':word_box,
                  'status':'Generated; inspect rendered PNG before release.'},indent=2))
