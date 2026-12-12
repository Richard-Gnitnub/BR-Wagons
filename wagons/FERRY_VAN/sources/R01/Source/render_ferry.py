"""Render the delivered BR Ferry Van STL components without changing geometry.

Run with a Python environment containing Pillow:
    python3 source/render_ferry.py --quick
    python3 source/render_ferry.py

Blender 4.3 or later must be on PATH (or set FERRY_BLENDER). Its CPU Cycles
renderer uses the actual assembly STL vertices. No subdivision, bevel,
displacement, hidden replacement geometry or generated illustration is used.
The only changes for explosion are the manifest's presentation translations.
Paint and markings are surface colour only, and not printable relief.

The supplied white artwork applies to Side L only. The selected photograph
does not establish the reverse markings, either end's detailed paint, or the
hidden brake equipment. Images retain those qualifications in their captions.
"""
from pathlib import Path
import argparse
import hashlib
import json
import math
import os
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
MM = .001                 # uniform native-mm to Blender-m display conversion
BACKGROUND = (245, 245, 241)
RED = '#a74638'            # visual estimate, not calibrated prototype paint
GREY = '#7a8689'
ROOF = '#595c5d'
DARK = '#343a3b'
STEEL = '#667078'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def studies():
    """Camera vectors are directions from subject to camera; bounds are mm."""
    return [
        dict(name='assembled', camera=(1.0,-3.8,1.5), size=(2200,1080),
             title='B787148  |  Railfreight ferry van',
             caption='Willesden, 28 June 1986. Actual exported R01 geometry; active traffic on that day is not established.'),
        dict(name='exploded', camera=(1.1,-3.8,1.7), size=(2200,1440), exploded=True,
             title='BR Ferry Van R01  |  linked component arrangement',
             caption='Manifest translations only. Blue-grey hardware is reference geometry, excluded from printing; fit trials NOT RUN.'),
        dict(name='photo_comparison', camera=(.025,-1,.042), size=(2200,800),
             title='Observed Side L  |  approximate photographic comparison',
             caption='Approximate comparison angle, not a calibrated 3D overlay. Foreground wagon and photographic obstructions omitted.'),
        dict(name='side_l', camera=(0,-1,0), size=(2200,790),
             title='Side L  |  photographed side',
             caption='Traced red/grey division and observed wording only. Roof, underframe and obscured detail retain recorded uncertainties.'),
        dict(name='side_r', camera=(0,1,0), size=(2200,790),
             title='Side R  |  inferred structural counterpart',
             caption='No reverse-side lettering or copied weathering. Construction and colour continuation require individual-wagon evidence.'),
        dict(name='end_a', camera=(-1,0,0), size=(1200,1300),
             title='End A  |  negative X',
             caption='End framing and red paint are family inferences. Coupling is a bought-part envelope, not a detailed screw coupling.'),
        dict(name='end_b', camera=(1,0,0), size=(1200,1300),
             title='End B  |  positive X',
             caption='Selected photograph shows neither end face. No undocumented end lettering, weathering or equipment identity is claimed.'),
        dict(name='roof', camera=(0,0,1), size=(2200,740),
             title='Roof  |  orthographic plan',
             caption='Actual analytic-shell export with supported seam relief. Seam spacing is an inference; physical printing NOT RUN.'),
        dict(name='underframe', camera=(0,0,-1), size=(2200,780), inspection=True,
             title='Underframe  |  orthographic underside',
             caption='Grey: resin. Blue: FDM. Brass: bought/formed reference envelopes. Working air and vacuum specification; layout inferred.'),
        dict(name='underside', camera=(1,-3,-1.9), size=(2200,1100), inspection=True,
             title='Underframe  |  servicing arrangement',
             caption='Removable bearing carriers, tread brakes and brake packs. Screw access and interfaces must pass physical assembly trials.'),
        dict(name='door_detail', camera=(0,-1,.018), size=(1900,1150),
             crop=(-33,-20,15,34,-13,46),
             title='Sliding door  |  fixed closed leaf',
             caption='Actual leaf, runner, stops, latch and wire-handle seats. Artwork is flat paint; the model door does not operate.'),
        dict(name='suspension_detail', camera=(.10,-1,.19), size=(1800,1100),
             crop=(-70,-20,-.8,-35,-8,17), inspection=True,
             title='Axle A  |  leaf suspension and roller-box form',
             caption='Original suspension inferred from family evidence. B787148 is obscured in 1986; no Bruninghaus conversion is asserted.'),
        dict(name='brake_detail', camera=(.15,-2,-1.8), size=(1800,1100),
             crop=(-28,-12,4,28,14,16), inspection=True,
             title='Brake equipment  |  air and vacuum systems',
             caption='VJ002A specifies both working systems. These cylinder sizes, equipment positions and wire routes remain engineering inferences.'),
        dict(name='end_detail', camera=(-1,-.65,.30), size=(1700,1200),
             crop=(-94,-20,7,-77,20,31),
             title='Headstock A  |  buffers and coupling interface',
             caption='Oval buffer-head geometry uses the design dimensions. Bought coupling envelope is indicative; retention awaits actual hardware.'),
        dict(name='roof_interface', camera=(.8,-3,1.6), size=(2200,1300), exploded=True,
             selected=['01_BodyShell','02_Roof','05_StructuralFloor'],
             title='Body, roof and floor  |  concealed joints',
             caption='Same definitions and manifest offsets as the full explosion. Roof lips, magnet pockets, nut traps and fixing holes are actual CAD.'),
        dict(name='bearing_interface', camera=(-.15,-2,-1.0), size=(1700,1100),
             selected=['14_Bearing_AL','14_Bearing_AR','REF_Wheelset_A'], exploded=True, inspection=True,
             title='Wheelset A  |  removable bearing carriers',
             caption='Carriers use their recorded exploded translations. Brass wheel/axle geometry is a candidate envelope; measured bought parts are required.'),
    ]


