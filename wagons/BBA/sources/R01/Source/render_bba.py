#!/usr/bin/env python3
"""Render the actual saved BR BBA R01 native geometry, without changing it.

Run using the Python interpreter compatible with installed FreeCAD:
  /usr/bin/python3 source/render_bba.py --views all
  /usr/bin/python3 source/render_bba.py --views assembled --preview

Dependencies: stock FreeCAD 1.0, Blender 4.x (CPU Cycles), Pillow for captions.
Set --freecad-lib or --blender if they are not on the default system paths.
No internet, generated imagery, decal text, mesh repair or model modification.

The two-phase pipeline tessellates native source definitions once, reads each
saved App::Link placement, then gives shared meshes and exact rigid placements
to Blender. Each definition has its own cache file so extraction and scene
loading retain only one Python topology list at a time. Exploded views use
saved native exploded links. A native hash and the render inputs/settings are
recorded; no custom object proxy is needed.
"""
import argparse
import csv
import gc
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

os.environ.setdefault('UCX_VFS_ENABLE','n')
ROOT = Path(__file__).resolve().parents[1]
VIEWS = [
    dict(name='assembled',role='assembled',camera=[1.25,-3.5,1.55],size=[2400,1100],title='BR BBA R01 | assembled native geometry',caption='Unloaded original-family reconstruction. 910570 is a working identity; its 1987–89 condition remains unverified.',source='BR-BB001B-I2;CRAIG-BB001B-1999'),
    dict(name='low_three_quarter',role='assembled',camera=[1.65,-4.4,.70],size=[2400,950],title='BR BBA R01 | low three-quarter inspection',caption='Lower viewpoint shows the wheelsets, FBT6A sideframes and solebar depth changes. No claim of a calibrated photographic overlay.',source='CRAIG-BB001B-1999;BARTLETT-910570-1980'),
    dict(name='exploded',role='exploded',camera=[1.15,-3.2,1.8],size=[2400,1450],title='BR BBA R01 | exploded assembly',caption='Saved linked component definitions; explosion changes placements only. Physical printing, fit and running NOT RUN.',source='MODEL-ENGINEERING-R01'),
    dict(name='side_l',role='assembled',camera=[0,-1,0],size=[2400,760],title='Side L | orthographic geometry',caption='Native outline; model Side L does not establish photographed handedness. No unconfirmed lettering has been applied.',source='CRAIG-BB001B-1999'),
    dict(name='side_r',role='assembled',camera=[0,1,0],size=[2400,760],title='Side R | orthographic geometry',caption='Opposite-side frame and equipment. Unverified side markings remain absent.',source='CRAIG-BB001B-1999'),
    dict(name='end_a',role='assembled',camera=[-1,0,0],size=[1300,1450],title='End A | negative X end',caption='Four-upright structure and separate fittings; detailed selected-wagon end condition remains qualified.',source='CRAIG-BB001B-1999'),
    dict(name='end_b',role='assembled',camera=[1,0,0],size=[1300,1450],title='End B | positive X end',caption='Independent end components and clear centre opening. No invented end markings.',source='CRAIG-BB001B-1999'),
    dict(name='top',role='assembled',camera=[0,0,1],size=[2400,800],title='Deck | orthographic top view',caption='47 perforated transverse ribs and separate indicative metal mesh. Exact mesh stock and rib section remain provisional.',source='CRAIG-BB001B-1999'),
    dict(name='underframe',role='assembled',camera=[0,0,-1],size=[2400,900],title='Underframe | orthographic underside',caption='Actual saved geometry. Inner structure, equipment brackets and some pipe routes are disclosed reconstructions.',source='CRAIG-BB001B-1999;MODEL-ENGINEERING-R01'),
    dict(name='underframe_detail',role='assembled',camera=[1,-3,-1.8],size=[2400,1150],title='Underframe | service-access inspection',caption='Underside angle showing removable bogies, carriers, pivot retention and brake equipment; physical service trial NOT RUN.',source='MODEL-ENGINEERING-R01'),
    dict(name='frame_without_deck',role='assembled',camera=[1.1,-3,2],size=[2400,1000],filter='frame',title='Open structural frame | deck and ends hidden',caption='Inspection presentation only: deck and end assemblies hidden, with source geometry and placements unchanged.',source='CRAIG-BB001B-1999;MODEL-ENGINEERING-R01'),
    dict(name='bogie_detail',role='assembled',camera=[1.2,-2.5,1.3],size=[1800,1300],filter='bogie_b',title='FBT6A | independent engineering assembly',caption='New native geometry: cosmetic coils/disc brakes and replaceable functional carriers. Detailed prototype dimensions remain qualified.',source='BR-BB001B-I2;CRAIG-BB001B-1999'),
    dict(name='bogie_exploded',role='bogie_exploded',camera=[1,-2.4,1.3],size=[1900,1500],title='FBT6A | exploded linked components',caption='Saved source-linked explosion; bought wheels, bearings and screws are reference envelopes. Physical fit NOT RUN.',source='MODEL-ENGINEERING-R01'),
    dict(name='prototype_angle_1980',role='assembled',camera=[1.8,-4.4,1.15],size=[2400,900],title='Approximate comparison angle | 1980 reference',caption='Compare with Paul Bartlett, 910570, Ebbw Junction, 9 September 1980. Approximate angle only; no calibrated photo overlay.',source='BARTLETT-910570-1980'),
]

