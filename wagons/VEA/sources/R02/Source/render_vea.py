"""Render actual VEA FreeCAD geometry using headless Blender CPU Cycles.

Normal use (system or primary Python):
  python3 render_vea_r02.py --fcstd PATH.FCStd --output PATH/previews

For matched R01 comparison views, read the accepted cache without changing it:
  python3 render_vea_r02.py --fcstd R01.FCStd --output before_previews \
      --reuse-cache-from R01/previews --prefix VEA_Vanwide_R01 \
      --views fullside,side_detail,end_detail,underframe_detail

The extraction stage runs in /usr/bin/python3 with the native FreeCAD module.
It tessellates *linked assembled/exploded shapes*, preserving their placements,
and separately includes the bought wheel reference group. The render stage is
Blender 4.3+, CPU Cycles. No generated imagery or invented photographic livery.
The .blend and manifest make the images reproducible from the saved native CAD.
"""
import argparse
import json
import math
import os
from pathlib import Path
import hashlib
import subprocess
import sys


def arguments():
    args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:]
    p=argparse.ArgumentParser()
    here=Path(__file__).resolve().parent
    p.add_argument('--fcstd',required=True)
    p.add_argument('--output',required=True)
    p.add_argument('--prefix',default='VEA_Vanwide_R02')
    p.add_argument('--reuse-cache-from',help='Read an existing extraction cache without modifying it')
    p.add_argument('--extract',action='store_true')
    p.add_argument('--blender',action='store_true')
    p.add_argument('--extract-only',action='store_true')
    p.add_argument('--render-only',action='store_true')
    p.add_argument('--probe-gear',action='store_true')
    p.add_argument('--samples',type=int,default=40)
    p.add_argument('--width',type=int,default=2000)
    p.add_argument('--height',type=int,default=1400)
    p.add_argument('--views',default='overview,opposite,end,underside,exploded,fullside,side_detail,end_detail,underframe_detail')
    return p.parse_args(args)


def classify(name):
    n=name.lower()
    if 'reference_' in n or 'bought' in n:return 'wheel_reference'
    if 'roof' in n:return 'roof'
    if any(k in n for k in ['suspension','air_brake','underframe','buffer','cassette']):return 'underframe'
    return 'body'


def extract(args):
    sys.path.append('/usr/lib/freecad-python3/lib')
    import FreeCAD as App
    import MeshPart
    out=Path(args.output);cache=out/'render_meshes';cache.mkdir(parents=True,exist_ok=True)
    fc=Path(args.fcstd)
    doc=App.openDocument(str(fc));doc.recompute()
    record={'source_fcstd':str(fc.resolve()),'source_fcstd_sha256':hashlib.sha256(fc.read_bytes()).hexdigest(),'FreeCAD_version':App.Version(),'meshing':{'linear_mm':0.01,'angular_degrees':3},'objects':[]}
    def one(obj,mode):
        shape=obj.Shape
        if shape.isNull():raise RuntimeError('Null rendering source '+obj.Name)
        file=cache/(mode+'__'+obj.Name+'.stl')
        mesh=MeshPart.meshFromShape(Shape=shape,LinearDeflection=0.01,AngularDeflection=math.radians(3),Relative=False)
        mesh.write(str(file));b=shape.BoundBox
        source=obj.LinkedObject.Name if obj.TypeId=='App::Link' else obj.Name
        record['objects'].append({'name':obj.Name,'source':source,'mode':mode,'file':str(file),'category':classify(source),
                                  'bounds_mm':[b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax],'triangles':mesh.CountFacets})
    if args.probe_gear:
        for n in ['RG_Suspension_RH','RG_Suspension_LH','RG_Air_Brake_Tray']:one(doc.getObject(n),'assembled')
    else:
        for group_name,mode in [('Assembled_View','assembled'),('Exploded_View','exploded')]:
            group=doc.getObject(group_name)
            if group is None:raise RuntimeError('Missing native view '+group_name)
            for obj in group.Group:one(obj,mode)
        wheels=doc.getObject('Bought_Wheelsets')
        if wheels:
            for obj in wheels.Group:one(obj,'wheels')
        # Regression guard: App::Link.Shape must contain the real assembly
        # placement, especially for buffer copies defined near the origin.
        buffers=[r for r in record['objects'] if r['mode']=='assembled' and 'Buffer' in r['name']]
        if buffers:
            if len(buffers)!=4:raise RuntimeError('Expected four assembled buffer links')
            if not all(abs((r['bounds_mm'][0]+r['bounds_mm'][3])/2)>30 for r in buffers):
                raise RuntimeError('Buffer link placements were not carried into shapes')
            record['buffer_link_placement_check']='PASS: four buffer centres outside |X|30 mm'
    (out/'render_manifest.json').write_text(json.dumps(record,indent=2))
    print('EXTRACTED '+str(len(record['objects']))+' placed meshes',flush=True)