def parse():
    argv = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else sys.argv[1:]
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--quick',action='store_true',help='assembled preview only')
    p.add_argument('--only',help='one named view, or comma-separated view names')
    p.add_argument('--samples',type=int,default=32)
    p.add_argument('--threads',type=int,default=8)
    p.add_argument('--worker',action='store_true')
    return p.parse_args(argv)


def rgb(hexcolour):
    """sRGB swatch to linear scene colour, without a prototype-colour claim."""
    v=[int(hexcolour[i:i+2],16)/255 for i in (1,3,5)]
    return tuple(c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4 for c in v)


def worker(args):
    import bpy
    import numpy as np
    from mathutils import Vector, Matrix

    input_blobs={p:(ROOT/p).read_bytes() for p in ['records/build_manifest.json','records/export_manifest.json']}
    source_hashes={p:hashlib.sha256(blob).hexdigest() for p,blob in input_blobs.items()}
    manifest=json.loads(input_blobs['records/build_manifest.json'])
    exports=json.loads(input_blobs['records/export_manifest.json'])
    pars={r[0]:float(r[1]) for r in manifest['rows'] if isinstance(r[1],(int,float))}
    length=pars['FrameLength']; width=pars['BodyWidth']; floor=pars['FloorHeight']
    eave=pars['RoofCrown']-pars['RoofRise']; band=pars['RailfreightBandBottom']
    # Livery retains its documented trace datum, independent of the CAD eave.
    livery_eave=45.5; livery_span=45.5-floor
    livery_path=ROOT/'livery/BR_Ferry_Van_R01_B787148_Observed_Side.png'
    livery=json.loads((ROOT/'livery/livery_record.json').read_text())
    texture=bpy.data.images.load(str(livery_path));texture.name='Observed Side L white artwork'

    bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
    scene=bpy.context.scene
    scene.render.engine='CYCLES';scene.cycles.device='CPU';scene.cycles.samples=args.samples
    # The installed Blender CPU build has no OpenImageDenoise library. Use
    # deterministic path samples rather than claim an unavailable denoiser.
    scene.cycles.use_denoising=False;scene.cycles.use_adaptive_sampling=True
    scene.cycles.adaptive_threshold=.025
    scene.cycles.max_bounces=6;scene.cycles.diffuse_bounces=4
    scene.cycles.glossy_bounces=3;scene.cycles.transmission_bounces=0
    scene.render.threads_mode='FIXED';scene.render.threads=args.threads
    scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGBA'
    scene.render.film_transparent=True
    scene.render.resolution_percentage=100
    scene.render.use_file_extension=True
    scene.render.dither_intensity=.6
    scene.view_settings.view_transform='AgX'
    try:scene.view_settings.look='AgX - Medium High Contrast'
    except TypeError:pass
    scene.unit_settings.system='METRIC';scene.unit_settings.scale_length=1.0
    scene.world.use_nodes=True
    world=scene.world.node_tree.nodes.get('Background')
    world.inputs['Color'].default_value=(.82,.85,.90,1)
    world.inputs['Strength'].default_value=.45

    def basic(name,colour,metallic=0.,roughness=.6):
        mat=bpy.data.materials.new(name);mat.use_nodes=True
        bs=mat.node_tree.nodes.get('Principled BSDF')
        bs.inputs['Base Color'].default_value=(*rgb(colour),1)
        bs.inputs['Roughness'].default_value=roughness
        bs.inputs['Metallic'].default_value=metallic
        return mat

    def bodypaint(name,observed=False,end=False):
        mat=basic(name,RED if end else GREY,roughness=.74)
        if end:return mat
        nt=mat.node_tree;nd=nt.nodes;links=nt.links
        uv=nd.new('ShaderNodeUVMap');uv.uv_map='native_xz_livery'
        split=nd.new('ShaderNodeSeparateXYZ');links.new(uv.outputs['UV'],split.inputs[0])
        above=nd.new('ShaderNodeMath');above.operation='GREATER_THAN'
        above.inputs[1].default_value=(band-floor)/livery_span
        links.new(split.outputs['Y'],above.inputs[0])
        mix=nd.new('ShaderNodeMixRGB');mix.blend_type='MIX'
        mix.inputs[1].default_value=(*rgb(GREY),1);mix.inputs[2].default_value=(*rgb(RED),1)
        links.new(above.outputs[0],mix.inputs[0]);colour=mix.outputs[0]
        if observed:
            # Small red/bauxite data-panel patches are paint only. Their empty
            # borders are observed, but no unreadable text is invented.
            masks=[]
            for box in livery['markings']['right_data_panel_boundaries']:
                limits=[(box['x']-.7)/length,(box['x']+box['width']+.7)/length,
                        1-(box['y']+box['height']+.45)/livery_span,1-(box['y']-.45)/livery_span]
                comps=[]
                for channel,operation,threshold in [('X','GREATER_THAN',limits[0]),('X','LESS_THAN',limits[1]),('Y','GREATER_THAN',limits[2]),('Y','LESS_THAN',limits[3])]:
                    n=nd.new('ShaderNodeMath');n.operation=operation;n.inputs[1].default_value=threshold
                    links.new(split.outputs[channel],n.inputs[0]);comps.append(n.outputs[0])
                mask=comps[0]
                for comp in comps[1:]:
                    n=nd.new('ShaderNodeMath');n.operation='MULTIPLY';links.new(mask,n.inputs[0]);links.new(comp,n.inputs[1]);mask=n.outputs[0]
                masks.append(mask)
            union=nd.new('ShaderNodeMath');union.operation='MAXIMUM'
            links.new(masks[0],union.inputs[0]);links.new(masks[1],union.inputs[1])
            patch=nd.new('ShaderNodeMixRGB');links.new(union.outputs[0],patch.inputs[0]);links.new(colour,patch.inputs[1]);patch.inputs[2].default_value=(*rgb('#8d4238'),1)
            colour=patch.outputs[0]
            tex=nd.new('ShaderNodeTexImage');tex.image=texture;tex.interpolation='Linear';tex.extension='CLIP'
            links.new(uv.outputs[0],tex.inputs['Vector'])
            marking=nd.new('ShaderNodeMixRGB');links.new(tex.outputs['Alpha'],marking.inputs[0]);links.new(colour,marking.inputs[1]);marking.inputs[2].default_value=(*rgb('#f0eee8'),1)
            colour=marking.outputs[0]
        links.new(colour,nd.get('Principled BSDF').inputs['Base Color'])
        return mat

    body=bodypaint('Estimated red and grey side paint')
    observed=bodypaint('Observed Side L paint and traced white artwork',observed=True)
    endpaint=bodypaint('Red end paint — family inference',end=True)
    mats={'roof':basic('Uncalibrated roof grey',ROOF,roughness=.72),
          'frame':basic('Underframe dark grey',DARK,roughness=.72),
          'floor':basic('Hidden FDM floor','#4d565a',roughness=.86),
          'steel':basic('Bought reference hardware — assembly appearance',STEEL,.65,.31),
          'wire':basic('Formed wire reference — assembly appearance','#606968',.5,.35),
          'observed_grip':basic('Side L main grip — light metal appearance','#bdc1b9',.20,.55),
          'observed_lugs':basic('Side L ferry securing eyes — observed yellow','#c4ae56',roughness=.78),
          'resin_inspect':basic('Inspection: resin components','#b0b8b9',roughness=.74),
          'fdm_inspect':basic('Inspection: hidden FDM components','#6d899b',roughness=.76),
          'reference_inspect':basic('Inspection: bought or formed references','#bba06a',.35,.4),
          'reference_explode':basic('Explosion: bought/formed reference hardware','#6f91a7',.4,.42),
          'coupon':basic('Trial coupon','#9caeb4',roughness=.7)}

    allrows=exports['parts']+exports.get('references',[])
    objects=[];geometry=[]
    dtype=np.dtype([('normal','<f4',(3,)),('v','<f4',(3,3)),('attribute','<u2')])
    for row in allrows:
        path=ROOT/row['assembly_stl'];raw=path.read_bytes()
        n=struct.unpack_from('<I',raw,80)[0]
        if len(raw)!=84+n*50:raise ValueError('Expected binary STL '+str(path))
        tri=np.frombuffer(raw,dtype=dtype,offset=84,count=n)['v'].astype(float)
        # Exact duplicate welding preserves every vertex position and triangle.
        coords,inds=np.unique(tri.reshape(-1,3),axis=0,return_inverse=True)
        faces=inds.reshape(-1,3)
        mesh=bpy.data.meshes.new(row['id']+' exported mesh')
        mesh.from_pydata((coords*MM).tolist(),[],faces.tolist());mesh.update()
        obj=bpy.data.objects.new(row['id'],mesh);scene.collection.objects.link(obj)
        name=row['id'];painted=name.startswith(('01_','03_'))
        if painted:
            for mat in (body,observed,endpaint):mesh.materials.append(mat)
            # UVs use original native coordinates, so translated presentations
            # retain exactly the same paint and observed-side artwork.
            uv=mesh.uv_layers.new(name='native_xz_livery')
            for poly in mesh.polygons:
                cent=np.mean(coords[list(poly.vertices)],axis=0)
                normal=poly.normal
                end_surface=(abs(cent[0])>length/2-.8 and abs(normal.x)>.5) or abs(cent[0])>length/2-.10
                poly.material_index=2 if end_surface else 1 if cent[1]<-width/2+.08 and normal.y<-.5 else 0
                for loop_index in poly.loop_indices:
                    co=coords[mesh.loops[loop_index].vertex_index]
                    uv.data[loop_index].uv=((co[0]+length/2)/length,(co[2]-floor)/livery_span)
        else:
            mat=mats['roof'] if name.startswith('02_') else mats['coupon'] if row.get('coupon') else mats['steel'] if name.startswith(('REF_Wheel','REF_Coupling')) else mats['wire'] if name.startswith('REF_') else mats['floor'] if row['process']=='fdm' else mats['frame']
            mesh.materials.append(mat)
            if name=='REF_Handles_L':
                # The main photographed door grip is light; the vent forks
                # remain dark. Do not silently duplicate this on Side R.
                mesh.materials.append(mats['observed_grip'])
                grip_x=-pars['DoorOpening']/2+.5
                for poly in mesh.polygons:
                    cent=np.mean(coords[list(poly.vertices)],axis=0)
                    if abs(cent[0]-grip_x)<.4 and floor+2.8<=cent[2]<=floor+14.4:
                        poly.material_index=1
            if name=='06_Solebar_L':
                mesh.materials.append(mats['observed_lugs'])
                # The protruding lug faces are 0.10 mm outside the solebar
                # web. Colour only those genuine surfaces, not a decal or
                # an invented rectangular patch on the frame behind them.
                web_outer=width/2-.7+pars['SolebarWeb']
                for poly in mesh.polygons:
                    cent=np.mean(coords[list(poly.vertices)],axis=0)
                    if cent[1]<-web_outer-.02 and cent[2]<floor-.05:
                        poly.material_index=1
        # Keep the exported triangle normals. No smoothing or surface modifier.
        for poly in mesh.polygons:poly.use_smooth=False
        objects.append(dict(row=row,obj=obj,coords=coords,materials=list(mesh.materials),material_indices=[p.material_index for p in mesh.polygons]))
        geometry.append({'id':name,'path':row['assembly_stl'],'sha256':hashlib.sha256(raw).hexdigest(),
                         'triangles':n,'unique_vertices':len(coords),'process':row['process'],
                         'coupon':bool(row.get('coupon')),'offset_mm':row.get('explode',[0,0,0])})

    camdata=bpy.data.cameras.new('Orthographic inspection camera')
    camera=bpy.data.objects.new('Orthographic inspection camera',camdata);scene.collection.objects.link(camera);scene.camera=camera
    camdata.type='ORTHO';camdata.sensor_fit='HORIZONTAL';camdata.clip_start=.001;camdata.clip_end=20
    lights=[]
    for name,energy,size in [('Key',1.5,.35),('Fill',.65,.30),('Rim',1.2,.25)]:
        data=bpy.data.lights.new(name,type='AREA');data.energy=energy;data.shape='DISK';data.size=size
        ob=bpy.data.objects.new(name,data);scene.collection.objects.link(ob);lights.append(ob)

    out=ROOT/'views';rawout=out/'raw';rawout.mkdir(parents=True,exist_ok=True)
    geometry_fingerprint=hashlib.sha256(json.dumps([(g['id'],g['sha256']) for g in geometry],separators=(',',':')).encode()).hexdigest()
    configs=studies()
    for rec in objects:
        if rec['row'].get('coupon'):
            name=rec['row']['id']
            configs.append(dict(name=name,camera=(-1,-2,1.6),size=(1400,900),selected=[name],inspection=True,
                                title=name.replace('_',' ')+'  |  actual trial geometry',
                                caption='Manufacturing trial coupon. Printing, washing, curing and measured interface acceptance remain NOT RUN.'))
    if args.quick:configs=configs[:1]
    if args.only:
        chosen=set(args.only.split(','));configs=[v for v in configs if v['name'] in chosen]
    if not configs:raise ValueError('No matching render view')
    records=[]
    for conf in configs:
        visible=[];bounds=[]
        for rec in objects:
            row=rec['row'];obj=rec['obj']
            show=(row['id'] in conf['selected']) if conf.get('selected') is not None else not row.get('coupon')
            obj.hide_render=not show;obj.hide_viewport=not show
            off=np.array(row.get('explode',[0,0,0]),float) if conf.get('exploded') else np.zeros(3)
            obj.location=Vector(off*MM)
            obj.data.materials.clear()
            inspect=conf.get('inspection')
            override=mats['reference_inspect'] if inspect and row['process']=='bought-reference' else mats['fdm_inspect'] if inspect and row['process']=='fdm' else mats['resin_inspect'] if inspect else mats['reference_explode'] if conf.get('exploded') and row['process']=='bought-reference' else None
            if override:
                obj.data.materials.append(override)
                for poly in obj.data.polygons:poly.material_index=0
            else:
                for mat in rec['materials']:obj.data.materials.append(mat)
                for poly,index in zip(obj.data.polygons,rec['material_indices']):poly.material_index=index
            if show:
                bounds.append((rec['coords']+off)*MM);visible.append(row['id'])
        cam=np.array(conf['camera'],float);cam/=np.linalg.norm(cam)
        right=np.cross([0.,0.,1.],cam)
        if np.linalg.norm(right)<1e-8:right=np.array([1.,0.,0.])
        right/=np.linalg.norm(right);up=np.cross(cam,right)
        basis=np.array([right,up,cam]).T
        xyz=np.concatenate(bounds)
        if conf.get('crop'):
            c=conf['crop'];fit=np.array([[x,y,z] for x in (c[0],c[3]) for y in (c[1],c[4]) for z in (c[2],c[5])])*MM
        else:fit=xyz
        projection=fit@basis;lo=projection.min(0);hi=projection.max(0);centre=((lo+hi)/2)@basis.T
        camera.location=Vector(centre+cam*.65)
        camera.rotation_euler=Matrix(basis.tolist()).to_quaternion().to_euler()
        w,h=conf['size'];scene.render.resolution_x=w;scene.render.resolution_y=h
        # Blender's horizontal sensor fit defines ortho_scale across the width.
        camdata.ortho_scale=max(hi[0]-lo[0],(hi[1]-lo[1])*w/h)*1.12
        # Lights follow the inspected hemisphere so undersides are assessable.
        for light,offset in zip(lights,[cam*.25+up*.24-right*.18,cam*.20+up*.08+right*.23,-cam*.18+up*.30+right*.06]):
            light.location=Vector(centre+offset)
            light.rotation_euler=(Vector(centre)-light.location).to_track_quat('-Z','Y').to_euler()
        scene.render.filepath=str(rawout/(conf['name']+'.png'))
        print('RENDER_START',conf['name'],len(visible),flush=True)
        bpy.ops.render.render(write_still=True)
        records.append({**conf,'visible_components':visible,'output_raw':'views/raw/'+conf['name']+'.png',
                        'visible_geometry_hashes':{g['id']:g['sha256'] for g in geometry if g['id'] in visible},
                        'renderer_sha256':sha(__file__),
                        'samples':args.samples,
                        'geometry_fingerprint':geometry_fingerprint,'export_manifest_sha256':source_hashes['records/export_manifest.json'],
                        'orthographic_scale_m':camdata.ortho_scale,'camera_position_m':list(camera.location),
                        'sha256_raw':sha(rawout/(conf['name']+'.png'))})
        (out/'render_progress.json').write_text(json.dumps(records,indent=2))
        print('RENDER_DONE',conf['name'],flush=True)
    record={'project':manifest['project'],'prototype':manifest['prototype'],
            'method':'Blender Cycles CPU; actual delivered assembly STL vertices, flat exported triangle normals, no geometric smoothing or generated illustration.',
            'blender_version':bpy.app.version_string,'samples':args.samples,'denoising':False,
            'sample_scope':'Top-level sample count is this invocation; each view records its own count when partial rerenders are merged.',
            'coordinate_transform':'Uniform 0.001 metres per native millimetre. All assembly positions are preserved. Only recorded manifest translations change exploded presentation.',
            'source_manifests':source_hashes,
            'renderer_sha256':sha(__file__),'geometry':geometry,'geometry_fingerprint':geometry_fingerprint,'views':records,
            'livery':{'source':'https://www.flickr.com/photos/15038/34457318012/',
                      'artwork_path':str(livery_path.relative_to(ROOT)),'artwork_sha256':sha(livery_path),
                      'observed_side':'L = negative Y only','eave_trace_datum_mm':livery_eave,
                      'model_eave_mm':eave,'band_bottom_mm':band,'paint_colours':'Uncalibrated visual approximations',
                      'reverse':'No reverse-side lettering; structural counterpart and paint continuation inferred',
                      'ends':'Red paint and framing are family inferences; no selected-wagon end photograph',
                      'weathering':'Not added: individual opposite-side condition unestablished',
                      'door_grip':'Main Side L grip given light-metal colour from photographed appearance; vent forks remain dark. No reverse grip colour assertion.',
                      'securing_lugs':'Four Side L securing straps/eyes painted yellow from the selected photograph. Side R colour unverified and not copied.',
                      'text':'Only supplied observed wording. Unreadable data and International/Speedlink wording omitted'},
            'hardware':'Wheelsets, couplings and train pipes are bought/formed reference envelopes, not printable parts. Inspection colours identify these explicitly.',
            'limits':'Images verify presentation of exported geometry, not prototype certainty, fit, physical printability or running. Photo-comparison camera is approximate, not calibrated.'}
    oldpath=out/'render_provenance.json'
    if (args.quick or args.only) and oldpath.exists():
        previous=json.loads(oldpath.read_text())
        previous_hashes={g['id']:g['sha256'] for g in previous.get('geometry',[])}
        for view in previous.get('views',[]):
            view.setdefault('visible_geometry_hashes',{ident:previous_hashes[ident] for ident in view['visible_components']})
            view.setdefault('renderer_sha256',previous.get('renderer_sha256'))
            view.setdefault('samples',previous.get('samples'))
        records_by_name={r['name']:r for r in previous.get('views',[])}
        records_by_name.update({r['name']:r for r in record['views']});record['views']=list(records_by_name.values())
    current_hashes={g['id']:g['sha256'] for g in geometry}
    for view in record['views']:
        view['matches_current_geometry']=all(current_hashes.get(ident)==digest for ident,digest in view['visible_geometry_hashes'].items())
    oldpath.write_text(json.dumps(record,indent=2))