def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for part in iter(lambda:stream.read(1024*1024),b''):h.update(part)
    return h.hexdigest()

def args_for_runtime():
    argv=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:]
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root',type=Path,default=ROOT)
    ap.add_argument('--model',type=Path)
    ap.add_argument('--output',type=Path)
    ap.add_argument('--cache',type=Path,default=Path(tempfile.gettempdir())/'br_bba_r01_render')
    ap.add_argument('--views',default='all')
    ap.add_argument('--preview',action='store_true')
    ap.add_argument('--phase',choices=['auto','extract','blender','finish','publish','audit'],default='auto')
    ap.add_argument('--resume',action='store_true',help='Reuse a matching native cache and completed views; use only while appearance code is unchanged.')
    ap.add_argument('--freecad-lib',default='/usr/lib/freecad/lib')
    ap.add_argument('--blender',default='blender')
    ap.add_argument('--samples',type=int,default=96)
    ap.add_argument('--threads',type=int,default=4)
    a=ap.parse_args(argv)
    a.root=a.root.resolve();a.cache=a.cache.resolve()
    a.model=(a.model or a.root/'BR_BBA_R01.FCStd').resolve()
    a.output=(a.output or a.root/'views').resolve()
    a.executed_script_sha256=sha(Path(__file__).resolve())
    a.cache.mkdir(parents=True,exist_ok=True);a.output.mkdir(parents=True,exist_ok=True)
    return a

def selected_views(a):
    names=set(a.views.split(','))
    result=VIEWS if 'all' in names else [v for v in VIEWS if v['name'] in names]
    if not result:raise ValueError('No recognised view name: '+a.views)
    return result

def scene_header(a):
    """Read the small metadata prefix without retaining the mesh topology."""
    with gzip.open(a.cache/'native_render_scene.json.gz','rt',encoding='utf-8') as f:
        prefix=''
        while ',"meshes":' not in prefix:
            block=f.read(4096)
            if not block or len(prefix)>65536:raise ValueError('Invalid native scene header')
            prefix+=block
    return json.loads(prefix.split(',"meshes":',1)[0]+'}')

def extract(a):
    sys.path.insert(0,a.freecad_lib)
    import FreeCAD as App
    import MeshPart
    t0=time.time();model_hash=sha(a.model)
    manifest_path=a.root/'records/component_manifest.json'
    manifest=json.loads(manifest_path.read_text())
    if isinstance(manifest,dict):manifest=manifest['parts']
    doc=App.openDocument(str(a.model))
    meshes=[];instances=[];checks=[]
    mesh_dir=a.cache/'meshes';mesh_dir.mkdir(exist_ok=True)
    try:
        for n,row in enumerate(manifest):
            if row.get('coupon'):continue
            source=doc.getObject(row['object_name'])
            if source is None or source.Shape.isNull():raise ValueError('Missing native source '+row['object_name'])
            # Rendering tessellation is independent of manufacturing exports.
            # 7.5 degrees avoids millions of subpixel triangles on small helices.
            linear=.01
            angle=7.5
            mesh=MeshPart.meshFromShape(Shape=source.Shape.cleaned(),LinearDeflection=linear,AngularDeflection=math.radians(angle),Relative=False)
            vv,ff=mesh.Topology
            vertices=[[round(p.x,8),round(p.y,8),round(p.z,8)] for p in vv]
            faces=[list(f) for f in ff]
            # Keep the native tessellation identical while bounding retained
            # Python memory. Large deck meshes are written and released before
            # the next definition is tessellated.
            mesh_path=mesh_dir/(row['id']+'.json.gz')
            with gzip.open(mesh_path,'wt',encoding='utf-8') as stream:
                json.dump({'vertices':vertices,'faces':faces},stream,separators=(',',':'))
            payload={'id':row['id'],'group':row['group'],'reference':bool(row.get('reference')),'colour':row.get('colour',[.2,.22,.24]),'mesh_file':str(mesh_path.relative_to(a.cache)),'mesh_file_sha256':sha(mesh_path),'vertex_count':len(vertices),'triangle_count':len(faces),'linear_deflection_mm':linear,'angular_deflection_degrees':angle,'process':row.get('process')}
            meshes.append(payload)
            triangle_count=len(faces)
            del vv,ff,vertices,faces,mesh
            gc.collect()
            for ins in row.get('instances',[]):
                if ins['role'] not in ('assembled','exploded','bogie_exploded'):continue
                link=doc.getObject(ins['name'])
                if link is None:raise ValueError('Missing link '+ins['name'])
                matrix=link.LinkPlacement.toMatrix()
                transformed=source.Shape.copy();transformed.transformShape(matrix)
                def bounds(s):
                    b=s.BoundBox;return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]
                delta=max(abs(p-q) for p,q in zip(bounds(transformed),bounds(link.Shape)))
                if delta>1e-6:raise ValueError('Native link transform mismatch '+ins['name']+' '+str(delta))
                checks.append({'instance':ins['name'],'max_native_bounds_difference_mm':delta})
                instances.append(dict(id=ins['name'],source_id=row['id'],role=ins['role'],bogie_end=ins.get('bogie_end'),matrix=list(matrix.A)))
            if n%10==0:print('Tessellated',n,row['id'],triangle_count,'triangles',flush=True)
        after=sha(a.model)
        if after!=model_hash:raise RuntimeError('Native file changed while extracting; rerun from the final saved file.')
        data=dict(model_file=a.model.name,model_sha256=model_hash,manifest_sha256=sha(manifest_path),FreeCAD_version=App.Version(),cache_format='per-definition-v2',meshes=meshes,instances=instances,checks=checks,
            vertex_rounding_mm=1e-8,created_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),elapsed_seconds=round(time.time()-t0,3))
        with gzip.open(a.cache/'native_render_scene.json.gz','wt',encoding='utf-8') as f:json.dump(data,f,separators=(',',':'))
        print('Extracted',len(meshes),'native definitions and',len(instances),'exact placements in',round(time.time()-t0,1),'s',flush=True)
    finally:
        App.closeDocument(doc.Name)

