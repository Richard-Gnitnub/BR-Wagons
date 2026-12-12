#!/usr/bin/env python3
"""Render the ACTUAL delivered VGA meshes, without smooth shading.

1. /usr/bin/python3 source/render_model.py --prepare
2. blender -b -t 6 --python source/render_model.py -- --render
3. python3 source/render_model.py --contact-sheet

Preparation reads final assembly STL hashes from parts_manifest.json, plus the
saved native exploded App::Links. Bought wheelset envelopes are meshed solely
for these inspection images and are explicitly not printable deliverables.
These are Blender inspection renders, not FreeCAD GUI screenshots. No imported
mesh is subdivided, smoothed, repaired or re-scaled by this renderer.
"""
from pathlib import Path
import argparse,hashlib,json,math,sys
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'previews'
INPUTS=OUT/'inputs'


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def vector(v):return [float(v.x),float(v.y),float(v.z)]
def bounds(s):
    b=s.BoundBox;return [[b.XMin,b.YMin,b.ZMin],[b.XMax,b.YMax,b.ZMax]]


def prepare():
    sys.path.append('/usr/lib/freecad/lib')
    import FreeCAD as App,Part,MeshPart
    OUT.mkdir(exist_ok=True);INPUTS.mkdir(exist_ok=True)
    old_inputs=OUT/'render_inputs.json'
    if old_inputs.exists():
        history=OUT/'history';history.mkdir(exist_ok=True)
        old_hash=sha(old_inputs);(history/('render_inputs_'+old_hash[:16]+'.json')).write_bytes(old_inputs.read_bytes())
        old_manifest=OUT/'render_manifest.json'
        if old_manifest.exists():
            old=json.loads(old_manifest.read_text())
            for row in old.get('views',[]):row.setdefault('input_snapshot_sha256',old.get('inputs_sha256',old_hash))
            old_manifest.write_text(json.dumps(old,indent=2))
    manifest=json.loads((ROOT/'parts_manifest.json').read_text())
    if not manifest['all_export_checks_passed']:raise RuntimeError('Final mesh export checks have not passed')
    mapping=json.loads((ROOT/'source/component_map.json').read_text())
    reverse={v:k for k,v in mapping['parts'].items()}
    doc=App.openDocument(str(ROOT/'CAD/VGA_Native_R03.FCStd'))
    rows=[]
    for row in manifest['parts']:
        path=ROOT/row['assembly_stl']
        if sha(path)!=row['assembly_sha256']:raise RuntimeError('Delivered STL hash mismatch: '+str(path))
        key=reverse.get(row['object_name'],row['object_name'])
        link=doc.getObject('Exploded_'+key)
        if link is None:raise RuntimeError('Native exploded link missing for '+key)
        off=vector(link.LinkPlacement.Base)
        source_shape=Part.getShape(doc.getObject(row['object_name']),transform=True)
        exploded_shape=Part.getShape(link,transform=True)
        a,e=bounds(source_shape),bounds(exploded_shape)
        error=max(abs(a[i][j]+off[j]-e[i][j]) for i in range(2) for j in range(3))
        if error>1e-6:raise RuntimeError('Native explosion is not the expected pure translation for '+key+': '+str(error))
        rows.append({'name':key,'object_name':row['object_name'],'path':row['assembly_stl'],'sha256':row['assembly_sha256'],'triangles':row['facets'],'exploded_offset':off,'native_explosion_bounds_error_mm':error,'role':'delivered_printable_mesh'})
    for key,name in mapping['bought_references'].items():
        obj=doc.getObject(name);shape=Part.getShape(obj,transform=True)
        mesh=MeshPart.meshFromShape(Shape=shape,LinearDeflection=.01,AngularDeflection=math.radians(5),Relative=False)
        path=INPUTS/('REFERENCE_NOT_PRINTABLE_'+name+'.stl');mesh.write(str(path))
        link=doc.getObject('Exploded_'+key)
        rows.append({'name':key,'object_name':name,'path':str(path.relative_to(ROOT)),'sha256':sha(path),'triangles':mesh.CountFacets,'exploded_offset':vector(link.LinkPlacement.Base),'role':'bought_wheelset_clearance_reference'})
    for key,name in mapping.get('metal_references',{}).items():
        obj=doc.getObject(name);shape=Part.getShape(obj,transform=True)
        mesh=MeshPart.meshFromShape(Shape=shape,LinearDeflection=.01,AngularDeflection=math.radians(5),Relative=False)
        path=INPUTS/('METAL_REFERENCE_NOT_PRINTABLE_'+name+'.stl');mesh.write(str(path))
        link=doc.getObject('Exploded_'+key)
        rows.append({'name':key,'object_name':name,'path':str(path.relative_to(ROOT)),'sha256':sha(path),'triangles':mesh.CountFacets,'exploded_offset':vector(link.LinkPlacement.Base),'role':'separately_made_metal_wire_reference'})
    oldroot=ROOT/'baseline/R02'
    old_manifest=json.loads((oldroot/'parts_manifest.json').read_text())
    r02_rows=[]
    for row in old_manifest['parts']:
        path=oldroot/row['assembly_stl']
        if sha(path)!=row['assembly_sha256']:raise RuntimeError('R02 baseline STL changed')
        r02_rows.append({'name':row['name'],'path':str(path.relative_to(ROOT)),'sha256':sha(path),'triangles':row['facets']})
    olddoc=App.openDocument(str(oldroot/'CAD/VGA_Native_R02.FCStd'))
    for obj in list(olddoc.BoughtInReferences.Group)+list(olddoc.MetalDetails.Group):
        mesh=MeshPart.meshFromShape(Shape=Part.getShape(obj,transform=True),LinearDeflection=.01,AngularDeflection=math.radians(5),Relative=False)
        path=INPUTS/('R02_REFERENCE_NOT_PRINTABLE_'+obj.Name+'.stl');mesh.write(str(path))
        key=obj.Name if obj.Name.startswith('Metal_') else 'wheelset_A' if obj.Name.endswith('A') else 'wheelset_B'
        r02_rows.append({'name':key,'path':str(path.relative_to(ROOT)),'sha256':sha(path),'triangles':mesh.CountFacets})
    coupons=[]
    for row in manifest['fit_coupons']:
        path=ROOT/row['assembly_stl']
        if sha(path)!=row['assembly_sha256']:raise RuntimeError('Coupon STL hash mismatch')
        coupons.append({'name':row['name'],'path':row['assembly_stl'],'sha256':row['assembly_sha256'],'triangles':row['facets']})
    baseline=ROOT/'originals/VGA_Wagon_v0_1.stl'
    data={'method':'Blender Cycles inspection rendering of delivered assembly STL bytes. Flat face shading; no mesh smoothing, subdivision or repair.',
          'units':'millimetres','parts_manifest_sha256':sha(ROOT/'parts_manifest.json'),'native_fcstd_sha256':sha(ROOT/'CAD/VGA_Native_R03.FCStd'),
          'baseline':{'path':str(baseline.relative_to(ROOT)),'sha256':sha(baseline),'translation_mm':[-66.997,-70.3995,-20.2638],'scale':1.0,'datum_note':'Source has no wheels: rail datum inferred from nominal12mm wheel diameter and measured bearing centre.'},
          'parts':rows,'r02_parts':r02_rows,'coupons':coupons,'colours':'Illustrative aluminium panels, charcoal roof and underframe, oxide-red ends. No numbered vehicle livery claimed.',
          'exploded_method':'Each delivered assembly mesh receives the pure translation read from its corresponding saved native App::Link. Translated shape bounds verified against the native linked geometry.',
          'wheelsets':'Native bought-part clearance envelopes only; widths/flanges/back-to-back are assumptions. Not wheelset print files.'}
    (OUT/'render_inputs.json').write_text(json.dumps(data,indent=2))
    print(json.dumps({'parts':len(rows),'coupons':len(coupons),'native_link_translation_checks':'PASS','inputs':str(OUT/'render_inputs.json')},indent=2))


