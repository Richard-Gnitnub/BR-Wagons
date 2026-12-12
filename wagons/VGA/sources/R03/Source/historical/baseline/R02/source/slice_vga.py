#!/usr/bin/env python3
"""Actual PrusaSlicer diagnostic for one native VGA R02 print export.

This is a generic geometry diagnostic, never machine-ready Bambu G-code.
The STL is read without repair or reorientation. The slicer centres it on a
256 mm bed. Run with --slicer /path/to/prusa-slicer (or a Python launcher).
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import time
import os

import numpy as np

STL_DTYPE = np.dtype([('normal','<f4',(3,)),('vertices','<f4',(3,3)),('attribute','<u2')])
PROFILE = '''# VGA R02 generic diagnostic only. DO NOT PRINT THIS G-CODE.
printer_technology = FFF
bed_shape = 0x0,256x0,256x256,0x256
max_print_height = 256
layer_height = 0.08
first_layer_height = 0.08
nozzle_diameter = 0.2
filament_diameter = 1.75
extrusion_width = 0.22
perimeter_extrusion_width = 0.22
external_perimeter_extrusion_width = 0.22
infill_extrusion_width = 0.22
solid_infill_extrusion_width = 0.22
top_infill_extrusion_width = 0.22
first_layer_extrusion_width = 0.22
support_material_extrusion_width = 0.22
perimeters = 3
perimeter_generator = arachne
min_feature_size = 25%
min_bead_width = 70%
fill_density = 15%
fill_pattern = rectilinear
top_solid_layers = 4
bottom_solid_layers = 4
support_material = 1
support_material_auto = 1
support_material_buildplate_only = 1
support_material_synchronize_layers = 1
support_material_threshold = 45
raft_layers = 0
brim_width = 5
skirts = 0
resolution = 0
slice_closing_radius = 0.005
gcode_resolution = 0.001
elefant_foot_compensation = 0
xy_size_compensation = 0
gcode_flavor = marlin2
binary_gcode = 0
use_relative_e_distances = 0
gcode_comments = 0
temperature = 205
first_layer_temperature = 205
bed_temperature = 60
first_layer_bed_temperature = 60
start_gcode = ; DIAGNOSTIC GEOMETRY SLICE ONLY - DO NOT SEND TO A PRINTER
end_gcode = ; END OF DIAGNOSTIC GEOMETRY SLICE
'''

def sha(path: Path) -> str:
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def stl_stats(path: Path) -> dict:
    with path.open('rb') as f:
        header = f.read(84)
    n = int.from_bytes(header[80:84], 'little')
    if path.stat().st_size != 84 + n*50:
        raise ValueError('An exact binary STL is required')
    r = np.memmap(path, dtype=STL_DTYPE, offset=84, shape=(n,), mode='r')
    lo, hi = np.full(3, np.inf), np.full(3, -np.inf)
    for start in range(0, n, 100000):
        v = r['vertices'][start:start+100000]
        lo, hi = np.minimum(lo,v.min(axis=(0,1))), np.maximum(hi,v.max(axis=(0,1)))
    return {'file':str(path),'sha256':sha(path),'facets':n,'bytes':path.stat().st_size,
            'bounds_mm':[lo.tolist(),hi.tolist()],'extents_mm':(hi-lo).tolist()}

def run(command: list[str], log: Path, timeout=1800) -> dict:
    start=time.monotonic()
    with log.open('w') as f:
        p=subprocess.run(command,stdout=f,stderr=subprocess.STDOUT,timeout=timeout,check=False)
    return {'command':command,'returncode':p.returncode,'seconds':time.monotonic()-start,'log':log.name}

def gcode_stats(path: Path, first_layer_path: Path) -> dict:
    axis=re.compile(r'([XYZEFIJ])([-+]?(?:\d+(?:\.\d*)?|\.\d+))')
    current=np.zeros(4,dtype=float)
    xyz_absolute=e_absolute=True
    layer=-1
    role='Custom'
    width=0.22
    layers=defaultdict(Counter)
    model_z_heights=set()
    role_counts=Counter()
    length_by_role=Counter()
    low=np.full(3,np.inf);high=np.full(3,-np.inf)
    model_low=np.full(3,np.inf);model_high=np.full(3,-np.inf)
    first_paths=[];first_roles=[];first_widths=[]
    statistics=[];warnings=[];configs={}
    arcs=0;line_count=0
    for line_count,raw in enumerate(path.open(errors='replace'),1):
        line=raw.strip()
        if line.startswith(';LAYER_CHANGE'):
            layer+=1
        elif line.startswith(';TYPE:'):
            role=line[6:].strip()
        elif line.startswith(';WIDTH:'):
            width=float(line[7:])
        if line.startswith(';'):
            if re.search(r'warn|error|repair|floating|unsupported|empty layer',line,re.I):
                warnings.append({'line':line_count,'text':line})
            if any(x in line for x in ['estimated printing time','filament used','total layers','max_z_height']):
                statistics.append(line)
            if ' = ' in line:
                k,v=line[1:].strip().split(' = ',1);configs[k]=v
            continue
        code=line.split(';',1)[0].strip()
        if not code:continue
        command=code.split()[0]
        if command=='G90':xyz_absolute=True;continue
        if command=='G91':xyz_absolute=False;continue
        if command=='M82':e_absolute=True;continue
        if command=='M83':e_absolute=False;continue
        vals={k:float(v) for k,v in axis.findall(code)}
        if command=='G92':
            for i,a in enumerate('XYZE'):
                if a in vals:current[i]=vals[a]
            continue
        if command in ['G2','G02','G3','G03']:arcs+=1;continue
        if command not in ['G0','G00','G1','G01']:continue
        nxt=current.copy()
        for i,a in enumerate('XYZE'):
            if a in vals:nxt[i]=vals[a] if (e_absolute if a=='E' else xyz_absolute) else current[i]+vals[a]
        de=nxt[3]-current[3]
        distance=float(np.linalg.norm(nxt[:3]-current[:3]))
        if de>1e-8 and distance>1e-8 and layer>=0:
            layers[layer][role]+=1;role_counts[role]+=1;length_by_role[role]+=distance
            low=np.minimum(low,np.minimum(current[:3],nxt[:3]));high=np.maximum(high,np.maximum(current[:3],nxt[:3]))
            if all(x not in role.lower() for x in ['support','skirt','brim']):
                model_low=np.minimum(model_low,np.minimum(current[:3],nxt[:3]));model_high=np.maximum(model_high,np.maximum(current[:3],nxt[:3]))
                model_z_heights.add(round(float(nxt[2]),6))
            if layer==0:
                first_paths.append([current[:3].tolist(),nxt[:3].tolist()]);first_roles.append(role);first_widths.append(width)
        current=nxt
    if arcs:raise ValueError('G-code contains arcs; refusing incomplete linear path audit')
    np.savez_compressed(first_layer_path,segments=np.asarray(first_paths,dtype=np.float32),roles=np.asarray(first_roles),widths=np.asarray(first_widths,dtype=np.float32))
    model_layers=[k for k,c in layers.items() if any('support' not in r.lower() and 'skirt' not in r.lower() and 'brim' not in r.lower() for r in c)]
    support_layers=[k for k,c in layers.items() if any('support' in r.lower() for r in c)]
    empty=sorted(set(range(layer+1))-set(layers))
    support_only_markers=sorted(set(range(min(model_layers),max(model_layers)+1))-set(model_layers)) if model_layers else []
    model_grid_numbers={int(round(z/.08)) for z in model_z_heights}
    no_model=sorted(set(range(min(model_grid_numbers),max(model_grid_numbers)+1))-model_grid_numbers) if model_grid_numbers else []
    within=bool(np.all(low[:2]>=-0.001) and np.all(high[:2]<=256.001) and low[2]>=-0.001 and high[2]<=256.001)
    result={'sha256':sha(path),'bytes':path.stat().st_size,'line_count':line_count,'layer_markers':layer+1,
            'layers_with_extrusion':len(layers),'model_layers_with_extrusion':len(model_layers),
            'support_layers_with_extrusion':len(support_layers),'empty_marked_layers':empty,
            'empty_model_layers_between_first_and_last':no_model,
            'model_layer_gap_basis':'Missing levels on the configured 0.08 mm model Z grid, ignoring interleaved support-only layer-change markers.',
            'support_only_change_markers_between_model_layers':support_only_markers,
            'model_z_heights_mm':sorted(model_z_heights),
            'first_model_layer_number':min(model_grid_numbers) if model_grid_numbers else None,
            'last_model_layer_number':max(model_grid_numbers) if model_grid_numbers else None,
            'first_model_change_marker_number':min(model_layers)+1 if model_layers else None,
            'last_model_change_marker_number':max(model_layers)+1 if model_layers else None,
            'extrusion_segments_by_role':dict(role_counts),'path_length_mm_by_role':dict(length_by_role),
            'all_extrusion_path_bounds_printer_mm':[low.tolist(),high.tolist()],
            'model_extrusion_path_bounds_printer_mm':[model_low.tolist(),model_high.tolist()],
            'all_extrusion_paths_within_256mm_bed_and_height':within,
            'statistics_comments':statistics,'warning_comments':warnings,
            'settings_confirmed':{k:configs.get(k) for k in ['nozzle_diameter','layer_height','first_layer_height','brim_width','support_material','support_material_buildplate_only','support_material_threshold','max_print_height','bed_shape','min_bead_width','min_feature_size','slice_closing_radius','gcode_resolution','resolution','extrusion_width','temperature','bed_temperature']},
            'first_layer_segment_cache':first_layer_path.name}
    return result

def slice_one(source, output, slicer, brim=5., support_mode='all', reuse_gcode=False):
    from types import SimpleNamespace
    args=SimpleNamespace(input=Path(source),out=Path(output),slicer=Path(slicer),brim=brim,support_mode=support_mode,reuse_gcode=reuse_gcode)
    source=args.input.resolve();out=args.out.resolve();out.mkdir(parents=True,exist_ok=True)
    report=out/'slice_report.json';profile=out/'diagnostic_profile.ini';gcode=out/'diagnostic.gcode'
    st=stl_stats(source)
    ptext=PROFILE.replace('brim_width = 5',f'brim_width = {args.brim:g}')
    if args.support_mode=='none':
        ptext=ptext.replace('support_material = 1','support_material = 0').replace('support_material_auto = 1','support_material_auto = 0')
    elif args.support_mode=='all':ptext=ptext.replace('support_material_buildplate_only = 1','support_material_buildplate_only = 0')
    pconfig={k.strip():v.strip() for line in ptext.splitlines() if '=' in line and not line.lstrip().startswith('#') for k,v in [line.split('=',1)]}
    psha=hashlib.sha256(ptext.encode()).hexdigest()
    if args.reuse_gcode:
        prior=json.loads(report.read_text())
        if prior['input']['sha256']!=st['sha256'] or prior['profile_sha256']!=psha:
            raise RuntimeError('Existing G-code does not match current input/profile')
    profile.write_text(ptext)
    slicer=args.slicer.resolve()
    runner=([sys.executable,str(slicer)] if slicer.suffix=='.py' else [str(slicer)])
    version=subprocess.run(runner+['--help'],capture_output=True,text=True,check=True,timeout=30)
    banner=next((l for l in version.stdout.splitlines() if l.startswith('PrusaSlicer')),None)
    if not banner:raise RuntimeError('No PrusaSlicer version banner')
    ext=np.asarray(st['extents_mm']);model_brim_fits=bool(np.all(ext[:2]+2*args.brim<=256) and ext[2]<=256)
    source_bounds=np.asarray(st['bounds_mm'])
    expected_translation=[128.0-source_bounds[:,0].mean(),128.0-source_bounds[:,1].mean(),-source_bounds[0,2]]
    meta={'status':'PENDING','input':st,'slicer':banner,'profile_sha256':psha,
          'print_frame':'Input is already in its intended print orientation; centred in XY and minimum Z moved onto the plate.',
          'expected_stl_to_slicer_translation_mm':expected_translation,
          'requested_scale':1.0,
          'requested_rotation_degrees':[0,0,0],
          'settings':{'nozzle_mm':0.2,'layer_mm':0.08,'support_mode':args.support_mode,'brim_mm':args.brim,'threads':2,'minimum_bead_width':pconfig['min_bead_width'],'minimum_feature_size':pconfig['min_feature_size'],'slice_closing_radius_mm':float(pconfig['slice_closing_radius']),'gcode_resolution_mm':float(pconfig['gcode_resolution'])},
          'model_bounds_plus_brim_fit_256mm_build_volume':model_brim_fits,
          'scope':'Actual generic PrusaSlicer diagnostic of this exact VGA R02 print export. Not Bambu Studio validation, printer-ready G-code or a physical print test.',
          'limits':['Automatic support placement and removal are not physically qualified.','Absence of slicer warnings does not prove every overhang or thin detail will print.','Review local supports around apertures, tabs, grilles and the buffer head.','The 0.2 mm nozzle basis is the detailed-print basis; a 0.4 mm nozzle requires a separate profile and review.']}
    report.write_text(json.dumps(meta,indent=2))
    if args.reuse_gcode:
        meta['info_run']=prior['info_run'];meta['slice_run']=prior['slice_run']
    else:
        meta['info_run']=run(runner+['--threads','2','--info',str(source)],out/'model_info.log')
        meta['slice_run']=run(runner+['--load',str(profile),'--threads','2','--loglevel','3','--center','128,128','--ensure-on-bed','--export-gcode','--output',str(gcode),str(source)],out/'slicing.log')
    report.write_text(json.dumps(meta,indent=2)+'\n')
    messages=[]
    for path in [out/'model_info.log',out/'slicing.log']:
        for n,line in enumerate(path.read_text(errors='replace').splitlines(),1):
            if re.search(r'warn|error|repair|degenerate|revers|non.manifold|overhang|empty layer|outside|no extrusions|floating|adhesion|loose|long bridging|Consider enabling',line,re.I):
                messages.append({'log':path.name,'line':n,'text':line})
    meta['diagnostic_messages']=messages
    # Progress text about overhang calculation is evidence of a slicer stage,
    # not a warning about this part.
    meta['actionable_slicer_messages']=[m for m in messages if not re.match(r'^\d+\s*=>',m['text'])]
    meta['slicer_model_information']={}
    for line in (out/'model_info.log').read_text(errors='replace').splitlines():
        if ' = ' in line:
            k,v=line.split(' = ',1)
            meta['slicer_model_information'][k.strip()]=v.strip()
    if meta['slice_run']['returncode']==0 and gcode.exists():
        meta['gcode']=gcode_stats(gcode,out/'first_layer_paths.npz')
        meta['input_unchanged']=sha(source)==st['sha256']
        confirmed=meta['gcode']['settings_confirmed']
        def equal_setting(a,b):
            if a is None or b is None:return False
            try:return abs(float(a)-float(b))<1e-10
            except ValueError:return str(a).strip()==str(b).strip()
        requested={k:pconfig[k] for k in confirmed if k in pconfig}
        meta['profile_application_check']={'requested':requested,'observed':confirmed,
          'pass':all(equal_setting(confirmed[k],v) for k,v in requested.items())}
        mb=meta['gcode']['model_extrusion_path_bounds_printer_mm']
        meta['placement_observation']={
             'source_minimum_z_mm':float(source_bounds[0,2]),
             'expected_translation_z_mm':float(-source_bounds[0,2]),
             'observed_first_model_extrusion_z_mm':mb[0][2],
             'observed_last_model_extrusion_z_mm':mb[1][2],
             'source_model_height_mm':float(ext[2]),
             'first_layer_at_requested_0p08_mm':abs(mb[0][2]-.08)<=.001,
             'observed_last_model_layer_within_two_layers_of_source_height':bool(abs(mb[1][2]-ext[2])<=.161),
             'note':'Observed extrusion heights test the slicer placement; sub-nozzle source details may not produce extrusion.'}
        meta['bounded_slice_checks_passed']=bool(meta['input_unchanged'] and meta['profile_application_check']['pass'] and model_brim_fits and
             meta['gcode']['all_extrusion_paths_within_256mm_bed_and_height'] and
             meta['gcode']['first_model_layer_number']==1 and
             meta['placement_observation']['first_layer_at_requested_0p08_mm'] and
             not meta['gcode']['empty_marked_layers'] and
             not meta['gcode']['empty_model_layers_between_first_and_last'] and
             meta['slicer_model_information'].get('manifold')=='yes')
        meta['status']='SLICED_WITH_LIMITATIONS' if meta['input_unchanged'] else 'INPUT_CHANGED'
    else:meta['status']='SLICE_FAILED'
    report.write_text(json.dumps(meta,indent=2)+'\n')
    print(json.dumps({'part':source.name,'status':meta['status'],'bounds_mm':st['extents_mm'],'model_plus_brim_fits':model_brim_fits,'messages':messages,'layers':meta.get('gcode',{}).get('model_layers_with_extrusion')},indent=2),flush=True)
    return meta


def preview_layers(gcode, out, meta, extra_z=()):
    """Render actual linear extrusion paths, without inventing layer geometry."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.collections import LineCollection
    heights=meta['gcode']['model_z_heights_mm']
    if not heights:
        return {'status':'NO_MODEL_LAYERS'}
    selected=sorted(set(heights[round(f*(len(heights)-1))] for f in [0.,.2,.4,.6,.8,1.]))
    selected=sorted(set(selected+[min(heights,key=lambda h:abs(h-z)) for z in extra_z]))
    positions={z:[] for z in selected};roles={z:[] for z in selected};widths={z:[] for z in selected}
    axis=re.compile(r'([XYZEFIJ])([-+]?(?:\d+(?:\.\d*)?|\.\d+))')
    current=np.zeros(4,dtype=float); xyz_absolute=e_absolute=True; role='Custom'; width=.22
    for raw in Path(gcode).open(errors='replace'):
        line=raw.strip()
        if line.startswith(';TYPE:'):role=line[6:].strip()
        elif line.startswith(';WIDTH:'):width=float(line[7:])
        code=line.split(';',1)[0].strip()
        if not code:continue
        cmd=code.split()[0]
        if cmd=='G90':xyz_absolute=True;continue
        if cmd=='G91':xyz_absolute=False;continue
        if cmd=='M82':e_absolute=True;continue
        if cmd=='M83':e_absolute=False;continue
        vals={k:float(v) for k,v in axis.findall(code)}
        if cmd=='G92':
            for i,a in enumerate('XYZE'):
                if a in vals:current[i]=vals[a]
            continue
        if cmd not in ('G0','G00','G1','G01'):continue
        nxt=current.copy()
        for i,a in enumerate('XYZE'):
            if a in vals:nxt[i]=vals[a] if (e_absolute if a=='E' else xyz_absolute) else current[i]+vals[a]
        z=round(float(nxt[2]),6)
        if z in positions and nxt[3]-current[3]>1e-8 and np.linalg.norm(nxt[:2]-current[:2])>1e-8:
            positions[z].append([current[:2].tolist(),nxt[:2].tolist()]);roles[z].append(role);widths[z].append(width)
        current=nxt
    def colour(role):
        r=role.lower()
        if 'support' in r:return '#bc8a44'
        if 'brim' in r or 'skirt' in r:return '#aeb6ba'
        if 'external' in r:return '#00646d'
        if 'perimeter' in r:return '#229da5'
        return '#627286'
    shift=np.asarray(meta['expected_stl_to_slicer_translation_mm'][:2])
    bounds=np.asarray(meta['input']['bounds_mm'])[:,:2]
    margin=meta['settings']['brim_mm']+1.
    nr=(len(selected)+2)//3
    fig,axs=plt.subplots(nr,3,figsize=(13,5.0*nr+.8),squeeze=False)
    for ax,z in zip(axs.flat,selected):
        seg=np.asarray(positions[z],dtype=np.float32)-shift
        if len(seg):
            ax.add_collection(LineCollection(seg,colors=[colour(r) for r in roles[z]],linewidths=.55,antialiaseds=True))
        ax.set_xlim(bounds[0,0]-margin,bounds[1,0]+margin)
        ax.set_ylim(bounds[0,1]-margin,bounds[1,1]+margin)
        ax.set_aspect('equal',adjustable='box');ax.set_title(f'Z {z:.2f} mm | {len(seg):,} extrusion moves',fontsize=10)
        ax.set_xlabel('X mm');ax.set_ylabel('Y mm');ax.grid(alpha=.15)
        cache=out/f'layer_{z:.2f}mm_paths.npz'
        np.savez_compressed(cache,segments_xy_local=seg,roles=np.asarray(roles[z]),widths_mm=np.asarray(widths[z]))
    for ax in list(axs.flat)[len(selected):]:ax.axis('off')
    fig.suptitle(f"{Path(meta['input']['file']).stem} — actual sliced extrusion paths",fontsize=14,y=.99)
    fig.text(.5,.012,'Teal: outer walls / perimeters    Slate: infill    Ochre: supports    Grey: brim\nToolpath centrelines from diagnostic G-code; line display width is illustrative. No physical print is claimed.',ha='center',fontsize=9)
    fig.tight_layout(rect=[0,.07,1,.95],h_pad=3.8,w_pad=1.5);image=out/'layer_previews.png';fig.savefig(image,dpi=170);plt.close(fig)
    record={'status':'RENDERED_FROM_ACTUAL_GCODE','image':image.name,'source_gcode_sha256':meta['gcode']['sha256'],
        'input_sha256':meta['input']['sha256'],'selected_z_mm':selected,'extrusion_moves_by_z':{str(z):len(positions[z]) for z in selected},
        'coordinate_note':'Slicer XY centring translation removed for display only; same print orientation and physical millimetres.',
        'limits':'Representative layers and toolpath centrelines only. These images need visual review and do not establish contour-by-contour retention or support removability.'}
    (out/'layer_preview_manifest.json').write_text(json.dumps(record,indent=2)+'\n')
    return record


