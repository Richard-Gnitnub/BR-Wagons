"""Slice delivered FDM STLs for a bounded geometry diagnostic.

Uses a generic 0.4 mm nozzle / 0.12 mm PLA configuration on a 256 mm envelope.
This is not a Bambu X1C machine profile and its G-code must not be printed.
No resin slicing, support preparation, dimensional calibration or print trial
is asserted.  Exact STL hashes bind the evidence to the delivered exports.
"""
from pathlib import Path
import argparse, datetime, hashlib, json, re, subprocess, sys, time
from collections import Counter,defaultdict
import numpy as np

PROFILE='''# Generic geometry diagnostic only. NOT A BAMBU MACHINE PROFILE.
printer_technology = FFF
bed_shape = 0x0,256x0,256x256,0x256
max_print_height = 256
layer_height = 0.12
first_layer_height = 0.12
nozzle_diameter = 0.4
filament_diameter = 1.75
filament_density = 1.24
extrusion_width = 0.42
perimeter_extrusion_width = 0.42
external_perimeter_extrusion_width = 0.42
infill_extrusion_width = 0.42
solid_infill_extrusion_width = 0.42
top_infill_extrusion_width = 0.42
first_layer_extrusion_width = 0.42
perimeters = 4
perimeter_generator = arachne
min_feature_size = 25%
min_bead_width = 85%
fill_density = 20%
fill_pattern = rectilinear
top_solid_layers = 6
bottom_solid_layers = 6
support_material = 0
support_material_auto = 0
raft_layers = 0
brim_width = 0
skirts = 0
resolution = 0
gcode_resolution = 0.001
elefant_foot_compensation = 0
xy_size_compensation = 0
gcode_flavor = marlin2
binary_gcode = 0
use_relative_e_distances = 0
temperature = 210
first_layer_temperature = 210
bed_temperature = 60
first_layer_bed_temperature = 60
perimeter_speed = 35
external_perimeter_speed = 25
infill_speed = 45
solid_infill_speed = 35
top_solid_infill_speed = 25
start_gcode = ; DIAGNOSTIC ONLY - DO NOT SEND THIS G-CODE TO A PRINTER
end_gcode = ; END OF DIAGNOSTIC GEOMETRY SLICE
'''

ROOT=Path(__file__).resolve().parents[1]
STL_DTYPE=np.dtype([('normal','<f4',(3,)),('vertices','<f4',(3,3)),('attribute','<u2')])

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def stl_info(path):
    data=path.read_bytes();n=int.from_bytes(data[80:84],'little')
    if len(data)!=84+n*50:raise ValueError('Expected binary STL: '+str(path))
    a=np.frombuffer(data,dtype=STL_DTYPE,offset=84,count=n)['vertices']
    lo=a.min(axis=(0,1));hi=a.max(axis=(0,1))
    return {'sha256':sha(path),'facets':n,'bytes':len(data),'bounds_mm':[lo.tolist(),hi.tolist()],
            'extents_mm':(hi-lo).tolist()}

