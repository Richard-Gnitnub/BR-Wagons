from pathlib import Path
import json, math, hashlib
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle, Polygon

out=Path(__file__).resolve().parent
scale=76.2
half=10438/scale/2
posts=19.5734908136483
X=np.array([-half,-posts,posts,half]); u=np.array([406.,1018.,1397.,1764.])
a,b,c=np.linalg.lstsq(np.stack((X,np.ones(4),-u*X),axis=1),u,rcond=None)[0]
inverse=lambda px:float((b-px)/(px*c-a))
forward=lambda x:float((a*x+b)/(c*x+1))
source='https://ukrailwaypics.smugmug.com/UKRailRollingstock/O/OCA-dropside-open-wagon/i-2h8rHzj'
ledger=[{'image_key': 's4fF3Lq', 'filename': 'OCA_112006_Eastleigh_180804.JPG', 'photographer': 'Martyn Read', 'caption': '', 'page_url': 'https://ukrailwaypics.smugmug.com/UKRailRollingstock/O/OCA-dropside-open-wagon/i-s4fF3Lq', 'image_url_for_internal_inspection': 'https://photos.smugmug.com/UKRailRollingstock/O/OCA-dropside-open-wagon/i-s4fF3Lq/3/L2tGwsTr553vjCXQ2cFcxLrGdcF2DZBGzPBFXsbDW/D/OCA_112006_Eastleigh_180804-D.jpg', 'capture_date': '2004-08-18T21:52:11+00:00', 'role': 'same vehicle, later OCA condition', 'distribution': 'Link and original analytical linework only; photographer image not included in model delivery.'}, {'image_key': 'XMqxxpv', 'filename': 'OCA_112052b_DawlishWarren_180307.JPG', 'photographer': 'Martyn Read', 'caption': '', 'page_url': 'https://ukrailwaypics.smugmug.com/UKRailRollingstock/O/OCA-dropside-open-wagon/i-XMqxxpv', 'image_url_for_internal_inspection': 'https://photos.smugmug.com/UKRailRollingstock/O/OCA-dropside-open-wagon/i-XMqxxpv/3/NdFrwFmF28wNFTpG8JwPVrPB7WvJCQt3bGwvbp9SS/D/OCA_112052b_DawlishWarren_180307-D.jpg', 'capture_date': '2007-03-18T21:32:05+00:00', 'role': 'OCA family detail only; does not prove Bass-period condition', 'distribution': 'Link and original analytical linework only; photographer image not included in model delivery.'}, {'image_key': 'vmZbtjN', 'filename': 'OCA_112052_DawlishWarren_180307.JPG', 'photographer': 'Martyn Read', 'caption': '', 'page_url': 'https://ukrailwaypics.smugmug.com/UKRailRollingstock/O/OCA-dropside-open-wagon/i-vmZbtjN', 'image_url_for_internal_inspection': 'https://photos.smugmug.com/UKRailRollingstock/O/OCA-dropside-open-wagon/i-vmZbtjN/3/KZSMpdZqtFtpN3G4BQP465fRdBLkn3bJP7RzTC477/D/OCA_112052_DawlishWarren_180307-D.jpg', 'capture_date': '2007-03-18T21:23:35+00:00', 'role': 'OCA family detail only; does not prove Bass-period condition', 'distribution': 'Link and original analytical linework only; photographer image not included in model delivery.'}, {'image_key': 'WwPpqTR', 'filename': 'OCA_112087_ExeterSD_290805b.JPG', 'photographer': 'Martyn Read', 'caption': '', 'page_url': 'https://ukrailwaypics.smugmug.com/UKRailRollingstock/O/OCA-dropside-open-wagon/i-WwPpqTR', 'image_url_for_internal_inspection': 'https://photos.smugmug.com/UKRailRollingstock/O/OCA-dropside-open-wagon/i-WwPpqTR/3/MGG4MbGKT7DtZ8T98fLkbSHhn8P3B5XnPFvx9v5WP/D/OCA_112087_ExeterSD_290805b-D.jpg', 'capture_date': '2005-08-30T00:39:04+00:00', 'role': 'OCA family detail only; does not prove Bass-period condition', 'distribution': 'Link and original analytical linework only; photographer image not included in model delivery.'}, {'image_key': 'LwGjbdS', 'filename': 'OCA_112331_Millbrook_011106.JPG', 'photographer': 'Martyn Read', 'caption': '', 'page_url': 'https://ukrailwaypics.smugmug.com/UKRailRollingstock/O/OCA-dropside-open-wagon/i-LwGjbdS', 'image_url_for_internal_inspection': 'https://photos.smugmug.com/UKRailRollingstock/O/OCA-dropside-open-wagon/i-LwGjbdS/3/Kv5tct2TL44v3rkMvWFXZ5ZcJ8XmqN9S3Z7m7dhd8/D/OCA_112331_Millbrook_011106-D.jpg', 'capture_date': '2005-11-01T23:02:31+00:00', 'role': 'OCA family detail only; does not prove Bass-period condition', 'distribution': 'Link and original analytical linework only; photographer image not included in model delivery.'}, {'image_key': '2h8rHzj', 'filename': 'ZDA_112006_DC_Mossend_TomSmith.jpg', 'photographer': 'Tom Smith', 'caption': 'ZDA (former OCA) DC112006 at Mossend -  Tom Smith image used with permission', 'page_url': 'https://ukrailwaypics.smugmug.com/UKRailRollingstock/O/OCA-dropside-open-wagon/i-2h8rHzj', 'image_url_for_internal_inspection': 'https://photos.smugmug.com/UKRailRollingstock/Z-Tops-codes/ZDA-ex-ODA/i-2h8rHzj/1/LDmNpDqGC2tXtf3gBc39PFKcVv6Sjd7nVBxC84jG7/D/ZDA_112006_DC_Mossend_TomSmith-D.jpg', 'capture_date': None, 'role': 'selected Bass specimen', 'distribution': 'Link and original analytical linework only; photographer image not included in model delivery.'}]