def load_parts(args):
    records=[]
    if args.manifest:
        data=json.loads(args.manifest.read_text())
        rows=data if isinstance(data,list) else data.get('parts',data.get('components',[]))+data.get('fit_coupons',[])
        root=args.root.resolve() if args.root else args.manifest.resolve().parent
        for row in rows:
            if not isinstance(row,dict):continue
            path=row.get('print_stl') or row.get('stl_print') or row.get('stl') or row.get('file')
            if not path:continue
            path=Path(path);path=path if path.is_absolute() else root/path
            if path.suffix.lower()!='.stl':continue
            name=row.get('name',path.stem)
            if args.parts and name not in args.parts:continue
            records.append({'name':name,'path':path,'support_mode':row.get('slice_support_mode',args.support_mode)})
    for path in args.inputs:
        if path.is_dir():paths=sorted(path.glob('*.stl'))
        else:paths=[path]
        for p in paths:
            if args.parts and p.stem not in args.parts:continue
            records.append({'name':p.stem,'path':p,'support_mode':args.support_mode})
    seen=set();unique=[]
    for row in records:
        p=row['path'].resolve()
        if p not in seen:seen.add(p);row['path']=p;unique.append(row)
    if not unique:raise ValueError('No selected STL files. Pass input files/a directory, or --manifest with rows containing name and print_stl.')
    return unique


