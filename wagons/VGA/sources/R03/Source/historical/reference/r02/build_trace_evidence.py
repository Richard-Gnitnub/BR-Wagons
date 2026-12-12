#!/usr/bin/env python3
"""Reproduce measured-pixel VGA reference traces, without changing source images."""
from pathlib import Path
import json, csv, hashlib
import numpy as np
from PIL import Image
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
REF=ROOT/'reference'
GUIDE=ROOT/'guide/r02'
GUIDE.mkdir(parents=True,exist_ok=True)
SCALE=76.2
AXLES=np.array([[623.,1886.],[2946.,1908.]])
P=(AXLES[1,0]-AXLES[0,0])/(9000/SCALE)
SLOPE=(AXLES[1,1]-AXLES[0,1])/(AXLES[1,0]-AXLES[0,0])
CX=AXLES[:,0].mean()
INTERCEPT=AXLES[0,1]-SLOPE*AXLES[0,0]
AZ=460/SCALE

def oo(p):
    u,v=p
    return [(u-CX)/P, AZ+(SLOPE*u+INTERCEPT-v)/P]

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    photo=Image.open(REF/'VGA_210550_Hugh_Llewelyn.jpg')
    # A bounded affine alignment, not a claim of calibrated photogrammetry.
    ppm=12.;xmin=-95.;xmax=95.;zmax=54.
    off=CX+P*xmin
    coeff=(P/ppm,0,off,SLOPE*P/ppm,P/ppm,SLOPE*off+INTERCEPT-P*(zmax-AZ))
    aligned=photo.transform((int((xmax-xmin)*ppm),int(zmax*ppm)),Image.Transform.AFFINE,coeff,
                           resample=Image.Resampling.BICUBIC,fillcolor=(240,240,240))
    aligned.save(HERE/'210550_affine_aligned.png')
    fig,ax=plt.subplots(figsize=(16,5.7))
    ax.imshow(aligned,extent=[xmin,xmax,0,zmax],origin='upper')
    # Actual manually identified rib centre-lines; no model feature projection is substituted.
    ribs=[418,695,968,1236,1503,2095,2368,2640,2912,3185]
    rib_records=[]
    for u in ribs:
        top=[u,1195+.0108*(u-110)];bottom=[u,1692+.0090*(u-110)]
        q=np.array([oo(top),oo(bottom)])
        ax.plot(q[:,0],q[:,1],color='#00ced4',lw=.85,alpha=.9)
        rib_records.append({'source_pixels':[top,bottom],'oo_estimate_mm':q.tolist()})
    for a in AXLES:
        x,z=oo(a);ax.plot(x,z,'o',mec='white',mfc='#e34540',ms=5)
    ax.annotate('',xy=(9000/SCALE/2,3.4),xytext=(-9000/SCALE/2,3.4),arrowprops={'arrowstyle':'<->','color':'#fff17a','lw':1.5})
    ax.text(0,1.2,'9,000 mm prototype wheelbase = 118.110 mm OO',ha='center',color='#fff17a',fontsize=10,
            bbox={'facecolor':'#16242c','alpha':.8,'pad':3,'edgecolor':'none'})
    for u in [1793,1805,1822]:
        q=np.array([oo([u,1115]),oo([u,1712])]);ax.plot(q[:,0],q[:,1],color='#ffd35e',lw=.7)
    for line in [[[120,1733],[3410,1763]],[[120,1751],[3410,1781]]]:
        q=np.array([oo(x) for x in line]);ax.plot(q[:,0],q[:,1],color='#eb779d',lw=1)
    ax.set_xlim(xmin,xmax);ax.set_ylim(0,zmax)
    ax.set_xlabel('Longitudinal position, OO mm; X=0 halfway between axles')
    ax.set_ylabel('Approximate height, OO mm')
    ax.set_title('VGA 210550 — scaled side trace',fontsize=17,pad=12)
    ax.text(.01,.985,'Cyan: traced ribs  |  Yellow: centre-edge bands  |  Pink: visible lower rail lines',transform=ax.transAxes,
            va='top',fontsize=9,color='white',bbox={'facecolor':'#16242c','alpha':.85,'pad':4,'edgecolor':'none'})
    fig.text(.5,.017,'Hugh Llewelyn, Didcot, 1 May 2010, CC BY-SA 2.0. Affine axle-line alignment only; depth/parallax and vertical foreshortening remain.\nHorizontal scale uses the BR 9,000 mm wheelbase. This trace does not redefine the verified body envelope.',ha='center',fontsize=9)
    fig.tight_layout(rect=[0,.065,1,1]);fig.savefig(HERE/'210550_side_trace.png',dpi=180);plt.close(fig)

    rows_y=[1226,1258,1287,1319,1349,1380,1411,1443,1474,1505,1537,1568,1599,1630,1661]
    fig,axs=plt.subplots(1,3,figsize=(12.5,7.5),gridspec_kw={'width_ratios':[1,2.2,2.8]})
    ax=axs[0];ax.imshow(photo);ax.set_xlim(397,437);ax.set_ylim(1695,1205)
    for y in rows_y:
        ax.scatter([412,422],[y,y],s=10,edgecolors='#00cdd1',facecolors='none',linewidths=.7)
    ax.set_title('Paired fastener marks',fontsize=11);ax.set_xticks([]);ax.set_xlabel('Two columns');ax.set_ylabel('Source Y px')
    ax=axs[1];ax.imshow(photo);ax.set_xlim(340,930);ax.set_ylim(2010,1720)
    links=[[[463,1785],[410,1860]],[[790,1789],[842,1870]]]
    for l in links:
        q=np.array(l);ax.plot(q[:,0],q[:,1],'-o',c='#ffd35e',lw=1.5,ms=4)
    ax.scatter([623],[1886],c='#e34540',s=25)
    ax.set_title('Inclined long-link suspension',fontsize=11);ax.set_xlabel('Source X px');ax.set_ylabel('Source Y px')
    ax=axs[2];ax.imshow(photo);ax.set_xlim(1550,2100);ax.set_ylim(1960,1710)
    lever=np.array([[1680,1900],[2020,1788]]);keeper=np.array([[1960,1756],[1960,1858]])
    ax.plot(lever[:,0],lever[:,1],'-o',color='#ffd35e',lw=1.3,ms=4)
    ax.plot(keeper[:,0],keeper[:,1],'-o',color='#00cdd1',lw=1.3,ms=4)
    ax.set_title('Visible-side lever and keeper',fontsize=11);ax.set_xlabel('Source X px');ax.set_ylabel('Source Y px')
    fig.suptitle('VGA 210550 — fine-detail trace landmarks',fontsize=17)
    fig.text(.5,.02,'Original photograph: Hugh Llewelyn, CC BY-SA 2.0. Landmarks are manual estimates, not surveyed dimensions.\nThe dark lever-root mark is not a resolved pivot pin. Lower fastener rows are inferred; opposite-side lever layout remains unverified.',ha='center',fontsize=9)
    fig.tight_layout(rect=[0,.065,1,.95]);fig.savefig(HERE/'210550_detail_traces.png',dpi=180);plt.close(fig)

    confirm=Image.open(REF/'VGA_210650_Geof_Sheppard.jpg')
    fig,ax=plt.subplots(figsize=(10,4.5))
    ax.imshow(confirm);ax.set_xlim(580,800);ax.set_ylim(645,545)
    ax.set_xticks(range(580,801,20));ax.set_yticks(range(550,641,10));ax.grid(alpha=.25)
    ax.add_patch(plt.Rectangle((644,597),16,13,fill=False,lw=1.1,ls='--',ec='#ffd35e'))
    ax.scatter([760],[570],s=30,edgecolors='#ffd35e',facecolors='none',linewidths=1.2)
    ax.set_xlabel('Source X, pixels');ax.set_ylabel('Source Y, pixels')
    ax.set_title('VGA 210650 — lever-root corroboration',fontsize=15)
    fig.text(.5,.025,'Geof Sheppard, Didcot, 12 April 2015, CC BY-SA 4.0. Dashed box marks the uncertain visible root region.\nA faint pin-like mark lies above the lowest edge; the dark endpoint is not a surveyed mechanical pivot. No new scale fit is claimed.',ha='center',fontsize=8)
    fig.tight_layout(rect=[0,.09,1,1]);fig.savefig(HERE/'210650_lever_corroboration.png',dpi=180);plt.close(fig)

    drawing=Image.open(REF/'BR_VG001C_dimension_crop.png')
    dx0,dx1=1727.,2011.;dy0,dy1=655.,250.
    pxmm=(dx1-dx0)/(2730/SCALE);pymm=(dy0-dy1)/(3874/SCALE)
    def dy(z):return dy0-z*pymm
    def dxx(y):return (dx0+dx1)/2+y*pxmm
    barpixels=[510.,467.,415.,359.]
    barz=[(dy0-y)/pymm for y in barpixels]
    fig,ax=plt.subplots(figsize=(9,10))
    ax.imshow(drawing);ax.set_xlim(1660,2090);ax.set_ylim(680,225)
    for low,high in [(1794,1821),(1919,1947)]:
        ax.add_patch(plt.Rectangle((low,308),high-low,239,fill=False,lw=1.4,ec='#d94540'))
    for y,z in zip(barpixels,barz):
        ax.plot([1735,2004],[y,y],c='#008f9a',lw=1.1)
        ax.annotate(f'Z ≈ {z:.1f} mm',xy=(2006,y),xytext=(2030,y-3),fontsize=9,color='#006e77')
    for x in [1774,1967]:ax.plot([x,x],[312,490],c='#b58416',lw=1.3)
    ax.annotate('Broad upright faces\n≈ 3.4–3.5 mm',xy=(1807.5,405),xytext=(1670,280),fontsize=10,
                arrowprops={'arrowstyle':'->','color':'#d94540'},color='#b62e2e')
    ax.set_title('BR VG001C — end-framing trace',fontsize=17,pad=14)
    ax.set_xlabel('Source drawing X, pixels');ax.set_ylabel('Source drawing Y, pixels')
    fig.text(.5,.025,'Original BR diagram VG001C Issue 2; scan courtesy of Chris Dugdale / Barrowmore MRG.\nHorizontal calibration: 2,730 mm across overall-width endpoints. Vertical calibration: 3,874 mm from rail to crown.\nAxes calibrated separately; undimensioned framing is a raster estimate from a schematic diagram.',ha='center',fontsize=9)
    fig.tight_layout(rect=[0,.075,1,1]);fig.savefig(HERE/'VG001C_end_trace.png',dpi=180);plt.close(fig)

    # A report-sized version preserves the trace marks without clipping small
    # axis labels or call-outs when the full figure is reduced on an A4 page.
    fig=plt.figure(figsize=(4,5));ax=fig.add_axes([0,0,1,1])
    ax.imshow(drawing);ax.set_xlim(1715,2025);ax.set_ylim(660,238);ax.set_axis_off()
    for low,high in [(1794,1821),(1919,1947)]:
        ax.add_patch(plt.Rectangle((low,308),high-low,239,fill=False,lw=1.0,ec='#d94540'))
    for y in barpixels:ax.plot([1735,2004],[y,y],c='#008f9a',lw=.8)
    for x in [1774,1967]:ax.plot([x,x],[312,490],c='#b58416',lw=.9)
    fig.savefig(HERE/'VG001C_end_trace_compact.png',dpi=220);plt.close(fig)

    end=Image.open(REF/'VGA_210633_Hugh_Llewelyn.jpg')
    fig,ax=plt.subplots(figsize=(7,9))
    ax.imshow(end);ax.set_xlim(3235,3520);ax.set_ylim(1775,960)
    ax.annotate('Dark cap recess\nthrough-depth unresolved',xy=(3410,1080),xytext=(3280,1010),fontsize=10,color='#fff17a',arrowprops={'arrowstyle':'->','color':'#fff17a'})
    ax.annotate('Broad upright flange\nwith narrow web behind',xy=(3360,1415),xytext=(3270,1530),fontsize=10,color='#fff17a',arrowprops={'arrowstyle':'->','color':'#fff17a'})
    ax.annotate('Short cross-support\nand operating rod',xy=(3300,1300),xytext=(3260,1190),fontsize=10,color='#fff17a',arrowprops={'arrowstyle':'->','color':'#fff17a'})
    ax.set_title('VGA 210633 — exposed end detail',fontsize=15)
    ax.set_xlabel('Source X, pixels');ax.set_ylabel('Source Y, pixels')
    fig.text(.5,.025,'Hugh Llewelyn, Didcot, 1 May 2010, CC BY-SA 2.0.\nOblique photograph: confirms section relationships and operating detail.\nIt does not independently measure section depth or prove a through-opening.',ha='center',fontsize=9)
    fig.tight_layout(rect=[0,.075,1,1]);fig.savefig(HERE/'210633_end_detail_trace.png',dpi=180);plt.close(fig)

    records=[]
    def record(feature,evidence,source_px,target,uncertainty,notes):
        records.append({'feature':feature,'evidence_class':evidence,'source_landmarks_px':json.dumps(source_px),
                        'estimated_oo_mm':target,'approx_uncertainty_oo_mm':uncertainty,'implementation_note':notes})
    record('Intermediate rib face width','Photograph-scaled',[['width_px',14,18]],'0.71–0.92','0.15','Keep accepted 0.72 mm face. Depth cannot be solved from this view.')
    record('Fastener row pitch','Photograph-scaled / repeated pattern inferred',rows_y,round(float(np.diff(rows_y).mean()/P),3),'0.12','15 paired rows suggested; lower marks are weathered.')
    record('Fastener head diameter','Photograph-scaled / FDM adjusted',[['diameter_px',2,4]],'0.10–0.20','0.08','Suggested printed boss 0.30 mm diameter with 0.12 mm relief; deliberate enlargement.')
    record('Long-link upper pin offsets about left axle','Photograph-scaled',links,'−8.14 / +8.49','0.8','Links slope outwards at lower pin; preserve hidden module mount and bearing interfaces.')
    record('Long-link lower pin offsets about left axle','Photograph-scaled',links,'−10.83 / +11.13','0.8','Pinpoint/axle datums unchanged; this is cosmetic suspension geometry.')
    record('Main leaf half-length','Photograph-scaled / endpoint inferred',[[463,1785],[790,1789]],'≈8.5','1.0','R01 half-length 11.6 mm is overly long against the inspected primary side photographs.')
    record('Visible-side handbrake lever horizontal span','Photograph-scaled / root selection inferred',lever.tolist(),round((2020-1680)/P,3),'0.7','Visible root X−5.3 / grip X+12.0 mm about wagon centre. The root is a dark endpoint, not a resolved pivot pin. Opposite side not directly evidenced.')
    record('Visible-side lever root height','Photograph-scaled / root selection inferred',[[1680,1900]],round(oo([1680,1900])[1],3),'0.8','Approximate visible root datum; not a surveyed mechanical pivot. Independent 210650 image corroborates the low visible root but does not resolve the pin precisely.')
    record('Visible-side lever grip height','Photograph-scaled',[[2020,1788]],round(oo([2020,1788])[1],3),'0.7','Grip tip height above rail from the bounded axle-line calibration; perspective and depth uncertainty remain.')
    record('Visible-side handbrake keeper height','Photograph-scaled',keeper.tolist(),round(102/P,3),'0.4','Keeper X≈+8.9 mm; use a slotted upright.')
    for i,((lo,hi),name) in enumerate(zip([(1794,1821),(1919,1947)],['left','right'])):
        record(f'End upright {name} flange width','Drawing-raster scaled',[[lo,380],[hi,380]],round((hi-lo)/pxmm,3),'0.35','Broad flat outer face with narrower web; section depth remains inferred.')
        record(f'End upright {name} centre','Drawing-raster scaled',[[(lo+hi)/2,380]],round(((lo+hi)/2-(dx0+dx1)/2)/pxmm,3),'0.5','Use approximate symmetric ±8.0 mm baseline; raster asymmetry is not evidence of prototype asymmetry.')
    for i,(py,z) in enumerate(zip(barpixels,barz),1):
        record(f'End crossbar level {i}, low to high','Drawing-raster scaled',[[1735,py],[2004,py]],round(z,3),'0.6','Segment into outer and central bays; broad upright flanges interrupt visible bars.')
    record('End upper crossbar height','Drawing-raster scaled',[['height_px',12,14]],'1.5–1.8','0.3','Lower crossbars ≈0.6–0.8 mm; print section thickness is a separate allowance.')
    record('Operating rod transverse centres','Drawing-raster scaled',[[1774,400],[1967,400]],'≈±12.2','0.6','Wire stock 0.5 mm is a practical assembly choice, not measured prototype rod diameter.')
    record('Arched cap opening','Unresolved depth; outline corroborated',[['drawing outline',1820,270,1915,295]],'≈12 wide ×3 high','0.6','Dark photographs do not distinguish a through-opening from a deep recess. Retain editable blind recess.')
    with (GUIDE/'detail_trace_dimensions.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=records[0].keys());writer.writeheader();writer.writerows(records)
    data={
      'revision':'VGA R02','scope':'Manual pixel traces for fine-detail reconstruction; no survey or calibrated multi-view photogrammetry claimed.',
      'principal_datums':'Accepted VG001C explicit dimensions preserved. Undimensioned detail estimates do not override stated dimensions.',
      'side_calibration':{'source_file':'reference/VGA_210550_Hugh_Llewelyn.jpg','source_sha256':sha(REF/'VGA_210550_Hugh_Llewelyn.jpg'),
        'source_size_px':list(photo.size),'axle_centres_px':AXLES.tolist(),'prototype_wheelbase_mm':9000,'oo_wheelbase_mm':9000/SCALE,
        'pixels_per_oo_mm':P,'image_axle_line_slope':SLOPE,'x_origin_source_px':CX,'oo_axle_height_prototype_scaled_mm':AZ,
        'mapping':'X=(u−1784.5)/P; Z=460/76.2+(1886+(u−623)*22/2323−v)/P.',
        'limitations':['Nearly broadside image; only axle-line affine shear removed.','Depth/parallax, lens distortion and vertical foreshortening remain.','Wheel/axle plane differs from outer side-panel plane; detail estimates carry stated uncertainty.','Body endpoints aroundX120/3437 give168.65mm, approximately0.24% above168.241mm headstocks; useful corroboration only.']},
      'side_rib_traces':rib_records,'fastener_rows_source_y_px':rows_y,
      'suspension_link_traces_source_px':links,'suspension_link_traces_oo_mm':[[oo(q) for q in l] for l in links],
      'brake_lever_source_px':lever.tolist(),'brake_lever_oo_mm':[oo(q) for q in lever],
      'lever_landmark_interpretation':'The first210550 point(1680,1900) marks a dark visible root/endpoint, not a clearly resolved pivot-pin centre. Use approximately+/-0.8mm height uncertainty.210650 corroborates the low visible root; concealed fulcrum/linkage remain unresolved.',
      'keeper_source_px':keeper.tolist(),'keeper_oo_mm':[oo(q) for q in keeper],
      'end_drawing_calibration':{'source_file':'reference/BR_VG001C_dimension_crop.png','source_sha256':sha(REF/'BR_VG001C_dimension_crop.png'),
        'width_endpoints_source_x_px':[dx0,dx1],'prototype_width_mm':2730,'rail_crown_source_y_px':[dy0,dy1],'prototype_height_mm':3874,
        'pixels_per_oo_mm_x':pxmm,'pixels_per_oo_mm_z':pymm,'note':'Separate axis calibration accounts for raster/scan anisotropy. This is a schematic vehicle diagram, so undimensioned framing remains approximate.'},
      'dimensions':records,
      'sources':[
        {'title':'BR VG001C Issue2, Book320 Part4, page58','url':'http://www.barrowmoremrg.co.uk/BRBDocuments/Book320Part04Dugdale01_Issue.pdf','attribution':'Original BRB (Residual) Ltd; scan courtesy of Chris Dugdale / Barrowmore MRG'},
        {'title':'VGA No.210550','url':'https://www.flickr.com/photos/camperdown/46735691704/in/album-72157704738536361','commons_url':'https://commons.wikimedia.org/wiki/File:VGA_No.210550.jpg','creator':'Hugh Llewelyn','date':'2010-05-01','licence':'CC BY-SA2.0','licence_url':'https://creativecommons.org/licenses/by-sa/2.0/'},
        {'title':'VGA No.210633','url':'https://www.flickr.com/photos/camperdown/33582491198/in/album-72157704738536361','commons_url':'https://commons.wikimedia.org/wiki/File:VGA_No.210633.jpg','creator':'Hugh Llewelyn','date':'2010-05-01','licence':'CC BY-SA2.0','licence_url':'https://creativecommons.org/licenses/by-sa/2.0/'},
        {'title':'Didcot VGA210650','url':'https://commons.wikimedia.org/wiki/File:Didcot_-_VGA_210650.JPG','creator':'Geof Sheppard','date':'2015-04-12','licence':'CC BY-SA4.0','licence_url':'https://creativecommons.org/licenses/by-sa/4.0/'}],
      'source_access_notes':['Paul Bartlett gallery text was accessible on23November2026. Image-level access returned403; no Bartlett image is claimed inspected or reproduced.','Flickr photographer pages independently confirm the two2010 photo identities/dates. Their caption builder attribution is not used as technical authority.','VKA recoding/modified-journal references were not used to change VGA running interfaces.','No exact numbered late1980s condition is established by2010/2015 photographs.'],
      'derivative_licensing':'Annotated and affine-transformed derivatives of Hugh Llewelyn photographs retain attribution and CC BY-SA2.0. The210650 corroborating crop retains Geof Sheppard attribution and CC BY-SA4.0. Full original photographs remain unchanged in reference/.',
      'outputs':['reference/r02/210550_affine_aligned.png','reference/r02/210550_side_trace.png','reference/r02/210550_detail_traces.png','reference/r02/VG001C_end_trace.png','reference/r02/VG001C_end_trace_compact.png','reference/r02/210633_end_detail_trace.png','reference/r02/210650_lever_corroboration.png','guide/r02/detail_trace_dimensions.csv']
    }
    (GUIDE/'prototype_trace_evidence.json').write_text(json.dumps(data,indent=2)+'\n')
    (HERE/'README.txt').write_text('''VGA R02 — scaled reference tracing
===================================

The source photographs and original BR diagram crop remain unchanged one level
above this directory. These images add measured-pixel annotations and a bounded
affine alignment; they do not constitute a photogrammetric survey.

210550_side_trace.png and 210550_affine_aligned.png use the two axle centres and
the BR 9,000 mm wheelbase. The image axle line is sheared horizontal. X positions
are scale estimates. Z positions still include uncorrected foreshortening and
parallax; they do not replace the verified principal CAD datums.

210550_detail_traces.png records paired fastener marks, the inclined long links
and visible-side handbrake lever/keeper. The lower fastener rows are weathered;
completing the repetition is explicitly inferred. Opposite-side handbrake
arrangement is not established by this photograph.
The dark lever-root endpoint is not a clearly resolved pivot pin. Its estimated
height has approximately +/-0.8 mm uncertainty. The separate 210650 corroborating
crop supports the low visible root but does not establish concealed linkage.

VG001C_end_trace.png calibrates the drawing axes separately against its stated
2,730 mm width and 3,874 mm height. Undimensioned flange widths, support levels and
rod positions remain approximate because the vehicle diagram is schematic.
VG001C_end_trace_compact.png repeats the same traced marks for the A4 report.

210633_end_detail_trace.png supports section/depth relationships. A dark cap
opening cannot distinguish a through-hole from a blind recess. The exact flange
section depth and concealed operating mechanism remain unresolved.

Photographs: Hugh Llewelyn, Didcot, 1 May 2010, CC BY-SA 2.0.
https://creativecommons.org/licenses/by-sa/2.0/
210650_lever_corroboration.png is derived from Geof Sheppard's photograph,
Didcot, 12 April 2015, CC BY-SA 4.0.
https://creativecommons.org/licenses/by-sa/4.0/
Photographic derivatives retain their source licence and attribution. Source URLs,
pixel landmarks, transforms, hashes and uncertainty are in
../../guide/r02/prototype_trace_evidence.json. The original BR diagram is
attributed to BRB (Residual) Ltd / Chris Dugdale / Barrowmore MRG.

Run build_trace_evidence.py with Python 3, Pillow, numpy and matplotlib to
recreate the trace images and dimension records. No image-generation model,
mesh smoothing or fabricated photographic detail was used.
''')
    print(json.dumps({'trace_images':7,'dimension_rows':len(records),'pixels_per_oo_mm':P,'bar_z_mm':barz},indent=2))

if __name__=='__main__':main()