def material_colour(row):
    # Appearance only. These values are not a measured or certified paint match.
    name=row['id'].lower()
    if 'end_frame' in name:return (.31,.035,.024),.0,.47
    if 'mu23' in name or ('bearing' in name and row.get('reference')):return (.38,.23,.06),.68,.32
    if any(k in name for k in ('wheelset','screw','discandcalliper','crossshaft')):return (.23,.26,.28),.60,.29
    if 'handwheel' in name:return (.62,.62,.54),.10,.43
    if row['group']=='Deck':return ((.14,.15,.15) if row.get('reference') else (.065,.067,.065)),.28,.47
    if row['group']=='Bogies':return (.055,.065,.073),.10,.43
    if row.get('process')=='WIRE':return (.20,.22,.23),.50,.34
    return (.035,.043,.050),.05,.48

def render_blender(a):
    import bpy
    from mathutils import Matrix,Vector
    data=json.loads(gzip.open(a.cache/'native_render_scene.json.gz','rt',encoding='utf-8').read())
    source_info={r['id']:r for r in data['meshes']}
    requested=selected_views(a)
    def required(inst):
        row=source_info[inst['source_id']]
        for view in requested:
            include=inst['role']==view['role']
            if view.get('filter')=='bogie_b':include=include and row['group']=='Bogies' and inst.get('bogie_end')=='B'
            if view.get('filter')=='frame':include=include and row['group'] not in ('Deck','End structures') and not row['id'].startswith('EN')
            if include:return True
        return False
    data['instances']=[i for i in data['instances'] if required(i)]
    needed={i['source_id'] for i in data['instances']}
    data['meshes']=[r for r in data['meshes'] if r['id'] in needed]
    del source_info
    gc.collect()
    bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
    source_mesh={};source_rows={}
    normals='Flat triangle normals'
    for row in data['meshes']:
        source_rows[row['id']]=row
        geometry=row
        if 'mesh_file' in row:
            mesh_path=(a.cache/row['mesh_file']).resolve()
            if not mesh_path.is_relative_to(a.cache) or sha(mesh_path)!=row['mesh_file_sha256']:
                raise ValueError('Changed native mesh cache '+row['id'])
            with gzip.open(mesh_path,'rt',encoding='utf-8') as stream:geometry=json.load(stream)
            if len(geometry['vertices'])!=row['vertex_count'] or len(geometry['faces'])!=row['triangle_count']:
                raise ValueError('Incomplete native mesh cache '+row['id'])
        me=bpy.data.meshes.new(row['id']);me.from_pydata(geometry['vertices'],[],geometry['faces']);me.update()
        if geometry is not row:del geometry
        if hasattr(me,'set_sharp_from_angle'):
            for poly in me.polygons:poly.use_smooth=True
            me.set_sharp_from_angle(angle=math.radians(30))
            normals='Angle-limited normal interpolation; sharp edges at 30 degrees; vertices unchanged'
        elif hasattr(me,'use_auto_smooth'):
            for poly in me.polygons:poly.use_smooth=True
            me.use_auto_smooth=True;me.auto_smooth_angle=math.radians(30)
            normals='Auto-smooth normals at 30 degrees; vertices unchanged'
        col,metal,rough=material_colour(row)
        mat=bpy.data.materials.new(row['id']+'_appearance');mat.use_nodes=True
        bs=mat.node_tree.nodes.get('Principled BSDF')
        bs.inputs['Base Color'].default_value=(*col,1)
        bs.inputs['Metallic'].default_value=metal;bs.inputs['Roughness'].default_value=rough
        me.materials.append(mat);source_mesh[row['id']]=me
        # Blender now owns the mesh. Release the large Python topology lists
        # before Cycles builds its acceleration structures.
        row.pop('vertices',None);row.pop('faces',None)
    gc.collect()
    objects=[]
    for inst in data['instances']:
        ob=bpy.data.objects.new(inst['id'],source_mesh[inst['source_id']]);bpy.context.collection.objects.link(ob)
        m=inst['matrix'];ob.matrix_world=Matrix(tuple(tuple(m[i*4+j] for j in range(4)) for i in range(4)))
        objects.append((ob,inst,source_rows[inst['source_id']]))
    scene=bpy.context.scene;scene.render.engine='CYCLES';scene.cycles.device='CPU'
    scene.cycles.samples=16 if a.preview else a.samples
    # The packaged Linux Blender build may omit OpenImageDenoise. Keep the
    # render reproducible without relying on that optional library; do not
    # blur fine geometry in a post-processing workaround.
    scene.cycles.use_denoising=False
    scene.render.threads_mode='FIXED';scene.render.threads=a.threads
    scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGBA'
    scene.render.film_transparent=True
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    scene.view_settings.exposure=.25
    world=bpy.data.worlds.new('Neutral studio');scene.world=world;world.use_nodes=True
    bg=world.node_tree.nodes.get('Background');bg.inputs['Color'].default_value=(.58,.61,.64,1);bg.inputs['Strength'].default_value=.55
    cam=bpy.data.cameras.new('Orthographic camera');co=bpy.data.objects.new('Orthographic camera',cam);bpy.context.collection.objects.link(co);scene.camera=co;cam.type='ORTHO';cam.sensor_fit='HORIZONTAL';cam.clip_start=.01;cam.clip_end=10000
    lamps=[]
    for name in ['Key','Fill','Rim']:
        light=bpy.data.lights.new(name,'AREA');light.shape='DISK';ob=bpy.data.objects.new(name,light);bpy.context.collection.objects.link(ob);lamps.append(ob)
    raw=a.cache/'raw';raw.mkdir(exist_ok=True)
    records=[]
    for view in selected_views(a):
        selected=[]
        for ob,inst,row in objects:
            include=inst['role']==view['role']
            if view.get('filter')=='bogie_b':include=include and row['group']=='Bogies' and inst.get('bogie_end')=='B'
            if view.get('filter')=='frame':include=include and row['group'] not in ('Deck','End structures') and not row['id'].startswith('EN')
            ob.hide_render=not include
            if include:selected.append(ob)
        if not selected:raise ValueError('No objects selected for '+view['name'])
        bpy.context.view_layer.update()
        corners=[ob.matrix_world@Vector(c) for ob in selected for c in ob.bound_box]
        lo=Vector(tuple(min(p[i] for p in corners) for i in range(3)))
        hi=Vector(tuple(max(p[i] for p in corners) for i in range(3)))
        centre=(lo+hi)/2;span=max(hi-lo)
        direction=Vector(view['camera']).normalized()
        co.location=centre+direction*max(600,span*5)
        co.rotation_euler=(centre-co.location).to_track_quat('-Z','Y').to_euler()
        rot=co.rotation_euler.to_matrix();right=rot@Vector((1,0,0));up=rot@Vector((0,1,0))
        xx=[(p-centre).dot(right) for p in corners];yy=[(p-centre).dot(up) for p in corners]
        centre+=right*((max(xx)+min(xx))/2)+up*((max(yy)+min(yy))/2)
        co.location=centre+direction*max(600,span*5)
        w,h=view['size']
        if a.preview:w=round(w*.6);h=round(h*.6)
        aspect=w/h
        cam.ortho_scale=max(max(xx)-min(xx),(max(yy)-min(yy))*aspect)*1.10
        scene.render.resolution_x=w;scene.render.resolution_y=h;scene.render.resolution_percentage=100
        # Light directions follow view side, making both underside and top views legible.
        toward=direction
        light_specs=[(right*(-.35)+up*.65+toward*.8,15,.95),
                     (right*.65+up*.15+toward*.6,8,.85),
                     (right*.20+up*.60-toward*.50,18,.70)]
        for ob,(offset,power,size) in zip(lamps,light_specs):
            ob.location=centre+offset*span*1.5;ob.rotation_euler=(centre-ob.location).to_track_quat('-Z','Y').to_euler()
            ob.data.energy=power*span*span;ob.data.size=size*span
        scene.render.filepath=str(raw/(view['name']+'.png'))
        bpy.ops.render.render(write_still=True)
        record={**view,'projection':'orthographic','camera_sensor_fit':cam.sensor_fit,'calibrated_photo_overlay':False,'native_instance_count':len(selected),'ortho_scale_mm':cam.ortho_scale,'target_mm':list(centre),'raw_pixels':[w,h],'samples':scene.cycles.samples,'cpu_threads':a.threads,'native_model_sha256':data['model_sha256'],'raw_image_sha256':sha(raw/(view['name']+'.png')),'executed_script_sha256':a.executed_script_sha256,'executed_script_snapshot':'source/render_bba.py','executed_script_original_path':'source/render_bba.py','execution_hash_capture':'SHA-256 captured at process entry before rendering.'}
        records.append(record)
        (a.cache/('render_view_'+view['name']+'.json')).write_text(json.dumps(record,indent=2)+'\n')
        (a.cache/'render_views.json').write_text(json.dumps(records,indent=2)+'\n')
        print('BBA_VIEW_COMPLETE',view['name'],flush=True)
    (a.cache/'render_engine.json').write_text(json.dumps({'Blender_version':bpy.app.version_string,'engine':'Cycles CPU','denoising':False,'normal_interpolation':normals,'mesh_repair':False,'geometry_bevels_or_subdivision':False,'decals_or_lettering':False,'lighting':'Neutral area lights and world fill; grey background composited afterwards','display_colours':'Illustrative dark frame and restrained red ends; no paint-match assertion'},indent=2)+'\n')

