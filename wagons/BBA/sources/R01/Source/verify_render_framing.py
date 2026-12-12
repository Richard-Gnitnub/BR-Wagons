#!/usr/bin/env python3
"""Check the camera-fit correction with Blender's projection matrices.

Run from the project root:
  blender --background --python-exit-code 1 --python source/verify_render_framing.py

This lightweight check loads no CAD meshes and changes no model file. Actual
silhouette margins are checked separately by render_bba.py for every PNG.
"""
import datetime
import hashlib
import importlib.util
import json
from pathlib import Path
import bpy

ROOT=Path(__file__).resolve().parents[1]
source=ROOT/'source/render_bba.py'
spec=importlib.util.spec_from_file_location('bba_renderer',source)
renderer=importlib.util.module_from_spec(spec);spec.loader.exec_module(renderer)
camera=bpy.data.cameras.new('Camera framing verification')
camera.type='ORTHO';camera.ortho_scale=40.0
camera.clip_start=.01;camera.clip_end=10000
ob=bpy.data.objects.new('Camera framing verification',camera)
bpy.context.collection.objects.link(ob)
graph=bpy.context.evaluated_depsgraph_get()
checks=[]
for view in renderer.VIEWS:
    width,height=view['size'];matrices={}
    for fit in ('AUTO','HORIZONTAL'):
        camera.sensor_fit=fit
        bpy.context.view_layer.update()
        m=ob.calc_matrix_camera(graph,x=width,y=height,scale_x=1.0,scale_y=1.0)
        matrices[fit]=[[float(m[i][j]) for j in range(4)] for i in range(4)]
    delta=max(abs(matrices['AUTO'][i][j]-matrices['HORIZONTAL'][i][j]) for i in range(4) for j in range(4))
    landscape=width>=height
    ok=(delta<=1e-12) if landscape else (delta>1e-12)
    checks.append({'view':view['name'],'pixels':[width,height],'maximum_projection_matrix_difference':delta,
                   'interpretation':'Projection unchanged by explicit horizontal fit' if landscape else 'Portrait projection changes as intended to follow the horizontal-scale framing calculation',
                   'status':'PASS' if ok else 'FAIL'})
result={'status':'PASS' if all(r['status']=='PASS' for r in checks) else 'FAIL',
        'checked_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'native_model_sha256':hashlib.sha256((ROOT/'BR_BBA_R01.FCStd').read_bytes()).hexdigest(),
        'current_renderer_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
        'baseline_renderer_sha256':'44051a041a4b281c934a0059ba470917c21d1c24db59d7fbf0bce9cdf7142739',
        'Blender_version':bpy.app.version_string,
        'method':'Compare actual Blender orthographic projection matrices at each requested image aspect, with identical scale and clipping planes; switch only AUTO to HORIZONTAL sensor fit.',
        'scope':'Projection equivalence for retained landscape views and intentional portrait-fit change. It does not replace final PNG silhouette checks or native dimensional verification.',
        'checks':checks}
(ROOT/'records/render_camera_framing_review.json').write_text(json.dumps(result,indent=2)+'\n')
print(result['status'],len(checks),'camera projection comparisons')
if result['status']!='PASS':raise RuntimeError('Unexpected camera projection change; inspect the framing review.')