def main():
    ap=argparse.ArgumentParser(description='Actual VGA STL slicing and G-code layer previews with a custom X1C-envelope PLA diagnostic profile. Not printer-ready G-code.')
    ap.add_argument('inputs',nargs='*',type=Path)
    ap.add_argument('--manifest',type=Path)
    ap.add_argument('--root',type=Path,help='Root for manifest-relative STL paths; default manifest parent')
    ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('--slicer',type=Path,required=True)
    ap.add_argument('--parts',nargs='+',help='Manifest names or explicit STL stems to slice')
    ap.add_argument('--support-mode',choices=['none','buildplate','all'],default='all')
    ap.add_argument('--brim',type=float,default=5.)
    ap.add_argument('--preview-z',nargs='*',type=float,default=[],help='Extra requested print-Z levels; nearest actual model layers used')
    ap.add_argument('--keep-gcode',action='store_true',help='Retain diagnostic only G-code temporarily for further visual analysis')
    ap.add_argument('--reuse-gcode',action='store_true',help='Reanalyse only when stored input and profile hashes match')
    args=ap.parse_args();args.out=args.out.resolve();args.out.mkdir(parents=True,exist_ok=True)
    parts=load_parts(args);records=[]
    for row in parts:
        safe=re.sub(r'[^A-Za-z0-9_.-]','_',row['name'])
        output=args.out/safe
        try:
            meta=slice_one(row['path'],output,args.slicer,args.brim,row['support_mode'],args.reuse_gcode)
            gc=output/'diagnostic.gcode'
            if meta.get('gcode') and gc.exists():
                meta['layer_preview']=preview_layers(gc,output,meta,args.preview_z)
                if not args.keep_gcode:
                    removal={'file':'diagnostic.gcode','sha256':meta['gcode']['sha256'],'bytes':meta['gcode']['bytes'],
                      'reason':'Diagnostic only. Metrics, logs, representative path caches and previews retained; no printer-ready G-code supplied.'}
                    gc.unlink();(output/'gcode_discard_record.json').write_text(json.dumps(removal,indent=2)+'\n')
            (output/'slice_report.json').write_text(json.dumps(meta,indent=2)+'\n')
            records.append({'name':row['name'],'stl':str(row['path']),'input_sha256':meta['input']['sha256'],
                'status':meta['status'],'bounded_checks_passed':meta.get('bounded_slice_checks_passed',False),
                'actionable_messages':meta.get('actionable_slicer_messages',[]),
                'model_layers':meta.get('gcode',{}).get('model_layers_with_extrusion'),
                'report':str((output/'slice_report.json').relative_to(args.out)),
                'preview':str((output/'layer_previews.png').relative_to(args.out)) if (output/'layer_previews.png').exists() else None})
        except Exception as e:
            records.append({'name':row['name'],'stl':str(row['path']),'status':'RUN_FAILED','error':repr(e),'bounded_checks_passed':False})
        summary={'scope':'Actual PrusaSlicer 2.9.2 CLI geometry diagnostics with custom X1C 256 mm envelope, PLA 205/60 C, 0.2 mm nozzle, 0.08 mm layer, 0.22 mm nominal extrusion, 70% nozzle-based minimum bead width, 0.005 mm slice-closing radius, 3 walls, 15% infill. Not Bambu Studio stock profile qualification or physical testing.',
            'selected_count':len(parts),'completed_count':len(records),'all_bounded_checks_passed':all(r.get('bounded_checks_passed',False) for r in records) and len(records)==len(parts),'parts':records}
        (args.out/'slicing_summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps({'summary':str(args.out/'slicing_summary.json'),'selected':len(parts),'bounded_pass':summary['all_bounded_checks_passed']},indent=2),flush=True)
    if not summary['all_bounded_checks_passed']:raise SystemExit(1)


if __name__=='__main__':
    main()

