from pathlib import Path
import numpy as np, json, math
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
P=Path(__file__).resolve().parent

def trace(f, top, axles, points, width=1800, height=1200, plane_y=-1.5):
    cx,cy=width/2,height/2
    K=np.array([[f,0,cx],[0,f,cy],[0,0,1.]])
    def line(p,q):return np.cross(np.r_[p,1],np.r_[q,1])
    v=np.cross(line(*top),line(*axles));v=v/v[2]
    ki=np.linalg.inv(K);rx=ki@v;rx/=np.linalg.norm(rx)
    vzx=cx;vzy=cy-((v[0]-cx)*(vzx-cx)+f*f)/(v[1]-cy)
    rz=ki@np.array([vzx,vzy,1]);rz/=np.linalg.norm(rz)
    if rz[1]>0:rz=-rz
    ry=np.cross(rz,rx);R=np.column_stack((rx,ry,rz))
    q1=ki@np.r_[axles[0],1];q2=ki@np.r_[axles[1],1]
    a,b=np.linalg.lstsq(np.column_stack((q1,-q2)),-rx*73,rcond=None)[0]
    t=a*q1+rx*36.5-rz*7;cam=-R.T@t
    def ray(xy):
        dr=R.T@ki@np.r_[xy,1];s=(plane_y-cam[1])/dr[1];return cam+s*dr
    coords={k:ray(xy).tolist() for k,xy in points.items()}
    return {'focal_px_at_1800_width':f,'principal_point_px':[cx,cy], 'longitudinal_vanishing_point_px':v[:2].tolist(),'vertical_vanishing_point_px':[vzx,vzy], 'camera_model_mm':cam.tolist(),'image_landmarks_px':points,'traced_coordinates_mm':coords}

points1={'top_left':[269,219],'top_right':[1558,306],'belt_left':[399,496],'belt_right':[1443,498],'fold_left':[600,495],'fold_left_kink':[554,424],'headstock_left':[215,635],'headstock_right':[1555,596],'axle_left':[490,789],'axle_right':[1391,724]}
points2={'top_left':[254,216],'top_right':[1748,439],'belt_left':[385,570],'belt_right':[1577,643],'fold_left':[629,561],'fold_left_kink':[581,480],'headstock_left':[133,715],'headstock_right':[1770,789],'axle_left':[457,928],'axle_right':[1634,930]}
a=trace(17*6825.938566552901/25.4*(1800/6000),[points1['top_left'],points1['top_right']],[points1['axle_left'],points1['axle_right']],points1)
b=trace(18*5315.436241610738/25.4*(1800/4752),[points2['top_left'],points2['top_right']],[points2['axle_left'],points2['axle_right']],points2)
def dims(t):
    q=t['traced_coordinates_mm'];return {'top_length_mm':q['top_right'][0]-q['top_left'][0],'top_height_mm':((q['top_left'][2]+q['top_right'][2])/2),'belt_span_mm':q['belt_right'][0]-q['belt_left'][0],'belt_height_mm':(q['belt_left'][2]+q['belt_right'][2])/2,'headstock_span_check_mm':q['headstock_right'][0]-q['headstock_left'][0],'fold_longitudinal_extent_left_mm':q['fold_left'][0]-q['belt_left'][0]}
