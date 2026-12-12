#!/usr/bin/env python3
"""Inspect delivered STL sections and nominal-grid samples for a resin candidate.

All print STLs are intersected at 0.05 mm Z spacing. Selected native-feature
windows are sampled on four phases of a 0.035 mm XY grid. This is a geometric
diagnostic, not PreForm, exposure simulation, support design or print approval.
Requires Python 3.11+, NumPy and Matplotlib. No meshing or repair is performed.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import re
import struct
import time
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection

LAYER_MM = .05
GRID_MM = .035
TIE_OFFSET_MM = 1e-7
ENDPOINT_DECIMALS = 9
SCOPE = ('Actual delivered-mesh geometry only. Sections and binary point samples '
         'do not simulate exposure, cure, anti-aliasing, optics, shrinkage, paint, '
         'supports, peel forces or material strength. No PreForm job or Formlabs '
         'process qualification is claimed.')


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def write(path, value):
    Path(path).write_text(json.dumps(value,indent=2)+'\n')


def load_stl(path):
    """Read the exact delivered coordinates, without welding or repair."""
    blob = Path(path).read_bytes()
    count = struct.unpack_from('<I',blob,80)[0] if len(blob)>=84 else -1
    if count>=0 and len(blob)==84+50*count:
        dtype = np.dtype([('normal','<f4',(3,)),('vertices','<f4',(3,3)),('attribute','<u2')])
        triangles = np.frombuffer(blob,dtype=dtype,count=count,offset=84)['vertices'].astype(np.float64)
    else:
        values = re.findall(rb'\bvertex\s+([^\s]+)\s+([^\s]+)\s+([^\s]+)',blob)
        triangles = np.asarray(values,dtype=np.float64).reshape(-1,3,3)
    if not len(triangles) or not np.isfinite(triangles).all():
        raise ValueError('Empty or non-finite STL: '+str(path))
    return triangles


class Sectioner:
    def __init__(self,triangles):
        self.triangles=triangles
        self.low=triangles[:,:,2].min(axis=1)
        self.high=triangles[:,:,2].max(axis=1)
        self.bounds=[triangles.min(axis=(0,1)),triangles.max(axis=(0,1))]

    def section(self,z):
        tri=self.triangles[(self.low<z)&(self.high>z)]
        if not len(tri): return np.empty((0,2,2)), {'segments':0,'bad_endpoint_degrees':0,'area_mm2':0.,'closed':True}
        first=tri[:,[0,1,2],:]; second=tri[:,[1,2,0],:]
        crossing=(first[:,:,2]>z)!=(second[:,:,2]>z)
        if not np.all(crossing.sum(axis=1)==2):
            raise RuntimeError('Non-generic triangle intersection at Z='+repr(z))
        a=first[crossing];b=second[crossing]
        t=(z-a[:,2])/(b[:,2]-a[:,2])
        segments=(a[:,:2]+(b[:,:2]-a[:,:2])*t[:,None]).reshape(-1,2,2)
        normals=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
        tangent=np.column_stack((-normals[:,1],normals[:,0]))
        reverse=np.sum((segments[:,1]-segments[:,0])*tangent,axis=1)<0
        segments[reverse]=segments[reverse,::-1,:]
        endpoint=np.round(segments.reshape(-1,2),ENDPOINT_DECIMALS)
        _,counts=np.unique(endpoint,axis=0,return_counts=True)
        bad=int(np.count_nonzero(counts!=2))
        area=float(.5*np.sum(segments[:,0,0]*segments[:,1,1]-segments[:,1,0]*segments[:,0,1]))
        return segments,{'segments':len(segments),'bad_endpoint_degrees':bad,'area_mm2':area,'closed':bad==0}


def raster(segments,xlim,ylim,phase):
    # Grid origin is zero in each individual print STL's local XY coordinates.
    # Four phases expose sampling dependence without asserting hardware phase.
    xs=(np.arange(math.floor(xlim[0]/GRID_MM),math.ceil(xlim[1]/GRID_MM))+.5+phase[0])*GRID_MM
    ys=(np.arange(math.floor(ylim[0]/GRID_MM),math.ceil(ylim[1]/GRID_MM))+.5+phase[1])*GRID_MM
    mask=np.zeros((len(ys),len(xs)),dtype=np.uint8)
    first=segments[:,0];second=segments[:,1]
    odd_scanlines=0
    for i,y in enumerate(ys):
        selected=(first[:,1]>y)!=(second[:,1]>y)
        a=first[selected];b=second[selected]
        crossings=np.sort(a[:,0]+(y-a[:,1])*(b[:,0]-a[:,0])/(b[:,1]-a[:,1]))
        if len(crossings)%2: odd_scanlines+=1
        mask[i]=(np.searchsorted(crossings,xs,side='right')%2).astype(np.uint8)
    return mask,[xs[0]-GRID_MM/2,xs[-1]+GRID_MM/2,ys[0]-GRID_MM/2,ys[-1]+GRID_MM/2],odd_scanlines


def plot_section(path,segments,part,z,bounds):
    fig,ax=plt.subplots(figsize=(9,4.8))
    ax.add_collection(LineCollection(segments,colors='#163a5f',linewidths=.65))
    ax.set_xlim(bounds[0][0]-.5,bounds[1][0]+.5)
    ax.set_ylim(bounds[0][1]-.5,bounds[1][1]+.5)
    ax.set_aspect('equal');ax.set_xlabel('Print X / mm');ax.set_ylabel('Print Y / mm')
    ax.set_title(f'{part}\nDelivered STL section at Z = {z:.5f} mm',fontsize=10)
    fig.text(.01,.01,'Geometric section only — no supports, exposure or physical print result.',fontsize=8)
    fig.tight_layout(rect=(0,.03,1,1));fig.savefig(path,dpi=160);plt.close(fig)


def target_review(root,target,sectioner,index,outdir):
    requested=target['requested_geometry_plane_mm']
    layer_index=max(0,int(round((requested-TIE_OFFSET_MM)/LAYER_MM-.5)))
    z=(layer_index+.5)*LAYER_MM+TIE_OFFSET_MM
    z=min(z,float(sectioner.bounds[1][2])-TIE_OFFSET_MM)
    segments,metrics=sectioner.section(z)
    phases=[(0.,0.),(.5,0.),(0.,.5),(.5,.5)]
    fig,axes=plt.subplots(2,2,figsize=(9.0,7.2))
    results=[]; sampled=[]
    for ax,phase in zip(axes.flat,phases):
        mask,extent,odd=raster(segments,target['xlim'],target['ylim'],phase)
        sampled.append((mask,extent))
        count=int(mask.sum())
        ax.imshow(mask,origin='lower',extent=extent,cmap='Greys',vmin=0,vmax=1,interpolation='nearest')
        ax.add_collection(LineCollection(segments,colors='#0f83b9',linewidths=.35))
        ax.set_xlim(target['xlim']);ax.set_ylim(target['ylim']);ax.set_aspect('equal')
        ax.set_title(f'XY phase {phase[0]:g}, {phase[1]:g} pixels · {count:,} occupied',fontsize=9)
        ax.set_xlabel('Print X / mm',fontsize=8);ax.set_ylabel('Print Y / mm',fontsize=8)
        results.append({'phase_pixels':list(phase),'raster_shape_yx':list(mask.shape),
            'occupied_samples':count,'sample_area_mm2':count*GRID_MM**2,
            'odd_crossing_scanlines':odd,'pass':odd==0})
    fig.suptitle(target['title']+f'\n{target["name"]} · section Z {z:.5f} mm · nominal 0.035 mm XY grid',fontsize=11)
    fig.text(.02,.018,'Black = sampled material. Blue = actual mesh contour. Binary geometric sampling only; no exposure or printability prediction.',fontsize=8)
    # Explicit spacing keeps equal-aspect crops, row titles, axis labels and
    # the scope caption separate at both full size and guide-thumbnail size.
    fig.subplots_adjust(left=.075,right=.98,bottom=.13,top=.84,hspace=.58,wspace=.26)
    filename=f'T{index:02d}_{target["name"]}.png';image=outdir/filename
    fig.savefig(image,dpi=170);plt.close(fig)
    extra={}
    if target['title']=='R03 rib fastener and surrounding face':
        # Seven-inch width matches the illustrated guide's figure slot; chart
        # text therefore remains 7–8 pt when placed at its intended size.
        wide,axes=plt.subplots(1,4,figsize=(7.,2.05))
        for ax,phase,(mask,extent),row in zip(axes,phases,sampled,results):
            ax.imshow(mask,origin='lower',extent=extent,cmap='Greys',vmin=0,vmax=1,interpolation='nearest')
            ax.add_collection(LineCollection(segments,colors='#0f83b9',linewidths=.5))
            ax.set_xlim(target['xlim']);ax.set_ylim(target['ylim']);ax.set_aspect('equal')
            ax.set_title(f'Phase {phase[0]:g}, {phase[1]:g} px\n{row["occupied_samples"]:,} samples',fontsize=7)
            ax.set_xlabel('Print X / mm',fontsize=7);ax.tick_params(labelsize=7)
            ax.set_xticks(np.linspace(target['xlim'][0]+.1,target['xlim'][1]-.1,3))
            ax.set_yticks(np.linspace(target['ylim'][0]+.1,target['ylim'][1]-.1,3))
            ax.xaxis.set_major_formatter(matplotlib.ticker.FormatStrFormatter('%.1f'))
            ax.yaxis.set_major_formatter(matplotlib.ticker.FormatStrFormatter('%.1f'))
        axes[0].set_ylabel('Print Y / mm',fontsize=7)
        wide.suptitle(f'Actual R03 rib-head STL · Z {z:.5f} mm · nominal 0.035 mm grid',fontsize=8)
        wide.text(.02,.025,'Black: material samples. Blue: mesh contour. Geometry only; no printer-process qualification.',fontsize=6.5)
        wide.subplots_adjust(left=.075,right=.99,bottom=.28,top=.64,wspace=.40)
        widepath=outdir.parent/'rib_head_grid_phases.png';wide.savefig(widepath,dpi=240);plt.close(wide)
        extra={'wide_image':str(widepath.relative_to(root)),'wide_image_sha256':sha(widepath)}
    return {**target,**extra,'sample_plane_z_mm':z,'distance_from_requested_plane_mm':z-requested,
        'section_metrics':metrics,'phases':results,'image':str(image.relative_to(root)),
        'image_sha256':sha(image),'pass':metrics['closed'] and len(segments)>0 and all(r['pass'] for r in results),
        'interpretation':'Sampling windows locate the named native features in the actual final STL. Occupied area includes surrounding material; it is not a feature-strength or minimum-feature test.'}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1])
    ap.add_argument('--parts',nargs='+',help='Development-only subset; final gate requires every printable part')
    ap.add_argument('--refresh-target-plots',action='store_true',
                    help='Regenerate target figures from unchanged delivered STLs; retain completed full-height section evidence')
    args=ap.parse_args();root=args.root.resolve()
    manifest=json.loads((root/'parts_manifest.json').read_text())
    targets_data=json.loads((root/'validation/resin_section_targets.json').read_text())
    if targets_data['native_sha256']!=manifest['native_source_sha256']:
        raise RuntimeError('Review targets are stale')
    out=root/'validation/resin_geometry';out.mkdir(parents=True,exist_ok=True)
    target_dir=out/'targets';target_dir.mkdir(exist_ok=True)
    rows=manifest['parts']+manifest['fit_coupons']
    if args.refresh_target_plots:
        report=json.loads((out/'resin_geometry_summary.json').read_text())
        if report['manifest_sha256']!=sha(root/'parts_manifest.json') or report['native_sha256']!=manifest['native_source_sha256']:
            raise RuntimeError('Plot-only refresh cannot reuse stale full-height section evidence')
        row_map={r['name']:r for r in rows};cache={};refreshed=[];started=time.monotonic()
        rank={r['name']:i for i,r in enumerate(rows)}
        ordered_targets=sorted(targets_data['targets'],key=lambda target:rank[target['name']])
        for index,target in enumerate(ordered_targets,1):
            row=row_map[target['name']];path=root/row['print_stl']
            if sha(path)!=row['print_sha256'] or target['print_stl_sha256']!=row['print_sha256']:
                raise RuntimeError('Plot-only refresh input is stale')
            if row['name'] not in cache:cache[row['name']]=Sectioner(load_stl(path))
            refreshed.append(target_review(root,target,cache[row['name']],index,target_dir))
        report['targets']=refreshed
        report['target_plot_refresh']={'reason':'Separate equal-aspect plot titles, axis labels and scope captions after visual review.',
            'full_height_sections_reused_unchanged':True,'elapsed_seconds':time.monotonic()-started}
        report['all_requested_targets_represented']=len(refreshed)==len(targets_data['targets'])
        report['all_geometric_checks_passed']=all(r['pass'] for r in report['parts']+refreshed)
        report['status']='PASS_GEOMETRY_ONLY' if report['all_geometric_checks_passed'] else 'REVIEW_REQUIRED'
        current_images={Path(target['image']).name for target in refreshed}
        for old in target_dir.glob('T*.png'):
            if old.name not in current_images:old.unlink()
        write(out/'resin_geometry_summary.json',report)
        print(json.dumps({'target_count':len(refreshed),'status':report['status'],'full_height_sections_reused':True},indent=2))
        if not report['all_geometric_checks_passed']:raise RuntimeError('Refreshed diagnostic needs review')
        return
    if args.parts: rows=[row for row in rows if row['name'] in args.parts]
    report={'scope':SCOPE,'native_sha256':manifest['native_source_sha256'],
        'manifest_sha256':sha(root/'parts_manifest.json'),
        'method':{'z_spacing_mm':LAYER_MM,'first_plane_mm':LAYER_MM/2+TIE_OFFSET_MM,
            'plane_tie_offset_mm':TIE_OFFSET_MM,'endpoint_comparison_decimal_places_mm':ENDPOINT_DECIMALS,
            'xy_grid_mm':GRID_MM,'xy_phases_pixels':[[0,0],[.5,0],[0,.5],[.5,.5]],
            'raster_rule':'Even-odd point inclusion at grid centres; no anti-aliasing or exposure model.',
            'full_height_section_scope':'Every 0.05 mm plane centre below each individual print STL maximum Z; boundary endpoint degrees and signed area checked. This is not a complete volume-distance proof.',
            'supports_generated':False,'preform_used':False,'formlabs_profile_used':False},
        'parts':[],'targets':[]}
    started=time.monotonic()
    for row in rows:
        print('RESIN GEOMETRY',row['name'],flush=True)
        path=root/row['print_stl'];digest=sha(path)
        if digest!=row['print_sha256']: raise RuntimeError('STL differs from manifest: '+row['name'])
        triangles=load_stl(path);sectioner=Sectioner(triangles)
        if len(triangles)!=row['facets']:raise RuntimeError('STL triangle count differs')
        planes=np.arange(LAYER_MM/2+TIE_OFFSET_MM,sectioner.bounds[1][2],LAYER_MM)
        partdir=out/row['name'];partdir.mkdir(exist_ok=True)
        data=[];max_area=(-1.,None)
        for number,z in enumerate(planes):
            segments,metrics=sectioner.section(float(z))
            data.append({'sample':number,'plane_z_mm':float(z),**metrics})
            if metrics['area_mm2']>max_area[0]:max_area=(metrics['area_mm2'],float(z))
        csvfile=partdir/'all_sections.csv'
        with csvfile.open('w',newline='') as stream:
            writer=csv.DictWriter(stream,fieldnames=['sample','plane_z_mm','segments','bad_endpoint_degrees','area_mm2','closed'])
            writer.writeheader();writer.writerows(data)
        failures=[r for r in data if not r['closed'] or r['area_mm2']<=0]
        image=partdir/'maximum_area_section.png'
        seg,_=sectioner.section(max_area[1]);plot_section(image,seg,row['name'],max_area[1],sectioner.bounds)
        result={'name':row['name'],'input':row['print_stl'],'input_sha256':digest,
            'facets_read':len(triangles),'section_count':len(data),'failed_sections':failures,
            'maximum_section_area_mm2':max_area[0],'maximum_area_plane_z_mm':max_area[1],
            'section_csv':str(csvfile.relative_to(root)),'section_csv_sha256':sha(csvfile),
            'preview':str(image.relative_to(root)),'preview_sha256':sha(image),
            'pass':bool(data) and not failures}
        report['parts'].append(result)
        for target in targets_data['targets']:
            if target['name']==row['name']:
                if target['print_stl_sha256']!=digest:raise RuntimeError('Feature window refers to stale STL')
                report['targets'].append(target_review(root,target,sectioner,len(report['targets'])+1,target_dir))
        write(out/'resin_geometry_summary.json',report)
    report['all_parts_represented']=len(rows)==len(manifest['parts'])+len(manifest['fit_coupons'])
    report['all_requested_targets_represented']=len(report['targets'])==len(targets_data['targets'])
    report['total_section_count']=sum(r['section_count'] for r in report['parts'])
    report['elapsed_seconds']=time.monotonic()-started
    report['all_geometric_checks_passed']=all(r['pass'] for r in report['parts']+report['targets'])
    report['status']='PASS_GEOMETRY_ONLY' if report['all_geometric_checks_passed'] else 'REVIEW_REQUIRED'
    report['physical_print_fit_running']='Not tested'
    write(out/'resin_geometry_summary.json',report)
    print(json.dumps({k:report[k] for k in ['status','all_parts_represented','total_section_count','elapsed_seconds']},indent=2))
    if not report['all_geometric_checks_passed']: raise RuntimeError('Inspect geometric section diagnostics')


if __name__=='__main__':main()