def finish(a,partial=False):
    from PIL import Image,ImageDraw,ImageFont
    data=scene_header(a) if partial else json.loads(gzip.open(a.cache/'native_render_scene.json.gz','rt',encoding='utf-8').read())
    if sha(a.model)!=data['model_sha256']:
        raise RuntimeError('Rendered native hash differs from the current file; no final render report written. Rerun on the final file.')
    records=[]
    for view in selected_views(a):
        path=a.cache/('render_view_'+view['name']+'.json')
        if not path.exists():raise RuntimeError('Missing rendered view '+view['name'])
        rec=json.loads(path.read_text())
        if rec['native_model_sha256']!=data['model_sha256']:
            raise RuntimeError('Stale rendered view '+view['name']+'; rerun from this native file.')
        execution_source=(a.root/rec.get('executed_script_snapshot','')).resolve()
        if not execution_source.is_relative_to(a.root) or not execution_source.is_file() or sha(execution_source)!=rec.get('executed_script_sha256'):
            raise RuntimeError('Missing or changed executed source for '+view['name']+'; rerender without reusing this view.')
        raw_hash=sha(a.cache/'raw'/(view['name']+'.png'))
        if rec.get('raw_image_sha256') and rec['raw_image_sha256']!=raw_hash:
            raise RuntimeError('Raw image changed after rendering: '+view['name'])
        # Earlier successful views can be published before the full batch.
        # The image hash records the actual PNG used for this caption pass.
        rec['raw_image_sha256']=raw_hash
        path.write_text(json.dumps(rec,indent=2)+'\n')
        records.append(rec)
    font_path='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
    def font(size):
        try:return ImageFont.truetype(font_path,size)
        except OSError:return ImageFont.load_default()
    for rec in records:
        im=Image.open(a.cache/'raw'/(rec['name']+'.png')).convert('RGBA')
        bounds=im.getchannel('A').getbbox()
        if bounds is None:raise RuntimeError('Empty silhouette for '+rec['name'])
        margins={'left':bounds[0],'top':bounds[1],'right':im.width-bounds[2],'bottom':im.height-bounds[3]}
        if min(margins.values())<2:raise RuntimeError('Silhouette touches image edge for '+rec['name']+'; correct camera framing and rerender.')
        rec['silhouette_bounds_px']=list(bounds);rec['image_edge_margins_px']=margins;rec['silhouette_margin_check']='PASS'
        w,h=im.size;header=max(90,round(w*.049));footer=max(70,round(w*.033))
        canvas=Image.new('RGB',(w,h+header+footer),(237,239,240))
        canvas.paste(im,(0,header),im)
        d=ImageDraw.Draw(canvas);margin=round(w*.025)
        title_size=max(22,round(w*.018));caption_size=max(15,round(w*.0105))
        # Fit labels without truncating their evidence qualifications.
        while d.textbbox((0,0),rec['title'],font=font(title_size))[2]>w-2*margin:title_size-=1
        d.text((margin,round(header*.26)),rec['title'],font=font(title_size),fill=(28,36,42))
        d.line((margin,header-13,w-margin,header-13),fill=(154,44,32),width=max(2,round(w/900)))
        while d.textbbox((0,0),rec['caption'],font=font(caption_size))[2]>w-2*margin:caption_size-=1
        d.text((margin,h+header+15),rec['caption'],font=font(caption_size),fill=(57,67,74))
        out=a.output/(rec['name']+'.png');canvas.save(out,optimize=True)
        rec['delivered_file']=str(out.relative_to(a.root)) if out.is_relative_to(a.root) else str(out)
        rec['sha256']=sha(out);rec['delivered_pixels']=list(canvas.size)
    if partial:
        # Publish new views without rewriting previously approved PNGs. Carry
        # forward only records whose actual file and native-source hashes agree.
        previous_path=(a.output if a.preview or not a.output.is_relative_to(a.root) else a.root/'records')/'render_provenance.json'
        if previous_path.exists():
            previous=json.loads(previous_path.read_text())
            if (previous.get('native_model_sha256')==data['model_sha256'] and
                previous.get('component_manifest_sha256')==data['manifest_sha256']):
                current={r['name']:r for r in records}
                allowed={v['name'] for v in VIEWS}
                for older in previous.get('views',[]):
                    file=a.root/older.get('delivered_file','')
                    if (older['name'] in allowed and older['name'] not in current and
                        file.is_file() and sha(file)==older.get('sha256')):
                        current[older['name']]=older
                records=[current[v['name']] for v in VIEWS if v['name'] in current]
    # Compact six-view sheet, drawn from actual rendered orthographic views.
    names=['side_l','side_r','end_a','end_b','top','underframe']
    by_name={r['name']:r for r in records}
    if all((a.output/(n+'.png')).exists() and n in by_name for n in names):
        tilew,tileh=1200,560
        contact=Image.new('RGB',(tilew*2,1840),(237,239,240));cd=ImageDraw.Draw(contact)
        cd.text((30,18),'BR BBA R01 | orthographic overview',font=font(42),fill=(28,36,42))
        cd.line((30,72,2370,72),fill=(154,44,32),width=3)
        for n,name in enumerate(names):
            rec=by_name[name];im=Image.open(a.output/(name+'.png')).convert('RGB')
            iw=im.width;head=max(90,round(iw*.049));rh=rec['raw_pixels'][1]
            # Preserve the actual delivered geometry pixels, with independent
            # readable labels rather than shrinking the end-view captions.
            im=im.crop((0,head,iw,head+rh));im.thumbnail((1140,425),Image.Resampling.LANCZOS)
            x0=(n%2)*tilew;y0=85+(n//2)*tileh
            cd.text((x0+30,y0+10),rec['title'],font=font(30),fill=(28,36,42))
            contact.paste(im,(x0+(tilew-im.width)//2,y0+60+(425-im.height)//2))
            lines=[];line=''
            for word in rec['caption'].split():
                candidate=(line+' '+word).strip()
                if line and cd.textbbox((0,0),candidate,font=font(22))[2]>1140:
                    lines.append(line);line=word
                else:line=candidate
            if line:lines.append(line)
            for k,line in enumerate(lines):cd.text((x0+30,y0+500+k*26),line,font=font(22),fill=(57,67,74))
        cd.text((30,1804),'Panels fitted separately; not a common drawing scale. Use the individual full-resolution views for close inspection.',font=font(22),fill=(57,67,74))
        contact.save(a.output/'orthographic_views.png',optimize=True)
    provenance={
        'status':'PASS',
        'completion_status':'COMPLETE' if {r['name'] for r in records}=={v['name'] for v in VIEWS} else 'PARTIAL',
        'completed_view_count':len(records),'standard_view_count':len(VIEWS),
        'native_model_file':a.model.name,'native_model_sha256':data['model_sha256'],'native_model_unchanged_by_renderer':True,
        'component_manifest_sha256':data['manifest_sha256'],'FreeCAD_version':data['FreeCAD_version'],
        'source_script_sha256':sha(Path(__file__)),'method':'Native BRep source definitions tessellated once; exact saved App::Link placements; Blender CPU render. No generated imagery or photo-derived mesh.',
        'source_script_hash_scope':'Current caption-composition and audit program. Each view independently records the SHA-256 and retained snapshot of the program that actually rendered it; earlier executions are not relabelled.',
        'executed_render_programs':[{'sha256':h,'snapshot':next(r['executed_script_snapshot'] for r in records if r['executed_script_sha256']==h),'views':[r['name'] for r in records if r['executed_script_sha256']==h]} for h in sorted({r['executed_script_sha256'] for r in records})],
        'camera_framing_policy':'Horizontal sensor fit matches the framing calculation for both portrait and landscape views. Retained AUTO landscape views keep their original executed-code hash; portrait end views were rerendered. Every final raw silhouette must leave at least two pixels at every image edge.',
        'mesh_cache_format':data.get('cache_format','legacy-single-scene'),
        'mesh_cache_validation':'Each per-definition compressed topology file is SHA-256 checked before Blender import; stored vertex and triangle counts are checked. The storage change does not alter tessellation or geometry.' if data.get('cache_format')=='per-definition-v2' else 'Legacy single-scene cache with frozen native and manifest hashes.',
        'tessellation_scope':'0.01 mm absolute / 7.5 degree targets for presentation renders only; manufacturing export settings are separate. Relative deviation disabled. Actual maximum mesh-to-surface deviation was not independently measured.',
        'geometric_scope':'Rendered parts are exactly the saved definitions. Angle-limited normal interpolation affects shading only. No bevel, smoothing subdivision, deformation, mesh repair or fabricated surface detail.',
        'engine':json.loads((a.cache/'render_engine.json').read_text()),
        'definitions':[{'id':r['id'],'vertices':r.get('vertex_count',len(r.get('vertices',[]))),'triangles':r.get('triangle_count',len(r.get('faces',[]))),'linear_deflection_mm':r['linear_deflection_mm'],'angular_deflection_degrees':r['angular_deflection_degrees']} for r in data.get('meshes',[])],
        'saved_link_transform_check':'PASS','max_native_link_bounds_difference_mm':max((r['max_native_bounds_difference_mm'] for r in data.get('checks',[])),default=0),
        'views':records,'physical_tests':'NOT RUN','historical_1987_89_individual_acceptance':'FAIL — selected-period identity/condition evidence missing',
        'comparison_policy':'Source photographs/drawings are linked in the source register, never embedded. Perspective resemblance is approximate; no view is a calibrated photographic overlay.'
    }
    if partial:
        provenance.pop('definitions');provenance.pop('max_native_link_bounds_difference_mm')
        provenance['partial_record']=True
        provenance['completion_status']='INTERIM: %d of %d requested views published'%(len(records),len(VIEWS))
        provenance['saved_link_transform_check']='Full native link table will accompany the complete render record; no check repeated by this lightweight caption pass.'
    record_dir = a.output if a.preview or not a.output.is_relative_to(a.root) else a.root/'records'
    (record_dir/'render_provenance.json').write_text(json.dumps(provenance,indent=2)+'\n')
    with (record_dir/'model_view_reference_index.csv').open('w',newline='',encoding='utf-8') as f:
        writer=csv.writer(f);writer.writerow(['model_view','source_ids','projection','comparison_status','note'])
        for rec in records:writer.writerow([rec['delivered_file'],rec['source'],'orthographic','Approximate comparison; not calibrated overlay',rec['caption']])
    print('Completed',len(records),'rendered views; native SHA-256',data['model_sha256'],flush=True)

def audit(a):
    """Verify the actual delivered PNGs and make the completion gate explicit."""
    from PIL import Image
    path=a.root/'records/render_provenance.json'
    record=json.loads(path.read_text())
    if record.get('partial_record'):raise RuntimeError('The render record is still interim.')
    native_hash=sha(a.model)
    if native_hash!=record['native_model_sha256']:raise RuntimeError('Native model hash changed.')
    if sha(a.root/'records/component_manifest.json')!=record['component_manifest_sha256']:raise RuntimeError('Component manifest hash changed.')
    views=record['views']
    if {r['name'] for r in views}!={v['name'] for v in VIEWS}:raise RuntimeError('The complete standard view set is not present.')
    checked=[]
    for view in views:
        file=(a.root/view['delivered_file']).resolve()
        if not file.is_relative_to(a.root):raise RuntimeError('A final view points outside the package.')
        file_hash=sha(file)
        if file_hash!=view['sha256']:raise RuntimeError('Changed delivered image '+view['name'])
        if view['native_model_sha256']!=native_hash:raise RuntimeError('Different native source for '+view['name'])
        execution_source=(a.root/view['executed_script_snapshot']).resolve()
        if not execution_source.is_relative_to(a.root) or sha(execution_source)!=view['executed_script_sha256']:raise RuntimeError('Executed render source changed for '+view['name'])
        if view.get('silhouette_margin_check')!='PASS' or min(view.get('image_edge_margins_px',{}).values(),default=0)<2:raise RuntimeError('Missing silhouette margin check for '+view['name'])
        with Image.open(file) as im:
            if list(im.size)!=view['delivered_pixels']:raise RuntimeError('Image dimensions changed for '+view['name'])
            im.verify()
        checked.append({'file':view['delivered_file'],'sha256':file_hash,'native_model_sha256':native_hash,'status':'PASS'})
    record.update(status='PASS',completion_status='COMPLETE',completed_view_count=len(views),standard_view_count=len(VIEWS),delivered_image_checks=checked)
    record['final_render_audit_utc']=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())
    path.write_text(json.dumps(record,indent=2)+'\n')
    print('PASS: all',len(views),'delivered view files match the native hash and recorded PNG hashes.',flush=True)

def main():
    a=args_for_runtime()
    if a.phase=='audit':audit(a);return
    if a.phase=='blender':
        if (a.cache/'render_pause.request').exists():
            print('PAUSED at a view boundary; completed PNGs and native cache retained.',flush=True)
            raise SystemExit(75)
        render_blender(a);return
    if a.phase=='publish':finish(a,partial=True);return
    if a.phase=='extract':extract(a)
    if a.phase=='extract':return
    if a.phase=='auto':
        # A separate extractor process releases FreeCAD and Python mesh memory
        # before Blender starts. A fresh Blender process per view bounds memory
        # and makes a failed view independently reproducible.
        common=['--root',str(a.root),'--model',str(a.model),'--output',str(a.output),'--cache',str(a.cache)]
        cache_ok=False
        if a.resume and (a.cache/'native_render_scene.json.gz').exists():
            header=scene_header(a)
            cache_ok=header['model_sha256']==sha(a.model) and header['manifest_sha256']==sha(a.root/'records/component_manifest.json')
        if not cache_ok:subprocess.run([sys.executable,str(Path(__file__).resolve()),'--phase','extract','--freecad-lib',a.freecad_lib]+common,check=True)
        header=scene_header(a)
        for view in selected_views(a):
            if (a.cache/'render_pause.request').exists():
                print('Paused at a view boundary; native cache and completed PNGs retained. Remove render_pause.request and use --resume to continue.',flush=True)
                return
            if a.resume:
                record_file=a.cache/('render_view_'+view['name']+'.json')
                raw_file=a.cache/'raw'/(view['name']+'.png')
                if record_file.exists() and raw_file.exists():
                    try:
                        record=json.loads(record_file.read_text())
                    except (OSError, ValueError):
                        # An interrupted/disk-full save is an incomplete cache,
                        # never a verified render to carry into the delivery.
                        record={}
                        print('Discarded incomplete cached view record',view['name'],flush=True)
                    size=[round(q*.6) for q in view['size']] if a.preview else view['size']
                    execution_source=(a.root/record.get('executed_script_snapshot','')).resolve()
                    execution_known=(execution_source.is_relative_to(a.root) and execution_source.is_file() and sha(execution_source)==record.get('executed_script_sha256'))
                    framing_current=(size[0]>=size[1] or record.get('camera_sensor_fit')=='HORIZONTAL')
                    if (record.get('native_model_sha256')==header['model_sha256'] and
                        execution_known and framing_current and
                        record.get('samples')==(16 if a.preview else a.samples) and
                        record.get('raw_pixels')==size and record.get('camera')==view['camera'] and
                        record.get('raw_image_sha256')==sha(raw_file)):
                        print('Retained verified view',view['name'],flush=True);continue
            command=[a.blender,'--background','--python-exit-code','1','--python',str(Path(__file__).resolve()),'--','--phase','blender']+common+['--views',view['name'],'--samples',str(a.samples),'--threads',str(a.threads)]
            if a.preview:command.append('--preview')
            log=a.cache/('blender_'+view['name']+'.log')
            print('Rendering',view['name'],'with Blender; log:',log,flush=True)
            with log.open('w') as stream:
                result=subprocess.run(command,stdout=stream,stderr=subprocess.STDOUT)
            if result.returncode==75:
                print('Paused between views; remove render_pause.request and use --resume when resources are available.',flush=True)
                return
            if result.returncode:raise RuntimeError('Blender exited with code '+str(result.returncode)+'; inspect '+str(log))
            # Blender can otherwise return zero after a Python output-write
            # failure. Require the success artefacts, including their hash.
            record_file=a.cache/('render_view_'+view['name']+'.json')
            raw_file=a.cache/'raw'/(view['name']+'.png')
            try:
                record=json.loads(record_file.read_text())
                complete=(raw_file.stat().st_size>0 and
                          record.get('native_model_sha256')==header['model_sha256'] and
                          record.get('raw_image_sha256')==sha(raw_file))
            except (OSError, ValueError):
                complete=False
            if not complete:raise RuntimeError('Blender output is incomplete; inspect '+str(log))
    finish(a)
    if not a.preview and {v['name'] for v in selected_views(a)}=={v['name'] for v in VIEWS}:audit(a)

if __name__=='__main__':main()