def parse_gcode(path):
    vals_re=re.compile(r'([XYZE])([-+]?(?:\d+(?:\.\d*)?|\.\d+))')
    current=np.zeros(4);xyz_abs=e_abs=True;layer=-1;role='Custom';width=.42
    segments=defaultdict(list);roles=defaultdict(list);zs={};counts=Counter();stats=[];configs={}
    arcs=0
    for raw in path.open(errors='replace'):
        line=raw.strip()
        if line.startswith(';LAYER_CHANGE'):layer+=1
        if line.startswith(';TYPE:'):role=line[6:].strip()
        if line.startswith(';WIDTH:'):width=float(line[7:].strip())
        if line.startswith(';'):
            if any(x in line for x in ['estimated printing time','filament used','total layers','max_z_height']):stats.append(line)
            if ' = ' in line:
                k,v=line[1:].strip().split(' = ',1);configs[k]=v
            continue
        code=line.split(';',1)[0].strip()
        if not code:continue
        command=code.split()[0]
        if command=='G90':xyz_abs=True;continue
        if command=='G91':xyz_abs=False;continue
        if command=='M82':e_abs=True;continue
        if command=='M83':e_abs=False;continue
        v={k:float(n) for k,n in vals_re.findall(code)}
        if command=='G92':
            for i,a in enumerate('XYZE'):
                if a in v:current[i]=v[a]
            continue
        if command in ['G2','G3','G02','G03']:arcs+=1;continue
        if command not in ['G0','G1','G00','G01']:continue
        nxt=current.copy()
        for i,a in enumerate('XYZE'):
            if a in v:nxt[i]=v[a] if (e_abs if a=='E' else xyz_abs) else current[i]+v[a]
        if nxt[3]-current[3]>1e-8 and np.linalg.norm(nxt[:3]-current[:3])>1e-8 and layer>=0:
            segments[layer].append([current[:2].tolist(),nxt[:2].tolist()]);roles[layer].append(role)
            zs[layer]=float(nxt[2]);counts[role]+=1
        current=nxt
    if arcs:raise RuntimeError('Arc paths need an arc-aware verifier')
    keys=sorted(segments)
    empty=sorted(set(range(layer+1))-set(keys))
    model_z=sorted(set(zs.values()))
    gaps=[(a,b) for a,b in zip(model_z,model_z[1:]) if b-a>.1201]
    merged=np.concatenate([np.asarray(segments[k]).reshape(-1,2) for k in keys])
    bounds=[merged.min(axis=0).tolist(),merged.max(axis=0).tolist()]
    return {'layer_markers':layer+1,'extruding_layers':len(keys),'empty_layers':empty,
            'model_z_mm':model_z,'gaps_over_nominal_layer':gaps,'extrusion_segments_by_role':dict(counts),
            'xy_path_bounds_mm':bounds,'all_paths_within_256mm_envelope':bool(np.min(merged)>=-.001 and np.max(merged)<=256.001 and max(model_z)<=256),
            'statistics_comments':stats,'settings_confirmed':{k:configs.get(k) for k in ['nozzle_diameter','layer_height','first_layer_height','support_material','fill_density','perimeters','bed_shape','xy_size_compensation','elefant_foot_compensation']},
            'gcode_sha256':sha(path)},segments,roles,zs