for entry in ledger:
 if entry['image_key']=='LwGjbdS':
  entry['capture_date']=None
  entry['date_from_filename']='2006-11-01'
  entry['date_from_exif']='2005-11-01'
  entry['date_note']='Filename 011106 suggests 1 November 2006; EXIF says 1 November 2005. Date unresolved, use filename date qualified.'

landmarks=[]
for name,px in [('end_A',406),('door_A_outer_channel',416),('door_A_middle_channel',724),('door_A_inner_channel',989),('stanchion_A',1018),('door_B_left_channel',1047),('door_B_middle_channel',1227),('door_B_right_channel',1374),('stanchion_B',1397),('door_C_inner_channel',1426),('door_C_middle_channel',1596),('door_C_outer_channel',1745),('end_B',1764),('handbrake_white_guard_axis',1299),('handbrake_grip_centre',1325)]:
 landmarks.append({'name':name,'image_u_px':px,'fitted_X_mm':round(inverse(px),3),'uncertainty_model_plus_minus_mm':1.2 if 'handbrake' in name else 1.0,'status':'photo interpretation; nominal datum retained for anchors'})

D={
 'title':'Bass DC112006: photo geometry and visual evidence',
 'scale_denominator':scale,'units':'OO model millimetres unless stated',
 'reference':{'photographer':'Tom Smith','host':'Martyn Read / UKRailwayPics','vehicle':'ZDA DC112006','location':'Mossend','capture_date':None,'capture_date_note':'Not stated by the photographer. Upload date is not a capture date. The later 18 August 2004 image is a separate OCA state.','page_url':source,'image_size_px':[1840,1232],'source_sha256':'1b555e2b6a80e53b2325533171d6f2dad32e18ebc9d9b217b8f0599f2e3e2d4a'},
 'method':{'type':'Approximate one-dimensional projective fit at near-side lower body/door-post station plane','forward_u':'(a*X+b)/(c*X+1)','inverse_X':'(b-u)/(u*c-a)','a':float(a),'b':float(b),'c':float(c),'anchors':[{'name':n,'nominal_X_mm':float(x),'picked_u_px':float(px),'residual_px':round(forward(x)-float(px),3)} for n,x,px in zip(['body_end_A','stanchion_A','stanchion_B','body_end_B'],X,u)],'largest_anchor_residual_px':round(max(abs(forward(x)-px) for x,px in zip(X,u)),3),'scope':'Support station checks and visible proportions. This is not photogrammetry or an independent dimensional survey. The end and stanchion positions are inherited from the accepted BR OC001A/T05 geometry.','limitations':['Manual landmark selection, lens effects and vertical parallax remain.','The photo validates three doors and two intermediate stanchions on the photographed side, but fitting against those datums does not independently prove their absolute dimensions.','The opposite side, hidden pipework and exact brake mechanism sections are not documented by this photograph.']},
 'datums':{'inside_length':10438/scale,'over_headstocks':10450/scale,'wheelbase':6320/scale,'finished_floor_z':1298/scale,'body_top_z':2203/scale,'source':'Accepted T05 OC001A Issue 1 audit; trace original drawing in baseline evidence.'},
 'landmarks':landmarks,
 'handbrake':{'white_guard_axis_x':round(inverse(1299),3),'white_guard_x_uncertainty_plus_minus':1.2,'white_guard_z_min':4.9,'white_guard_z_max':14.9,'white_guard_z_uncertainty_plus_minus':1.2,'white_guard_width':0.65,'grip_outer_x':round(inverse(1337),3),'grip_centre_x':round(inverse(1325),3),'white_horizontal_members_z':[13.5,9.2,7.5],'grip_x_span':[round(inverse(1304),3),round(inverse(1337),3)],'dark_crank_approximate_xz':[[-3,9.6],[-1,11.2],[1.5,12.8],[4.5,13.7],[8.7,13.8]],'pivot_xz_mm':[-3,9.6],'pivot_uncertainty_plus_minus_mm':1.5,'lower_crossbars_z_mm':[7.5,9.2],'upper_hand_grip_z_mm':13.5,'topology':'Short crank with low round pivot; two lower bars and one outer upright; separate upper grip with upturned end.','notes':'R02 corrects R01: there are TWO lower bars and a separate upper hand grip. The short dark crank ends at a round low pivot. R01 wrongly joined a separate inboard linkage/shadow into a long free-ended blade. P1 Mossend and P3 OCA112052b support the revised topology. Exact contour, boss size and section sizes remain estimates; unseen inboard operating linkage is not reconstructed.','far_side':'Opposite-side location/handedness is not directly confirmed; do not imply bilateral proof.'},
 'body_findings':{'doors_per_side':3,'intermediate_stanchions_per_side':2,'door_face':'Each steel leaf has two broad panels divided by one mid-leaf channel; edge channels flank the removable stanchions.','end':'Steel end has two central upright ribs and deep corner stanchions; visible top is level with side top rail.','door_hinges':'Short lower vertical straps/hinge knuckles below door rails; upper securing chains and latch eyes visible.','floor':'Not visible in selected photo; retain accepted wooden floor/turnover-bolster evidence, not a new photo measurement.'},
 'livery':{'condition':'Representative grey/yellow departmental condition of DC112006 in selected undated photo.','body_and_ends':'Light/mid grey sheet and ribs; exact colour standard and paint shade not measured.','top_rails':'Yellow on near side and visible end top rails.','underframe':'Very dark/black chassis, spring carriers and buffers.','axlebox_caps':'Yellow circular front caps on photographed side.','handbrake':'White guide/guard and short grip members; short pivoted crank dark.','lettering':{'left_board':'ZDA; 31T; tare 14,450 kg; DC112006. The tare typography is hand-painted/condensed.','left_board_location':'Near lower left door panel, approximately X -66 to -57 mm; white on black rectangle.','restriction_stencil':'TO WORK / BETWEEN / PERTH    CARLISLE / 03128    09181 / ONLY','restriction_stencil_confidence':'Place names and ONLY clear; first numeric code probably 03128 and second 09181 but verify original scan before final transfer artwork.','restriction_stencil_location':'White lettering on right panel of left door and left panel of right door.','right_data_board':'Black data panel near lower outer panel of right door; small lettering cannot be transcribed reliably.'}},
 'buffers_and_hoses':{'visible_buffers':'Round heads, narrow shanks and long cylindrical stock housing are visible at end A. Exact buffer maker, stroke and rear fixing detail unconfirmed.','air_hose':'Near left in photograph, hose drops diagonally towards centre beneath the coupling. It is not a neat symmetric U-loop. Use an approximate bent-wire/soft-pipe interpretation and retain buffer/coupler clearances.','end_grabs':'One short horizontal grab and one tall near-vertical end grab appear in light colour on visible end. Their exact length and handedness need caution.','disc_brakes':'A yellow axlebox front is not a brake disc. This photograph does not establish the count or axial locations of brake discs; retain diagram evidence or mark hidden running-gear details unverified.'},
 'access_limits':{'Paul_Bartlett':'OCA/OTA/Bass/Seahorse gallery description read. Individual photo pages and images could not be retrieved in this session; no Bass geometry is claimed as traced from Bartlett.','Paul_gallery_url':'https://paulbartlett.zenfolio.com/oca','known_Bartlett_photo_links_not_inspected':['https://paulbartlett.zenfolio.com/oca/h1e587595','https://paulbartlett.zenfolio.com/oca/h12863c8f'],'Technical_drawing':'OCA family dimensional baseline exists: BR OC001A Issue 1. No separate Bass conversion works drawing accessed; reclassification preserves the principal OCA body.'},
 'source_ledger':ledger,
 'additional_primary_source':{'title':'Didcot Railway Centre — No 112306 OCA Open Wagon','url':'https://didcotrailwaycentre.org.uk/article.php/687/no-112306-oca-open-wagon','supports':['Three steel doors per side, removable intermediate stanchions, wooden floor.','Transfer to ZDA Bass and grey/yellow departmental livery.'],'caution':'Its build dates differ from Paul Bartlett gallery (1980/81 versus 1981/82); adopt the established baseline Lot 4014 identity rather than resolving build year by inference.'}
}
D['end_A_wire_references']={
 'status':'Optional wire-reference interpretation only; geometry visible, fitting identity/stand-off uncertain.',
 'coordinates':'End A is X negative; photographed side is Y negative. Y positive points towards the far side in the selected photograph. X position is relative to the accepted outer end face, not an independently measured face datum.',
 'method':'Four-point end-plane homography. World Y/Z corners are +/-16.8635, Z17.034/28.911. Photo upper far/near corners (163,481)/(351,457), lower near/far corners (365,653)/(163,650). The front of the ribs is not the sheet plane; perspective and projection remain approximate.',
 'horizontal_fitting':{'image_endpoints_px':[[235,617],[253,617]],'estimated_YZ_endpoints_mm':[[3.447,19.181],[0.331,19.167]],'suggested_hole_centres_YZ_mm':[[0.5,19.2],[3.5,19.2]],'hole_pitch_mm':3.0,'visible_identity':'Small horizontal light-coloured bar/handle-like fitting. U-shaped grab interpretation is plausible, not proven.'},
 'vertical_fitting':{'image_endpoints_px':[[205,593],[210,647]],'estimated_YZ_endpoints_mm':[[8.778,20.785],[8.018,17.269]],'suggested_hole_centres_YZ_mm':[[8.4,17.4],[8.4,20.8]],'hole_pitch_mm':3.4,'visible_identity':'Tall light-coloured fitting aligned with an end rib, with a short transverse piece near mid-height. A simple U-grab is an approximation; it may include a bracket or painted rib. Do not claim a confirmed grab-handle type.'},
 'shared_model_choices':{'position_uncertainty_mm':1.0,'pitch_uncertainty_mm':1.0,'wire_diameter_mm':0.3,'wire_diameter_status':'Practical model choice; prototype stock gauge cannot be measured from image.','stand_off_from_outer_face_mm':0.45,'stand_off_status':'Practical model choice, not recovered from the photograph.','pilot_nominal_mm':0.35,'drilling_note':'Offer a paper marking/bending guide for hand-drilled holes after inspection; do not silently cut preserved accepted end geometry. Verify ends and clearance before drilling.'},
 'opposite_end':'No direct photographic confirmation; any duplication at end B must be labelled an inference.'
}
D['revision']='R02; long crank and white grip topology corrected after fresh side review'
D['supersedes']='R01 handbrake interpretation and detailed-side visual sign-off; body station fit retained.'
(out/'Bass_DC112006_Photo_Geometry.json').write_text(json.dumps(D,indent=2))
with (out/'Bass_DC112006_Landmarks.csv').open('w') as f:
 f.write('feature,image_u_px,fitted_X_mm,uncertainty_mm\n')
 for l in landmarks:f.write(f"{l['name']},{l['image_u_px']},{l['fitted_X_mm']},{l['uncertainty_model_plus_minus_mm']}\n")

plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'svg.fonttype':'none'})
fig=plt.figure(figsize=(16,11),facecolor='white')
fig.text(.06,.951,'BASS  /  DC112006',fontsize=25,fontweight='bold',color='#17354b')
fig.text(.06,.918,'R02 photo geometry review  ·  OO 1:76.2  ·  Undated Mossend condition',fontsize=14,color='#344854')
fig.text(.06,.881,'Original analytical linework from Tom Smith’s photograph. Dimensions below are model estimates, except the retained drawing datums.',fontsize=11.4,color='#344854')
ax=fig.add_axes([.055,.485,.89,.345]);ax.set_xlim(-80,80);ax.set_ylim(-9,42);ax.axis('off')
floor=1298/scale;top=2203/scale
ax.add_patch(Rectangle((-half,floor),2*half,top-floor,facecolor='#c5c9ca',edgecolor='#344854',lw=1.4))
ax.add_patch(Rectangle((-half,top-.7),2*half,.7,facecolor='#e0bd40',edgecolor='#344854',lw=.6))
ax.add_patch(Rectangle((-half,floor-3.3),2*half,3.3,facecolor='#37434b',edgecolor='#344854',lw=.6))
for p in [-posts,posts]:ax.add_patch(Rectangle((p-.75,floor-3.1),1.5,top-floor+3.1,facecolor='#8e969a',edgecolor='#344854',lw=.8))
for p in [-67.0,-45.10,-22.46,-17.04,.95,17.15,23.25,44.67,65.57]:ax.plot([p,p],[floor,top-.7],color='#6c797f',lw=2)
for p in [-6320/scale/2,6320/scale/2]:
 ax.add_patch(Circle((p,6),6,facecolor='#36414a',edgecolor='#1f2930',lw=1));ax.add_patch(Circle((p,6.8),1.45,facecolor='#e0bd40',edgecolor='#344854',lw=.7))