def render(selected=None):
    import bpy
    from mathutils import Vector
    from bpy_extras.object_utils import world_to_camera_view
    data=json.loads((OUT/'render_inputs.json').read_text())
    for r in data['parts']+data['r02_parts']+data['coupons']+[data['baseline']]:
        if sha(ROOT/r['path'])!=r['sha256']:raise RuntimeError('Input changed since prepare: '+r['path'])
    bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
    scene=bpy.context.scene
    bpy.context.preferences.filepaths.save_version=0
    scene.render.engine='CYCLES';scene.cycles.samples=24;scene.cycles.use_denoising=False
    scene.render.image_settings.file_format='PNG';scene.render.film_transparent=False
    scene.render.image_settings.color_mode='RGB';scene.render.image_settings.color_depth='8'
    scene.view_settings.view_transform='Standard';scene.view_settings.look='Medium High Contrast'
    scene.view_settings.exposure=0;scene.view_settings.gamma=1
    scene.world.use_nodes=True
    scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.94,.95,.96,1)
    scene.world.node_tree.nodes['Background'].inputs[1].default_value=.5
    def material(name,colour,metal=.0,rough=.48):
        m=bpy.data.materials.new(name);m.use_nodes=True
        p=m.node_tree.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=(*colour,1)
        p.inputs['Metallic'].default_value=metal;p.inputs['Roughness'].default_value=rough
        return m
    mats={
      'neutral':material('Neutral inspection grey',(.36,.42,.46),.05,.44),
      'panel':material('Illustrative aluminium panel',(.56,.60,.62),.28,.47),
      'roof':material('Illustrative dark fixed roof',(.075,.09,.105),.06,.6),
      'end':material('Illustrative oxide-red framing',(.36,.065,.045),.04,.52),
      'frame':material('Charcoal underframe',(.105,.125,.14),.08,.48),
      'wheel':material('Bought wheel envelope',(.22,.235,.25),.42,.42),
      'buffer':material('Buffer head and housing',(.17,.19,.21),.22,.4),
      'coupon':material('Interface coupon',(.48,.57,.61),.04,.48),
      'metal':material('Separately fitted metal wire',(.64,.59,.43),.5,.38),
    }
    def category(n):
        if n.startswith('Panel_'):return 'panel'
        if n=='Fixed_Roof':return 'roof'
        if n.startswith('End_'):return 'end'
        if n.startswith('wheelset_'):return 'wheel'
        if n.startswith('Buffer_'):return 'buffer'
        if n.startswith('Metal_'):return 'metal'
        return 'frame'
    items={};coupons={};r02items={}
    def load(name,path,mat):
        bpy.ops.wm.stl_import(filepath=str(path))
        o=bpy.context.object;o.name=name
        o.data.materials.clear();o.data.materials.append(mat)
        for f in o.data.polygons:f.use_smooth=False
        o.hide_render=True
        return o
    for row in data['parts']:
        o=load(row['name'],ROOT/row['path'],mats[category(row['name'])]);items[row['name']]={'obj':o,**row}
    for row in data['r02_parts']:
        o=load('R02_'+row['name'],ROOT/row['path'],mats['neutral']);r02items[row['name']]={'obj':o,**row}
    for row in data['coupons']:
        o=load('Coupon_'+row['name'],ROOT/row['path'],mats['coupon']);coupons[row['name']]={'obj':o,**row}
    before=load('Source_v01_no_scale',ROOT/data['baseline']['path'],mats['neutral']);before.location=data['baseline']['translation_mm']
    for loc,energy,size in [((-80,-130,180),240000,130),((100,100,120),160000,115),((-100,70,20),70000,90),((20,-30,-110),35000,100)]:
        bpy.ops.object.light_add(type='AREA',location=loc);light=bpy.context.object;light.data.energy=energy;light.data.shape='DISK';light.data.size=size
    bpy.ops.object.camera_add();cam=bpy.context.object;cam.name='InspectionCamera';cam.data.type='ORTHO';scene.camera=cam
    views=[]
    def view(name,dataset,location,target,scale,res=(1600,900),colour=False,include=None,offsets=None,samples=24,note=''):
        views.append({'name':name,'dataset':dataset,'location':location,'target':target,'scale':scale,'resolution':res,'colour':colour,'include':include,'offsets':offsets or {},'samples':samples,'note':note})
    # The before/after cameras are intentionally identical and retain scale.
    matched=[
      ('side_A',(0,-350,25.5),(0,0,25.5),210,(1600,600)),
      ('side_B',(0,350,25.5),(0,0,25.5),210,(1600,600)),
      ('end_A',(350,0,25.5),(0,0,25.5),65,(1000,1000)),
      ('end_B',(-350,0,25.5),(0,0,25.5),65,(1000,1000)),
      ('top',(0,0,350),(0,0,25.5),210,(1600,500)),
      ('underside',(155,-215,-150),(0,0,25.5),220,(1600,900)),
      ('threequarter',(155,-215,135),(0,0,24),220,(1600,1000)),
    ]
    for name,loc,tgt,scale,res in matched:
        for dataset in ['r02','revised']:
            view(('baseline' if dataset=='r02' else 'revised')+'_'+name,dataset,loc,tgt,scale,res,note='Matched R02/R03 camera and rail datum. Same scale; wheelsets are bought-part clearance envelopes.')
    view('assembled_overview','revised',(155,-215,135),(0,0,24),220,(1800,1125),True,samples=40,note='Delivered mesh assembly, illustrative colours, flat face shading.')
    view('exploded_overview','exploded',(185,-245,240),(0,0,26),300,(1800,1250),True,samples=32,note='Delivered meshes translated by native exploded-link placements; wheelsets are bought references.')
    for ds in ['r02','revised']:
        view(('baseline_' if ds=='r02' else '')+'detail_upper_seam',ds,(52,-105,71),(0,-13,42),65,(1500,950),False,samples=32,note='Actual flat-shaded mesh close-up of central panel seam, curved shoulder and fixed roof junction.')
    view('detail_ribs','revised',(-10,-105,54),(-35,-17,31),42,(1400,950),False,samples=32,note='Actual delivered panel ribs and skin; channels/lips are native solids, not shading effects.')
    view('detail_end_framing','revised',(150,-105,82),(82,0,27),77,(1400,1050),True,samples=32,note='End A, optional printed buffers and end fittings. No identity-specific livery claim.')
    under=[k for k in items if not (k.startswith('Panel_') or k.startswith('End_') or k.startswith('Buffer_') or k=='Fixed_Roof' or k.startswith('ballast_'))]
    view('detail_suspension','revised',(83,-95,20),(59,-10,8),40,(1400,1000),False,['suspension_AL','wheelset_A'],samples=32,note='Actual removable suspension_AL mesh and bought wheelset_A clearance envelope, isolated to expose five native circular-arc leaves, carrier and fixing holes. Cosmetic rigid suspension; physical fit untested.')
    view('detail_coupling_socket','revised',(112,-24,22),(77,0,8),32,(1400,950),False,['coupling_drawbar_A','coupling_retainer_A'],{'coupling_retainer_A':(0,0,-2)},32,'Actual coupling/retainer meshes isolated; retainer lowered2mm for visibility. Socket fit remains provisional.')
    view('detail_roof_key','coupon',(109,-13,68),(79,8,49),22,(1400,1000),False,['Fit_Roof_Key','Fit_Roof_Socket'],{'Fit_Roof_Key':(0,0,4)},32,'Actual delivered mating coupon meshes. Roof key raised4mm solely to reveal interface; nominal0.2mm per-face clearance remains untested.')
    # Open-top inspection of detachable ballast arrangement, using actual parts.
    subset=['chassis','ballast_well','ballast_cover']
    view('detail_ballast','revised',(95,-120,110),(0,0,18),150,(1400,900),False,subset,{'ballast_cover':(0,0,14)},24,'Actual separate well and cover; cover raised14mm for display. Well rests directly on deck and twoM2 screws clamp the stack.')
    view('source_original_threequarter','original',(155,-215,135),(0,0,24),220,(1600,1000),False,samples=24,note='Preserved original v0.1 mesh, rigid alignment only; no wheels or buffer heads in source.')
    view('baseline_detail_ribs','r02',(-10,-105,54),(-35,-17,31),42,(1400,950),False,samples=32,note='R02 baseline at exactly the R03 rib detail camera.')
    view('baseline_detail_end_framing','r02',(150,-105,82),(82,0,27),77,(1400,1050),True,samples=32,note='R02 baseline at exactly the R03 end detail camera.')
    view('baseline_detail_suspension','r02',(83,-95,20),(59,-10,8),40,(1400,1000),False,['suspension_AL','wheelset_A'],samples=32,note='R02 native suspension/wheel envelope at the R03 camera.')
    view('detail_rib_runner_coupon','coupon',(-68,65,31),(-70,16,18),10,(1300,950),False,['Fit_Rib_Runner_Detail'],samples=32,note='Actual native-cropped rib, paired fasteners and runner coupon. Same geometry and mesh as delivered print part.')
    view('resin_coupon','coupon',(25,-48,90),(0,0,1),65,(1800,1050),False,['Resin_Fastener_Matrix','Resin_Groove_Channel_Matrix'],{'Resin_Fastener_Matrix':(-14,0,0),'Resin_Groove_Channel_Matrix':(14,0,0)},40,'Actual exported native comparison coupons. Left: paired-head diameter/relief matrix. Right: engraved grooves and supported channel walls. Geometry samples only; no physical print qualification.')
    priority={name:i for i,name in enumerate([
        'assembled_overview','resin_coupon','detail_ribs','baseline_detail_ribs',
        'detail_end_framing','baseline_detail_end_framing',
        'detail_suspension','baseline_detail_suspension',
        'detail_upper_seam','baseline_detail_upper_seam',
        'detail_rib_runner_coupon','exploded_overview','revised_side_A','revised_end_A'])}
    views.sort(key=lambda v:priority.get(v['name'],100))
    records=[]
    if (OUT/'render_manifest.json').exists():records=json.loads((OUT/'render_manifest.json').read_text()).get('views',[])
    for spec in views:
        if selected and spec['name'] not in selected:continue
        before.hide_render=True
        for it in list(items.values())+list(coupons.values())+list(r02items.values()):it['obj'].hide_render=True;it['obj'].location=(0,0,0)
        visible=[]
        if spec['dataset']=='original':before.hide_render=False;visible=[before]
        else:
            pool=coupons if spec['dataset']=='coupon' else r02items if spec['dataset']=='r02' else items
            for k,it in pool.items():
                if spec['include'] is not None and k not in spec['include']:continue
                o=it['obj'];o.hide_render=False;visible.append(o)
                o.data.materials[0]=mats[category(k)] if spec['colour'] and pool is not coupons else (mats['wheel'] if k.startswith('wheelset_') else mats['neutral'])
                if spec['dataset']=='exploded':o.location=it['exploded_offset']
                if k in spec['offsets']:o.location=Vector(o.location)+Vector(spec['offsets'][k])
        cam.location=spec['location'];cam.rotation_euler=(Vector(spec['target'])-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.ortho_scale=spec['scale']
        scene.render.resolution_x,scene.render.resolution_y=spec['resolution'];scene.render.resolution_percentage=100;scene.cycles.samples=spec['samples']
        bpy.context.view_layer.update()
        # Full-view framing is checked numerically. Close-ups intentionally crop.
        projected=[]
        for o in visible:
            for corner in o.bound_box:
                p=world_to_camera_view(scene,cam,o.matrix_world@Vector(corner));projected.append((p.x,p.y))
        pb=[min(p[0] for p in projected),min(p[1] for p in projected),max(p[0] for p in projected),max(p[1] for p in projected)]
        full=spec['name'].startswith(('baseline_side','revised_side','baseline_end','revised_end','baseline_top','revised_top','baseline_under','revised_under','baseline_three','revised_three','assembled_','exploded_'))
        if full and not (min(pb[:2])>=.015 and max(pb[2:])<=.985):raise RuntimeError('Camera framing failed for '+spec['name']+': '+str(pb))
        path=OUT/(spec['name']+'.png');scene.render.filepath=str(path)
        print('RENDER '+spec['name'],flush=True);bpy.ops.render.render(write_still=True)
        record={'input_snapshot_sha256':sha(OUT/'render_inputs.json'),'name':spec['name'],'path':str(path.relative_to(ROOT)),'sha256':sha(path),'dataset':spec['dataset'],'camera':{'location':spec['location'],'target':spec['target'],'orthographic_scale_mm':spec['scale']},'resolution':spec['resolution'],'visible_objects':[o.name for o in visible],'projected_bbox_0_to_1':pb,'full_view_framing_pass':True if full else 'close-up; deliberate cropping','flat_face_shading':True,'note':spec['note']}
        records=[r for r in records if r['name']!=spec['name']]+[record]
        (OUT/'render_manifest.json').write_text(json.dumps({'method':data['method'],'inputs_sha256':sha(OUT/'render_inputs.json'),'blender_version':bpy.app.version_string,'smooth_shading':False,'mesh_subdivision':False,'views':records},indent=2))
    # Reusable renderer scene opens on the assembled wagon, not the last detail.
    before.hide_render=True
    for it in list(coupons.values())+list(r02items.values()):it['obj'].hide_render=True
    for k,it in items.items():
        it['obj'].hide_render=False;it['obj'].location=(0,0,0);it['obj'].data.materials[0]=mats[category(k)]
    cam.location=(155,-215,135);cam.rotation_euler=(Vector((0,0,24))-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.ortho_scale=220
    scene.render.resolution_x=1800;scene.render.resolution_y=1125
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'VGA_R03_mesh_inspection.blend'))