a['derived_estimates']=dims(a);b['derived_estimates']=dims(b)
model={'scale_denominator':76.2,'wheelbase_mm':73.,'over_headstocks_mm':105.,'over_buffers_mm':118.6666666667,'body_top_length_mm':100.,'body_top_z_mm':42.5,'belt_z_mm':26.,'end_slope_deg':60.,'belt_length_mm':100-2*(42.5-26)/math.tan(math.radians(60)),'shell_width_mm':33.5,'lower_corner_chamfer_x_mm':13.,'lower_corner_chamfer_y_mm':8.,'top_corner_chamfer_mm':.8,'discharge_chutes':3}
sources=[
 {'id':'S01','name':'Science Museum Group: prototype HAA 350000','url':'https://collection.sciencemuseumgroup.org.uk/objects/co207788/prototype-british-railways-merry-go-round-hopper-coal-wagon-1964','supports':'29 ft 8 in over buffers; 9 ft overall width; prototype identity. Width is not established specifically as shell width.'},
 {'id':'S02','name':'Polach et al. (2007), Computer simulations of the coal wagon laboratory kinematic excitation','url':'https://experimentalni-mechanika.cz/en/konference/konference/2007.html?download=574%3Acomputer-simulations-of-the-coal-wagon-laboratory-kinematic-excitation','supports':'Indexed PDF drawing Fig.5 reads 18 ft 3 in wheelbase and 26 ft 3 in headstocks. Pixel retrieval failed; dimensions remain text-extraction evidence, not a visually verified drawing. Extracted buffer length conflicts with S01/S04 and was rejected.'},
 {'id':'S03','name':'RAIB Report 02/2008, King Edward Bridge derailment','url':'https://assets.publishing.service.gov.uk/media/547c9032e5274a428d00017f/R022008_080131_King_Edward_Bridge.pdf','supports':'p11 para29: three discharge chutes, welded chassis, riveted hopper; Figure3. Paras78/80 use 5562mm wheelbase; para86 has inconsistent 5662mm.'},
 {'id':'S04','name':'EWS Stuart Boner, Making way for freight seminar, slides9 and11','url':'https://www.rcea.org.uk/ClientArea/files/Past_Seminars/MakingWayforFreightSeminar2003/Stuart_Boner.pdf','supports':'Operator photograph slide9; slide11 HAA length9.04m and end slope60 degrees.'},
 {'id':'S05','name':'National Wagon Preservation Group, Project MGR','url':'https://www.nwpg.co.uk/about-1-1','supports':'Owner photographs of350002,354966,351500; historical identities but original/replacement body status not certified.'},
 {'id':'S06','name':'Paul Bartlett: HAA before1981 and after1980 galleries','url':'https://paulbartlett.zenfolio.com/brhaapre80','related_url':'https://paulbartlett.zenfolio.com/brhaapost80','supports':'Technical drawings exist in published1987/2011/2022 works. Gallery text retrieved but direct pixels unavailable403; these galleries were not used for the numerical trace.'}
]
meta={'status':'Photo-derived engineering estimates; not survey or drawing-certified dimensions.','units':'model mm at1:76.2','model_proposal':model,'photo_350002':a,'photo_354966':b,'source_urls':sources,'uncertainty':{'top_length_mm_plusminus':2,'top_height_mm_plusminus':2,'belt_length_mm_plusminus':2,'shell_width_mm_plusminus':1.5,'fold_x_mm_plusminus':2,'fold_y_mm_plusminus':3},'assumptions':['Principal point at image centre, square pixels, zero skew; no lens-distortion calibration.','Focal length and focal-plane pixel density read from original JPEG EXIF.','Wheelbase73mm sets longitudinal scale. Axle-cap height7mm is engineering wheelset assumption.','Side trace plane1.5mm outboard of axle-cap plane.','Top rim and axle-centre lines determine longitudinal vanishing point; vertical vanishing point constrained by orthogonality and centre x.','Different physical planes cause parallax, particularly folded corner endpoints and headstocks.','Model represents a standard open HAA with a mixed-source photographed body condition; no number or as-built body claim.','Source photographs are intermediate only. Final evidence plot contains traced line geometry, not copied photographs.']}
(P/'trace_evidence.json').write_text(json.dumps(meta,indent=2))

plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10})
fig=plt.figure(figsize=(14,8.5),facecolor='white')
gs=fig.add_gridspec(2,2,height_ratios=[3,1.5],width_ratios=[2.25,1],hspace=.37,wspace=.25)
ax=fig.add_subplot(gs[0,0]);ax.set_aspect('equal');ax.set_xlim(-61,61);ax.set_ylim(-3,49)
# Model silhouette showing end slope and belt. Chutes/running gear are excluded from this trace check.
L=model['body_top_length_mm']/2;B=model['belt_length_mm']/2
ax.plot([-L,L,B,-B,-L],[42.5,42.5,26,26,42.5],color='#162b40',lw=2.2,label='R01 model outline')
ax.plot([-B+13,-L],[26,42.5],color='#162b40',lw=1.2);ax.plot([B-13,L],[26,42.5],color='#162b40',lw=1.2)
ax.plot([-52.5,52.5],[17.6,17.6],color='#52606d',lw=1.2)
ax.axhline(0,color='#777',lw=.8)
for x in [-36.5,36.5]:ax.add_patch(plt.Circle((x,7),7,fill=False,lw=.9,color='#777'))
colors=['#006d77','#c55e15']
for t,col,label in [(a,colors[0],'350002 photo trace'),(b,colors[1],'354966 independent trace')]:
 q=t['traced_coordinates_mm'];xmid=(q['top_left'][0]+q['top_right'][0])/2
 v=np.array([q[k] for k in ['top_left','top_right','belt_right','belt_left','top_left']]);v[:,0]-=xmid
 ax.plot(v[:,0],v[:,2],ls='--',lw=1.2,marker='o',ms=3,color=col,label=label)
 ax.plot([q['top_left'][0]-xmid,q['fold_left'][0]-xmid],[q['top_left'][2],q['fold_left'][2]],color=col,ls=':',lw=1)