ax.plot([-78,78],[0,0],color='#adbac0',lw=.8)
ax.plot([-3,-1,1.5,4.5,8.7],[9.6,11.2,12.8,13.7,13.8],color='#202b32',lw=3,solid_capstyle='round')
gx=inverse(1299);ax.add_patch(Rectangle((gx-.3,4.9),.6,10,facecolor='#fff',edgecolor='#44545e',lw=.75))
for z in [7.5,9.2,13.5]:
 ax.plot([gx+.3,12.93],[z,z],color='#44545e',lw=3.7)
 ax.plot([gx+.3,12.93],[z,z],color='#f4f5f4',lw=2.5)
ax.plot([11.59,11.59],[6.7,12.0],color='#44545e',lw=3.7)
ax.plot([11.59,11.59],[6.7,12.0],color='#f4f5f4',lw=2.5)
for p in [-half,-posts,posts,half]:ax.plot([p,p],[top+1.5,35],color='#8b989f',lw=.6)
for x1,x2 in [(-half,-posts),(-posts,posts),(posts,half)]:
 ax.annotate('',xy=(x1,34),xytext=(x2,34),arrowprops={'arrowstyle':'|-|','lw':.8,'color':'#344854'})
 ax.text((x1+x2)/2,38.1,f'{x2-x1:.2f} mm station spacing',ha='center',va='center',fontsize=10.7,color='#244455',bbox={'facecolor':'white','edgecolor':'none','pad':4})
