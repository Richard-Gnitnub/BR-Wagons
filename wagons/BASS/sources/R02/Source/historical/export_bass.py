#!/usr/bin/env python3
"""Export the final native Bass document without rebuilding its feature history."""
import os,sys,json,math,csv,argparse
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.extend(['/usr/lib/freecad/lib','/usr/lib/freecad/Mod'])
import FreeCAD as A,Part,MeshPart
ap=argparse.ArgumentParser(description=__doc__)
ap.add_argument('--only',help='Comma-separated native part names to retessellate; other current STL bytes are retained.')
args=ap.parse_args();only=set(args.only.split(',')) if args.only else None
manifest=json.loads((ROOT/'build_manifest.json').read_text())
NAME=manifest['model'];native=ROOT/manifest['native_file'];doc=A.openDocument(str(native));doc.recompute()
parts=[doc.getObject(n) for n in manifest['printed_parts']];refs=[doc.getObject(n) for n in manifest['reference_parts']];new=[doc.getObject(n) for n in manifest['new_parts']]
revised_names=[n for n in manifest['printed_parts'] if n.startswith(('BodyDoor','BodyStanchion')) or n=='TimberFloorInsertBody']
manifest['revised_parts']=revised_names+['HandbrakeAssemblyLeft','HandbrakeAssemblyRight']
manifest['unchanged_from_R01_parts']=[n for n in manifest['printed_parts'] if n not in manifest['revised_parts']]
manifest['mesh_settings'].update(revised_side_linear_deflection_mm=0.005,revised_side_angular_degrees=2)
previous_parts={x['name']:x for x in manifest['parts']}
if only and not only.issubset(set(manifest['printed_parts'])|set(manifest['reference_parts'])):raise ValueError('Unknown selective export part')
sheet=doc.Bass;rows=manifest['parameter_rows'];manifest['parts']=[]
palette={'frame':(0.13,0.15,0.16),'body':(0.55,0.57,0.57),'floor':(0.42,0.37,0.29),'metal':(0.33,0.37,0.38),'detail':(0.15,0.17,0.18),'wire':(0.90,0.91,0.87)}
def paint_rules(n):
    yellow=[0.95,0.75,0.08];white=[0.90,0.91,0.87]
    if n.startswith('BodyDoor'):return [{'name':'Yellow top rail','color':yellow,'centroid_bounds_mm':{'z':[27.31,None]}}]
    if n.startswith('BodyEnd'):return [{'name':'Yellow end top rail','color':yellow,'centroid_bounds_mm':{'z':[28.20,None]}}]
    if 'BearingHolder' in n:
        xx=-6320/76.2/2 if n.startswith('Fixed') else 6320/76.2/2
        return [{'name':'Yellow axlebox lid','color':yellow,'centroid_abs_bounds_mm':{'y':[14.519,None]},'radial_mm':{'axes':['x','z'],'centre':[xx,6.0],'radius':[0,1.101]}}]
    if n.startswith('HandbrakeAssembly'):
        xr=[8.39,None] if n.endswith('Left') else [None,-8.39]
        return [{'name':'White guard and grips','color':white,'centroid_bounds_mm':{'x':xr,'z':[None,15.05]},'centroid_abs_bounds_mm':{'y':[16.7,None]}}]
    return []
def kind(n):
    if n.startswith('WireGrab'):return 'wire'
    if n.startswith(('BodyDoor','BodyStanchion','BodyEnd')):return 'body'
    if n=='TimberFloorInsertBody':return 'floor'
    if n.startswith('Handbrake'):return 'detail'
    if n.startswith(('HydraulicBuffer','DummyDrawhook','AirHose')) or 'Reference' in n:return 'metal'
    return 'frame'
