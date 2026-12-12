"""Isolated handrail contingency; never opens or changes the delivered master."""
import os,sys,json,math
from pathlib import Path
os.environ.setdefault('UCX_VFS_ENABLE','n')
sys.path.insert(0,'/usr/lib/freecad-python3/lib')
sys.path.insert(0,'/workspace/scratch/7d0c461e271d/Norsk_Hydro_Holdall_R01/source')
import FreeCAD as App
import Part,Mesh,MeshPart
from native import Builder,sheet
from verify_exports import topology_checks,stable_mesh_volume,bounds

OUT=Path('/tmp/norsk_holdall/rounded_handrail_trial')
OUT.mkdir(parents=True,exist_ok=True)
p=json.loads(Path('/workspace/scratch/7d0c461e271d/Norsk_Hydro_Holdall_R01/records/parameter_values.json').read_text())
d=App.newDocument('RoundedHandrailTrial')
rows=[(k,p[k],'BASELINE','Copied current model datum') for k in ['FrameLength','EndHandrailWire','EndHandrailY','EndHandrailLowZ','EndHandrailHighZ']]
rows.append(('EndHandrailBendRadius',.60,'MANUFACTURING PROPOSAL','Centreline bend radius, not measured prototype or formed hardware'))
params=sheet(d,'Parameters',rows)
group=d.addObject('App::DocumentObjectGroup','NativeDefinitions')
B=Builder(d,group,params)
results={'method':'Native cylinders and full-section quarter tori, exactly tangent at shared circular interfaces; no healing or mesh repair. Tests use actual assembled positions.', 'runtime':str(App.Version()),'occ':Part.OCC_VERSION,'parts':[]}
for sign,tag in [(-1,'L'),(1,'R')]:
    x='$FrameLength/2+2.25 mm';y=f'{sign}*$EndHandrailY'
    lo='$EndHandrailLowZ';hi='$EndHandrailHighZ';r='$EndHandrailBendRadius'
    start='$FrameLength/2-.65 mm'
    bits=[B.cyl('HandrailB'+tag+'Upright','$EndHandrailWire/2',hi+'-'+lo+'-2*'+r,x,y,lo+'+'+r)]
    for end,z,axis in [('Lower',lo,(0,1,0)),('Upper',hi,(0,-1,0))]:
        bits.append(B.cyl('HandrailB'+tag+end+'Straight','$EndHandrailWire/2','('+x+')-'+r+'-('+start+')',start,y,z,(1,0,0)))
        tz=z+'+'+r if end=='Lower' else z+'-'+r
        torus=B.torus('HandrailB'+tag+end+'Bend',r,'$EndHandrailWire/2','('+x+')-'+r,y,tz,axis)
        torus.Angle1=-180;torus.Angle2=180;torus.Angle3=90
        bits.append(torus)
    obj=B.fuse('RoundedHandrailB'+tag,bits)
    d.recompute()
    s=obj.Shape
    try:extended=s.check(True);err=None
    except Exception as exc:extended=None;err=str(exc)
    row={'id':tag,'object':obj.Name,'native_type':obj.TypeId,'valid':s.isValid(),'solids':len(s.Solids),'extended_check':str(extended),'extended_error':err,'bounds_mm':bounds(s,True),'volume_mm3':s.Volume,'surfaces':sorted(set(type(f.Surface).__name__ for f in s.Faces)),'mesh':[]}
    for linear in [.01,.005]:
        m=MeshPart.meshFromShape(Shape=s.cleaned(),LinearDeflection=linear,AngularDeflection=math.radians(5),Relative=False)
        path=OUT/f'RoundedHandrail{tag}_{linear:g}_5deg.stl'
        m.write(str(path));received=Mesh.Mesh(str(path))
        vertices,facets=received.Topology
        topology=topology_checks([tuple(v) for v in vertices],facets)
        native={'solid':received.isSolid(),'components':received.countComponents(),'invalid_points':received.hasInvalidPoints(),'invalid_neighbourhood':received.hasInvalidNeighbourhood(),'nonmanifolds':received.hasNonManifolds(),'self_intersections':received.hasSelfIntersections()}
        vol=stable_mesh_volume(vertices,facets)
        delta=max(abs(a-b) for a,b in zip(bounds(received),bounds(s,True)))
        rel=abs(vol-s.Volume)/s.Volume
        passed=topology['status']=='PASS' and topology['edge_connected_components']==1 and native['solid'] and native['components']==1 and not any(native[k] for k in ['invalid_points','invalid_neighbourhood','nonmanifolds','self_intersections']) and rel<=.005 and delta<=linear+.00005
        row['mesh'].append({'linear_mm':linear,'angular_degrees':5,'file':str(path),'topology':topology,'native_mesh_checks':native,'stable_volume_mm3':vol,'relative_volume_delta':rel,'max_bound_delta_mm':delta,'status':'PASS' if passed else 'FAIL'})
    results['parts'].append(row)
d.saveAs(str(OUT/'RoundedHandrailTrial.FCStd'))
results['status']='PASS' if all(r['valid'] and r['solids']==1 and not r['extended_error'] and all(m['status']=='PASS' for m in r['mesh']) for r in results['parts']) else 'FAIL'
(OUT/'trial_results.json').write_text(json.dumps(results,indent=2))
print(json.dumps(results,indent=2))
App.closeDocument(d.Name)