def blender_render(args):
    import bpy
    from mathutils import Vector
    out=Path(args.output);data=json.loads((out/'render_manifest.json').read_text())
    bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
    for col in list(bpy.data.collections):
        if col.name!='Collection':bpy.data.collections.remove(col)
    scene=bpy.context.scene
    scene.render.engine='CYCLES';scene.cycles.device='CPU'
    # This installed CPU build lacks OpenImageDenoise; render actual samples.
    scene.cycles.samples=args.samples;scene.cycles.use_denoising=False
    scene.cycles.use_adaptive_sampling=True
    scene.cycles.adaptive_threshold=0.025
    scene.cycles.max_bounces=8
    scene.render.resolution_x=args.width;scene.render.resolution_y=args.height;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGB'
    scene.render.film_transparent=False
    scene.render.threads_mode='FIXED';scene.render.threads=6
    scene.view_settings.view_transform='AgX'
    try:scene.view_settings.look='AgX - Medium High Contrast'
    except (TypeError,ValueError):pass
    scene.world.use_nodes=True
    scene.world.node_tree.nodes['Background'].inputs['Color'].default_value=(0.82,0.86,0.90,1)
    scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value=0.35
    scene.unit_settings.system='METRIC'
    def mat(name,colour,roughness,metallic=0):
        m=bpy.data.materials.new(name);m.use_nodes=True;p=m.node_tree.nodes.get('Principled BSDF')
        # The requested colours are display/sRGB values; shader inputs are
        # scene-linear. Converting avoids a washed-out near-white CAD model.
        linear=tuple(v/12.92 if v<=0.04045 else ((v+0.055)/1.055)**2.4 for v in colour)
        p.inputs['Base Color'].default_value=(*linear,1);p.inputs['Roughness'].default_value=roughness;p.inputs['Metallic'].default_value=metallic
        return m
    mats={'body':mat('Neutral resin blue-grey',(0.48,0.52,0.55),0.46),
          'roof':mat('Roof grey',(0.38,0.41,0.43),0.42),
          'underframe':mat('Underframe graphite',(0.25,0.28,0.30),0.46),
          'wheel_reference':mat('Bought wheels reference',(0.10,0.12,0.14),0.3,0.28)}
    collections={}
    for name in ['assembled','exploded','wheels']:
        c=bpy.data.collections.new(name);scene.collection.children.link(c);collections[name]=c
    for item in data['objects']:
        bpy.ops.wm.stl_import(filepath=item['file'],global_scale=0.01)
        ob=bpy.context.object;ob.name=item['name']
        for c in list(ob.users_collection):c.objects.unlink(ob)
        collections[item['mode']].objects.link(ob)
        ob.data.materials.append(mats[item['category']])
        # Smooth only within geometrically continuous surfaces. Edge splitting
        # preserves crisp sheet edges, corrugations, plates and cut apertures.
        for face in ob.data.polygons:face.use_smooth=True
        mod=ob.modifiers.new('Crisp manufacturing edges','EDGE_SPLIT');mod.split_angle=math.radians(30);mod.use_edge_angle=True;mod.use_edge_sharp=False
        ob['native_source']=item['source'];ob['native_units']='millimetres';ob['render_scale']=0.01
        ob['render_category']=item['category']
    floor_mat=mat('Warm white ground',(0.87,0.88,0.87),0.75)
    bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-0.008))
    ground=bpy.context.object;ground.name='Render ground';ground.data.materials.append(floor_mat)
    def light(name,loc,power,size):
        d=bpy.data.lights.new(name,'AREA');d.energy=power;d.shape='DISK';d.size=size
        ob=bpy.data.objects.new(name,d);scene.collection.objects.link(ob);ob.location=loc
        ob.rotation_euler=(Vector((0,0,0.25))-ob.location).to_track_quat('-Z','Y').to_euler()
    # A broad light from the side reveals sub-millimetre relief. Both revisions
    # use precisely these materials, lights and cameras for the comparison.
    light('Soft raking key',(-1.2,-0.65,1.25),30,0.65)
    light('Soft rear rim',(0.3,1.0,1.25),22,0.9)
    light('Front fill',(1.1,-0.9,0.55),7,1.1)
    light('Low inspection fill',(-0.3,-0.4,-0.9),14,0.9)
    cd=bpy.data.cameras.new('Inspection camera');cam=bpy.data.objects.new('Inspection camera',cd);scene.collection.objects.link(cam);scene.camera=cam
    cd.type='ORTHO';cd.lens=55;cd.clip_start=.001;cd.clip_end=1000
    settings={
        'overview':((1.6,-2.2,1.15),(0,0,0.245),1.12,'assembled'),
        'opposite':((-1.65,2.2,1.05),(0,0,0.245),1.12,'assembled'),
        'end':((3,0,0.0),(0,0,0.235),0.83,'assembled'),
        'underside':((1.4,-2,-1.6),(0,0,0.18),1.12,'assembled'),
        'exploded':((1.65,-2.2,1.35),(0,0,0.34),1.57,'exploded'),
        # Exact orthographic side elevation, including the reference wheels.
        'fullside':((0,-3,0),(0,0,0.235),0.99,'assembled'),
        # Right door, the meeting stile and adjacent fixed-panel diagonal.
        # Cropping is identical for R01/R02; the fullside view retains context.
        'side_detail':((0,-3,0),(0.14,0,0.31),0.49,'assembled'),
        # Straight-on end: bonnet, corrugations, plates, buffer beam and buffers.
        'end_detail':((3,0,0),(0,0,0.298),0.60,'assembled'),
        # Native body/roof hidden to expose the actual underframe and gear.
        'underframe_detail':((1.25,-2.3,-1.25),(0,0,0.102),0.98,'assembled')}
    if args.probe_gear:
        settings['overview']=((1.6,-2.2,1.6),(0,0,0.09),.92,'assembled')
    render_record={'source_fcstd':data['source_fcstd'],
                   'source_fcstd_sha256':hashlib.sha256(Path(data['source_fcstd']).read_bytes()).hexdigest(),
                   'extraction_manifest_sha256':hashlib.sha256((out/'render_manifest.json').read_bytes()).hexdigest(),
                   'geometry':'Actual placed FreeCAD shapes; no generated imagery',
                   'renderer':'Blender CPU Cycles', 'samples':args.samples,
                   'resolution_px':[args.width,args.height],
                   'materials':'Neutral illustrative CAD colours, identical for matched revisions',
                   'views':{}}
    for name in args.views.split(','):
        if name not in settings:raise ValueError('Unknown view '+name)
        direction,target,scale,mode=settings[name]
        collections['assembled'].hide_render=mode!='assembled';collections['exploded'].hide_render=mode!='exploded'
        collections['assembled'].hide_viewport=mode!='assembled';collections['exploded'].hide_viewport=mode!='exploded'
        collections['wheels'].hide_render=False
        for ob in collections['assembled'].objects:
            ob.hide_render=name=='underframe_detail' and ob.get('render_category') in ['body','roof']
            ob.hide_viewport=ob.hide_render
        target=Vector(target);cam.location=target+Vector(direction).normalized()*3
        cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();cd.ortho_scale=scale
        if name in ['underside','exploded']:
            # These views have a taller projected envelope. Frame the actual
            # visible component bounds rather than risk clipping a roof edge.
            rot=cam.rotation_euler.to_matrix();inv=rot.transposed()
            subject=list(collections[mode].objects)+list(collections['wheels'].objects)
            pts=[inv@(ob.matrix_world@Vector(corner)-target) for ob in subject for corner in ob.bound_box]
            xmin=min(v.x for v in pts);xmax=max(v.x for v in pts)
            ymin=min(v.y for v in pts);ymax=max(v.y for v in pts)
            target+=rot@Vector(((xmin+xmax)/2,(ymin+ymax)/2,0))
            cam.location=target+Vector(direction).normalized()*3
            frame=cd.view_frame(scene=scene)
            framew=max(v.x for v in frame)-min(v.x for v in frame)
            frameh=max(v.y for v in frame)-min(v.y for v in frame)
            cd.ortho_scale=scale*max((xmax-xmin)/framew,(ymax-ymin)/frameh)*1.12
        ground.hide_render=name in ['underside','exploded','underframe_detail']
        scene.render.filepath=str(out/(args.prefix+'_'+name+'.png'))
        render_record['views'][name]={'direction':list(direction),'target':list(target),
                                    'orthographic_scale':cd.ortho_scale,'mode':mode,
                                    'hidden_categories':['body','roof'] if name=='underframe_detail' else [],
                                    'file':str(scene.render.filepath)}
        bpy.ops.render.render(write_still=True)
        (out/'render_settings.json').write_text(json.dumps(render_record,indent=2))
        print('RENDERED '+name,flush=True)
        if (out/'STOP_AFTER_CURRENT_VIEW').exists():
            print('STOPPED_AFTER_CURRENT_VIEW',flush=True)
            break
    collections['assembled'].hide_render=False;collections['assembled'].hide_viewport=False
    for ob in collections['assembled'].objects:ob.hide_render=False;ob.hide_viewport=False
    collections['exploded'].hide_render=True;collections['exploded'].hide_viewport=True
    ground.hide_render=False
    direction,target,scale,mode=settings['overview'];target=Vector(target);cam.location=target+Vector(direction).normalized()*3
    cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();cd.ortho_scale=scale
    bpy.ops.wm.save_as_mainfile(filepath=str(out/(args.prefix+'_preview.blend')))