ax.set_xlabel('Longitudinal position (model mm)');ax.set_ylabel('Height above rail (model mm)')
ax.grid(alpha=.12);ax.legend(loc='lower center',bbox_to_anchor=(.5,-.39),ncol=1,frameon=False,fontsize=9)
ax.set_title('Side geometry: two independent photographic traces',loc='left',weight='bold',pad=14)
ax.text(-59,46,'Finescale geometry at 1:76.2',fontsize=9,color='#555')

ax2=fig.add_subplot(gs[0,1]);ax2.axis('off');ax2.set_title('Numerical comparison',loc='left',weight='bold',pad=14)
rows=[['Dimension','350002','354966','Model'],['Top length','100.3','99.5','100.0'],['Top height','42.4','41.7','42.5'],['Belt span','81.6','74.0*','80.95'],['Belt height','26.0','24.7*','26.0'],['Headstock check','104.7','99.6*','105.0']]
table=ax2.table(cellText=rows[1:],colLabels=rows[0],cellLoc='left',colLoc='left',bbox=[0,.38,1,.60],colWidths=[.42,.2,.2,.18]);table.auto_set_font_size(False);table.set_fontsize(9)
for (r,c),cell in table.get_celld().items():
 cell.set_edgecolor('#d8dee5');cell.set_linewidth(.5)
 if r==0:cell.set_facecolor('#162b40');cell.set_text_props(color='white',weight='bold')
 else:cell.set_facecolor('#f1f5f8' if r%2 else 'white')
ax2.text(0,.30,'All values in model mm.\n* Oblique corner/headstock parallax limits\nthese checks; do not average them.',ha='left',va='top',fontsize=9,color='#555',linespacing=1.5)
ax2.text(0,.12,'Working uncertainty: ±2 mm for traced\nlengths/heights. Shell width and the\ntransverse corner fold remain estimates.',ha='left',va='top',fontsize=9,color='#555',linespacing=1.5)

ax3=fig.add_subplot(gs[1,:]);ax3.axis('off')
notes=[('Calibration','Wheelbase 73.0 mm; original photo EXIF focal length; perspective correction using longitudinal and vertical vanishing points.'),('Checks','350002 headstock trace gives 104.7 mm against 105.0 mm. Operator evidence supports 60° end slopes; RAIB specifies three chutes.'),('Limits','Axle-cap height 7.0 mm and side-plane offset 1.5 mm are engineering assumptions. Lens distortion was not calibrated.'),('Identity','Standard open HAA; mixed-source photographed condition. No vehicle number or as-built body claim.'),('Sources','NWPG Project MGR photographs; EWS Stuart Boner seminar; RAIB Report 02/2008; Science Museum Group 350000 record.')]
for i,(head,body) in enumerate(notes):
 y=.98-i*.19;ax3.text(0,y,head,weight='bold',va='top',fontsize=10,color='#162b40');ax3.text(.115,y,body,va='top',fontsize=9.5,color='#333')
fig.suptitle('HAA hopper | scaled photography evidence',x=.06,ha='left',fontsize=20,weight='bold',color='#162b40')
fig.text(.06,.015,'Derived linework only. Source photographs remain in the research working set. | 24 November 2026',fontsize=9,color='#666')
fig.subplots_adjust(top=.88,bottom=.07,left=.06,right=.97)
fig.savefig(P/'trace_evidence.png',dpi=160);fig.savefig(P/'trace_evidence.svg')
print(json.dumps({'photo1':a['derived_estimates'],'photo2':b['derived_estimates'],'outputs':['trace_evidence.json','trace_evidence.png','trace_evidence.svg']},indent=2))