def annotate():
    from PIL import Image,ImageDraw,ImageFont
    out=ROOT/'views';record=json.loads((out/'render_provenance.json').read_text())
    def font(size,bold=False):
        for p in [f'/usr/share/fonts/opentype/urw-base35/NimbusSans-{"Bold" if bold else "Regular"}.otf',
                  '/usr/share/fonts/truetype/dejavu/DejaVuSans'+('-Bold' if bold else '')+'.ttf']:
            if Path(p).exists():return ImageFont.truetype(p,size)
        return ImageFont.load_default(size=size)
    cards={}
    for view in record['views']:
        path=ROOT/view['output_raw']
        if not path.exists():continue
        image=Image.open(path).convert('RGBA');base=Image.new('RGBA',image.size,(*BACKGROUND,255));base.alpha_composite(image)
        flat=base.convert('RGB')
        # Keep a flat, plain-background image for comparable model/source views.
        plain=out/(view['name']+'_clean.png');flat.save(plain)
        w,h=flat.size;caption_font=font(18 if w>=1700 else 15)
        draw=ImageDraw.Draw(Image.new('RGB',(1,1)))
        words=view['caption'].split();lines=[];line=''
        for word in words:
            candidate=(line+' '+word).strip()
            if draw.textbbox((0,0),candidate,font=caption_font)[2]>w-72 and line:lines.append(line);line=word
            else:line=candidate
        if line:lines.append(line)
        footer=42+len(lines)*24
        card=Image.new('RGB',(w,h+86+footer),BACKGROUND);card.paste(flat,(0,80));d=ImageDraw.Draw(card)
        d.rectangle((0,0,w,8),fill='#9b4037');d.text((36,28),view['title'],font=font(30 if w>=1700 else 24,True),fill='#263239')
        for j,line in enumerate(lines):d.text((36,h+99+j*24),line,font=caption_font,fill='#4e5b62')
        dest=out/(view['name']+'.png');card.save(dest);cards[view['name']]=dest
        view['output']='views/'+dest.name;view['sha256']=sha(dest);view['plain_output']='views/'+plain.name;view['plain_sha256']=sha(plain)
    def sheet(names,path,title,cols,cell):
        selected=[cards[n] for n in names if n in cards]
        if not selected:return
        rows=math.ceil(len(selected)/cols);cw,ch=cell
        canvas=Image.new('RGB',(cw*cols,ch*rows+90),BACKGROUND);d=ImageDraw.Draw(canvas)
        d.rectangle((0,0,canvas.width,8),fill='#9b4037');d.text((36,29),title,font=font(30,True),fill='#263239')
        for i,p in enumerate(selected):
            im=Image.open(p);im.thumbnail((cw-20,ch-16),Image.Resampling.LANCZOS)
            canvas.paste(im,(i%cols*cw+(cw-im.width)//2,90+i//cols*ch+(ch-im.height)//2))
        canvas.save(path)
    sheet(['side_l','side_r','end_a','end_b','roof','underframe'],out/'orthographic_views.png','BR Ferry Van R01  |  all-round model inspection',2,(1100,660))
    sheet(['assembled','exploded'],out/'BR_Ferry_Van_R01_Preview.png','B787148  |  Diagram 1/227  |  OO 1:76.2',1,(2200,1300))
    sheet(['90_DetailCoupon','91_RoofFit_Male','92_RoofFit_Female','93_BearingCoupon'],out/'trial_coupons.png','BR Ferry Van R01  |  fit and detail trials',2,(1100,760))
    record['postprocessing']='Alpha composited onto uniform off-white, then factual titles/captions. No image retouching, geometric additions, weathering or photographic background.'
    record['outputs']={str(p.relative_to(ROOT)):sha(p) for p in sorted(out.glob('*.png'))}
    (out/'render_provenance.json').write_text(json.dumps(record,indent=2))


def main():
    args=parse()
    if args.worker:
        worker(args);return
    blender=os.environ.get('FERRY_BLENDER','blender')
    cmd=[blender,'--background','--factory-startup','--threads',str(args.threads),'--python',str(Path(__file__).resolve()),'--','--worker','--samples',str(args.samples),'--threads',str(args.threads)]
    if args.quick:cmd.append('--quick')
    if args.only:cmd.extend(['--only',args.only])
    subprocess.run(cmd,check=True)
    annotate()


if __name__=='__main__':main()
