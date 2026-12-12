#!/usr/bin/env python3
"""Independent sampled removal-path checks of the actual saved OBA geometry.

These checks compare exact solids at explicitly listed translations. They do
not certify every intervening position, flexible parts, hardware fits, screw
strength, or physical access. No authoring module is imported and no native
document is saved.
"""
import argparse, hashlib, json, os, sys, time
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, '/usr/lib/freecad-python3/lib')
sys.path.append('/usr/share/freecad/Mod')
import FreeCAD as App
import Part

ROOT = Path(__file__).resolve().parents[1]

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def box(s):
    b=s.optimalBoundingBox(False)
    return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]

def candidate(a,b):
    return all(min(a[k+3],b[k+3])-max(a[k],b[k])>1e-7 for k in range(3))

def trajectory(shapes,name,moving,direction,samples,omitted=()):
    fixed={k:v for k,v in shapes.items() if k not in moving and k not in omitted}
    fixed_boxes={k:box(v) for k,v in fixed.items()}
    poses=[]
    for travel in samples:
        clashes=[];exact=0
        for ident in moving:
            if ident not in shapes: raise ValueError('Missing removal-path component '+ident)
            s=shapes[ident].copy();s.translate(App.Vector(*[travel*x for x in direction]));b=box(s)
            for target,t in fixed.items():
                if not candidate(b,fixed_boxes[target]):continue
                exact+=1
                common=s.common(t)
                if common.Volume>1e-6:clashes.append({'moving':ident,'fixed':target,'volume_mm3':common.Volume,'intersection_bbox_mm':box(common)})
        poses.append({'translation_mm':[travel*x for x in direction],'exact_pairs':exact,'clashes':clashes,'status':'FAIL' if clashes else 'PASS'})
    return {'name':name,'status':'PASS' if all(p['status']=='PASS' for p in poses) else 'FAIL',
            'moving_ids':list(moving),'omitted_ids':list(omitted),'direction':list(direction),'poses':poses,
            'scope':'Only listed sampled translations checked with exact positive-volume intersections. This is not a continuous swept-volume certificate.'}

def pocket_yaw(shapes,parameters):
    reports=[]
    for end,sign in [('A',-1),('B',1)]:
        ident='RG_NEM_'+end
        if ident not in shapes:continue
        x=sign*(float(parameters.FrameLength)/2-float(parameters.NEMPivotSetback))
        origin=App.Vector(x,0,0);poses=[]
        fixed={k:v for k,v in shapes.items() if k!=ident};boxes={k:box(s) for k,s in fixed.items()}
        for angle in range(-10,11):
            s=shapes[ident].copy();s.rotate(origin,App.Vector(0,0,1),angle);b=box(s);clashes=[]
            for target,t in fixed.items():
                if not candidate(b,boxes[target]):continue
                common=s.common(t)
                if common.Volume>1e-6:clashes.append({'fixed':target,'volume_mm3':common.Volume,'intersection_bbox_mm':box(common)})
            poses.append({'angle_degrees':angle,'clashes':clashes,'status':'PASS' if not clashes else 'FAIL'})
        reports.append({'id':ident,'pivot_xy_mm':[x,0],'status':'PASS' if all(p['status']=='PASS' for p in poses) else 'FAIL','poses':poses,
                        'scope':'Native cassette envelope only, sampled at 1 degree increments. Bought coupler head/knuckle, centring, physical retention, continuous sweep and track running are NOT RUN.'})
    return reports

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--model',type=Path,default=ROOT/'BR_OBA_R01.FCStd')
    ap.add_argument('--manifest',type=Path,default=ROOT/'records/build_manifest.json')
    ap.add_argument('--report',type=Path,default=ROOT/'records/independent_service_access.json')
    ap.add_argument('--only-yaw',action='store_true',help='Run only the separate sampled cassette yaw check.')
    args=ap.parse_args();start=time.time();original=sha(args.model)
    manifest=json.loads(args.manifest.read_text());doc=App.openDocument(str(args.model));doc.recompute()
    shapes={r['id']:doc.getObject(r['object_name']).Shape.copy() for r in manifest['parts'] if not r.get('coupon') and not r.get('optional') and not r.get('option')}
    report={'native_file':str(args.model),'native_sha256':original,'runtime':App.Version(),'occ':Part.OCC_VERSION,
            'method':'Exact Boolean tests at listed sampled relative translations; no authoring module imported.',
            'assumptions':['Fasteners removed before moving the corresponding parts.',
                           'Bought hardware envelopes are provisional and are included in collision checks.',
                           'All six inner stanchion modules and their attached wire loops are withdrawn first; do not permanently glue them into the outer posts.',
                           'Deck and six bolsters then lift together before carrier screws are accessed from above.',
                           'The wagon is supported clear of the track for downward wheelset removal.'],
            'trajectories':[],'physical_access_and_assembly':'NOT RUN','continuous_swept_path':'NOT RUN'}
    deck=['Interior_Deck']+['Bolster_'+str(i) for i in range(1,7)]
    inner_modules=[prefix+side+str(i) for prefix in ('Post_Inner_','Wire_Lifting_Loop_') for side in ('L','R') for i in range(1,4)]
    if not args.only_yaw:
        diagnostic=trajectory(shapes,'Rejected order: deck lifted before removing inner stanchions',deck,[0,0,1],[12])
        diagnostic['acceptance_role']='Diagnostic of the rejected sequence only. Its recorded obstruction explains the mandatory removal order; it is not suppressed or treated as physical validation.'
        report['rejected_sequence_diagnostic']=diagnostic
        for side in ('L','R'):
            for i in range(1,4):
                suffix=side+str(i);group=['Post_Inner_'+suffix,'Wire_Lifting_Loop_'+suffix]
                report['trajectories'].append(trajectory(shapes,'First withdraw inner stanchion '+suffix+' with its wire loop',group,[0,0,1],[.1,.5,1,2,4,8,12,20]))
        report['trajectories'].append(trajectory(shapes,'Then lift deck with six bolsters after removing inner stanchions',deck,[0,0,1],[.1,.25,.5,1,2,4,8,12,18,25],inner_modules))
        for i in range(1,7):
            report['trajectories'].append(trajectory(shapes,'Bolster '+str(i)+' lifts from its recess',['Bolster_'+str(i)],[0,0,1],[.05,.10,.20,.40,.80,1.5,3.0]))
        for axle in ('A','B'):
            group=['HW_Wheelset_'+axle]+[prefix+axle+side for prefix in ('RG_Carrier_','HW_Bearing_') for side in ('L','R')]
            report['trajectories'].append(trajectory(shapes,'Finally lower axle '+axle+' and carriers together',group,[0,0,-1],[.1,.25,.5,1,2,4,8,16],deck+inner_modules))
    report['coupling_yaw']=pocket_yaw(shapes,doc.getObject('Parameters'))
    App.closeDocument(doc.Name);report['native_preserved']=sha(args.model)==original
    report['seconds']=time.time()-start;report['status']='PASS' if report['native_preserved'] and all(t['status']=='PASS' for t in report['trajectories']+report['coupling_yaw']) else 'FAIL'
    args.report.parent.mkdir(parents=True,exist_ok=True);args.report.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'status':report['status'],'seconds':report['seconds'],'trajectories':[{'name':t['name'],'status':t['status'],'clashes':sum(len(p['clashes']) for p in t['poses'])} for t in report['trajectories']]}),flush=True)
    return 0 if report['status']=='PASS' else 1

if __name__=='__main__':
    code=main();sys.stdout.flush();sys.stderr.flush();os._exit(code)