def layer_png(name,segments,roles,zs,path):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.collections import LineCollection
    from matplotlib.lines import Line2D
    keys=sorted(segments)
    # Inspect the bed-contact layer, a mid-height section and the last layer.
    indices=[keys[0],keys[len(keys)//2],keys[-1]]
    if name=='Structural_Floor':
        # Show the flat bed-contact plate, body-head counterbores and wire-seat
        # bores; a generic mid-height image would miss the counterbore change.
        indices=[min(keys,key=lambda k:abs(zs[k]-target)) for target in [.12,1.08,2.04]]
    fig,axes=plt.subplots(1,3,figsize=(13.2,4.8),facecolor='white')
    allpts=np.concatenate([np.asarray(segments[k]).reshape(-1,2) for k in keys]);centre=(allpts.min(0)+allpts.max(0))/2
    span=allpts.max(0)-allpts.min(0)
    colours={'External perimeter':'#19505d','Perimeter':'#3b8894','Solid infill':'#e3a44a','Top solid infill':'#ae6f21','Internal infill':'#c1b08b','Bridge infill':'#c23636','Overhang perimeter':'#c23636','Gap fill':'#7555a4'}
    for ax,key in zip(axes,indices):
        seg=np.asarray(segments[key])-centre
        cs=[colours.get(r,'#657981') for r in roles[key]]
        ax.add_collection(LineCollection(seg,colors=cs,linewidths=.48))
        ax.set_xlim(-span[0]/2-1.0,span[0]/2+1.0);ax.set_ylim(-span[1]/2-1.0,span[1]/2+1.0)
        ax.set_aspect('equal');ax.set_title('Layer '+str(key+1)+' · Z '+format(zs[key],'.2f')+' mm',fontsize=11)
        ax.set_xlabel('X from slice centre / mm',fontsize=9);ax.set_ylabel('Y / mm',fontsize=9);ax.tick_params(labelsize=8)
        ax.spines[['top','right']].set_visible(False)
    fig.suptitle(name.replace('_',' ')+' — actual diagnostic toolpaths',fontsize=15,fontweight='bold',x=.04,ha='left')
    brim='3 mm brim' if name.startswith('Bearing_Block_') else 'no brim'
    fig.text(.04,.045,'Generic 0.4 mm nozzle · 0.12 mm layers · PLA · supports off · '+brim+'. Geometry diagnostic only; physical print untested.',fontsize=9,color='#44515b')
    fig.legend(handles=[Line2D([0],[0],color='#19505d',label='Perimeters'),Line2D([0],[0],color='#e3a44a',label='Solid fill'),Line2D([0],[0],color='#c23636',label='Bridge / overhang paths')],loc='lower center',bbox_to_anchor=(.5,.085),ncol=3,frameon=False,fontsize=9)
    fig.subplots_adjust(left=.055,right=.98,top=.82,bottom=.23,wspace=.3)
    fig.savefig(path,dpi=180);plt.close(fig)

def write_summary(evidence):
    names=['Structural_Floor','Bearing_Block_AL','Bearing_Block_AR','Bearing_Block_BL','Bearing_Block_BR','Bearing_Fit_Coupon']
    if not all((evidence/(n+'_slice.json')).exists() for n in names):return
    rows=[]
    for name in names:
        p=evidence/(name+'_slice.json');d=json.loads(p.read_text());stl=ROOT/d['source']['file']
        same=sha(stl)==d['source']['sha256'];profile=evidence/d['profile_file']
        profile_same=sha(profile)==d['profile_sha256']
        if not same or not profile_same:raise RuntimeError('Stale slice record: '+name)
        rows.append({'name':name,'status':d['status'],'input_sha256':sha(stl),'input_matches_report':same,
                     'profile_matches_report':profile_same,'layers':d['gcode_stats']['extruding_layers'],
                     'brim_mm':d['brim_mm'],'warnings':d['warnings'],'empty_layers':d['gcode_stats']['empty_layers'],
                     'report':p.name,'layer_preview':d['layer_preview']})
    out={'status':'PASS' if all(r['status']=='PASS' for r in rows) else 'FAIL',
         'scope':'Six exact delivered FDM STL files sliced and selected toolpath layers inspected; generic diagnostic, not machine-qualified G-code.',
         'freecad_scope':'This report is independent of CAD validity and actual bearing/fastener fit.',
         'slicer':'PrusaSlicer 2.9.2','date_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
         'checker_sha256':sha(Path(__file__)),
         'settings':{'printer_envelope_mm':[256,256,256],'nozzle_mm':.4,'layer_height_mm':.12,
                     'material':'Generic PLA; not a calibrated Bambu material preset','temperature_c':210,'bed_c':60,
                     'perimeters':4,'supports':False,'xy_compensation_mm':0,'elephant_foot_compensation_mm':0},
         'parts':rows,
         'warning_resolution':'The initial four bearing-block runs without a brim warned Low bed adhesion. A 3 mm brim removed those warnings; original warning logs are retained. Floor and coupon needed no brim in this diagnostic.',
         'visual_review':'Selected bearing/coupon toolpath sections retain the intended bores and perimeters. Floor sections at Z0.12/1.08/2.04 mm show the plate holes, enlarged underside counterbores and wire-seat sections. Bridge/overhang toolpaths exist at the horizontal bearing fixing pilots and wire seats; physical bridging quality is untested.',
         'visual_review_scope':'Representative images inspected: Bearing_Block_AL, Bearing_Fit_Coupon and Structural_Floor. All four blocks also received exact-mesh slicing and numeric layer/path checks.',
         'not_run':['Bambu Studio machine-qualified slicing','Resin slicing/supports/drainage/layer review in PreForm',
                    'Physical print, dimensional calibration, tapped screw fit, bearing fit, axle endplay and track running'],
         'gcode_delivery':'Diagnostic G-code kept outside deliverable folder; no machine toolpath is delivered.'}
    (evidence/'FDM_Slice_Summary.json').write_text(json.dumps(out,indent=2)+'\n')

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--slicer',type=Path,required=True)
    ap.add_argument('--gcode-dir',type=Path,required=True)
    ap.add_argument('--names',nargs='+',default=['Bearing_Block_AL','Bearing_Block_AR','Bearing_Block_BL','Bearing_Block_BR','Bearing_Fit_Coupon','Structural_Floor'])
    args=ap.parse_args();evidence=ROOT/'evidence/fdm_diagnostic';evidence.mkdir(parents=True,exist_ok=True)
    args.gcode_dir.mkdir(parents=True,exist_ok=True)
    profile=evidence/'generic_04_012_PLA.ini';profile.write_text(PROFILE)
    runner=([sys.executable,str(args.slicer)] if args.slicer.suffix=='.py' else [str(args.slicer)])
    for name in args.names:
        brim=3.0 if name.startswith('Bearing_Block_') else 0.0
        profile=evidence/('generic_04_012_PLA_bearing_brim3.ini' if brim else 'generic_04_012_PLA.ini')
        profile.write_text(PROFILE.replace('brim_width = 0','brim_width = '+format(brim,'g')))
        stl=ROOT/'exports/fdm'/f'{name}.stl';gcode=args.gcode_dir/f'{name}.diagnostic.gcode'
        inp=stl_info(stl);commands=[];logs={}
        for stage,command in [
            ('info',runner+['--info',str(stl)]),
            ('slice',runner+['--load',str(profile),'--center','128,128','--export-gcode','--output',str(gcode),str(stl)])]:
            start=time.monotonic();p=subprocess.run(command,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=180)
            logs[stage]=p.stdout;(evidence/f'{name}_{stage}.log').write_text(p.stdout)
            commands.append({'stage':stage,'command':command,'returncode':p.returncode,'seconds':time.monotonic()-start})
            if p.returncode:raise RuntimeError(stage+' failed for '+name+': '+p.stdout)
        stats,segments,roles,zs=parse_gcode(gcode)
        if sha(stl)!=inp['sha256']:raise RuntimeError('STL changed during slicing: '+name)
        warnings=[]
        for log in logs.values():
            in_warning=False
            for line in log.splitlines():
                if re.search(r'warning|error|repair|floating|unsupported|empty layer',line,re.I):in_warning=True
                elif re.match(r'^\d+\s*=>',line):in_warning=False
                if in_warning and line.strip():warnings.append(line)
        report={'status':'PASS' if not stats['empty_layers'] and not stats['gaps_over_nominal_layer'] and stats['all_paths_within_256mm_envelope'] else 'FAIL',
                'scope':'Actual exported FDM mesh read and sliced, generic diagnostic only. No physical print or Bambu machine validation; resin slicing NOT RUN.',
                'slicer':'PrusaSlicer 2.9.2','profile_file':profile.name,'profile_sha256':sha(profile),'brim_mm':brim,'source':{'file':'exports/fdm/'+stl.name,**inp},
                'commands':commands,'warnings':warnings,'gcode_stats':stats,'supports_generated':False,
                'limitations':['No calibrated X1C machine profile.','Unsupported fine bridge/overhang behaviour requires actual material trial.','Bearing fits, body fastener fit, wheel running and shrinkage remain untested.'],
                'layer_preview':name+'_layers.png'}
        layer_png(name,segments,roles,zs,evidence/(name+'_layers.png'))
        (evidence/(name+'_slice.json')).write_text(json.dumps(report,indent=2)+'\n')
        print(name,report['status'],'layers',stats['extruding_layers'],'warnings',len(warnings),flush=True)
    write_summary(evidence)

if __name__=='__main__':main()