scene=[]
for directory in ['STL','render_meshes']:(ROOT/directory).mkdir(exist_ok=True)
for i,o in enumerate(parts+refs,1):
    sh=o.Shape.copy();lin,ang=(0.005,2) if o in new or o.Name in revised_names else (0.01,5)
    selected=only is None or o.Name in only
    renderpath=ROOT/'render_meshes'/(o.Name+'.stl')
    if selected:
        mesh=MeshPart.meshFromShape(Shape=sh,LinearDeflection=lin,AngularDeflection=math.radians(ang),Relative=False)
        mesh.write(str(renderpath))
    elif not renderpath.is_file():raise ValueError('Missing retained render mesh '+o.Name)
    scene.append({'name':o.Name,'mesh_file':str(renderpath.relative_to(ROOT)),'color':palette[kind(o.Name)],
         'kind':kind(o.Name),'face_color_rules':paint_rules(o.Name),'exploded_offset':[float(doc.getObject('Exploded_'+o.Name).LinkPlacement.Base[k]) for k in range(3)]})
    if o.Name.startswith(('BodyDoor','BodyEnd','BodyStanchion')):
        scene[-1]['height_color_rule']={'name':'Dark fittings below floor','below_z_mm':1298/76.2,'color':[0.13,0.15,0.16]}
    if o in parts:
        if not selected:
            previous=previous_parts.get(o.Name)
            if not previous or not (ROOT/'STL'/previous['stl']).is_file():raise ValueError('Missing retained print mesh '+o.Name)
            if abs(float(previous['volume_mm3'])-sh.Volume)>1e-6:raise ValueError('Unselected native part changed '+o.Name)
            manifest['parts'].append(previous)
            continue
        # Individual geometry-only print components: translated to positive XYZ.
        # No supports, no shrink compensation, no printer job is claimed.
        bb=sh.BoundBox;delta=A.Vector(-bb.XMin,-bb.YMin,-bb.ZMin)
        mesh.translate(delta.x,delta.y,delta.z)
        file=f'{i:02d}_{o.Name}.stl';mesh.write(str(ROOT/'STL'/file))
        manifest['parts'].append({'name':o.Name,'stl':file,'material_role':'FDM functional or engineering resin' if o.Name in ['MainFrame','FixedCarrier','RockingCarrier'] else 'fine-detail resin',
          'linear_deflection_mm':lin,'angular_deflection_degrees':ang,'triangles':mesh.CountFacets,'valid':sh.isValid(),'solids':len(sh.Solids),'volume_mm3':sh.Volume,
          'assembly_bounds_mm':[bb.XMin,bb.XMax,bb.YMin,bb.YMax,bb.ZMin,bb.ZMax],
          'print_translation_mm':[delta.x,delta.y,delta.z],'size_mm':[bb.XLength,bb.YLength,bb.ZLength]})
        print('EXPORTED',o.Name,mesh.CountFacets,flush=True)
Part.export(parts,str(ROOT/(NAME+'.step')))
doc.recompute()
(ROOT/'build_manifest.json').write_text(json.dumps(manifest,indent=2))
(ROOT/'render_scene.json').write_text(json.dumps({'objects':scene,'detail_view':{'bounds_mm':[[-36,-20,2],[26,-10,31]],'back':[0.1,-1,0.16],'margin':1.1,'width':1600,'height':960}},indent=2))
with (ROOT/'Parameters_Bass.csv').open('w',newline='') as f:
    w=csv.writer(f);w.writerow(['Parameter','Cell','Input','Current value','Meaning / range'])
    for alias,row in rows.items():w.writerow([alias,'B'+str(row),sheet.getContents('B'+str(row)),str(getattr(sheet,alias)),sheet.getContents('C'+str(row))])
side_record=json.loads((ROOT/'side_baseline_rebuild.json').read_text())
with (ROOT/'Parameters_OCA.csv').open('w',newline='') as f:
    w=csv.writer(f);w.writerow(['Parameter','Cell','Input','Current value','Meaning / range'])
    for alias,row in side_record['parameter_rows'].items():
        w.writerow([alias,'B'+str(row),doc.Parameters.getContents('B'+str(row)),str(getattr(doc.Parameters,alias)),doc.Parameters.getContents('C'+str(row))])
# Inspect every final STL and record only actual exact duplicate-vertex facets.
# Drop those representation-only collapses; preserve all other facet bytes.
import runpy
runpy.run_path(str(ROOT/'clean_stl_rounding.py'))
print('BUILD_COMPLETE',native,flush=True)
A.closeDocument(doc.Name)