def contact_sheet():
    from PIL import Image,ImageDraw,ImageFont
    OUT.mkdir(exist_ok=True)
    try:font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',21)
    except:font=ImageFont.load_default()
    def sheet(names,out,cols=2,w=850,h=520):
        rows=math.ceil(len(names)/cols);can=Image.new('RGB',(cols*w,rows*h),(255,255,255));draw=ImageDraw.Draw(can)
        for i,name in enumerate(names):
            p=OUT/(name+'.png')
            if not p.exists():continue
            im=Image.open(p).convert('RGB');im.thumbnail((w-24,h-55));x=(i%cols)*w+(w-im.width)//2;y=(i//cols)*h+42+(h-50-im.height)//2;can.paste(im,(x,y))
            label=('R02 - ' if name.startswith('baseline_') else 'R03 - ')+name.removeprefix('baseline_').removeprefix('revised_').removeprefix('detail_').replace('_',' ')
            draw.text(((i%cols)*w+16,(i//cols)*h+12),label,font=font,fill=(22,30,36))
        can.save(OUT/out)
    names=[]
    for v in ['side_A','side_B','end_A','end_B','top','underside','threequarter']:
        names += ['baseline_'+v,'revised_'+v]
    sheet(names,'matched_views_contact.png',w=850,h=520)
    sheet(['baseline_detail_upper_seam','detail_upper_seam','baseline_detail_ribs','detail_ribs','baseline_detail_end_framing','detail_end_framing','baseline_detail_suspension','detail_suspension'],'details_contact.png',w=850,h=600)
    print('Contact sheets saved')


if __name__=='__main__':
    argv=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:]
    p=argparse.ArgumentParser();p.add_argument('--prepare',action='store_true');p.add_argument('--render',action='store_true');p.add_argument('--contact-sheet',action='store_true');p.add_argument('--views',default='')
    args=p.parse_args(argv)
    if args.prepare:prepare()
    elif args.render:render(set(args.views.split(',')) if args.views else None)
    elif args.contact_sheet:contact_sheet()
    else:p.print_help()
