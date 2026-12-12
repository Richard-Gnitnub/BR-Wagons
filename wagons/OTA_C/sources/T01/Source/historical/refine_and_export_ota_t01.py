"""Final ordinary native parameter refinement and resolved-instance re-export.

The first integrated model is already saved. This refinement changes the
photo-estimated socket height/run through the saved spreadsheet, without
reconstructing its feature tree. The main builder has the same final defaults.
"""
import ast
import importlib
import json
from pathlib import Path
import sys
for p in ('/usr/lib/freecad-python3/lib','/usr/lib/freecad/Mod'):
    if p not in sys.path:sys.path.append(p)
import FreeCAD as App
from export_ota_meshes import export_all, export_step_parts

ROOT=Path(__file__).resolve().parent
manifest=json.loads((ROOT/'build_manifest.json').read_text())
doc=App.openDocument(str(ROOT/'OTA_112380_T01.FCStd'))
doc.recompute()
rows={}
for row in range(2,1000):
    alias=doc.Parameters.getContents('A'+str(row)).removeprefix("'")
    if not alias:break
    rows[alias]=row
changes={}
for alias,value in [('OTASocketHeight','3.8 mm'),('OTAGussetRun','3.0 mm')]:
    cell='B'+str(rows[alias]);old=doc.Parameters.getContents(cell)
    doc.Parameters.set(cell,value)
    changes[alias]={'before':old,'after':value,'basis':'1987 same-wagon photographic proportion review'}
doc.recompute()
printed=list(doc.PrintedParts.Group)
for obj in printed:
    if not obj.Shape.isValid() or len(obj.Shape.Solids)!=1:
        raise RuntimeError('Invalid refined component: '+obj.Name)
manifest['printed_parts']=[o.Name for o in printed]
manifest['reference_parts']=[o.Name for o in doc.BoughtReference.Group]
manifest['handbrake_parts']=['OTAHandbrakeObservedLeft']
manifest['body_parts']=list(dict.fromkeys(manifest['body_parts']+manifest['handbrake_parts']))
manifest['parameter_rows']=rows
manifest['scope']={k:getattr(doc.ReadMe,k) for k in ('Status','Prototype','Source','Scope','DatumDifference','Dimensions','ModelAdaptations','Unfinished','Edit','Provenance')}

# Preserve module-produced reference metadata without constructing duplicate parts.
module=importlib.import_module('ota_superstructure_module')
tree=ast.parse((ROOT/'ota_superstructure_module.py').read_text())
for node in ast.walk(tree):
    if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='metadata' for t in node.targets):
        manifest['superstructure_metadata']=eval(compile(ast.Expression(node.value),'<metadata>','eval'),vars(module))
module=importlib.import_module('ota_handbrake_module')
tree=ast.parse((ROOT/'ota_handbrake_module.py').read_text())
for node in ast.walk(tree):
    if isinstance(node,ast.Return) and isinstance(node.value,ast.Dict):
        for key,value in zip(node.value.keys,node.value.values):
            if isinstance(key,ast.Constant) and key.value=='metadata':
                manifest['handbrake_metadata']=eval(compile(ast.Expression(value),'<metadata>','eval'),vars(module))
manifest['final_photo_refinement']=changes
manifest['superstructure_metadata']['socket_height_model_mm']=3.8
manifest['superstructure_metadata']['gusset_run_model_mm']=3.0
doc.recompute();doc.save()
(ROOT/'build_manifest.json').write_text(json.dumps(manifest,indent=2))
print('REFINED_NATIVE_SAVED',len(printed),flush=True)
export_step_parts(doc,printed,ROOT/'OTA_112380_T01.step')
print('STEP_RESOLVED_EXPORT_COMPLETE',flush=True)
export_all(doc,manifest,ROOT)
doc.save()
App.closeDocument(doc.Name)
print('FINAL_PHOTO_REFINEMENT_COMPLETE',flush=True)
