from pathlib import Path
import argparse,json,math
import numpy as np
from scipy.optimize import least_squares
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch,Polygon,Rectangle
parser=argparse.ArgumentParser(description='Reproduce the recorded BR VE001B end trace from retained measured coordinates.')
parser.add_argument('--output',type=Path,default=Path(__file__).resolve().parent.parent/'evidence',help='Output directory for research JSON, PNG and SVG; defaults to ../evidence relative to this script.')
p=parser.parse_args().output.resolve()
p.mkdir(parents=True,exist_ok=True)
# Read from the 2200 x 1556 rendering of BR VE001B (not a fabrication drawing).
cal={'source_image':'research_vea/ve001b.png','image_dimensions_px':[2200,1556],
 'vertical_crown_pixel_y':504.0,'vertical_rail_pixel_y':1037.0,'total_height_prototype_mm':3603,
 'horizontal_overall_width_left_px':1571.0,'horizontal_overall_width_right_px':1960.0,
 'overall_width_prototype_mm':2590,'scale':76.2,
 'note':'Independent X/Y calibration of scanned overview drawing. Pixel coordinates manually read to about 1-3 px. Alternative labelled-span calibration differs by about 1%; traced figures are approximate, not labelled construction dimensions.'}
zfac=3603/76.2/(1037-504);yfac=2590/76.2/(1960-1571);cx=(1571+1960)/2
cal.update({'vertical_OO_mm_per_pixel':zfac,'horizontal_OO_mm_per_pixel':yfac,'horizontal_centre_pixel_x':cx})
def yz(x,y): return [(x-cx)*yfac,(1037-y)*zfac]
lowpx=[830.5,814.5,799.0,780.5,764.5,747.25,730.75,714.0]
uppx=[685.75,668.0,650.5,630.75,609.5]
splitpx=[594.5,579.5,564.25]
lowz=[round(yz(cx,y)[1],3) for y in lowpx];upz=[round(yz(cx,y)[1],3) for y in uppx];splitz=[round(yz(cx,y)[1],3) for y in splitpx]
roofpix=[(1583,559),(1600,552),(1640,535),(1680,521),(1720,510),(1767,504),(1810,507),(1850,518),(1890,534),(1930,552),(1957,562)]
rp=np.array([yz(*xy) for xy in roofpix]);fit=least_squares(lambda q:np.linalg.norm(rp-q[:2],axis=1)-q[2],[0,18,29]);roof_fit={'centre_yz_mm':fit.x[:2].tolist(),'radius_mm':float(fit.x[2]),'rms_radial_residual_mm':float(np.sqrt(np.mean(fit.fun**2))),'max_sampled_radial_residual_mm':float(abs(fit.fun).max()),'note':'Only fit to the manually picked overview-drawing outline. Existing dimensioned roof crown is retained; this does not prove full-size roof section.'}
rows=[]
for j,z in enumerate(lowz):rows.append({'feature':'lower_rib_'+str(j+1),'pixel_y':lowpx[j],'R01_z_mm':round(18.65+1.47*j,3),'diagram_trace_z_mm':z,'proposed_z_mm':round(18.3+1.47*j,3)})
for j,z in enumerate(upz):rows.append({'feature':'upper_full_rib_'+str(j+1),'pixel_y':uppx[j],'R01_z_mm':round(31.1+1.6*j,3),'diagram_trace_z_mm':z,'proposed_z_mm':[31.15,32.75,34.30,36.05,37.95][j]})
for j,z in enumerate(splitz):rows.append({'feature':'upper_split_rib_'+str(j+1),'pixel_y':splitpx[j],'R01_z_mm':[39.15,40.60,42.05][j],'diagram_trace_z_mm':z,'proposed_z_mm':[39.25,40.60,41.95][j]})
result={'task':'Independent R02 VEA end fidelity review','status':'Research and implementation suggestions; proposed dimensions are not a report of completed CAD changes',
'calibration':cal,'sources':[
 {'id':'BR_VE001B','file':'research_vea/ve001b.png','url':'http://www.barrowmoremrg.co.uk/BRBDocuments/Book320part4Issue.pdf','role':'Primary BR overview diagram, PDF page 52, issue 3. Dimension labels govern principal dimensions; unlabelled detail is approximate.'},
 {'id':'BR_VE001D','file':'research_vea/ve001d.png','url':'http://www.barrowmoremrg.co.uk/BRBDocuments/Book320part4Issue.pdf','role':'Primary BR overview diagram, PDF page 53. Simpler end outline omits corrugations; not evidence of smooth end construction.'},
 {'id':'VEA230079_1987','file':'research_vea/230079_JohnDedman_19870409.jpg','url':'https://www.flickr.com/photos/johndedman/53480103577','role':'John Dedman, Salisbury 9 April 1987. Governs selected revenue-era condition; broad end visible.'},
 {'id':'VEA230038_1983','file':'research_vea/230038_SteveJones_198303.jpg','url':'https://www.modelrailways.co.uk/directory/vehicledetails/3142985/vea_vanwide_van','role':'Steve Jones, Duddeston March 1983. Strong supporting broad end view; lower corner partly obstructed.'},
 {'id':'B783739_preserved','file':'work/r02/reference/B783739_HughLlewelyn_CC_BY_SA_2.jpg','url':'https://commons.wikimedia.org/wiki/File:217_No.B783739.jpg','role':'Hugh Llewelyn, preserved vacuum Vanwide. High-resolution shared body construction only; no inference of VEA brakes or buffers.'},
 {'id':'B783717_preserved','file':'work/r02/reference/B783717_HughLlewelyn_CC_BY_SA_2.jpg','url':'https://commons.wikimedia.org/wiki/File:217_No.B783717_-_32693874097.jpg','role':'Hugh Llewelyn, preserved vacuum Vanwide. Confirms bonnet mouth/cheeks and pressed ribs; body construction only.'},
 {'id':'230380_preserved','file':'reference/4228_awaiting_delivery.jpg','url':'https://www.bluebell-railway.co.uk/bluebell/wagon/b783270.html','role':'Later WGB4228/230380 condition. Supporting retained body construction, not authoritative 1980s fittings.'}
],
'conclusions':[
 'Retain the 16-row end pattern: eight lower, five complete upper, three split around bonnet. Supported by both VEA era photographs and BR VE001B.',
 'Replace narrow round beads with broader pressed-rib footprints and gently sloping rounded shoulders. High-resolution preserved body is consistent with era photographs; exact cross-section is not dimensioned.',
 'Widen bonnet to about 10.5 mm and increase lower projection to about 2.7-3.0 mm. Retain plain sloping face, triangular cheeks and genuinely open lower mouth.',
 'Add gable-arch fasteners and a continuous dense lap fixing line; R01 missing arch line and had an unnatural central gap in lap fixings.',
 'Do not add the end label board for the chosen 230079 condition: 1987 photograph shows uninterrupted lower corrugations. Schematic diagram rectangle is insufficient to override this photographic evidence.',
 'VE001D simplified end is not a separate smooth-end variant; do not erase corrugations.'
],
'row_placement_comparison':rows,
'feature_comparison':[
 {'feature':'full_rib_outer_span','R01_mm':29.64,'diagram_trace_mm':round((1934-1607)*yfac,3),'proposed_mm':28.8,'uncertainty_mm':0.3,'basis':'Unlabelled end outline plus photographs; additional corner margin improves fidelity.'},
 {'feature':'rib_vertical_footprint','R01_mm':0.64,'diagram_trace_mm':round(10*zfac,3),'proposed_mm':0.90,'uncertainty_mm':0.12,'basis':'Approx 9-11 px outlined rib height; photographs show broad shoulders.'},
 {'feature':'rib_front_plateau_height','R01_mm':0.0,'proposed_mm':0.44,'uncertainty_mm':0.15,'basis':'Manufacturing interpretation of visibly pressed profile; not measured section.'},
 {'feature':'rib_relief_from_end_plane','R01_mm':0.36,'proposed_mm':0.28,'uncertainty_mm':0.1,'basis':'Photographic interpretation; exact depth unavailable.'},
 {'feature':'middle_lap_centre_Z','R01_mm':30.29,'diagram_trace_mm':round(yz(cx,701.5)[1],3),'proposed_mm':29.75,'uncertainty_mm':0.5,'basis':'Overview drawing trace plus perspective-limited era photographs.'},
 {'feature':'bonnet_width','R01_mm':9.2,'diagram_trace_mm':round((1830-1710)*yfac,3),'proposed_mm':10.5,'uncertainty_mm':0.7,'basis':'End diagram trace and era-photo proportions.'},
 {'feature':'bonnet_top_Z','R01_mm':45.15,'diagram_trace_mm':round(yz(cx,525)[1],3),'proposed_mm':45.5,'uncertainty_mm':0.4,'basis':'End diagram; excludes roof crown.'},
 {'feature':'bonnet_lower_mouth_Z','R01_mm':39.2,'diagram_trace_mm':round(yz(cx,597)[1],3),'proposed_mm':39.2,'uncertainty_mm':0.35,'basis':'Retain accepted lower mouth height within tracing uncertainty.'},
 {'feature':'bonnet_lower_projection_from_end','R01_mm':2.0,'proposed_mm':2.8,'uncertainty_mm':0.6,'basis':'Oblique VEA photographs; corroborating preserved original-body detail. No labelled depth.'},
 {'feature':'lap_fixing_count','R01':16,'proposed':23,'basis':'Approximate visual count and continuous spacing. Counts not dimensioned; avoid claiming exact vehicle-specific riveting schedule.'}
],
'implementation':{
 'rib_native_construction':'Use two or three same-axis capsule sketches and a native Part::Loft; base footprint slightly embedded into end wall. Retain this construction in FCStd, not frozen replacement solids.',
 'full_rib':{'end_sx_values':[-1,1],'rear_plane_abs_X_mm':34.97,'rear_capsule_total_span_Y_mm':28.8,'rear_capsule_height_Z_mm':0.90,'front_plane_abs_X_mm':35.28,'front_capsule_total_span_Y_mm':28.35,'front_capsule_height_Z_mm':0.44,'optional_shoulder_plane_abs_X_mm':35.18,'optional_shoulder_height_Z_mm':0.66,'note':'Dimensions give relief over end plane X=35; footprints describe the entire capsule including rounded ends. Avoid a spherical cap/cylinder seam or knife edge. Part fusion must remain valid.'},
 'split_rib':{'outer_extent_abs_Y_mm':14.4,'inner_extent_abs_Y_mm':5.6,'footprint_height_mm':0.90,'front_plateau_height_mm':0.44,'relief_mm':0.28,'note':'Shorten each side to clear widened 10.5-mm bonnet; preserve small visible gap.'},
 'bonnet_positive_X_profile':{'outer_profile_XZ_mm':[[34.96,39.2],[37.8,39.2],[35.14,45.5],[34.96,45.5]],'overall_width_Y_mm':10.5,'recommended_cheek_thickness_mm':0.35,'recommended_face_thickness_mm':0.30,'note':'Mirror X for opposite end. Inner cutter must reach below Z39.2 to open mouth. End-wall aperture ends at X35.03, not through sloped exterior.'},
 'lap_fixings':{'centre_Z_mm':29.75,'Y_coordinates_mm':[round(-14.6+i*29.2/22,4) for i in range(23)],'head_radius_mm':0.12,'head_relief_mm':0.16,'note':'Minor manufacturing allowance; shallow domed or flat indications acceptable.'},
 'arch_fixings':{'Y_coordinates_mm':[-14.4,-13.2,-11.7,-10.2,-8.7,-7.2,-5.7,5.7,7.2,8.7,10.2,11.7,13.2,14.4],'Z_formula':'Roof_CentreZ + sqrt((Roof_Radius - RoofThickness - JointClearance - 0.45 mm)^2 - Y^2)','head_radius_mm':0.12,'head_relief_mm':0.16,'note':'Follow actual gable geometry and skip central hood area. Check no roof clash at outermost fixings.'},
 'rib_face_fixings':{'candidate_Z_rows_mm':[31.15,37.95,22.71],'candidate_Y_positions_mm':[-13.7,-9.2,-4.6,0,4.6,9.2,13.7],'head_radius_mm':0.10,'head_relief_mm':0.12,'note':'Several fasteners are visible on these bands in high-resolution original-body photos and weakly in era views. Treat arrangement as inferred; no claim of exact number or hidden-side matching.'},
 'headstock_and_buffers':{'preserve_dimensioned_mm':{'headstock_length':70.0,'buffer_face_projection':620/76.2,'buffer_centres_transverse':1714/76.2,'buffer_centre_Z':1048/76.2,'buffer_head_diameter':330/76.2},'detail_options':['Retain four buffer mounting bolts per baseplate; ease plate corners if native feature remains stable.','A native annular buffer gland/collar can refine the simple R01 cylindrical housing, but barrel step lengths are photographic estimates.','Keep bought screw-coupling interface and separate cosmetic hook distinct; BR VE001B calls for screw coupling, VE001D instanter.','Do not copy preserved vacuum buffer/brake fittings into the selected air-braked VEA condition.']}
},
'roof_trace_fit':roof_fit,
'roof_trace_points_pixel_xy':roofpix,
'roof_trace_points_model_YZ_mm':rp.tolist(),
'not_verified':['Measured original pressed-rib cross-section','Exact bonnet sheet thickness/projection','Vehicle-specific rivet schedule on obscured end','Label-board fitting on other VEA identities','Physical survival of sub-0.3-mm relief in selected resin and support orientation']}
(p/'research_ends.json').write_text(json.dumps(result,indent=2))
# Independent schematic trace; this is not a CAD render or claimed fabrication drawing.
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10})
fig,ax=plt.subplots(figsize=(10,11),layout='constrained');ax.set_aspect('equal');ax.set_xlim(-24,26);ax.set_ylim(10,51)
bodyw=2400/76.2;side=41.55;ax.plot([-bodyw/2,-bodyw/2,bodyw/2,bodyw/2],[side,16,16,side],color='#55646f',lw=1.3)
ax.plot(rp[:,0],rp[:,1],'-o',color='#22577a',lw=1.7,ms=3,label='Traced roof outline')
for z in lowz+upz:
 ax.add_patch(FancyBboxPatch((-14.3,z-.44),28.6,.88,boxstyle='round,pad=0,rounding_size=.44',facecolor='#dce7ee',edgecolor='#466577',lw=.8))