ax.text(-half,-5.5,'A',ha='center',va='center',fontweight='bold',fontsize=12,color='#17354b')
ax.text(half,-5.5,'B',ha='center',va='center',fontweight='bold',fontsize=12,color='#17354b')
ax.text(0,-5.5,'Retained wheelbase 82.94 mm   |   Body datum length 136.98 mm',ha='center',va='center',fontsize=11,color='#344854')
fig.text(.06,.464,'Visible side: three steel doors; two removable intermediate stanchions; nine principal door channels.',fontsize=12,fontweight='bold',color='#17354b')
fig.text(.06,.435,'Station fit: four inherited anchors; largest image residual 2.13 px. Far-side arrangement remains an explicit modelling assumption.',fontsize=10.8,color='#344854')

# Left lower analysis panel with all text in a dedicated gutter.
fig.text(.06,.382,'LANDMARKS AND PAINT POSITIONS',fontsize=12.5,fontweight='bold',color='#17354b')
lines=[
('Stanchion centres','−19.57 / +19.57 mm (retained datums)'),
('Door middle channels','−45.10 / +0.95 / +44.67 mm (photo)'),
('White handbrake guard','X +8.70 mm; estimated Z 4.9–14.9 mm'),
('Estimated position uncertainty','±1.0 mm body; ±1.2 mm brake'),
('Yellow features','Top rails and visible axlebox caps'),
('Grey / dark features','Grey body sheets; dark chassis and buffers'),
('Lettering placement','Number board at A; restriction text on outer doors')]
y=.346
for left,right in lines:
 fig.text(.06,y,left,fontsize=10.5,fontweight='bold',color='#344854')
 fig.text(.06,y-.022,right,fontsize=10.5,color='#344854')
 y-=.038

