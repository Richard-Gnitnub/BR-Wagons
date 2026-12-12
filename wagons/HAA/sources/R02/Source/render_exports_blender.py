"""Render actual exported HAA STL geometry with Blender 4.x.

blender -b -t 4 -P render_exports_blender.py -- \
  --manifest OUTPUT/export_manifest.json --out OUTPUT/previews \
  --views assembled,side,end,underside,exploded --samples 32 --engine BLENDER_WORKBENCH

The export manifest supplies native component colours and optional explode
offsets in millimetres. print:false preview_reference meshes are explicitly
identified in the render metadata. No geometry is generated or repaired.
"""
from pathlib import Path
import argparse, json, math, sys
import bpy
from mathutils import Vector

def args():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--manifest',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
 p.add_argument('--prefix',default='HAA_R01')
 p.add_argument('--engine',choices=('CYCLES','BLENDER_WORKBENCH'),default='CYCLES')
 p.add_argument('--views',default='assembled,side,end,underside,exploded')
 p.add_argument('--samples',type=int,default=32);p.add_argument('--width',type=int,default=1800)
 p.add_argument('--height',type=int,default=1000);p.add_argument('--include-reference',action='store_true')
 return p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])

def main():
 opt=args();opt.out.mkdir(parents=True,exist_ok=True)
 data=json.loads(opt.manifest.read_text());entries=data['components'] if isinstance(data,dict) else data
 bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
 scene=bpy.context.scene;scene.render.engine=opt.engine;scene.cycles.device='CPU'
 scene.cycles.samples=opt.samples;scene.cycles.use_denoising=False
 scene.cycles.max_bounces=6;scene.cycles.diffuse_bounces=3;scene.cycles.glossy_bounces=3
 scene.render.resolution_x=opt.width;scene.render.resolution_y=opt.height;scene.render.resolution_percentage=100
 scene.render.image_settings.file_format='PNG';scene.render.film_transparent=False
 scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.94,.95,.97,1)
 scene.world.node_tree.nodes['Background'].inputs[1].default_value=.35
 scene.view_settings.view_transform='AgX';scene.view_settings.exposure=0
 if opt.engine=='BLENDER_WORKBENCH':
  shade=scene.display.shading;shade.light='STUDIO';shade.color_type='MATERIAL'
  shade.show_shadows=True;shade.show_cavity=True;shade.cavity_type='BOTH'
  shade.curvature_ridge_factor=1.4;shade.curvature_valley_factor=1.0
  shade.cavity_ridge_factor=1.2;shade.cavity_valley_factor=1.0
  shade.background_type='WORLD';scene.world.color=(.94,.95,.97)
  scene.view_settings.view_transform='Standard'
 scale=.01;objects=[];included=[]
 for e in entries:
  if not e.get('print',True) and not opt.include_reference:continue
  path=Path(e.get('absolute_stl_path',''))
  if not path.is_file():path=opt.manifest.parent/e['stl']
  before=set(bpy.data.objects)
  bpy.ops.wm.stl_import(filepath=str(path.resolve()))
  new=[o for o in bpy.data.objects if o not in before and o.type=='MESH']
  for obj in new:
   obj.name=e['name'];obj.scale=(scale,scale,scale)
   mat=bpy.data.materials.new(e['name']+'_Material');mat.use_nodes=True
   shader=mat.node_tree.nodes.get('Principled BSDF')
   rgb=e.get('color',[.64,.68,.72]);shader.inputs['Base Color'].default_value=(*rgb[:3],1)
   mat.diffuse_color=(*rgb[:3],1)
   shader.inputs['Roughness'].default_value=.62
   obj.data.materials.clear();obj.data.materials.append(mat)
   objects.append((obj,e));included.append({'name':e['name'],'file':str(path.resolve()),'print':e.get('print',True),'triangles':len(obj.data.polygons)})
 bpy.context.view_layer.update()
 assert objects,'No STL meshes selected for rendering.'
 def points():return [obj.matrix_world@Vector(corner) for obj,e in objects for corner in obj.bound_box]
 p=points();base_min_z=min(v.z for v in p)
 bmin=Vector(tuple(min(v[i] for v in p) for i in range(3)));bmax=Vector(tuple(max(v[i] for v in p) for i in range(3)))
 centre=(bmin+bmax)/2;diagonal=(bmax-bmin).length
 bpy.ops.mesh.primitive_plane_add(size=max(10,diagonal*15),location=(centre.x,centre.y,base_min_z-.015))
 floor=bpy.context.object;floor.name='PresentationFloor'
 mat=bpy.data.materials.new('PresentationFloorMaterial');mat.use_nodes=True
 mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(.88,.90,.92,1)
 mat.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.9;floor.data.materials.append(mat)
 lights=[]
 light_scale=max(diagonal,.5)
 for name,offset,energy,size in [('Key',(-1.1,-1.8,2.4),22,2.8),('Fill',(1.5,.2,1.3),12,2.4),('Rim',(-.8,1.4,1.8),16,2)]:
  ld=bpy.data.lights.new(name,'AREA');ld.energy=energy*light_scale*light_scale;ld.shape='DISK';ld.size=size*light_scale
  lo=bpy.data.objects.new(name,ld);scene.collection.objects.link(lo);lo.location=centre+Vector(offset)*light_scale
  lo.rotation_euler=(centre-lo.location).to_track_quat('-Z','Y').to_euler();lights.append(lo)
 camera_data=bpy.data.cameras.new('Camera');camera=bpy.data.objects.new('Camera',camera_data);scene.collection.objects.link(camera)
 camera_data.type='ORTHO';camera_data.lens=60;camera_data.clip_start=.001;camera_data.clip_end=1000;scene.camera=camera
 views={'assembled':(1.15,-1.65,.95),'side':(0,-1,0),'detail':(0,-1,0),'end':(1,0,0),
  'underside':(1.1,-1.5,-1.2),'exploded':(1.15,-1.65,1.15)}
 report={'source':'Actual exported STL meshes','geometry_modified':False,'render_scale_only':scale,
  'includes_non_print_reference':opt.include_reference,'components':included,'views':[],
  'renderer':'Blender '+bpy.app.version_string+' / '+opt.engine,'samples':opt.samples,
  'appearance':'Studio lighting and cavity emphasis for engineering inspection; presentation only' if opt.engine=='BLENDER_WORKBENCH' else 'CPU path-traced studio lighting',
  'scope':'Visual geometry preview; not a slicer, print result or photographic evidence.'}
 for view in [v.strip() for v in opt.views.split(',') if v.strip()]:
  if view not in views:raise ValueError('Unknown view '+view)
  if view=='exploded' and not any(any(float(v) for v in e.get('explode',[0,0,0])) for _,e in objects):
   report['views'].append({'view':view,'status':'NOT RUN','reason':'No explicit explode offsets supplied.'});continue
  for obj,e in objects:obj.location=Vector(e.get('explode',[0,0,0]))*scale if view=='exploded' else Vector((0,0,0))
  floor.hide_render=opt.engine=='BLENDER_WORKBENCH' or view in ('underside','exploded')
  bpy.context.view_layer.update();p=points()
  bmin=Vector(tuple(min(v[i] for v in p) for i in range(3)));bmax=Vector(tuple(max(v[i] for v in p) for i in range(3)))
  target=(bmin+bmax)/2;direction=Vector(views[view]).normalized();distance=max(3,(bmax-bmin).length*3)
  camera.location=target+direction*distance;camera.rotation_euler=(target-camera.location).to_track_quat('-Z','Y').to_euler()
  rot=camera.rotation_euler.to_matrix();right=rot@Vector((1,0,0));up=rot@Vector((0,1,0))
  xs=[(v-target).dot(right) for v in p];ys=[(v-target).dot(up) for v in p]
  width=max(xs)-min(xs);height=max(ys)-min(ys)
  # Centre the projected envelope, which can differ from the world-space
  # enclosure centre in an asymmetric exploded arrangement.
  if view=='exploded':
   target=target+right*((min(xs)+max(xs))/2)+up*((min(ys)+max(ys))/2)
   camera.location=target+direction*distance
   camera.rotation_euler=(target-camera.location).to_track_quat('-Z','Y').to_euler()
  aspect=opt.width/opt.height;camera_data.ortho_scale=max(width,height*aspect)*1.16
  if view=='detail':
   target=Vector((17,0,13))*scale
   camera.location=target+direction*distance
   camera.rotation_euler=(target-camera.location).to_track_quat('-Z','Y').to_euler()
   camera_data.ortho_scale=84*scale
  # Orthographic scale specifies the horizontal extent for this landscape image.
  file=opt.out/(opt.prefix+'_'+view+'.png');scene.render.filepath=str(file.resolve())
  bpy.ops.render.render(write_still=True)
  report['views'].append({'view':view,'status':'PASS','file':file.name,
   'rendered_bounds_model_mm':[tuple(bmin/scale),tuple(bmax/scale)],'camera_direction':list(direction)})
 (opt.out/'render_record.json').write_text(json.dumps(report,indent=2)+'\n')
 print('ACTUAL_MESH_RENDER_COMPLETE '+str(opt.out),flush=True)

if __name__=='__main__':main()