for z in splitz:
 for y0 in [-14.3,5.6]:ax.add_patch(FancyBboxPatch((y0,z-.44),8.7,.88,boxstyle='round,pad=0,rounding_size=.44',facecolor='#dce7ee',edgecolor='#466577',lw=.8))
ax.add_patch(Rectangle((-5.25,39.2),10.5,6.3,fill=False,edgecolor='#914c7e',lw=1.6))
ax.plot([-15.75,15.75],[29.75,29.75],color='#914c7e',lw=1.3)
ax.scatter([-14.6+i*29.2/22 for i in range(23)],[29.75]*23,s=5,color='#914c7e')
ax.add_patch(Rectangle((-16.14,12.4),32.28,3.6,fill=False,edgecolor='#55646f',lw=1.0))
for y in [-1714/152.4,1714/152.4]:ax.add_patch(plt.Circle((y,1048/76.2),330/152.4,fill=False,color='#55646f',lw=1.2))
for z,t in [(47.283,'47.283 crown'),(16.0,'16.000 floor'),(13.753,'13.753 buffer centre')]:
 ax.annotate(t,xy=(17 if z>40 else 16.2,z),xytext=(20,z+.3),ha='left',va='center',fontsize=9,arrowprops={'arrowstyle':'-','color':'#758491'},color='#334553')