# Right lower brake detail, with annotation outside the diagram.
bx=fig.add_axes([.58,.17,.35,.21]);bx.set_xlim(-10,20);bx.set_ylim(1.5,18);bx.axis('off')
bx.plot([-3,-1,1.5,4.5,8.7],[9.6,11.2,12.8,13.7,13.8],color='#344854',lw=8,solid_capstyle='round')
bx.add_patch(Circle((-3,9.6),.55,facecolor='#344854',edgecolor='#344854',lw=1))
bx.add_patch(Rectangle((gx-.32,4.9),.64,10,facecolor='#fbfcfc',edgecolor='#344854',lw=1.3))
for z in np.arange(5.5,10.5,.6):bx.add_patch(Rectangle((gx-.10,z),.20,.25,facecolor='#344854',lw=0))
for z in [7.5,9.2,13.5]:bx.add_patch(Rectangle((gx+.32,z-.18),12.93-gx-.32,.36,facecolor='#fbfcfc',edgecolor='#344854',lw=.8))
bx.add_patch(Rectangle((11.8-.18,7.0),.36,4.7,facecolor='#fbfcfc',edgecolor='#344854',lw=.8))
bx.add_patch(Rectangle((12.55,13.5),.38,.75,facecolor='#fbfcfc',edgecolor='#344854',lw=.8))
bx.plot([15.5,15.5],[4.9,14.9],color='#6c797f',lw=.7)
bx.plot([14.5,16.5],[4.9,4.9],color='#6c797f',lw=.7);bx.plot([14.5,16.5],[14.9,14.9],color='#6c797f',lw=.7)
fig.text(.58,.382,'R02: SHORT PIVOTED CRANK',fontsize=12.5,fontweight='bold',color='#17354b')
fig.text(.58,.137,'Two lower bars, separate top grip; no long free tail.',fontsize=10.4,color='#344854')
fig.text(.58,.113,'Pivot ≈X −3, Z9.6 mm (±1.5 mm); sections estimated.',fontsize=10.4,color='#344854')
fig.text(.58,.087,'R01 long-crank interpretation superseded.',fontsize=10.4,fontweight='bold',color='#17354b')
fig.text(.06,.049,'Sources: BR OC001A / OCA T05 datums; Tom Smith, Mossend (2h8rHzj); Martyn Read, OCA112052b (XMqxxpv).',fontsize=9,color='#51636d')
fig.text(.06,.028,'Bartlett gallery text checked; individual Bartlett images unavailable. No photographer image is reproduced in this sheet.',fontsize=9,color='#51636d')
for ext in ['png','svg']:fig.savefig(out/f'Bass_DC112006_Photo_Geometry.{ext}',dpi=150)
plt.close(fig)
print(out/'Bass_DC112006_Photo_Geometry.json')
print(out/'Bass_DC112006_Photo_Geometry.png')