def main(args):
    out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
    if args.extract:extract(args);return
    if args.blender:blender_render(args);return
    this=str(Path(__file__).resolve())
    forwarded=['--fcstd',str(Path(args.fcstd).resolve()),'--output',str(out.resolve()),'--samples',str(args.samples),
               '--width',str(args.width),'--height',str(args.height),'--views',args.views,'--prefix',args.prefix]
    if args.probe_gear:forwarded.append('--probe-gear')
    if args.reuse_cache_from:
        cache=Path(args.reuse_cache_from).resolve()
        cached=json.loads((cache/'render_manifest.json').read_text())
        if Path(cached['source_fcstd']).resolve()!=Path(args.fcstd).resolve():
            raise ValueError('Cache source does not match the requested FCStd')
        for item in cached['objects']:
            original=Path(item['file'])
            if not original.is_absolute():original=cache/original
            if not original.is_file():raise FileNotFoundError(str(original))
            item['file']=str(original.resolve())
        cached['read_only_cache_origin']=str(cache)
        (out/'render_manifest.json').write_text(json.dumps(cached,indent=2))
    elif not args.render_only:
        subprocess.run(['/usr/bin/python3',this,'--extract',*forwarded],check=True)
    if args.extract_only:return
    subprocess.run(['/usr/bin/blender','-b','--factory-startup','-t','6','--python',this,'--','--blender',*forwarded],check=True)


if __name__=='__main__':main(arguments())