ax.annotate('Bonnet\n10.5 × 6.3 mm\n(approximate)',xy=(5.25,43.1),xytext=(19,43.5),arrowprops={'arrowstyle':'-','color':'#914c7e'},ha='left',fontsize=9,color='#743a65')
ax.annotate('3 split rows',xy=(-14.3,40.55),xytext=(-22,43),ha='center',fontsize=9,arrowprops={'arrowstyle':'-','color':'#466577'})
ax.annotate('5 full rows',xy=(-14.3,34.3),xytext=(-22,35),ha='center',fontsize=9,arrowprops={'arrowstyle':'-','color':'#466577'})
ax.annotate('Lap ≈ 29.75 mm',xy=(15,29.75),xytext=(18,31),ha='left',fontsize=9,arrowprops={'arrowstyle':'-','color':'#914c7e'},color='#743a65')
ax.annotate('8 lower rows',xy=(-14.3,23),xytext=(-22,23),ha='center',fontsize=9,arrowprops={'arrowstyle':'-','color':'#466577'})
ax.annotate('No label board on\n230079 in 1987',xy=(10.5,19.7),xytext=(18,22),ha='left',fontsize=9,arrowprops={'arrowstyle':'-','color':'#758491'},color='#334553')
ax.set_xlabel('Y across vehicle / OO model millimetres');ax.set_ylabel('Z above rail / OO model millimetres');ax.grid(color='#e9ecef',lw=.7);ax.set_axisbelow(True)
ax.set_title('VEA end study — traced BR VE001B proportions',loc='left',fontsize=16,pad=14)
fig.text(.08,.005,'Scale 1:76.2. Principal dimensions use BR labels; unlabelled detail is an approximate trace.\nCalibrated from 2,200 × 1,556 px rendering: 0.08738 mm/px horizontal; 0.08871 mm/px vertical.\nCorrugation section, bonnet depth and rivet arrangement remain photographic interpretations.\nSource: BR VE001B issue 3, Book 320 p52 (J. D. Faulkner / Barrowmore MRG); 230079, John Dedman, 1987.',fontsize=8,color='#52616b')
fig.savefig(p/'VE001B_end_trace.png',dpi=180,bbox_inches='tight');fig.savefig(p/'VE001B_end_trace.svg',bbox_inches='tight')
print('Rows',json.dumps(rows));print('Roof',roof_fit);print('Saved',p/'research_ends.json')
