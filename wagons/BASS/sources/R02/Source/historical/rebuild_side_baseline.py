#!/usr/bin/env python3
"""Replace only the six native door definitions in an isolated OCA T05 copy.

The accepted source remains read-only. Native helper function definitions are
loaded from the bundled OCA builder without executing its top-level rebuild.
All non-door manufactured and purchased/reference geometry must remain exact.
Run: /usr/bin/python3 rebuild_side_baseline.py
"""
import ast
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
for p in ('/usr/lib/freecad/lib', '/usr/lib/freecad/Mod'):
    if p not in sys.path:
        sys.path.append(p)
import FreeCAD as App
import Part
import Sketcher

SOURCE = ROOT/'source/OCA_T05_Accepted_Native_Source.FCStd'
OUTPUT = ROOT/'source/OCA_T05_Side_Corrected_R02.FCStd'
EXPECTED_SHA = 'f982030e305fdca5d8b8e80f0d7472d242e1f9475ebb35754bca0854a33652ef'
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()


def shape_record(shape):
    b = shape.optimalBoundingBox(False, False)
    return {'valid':shape.isValid(), 'solids':len(shape.Solids),
            'volume_mm3':shape.Volume,
            'bounds_mm':[b.XMin,b.XMax,b.YMin,b.YMax,b.ZMin,b.ZMax],
            'brep_sha256':hashlib.sha256(shape.exportBrepToString().encode()).hexdigest()}


def main():
    initial_sha = sha(SOURCE)
    if initial_sha != EXPECTED_SHA:
        raise RuntimeError('Accepted OCA source does not match the protected source hash')
    mf = json.loads((ROOT/'source/oca_t05_manifest.json').read_text())
    doors = set(mf['door_parts'])
    post_names = set(mf['stanchion_parts'])
    floor_name=mf['floor_part']
    protected_names = [n for n in mf['printed_parts'] if n not in doors|post_names|{floor_name}] + mf['reference_parts'] + ['BearingFitCoupon']
    retained_names = protected_names + list(post_names)+[floor_name]
    print('OPEN_ACCEPTED_SOURCE', SOURCE.name, flush=True)
    doc = App.openDocument(str(SOURCE))
    before_shapes = {n:doc.getObject(n).Shape.copy() for n in protected_names}
    before_posts = {n:doc.getObject(n).Shape.copy() for n in post_names}
    before_floor=doc.getObject(floor_name).Shape.copy()
    rows = dict(mf['parameter_rows'])
    sheet = doc.getObject('Parameters')
    old_inputs = {n:sheet.getContents('B'+str(r)) for n,r in rows.items()}
    original_objects = {o.Name:o.TypeId for o in doc.Objects}
    keep=set();stack=[doc.getObject(n) for n in retained_names+['Parameters']]
    while stack:
        o=stack.pop()
        if o is None or o.Name in keep:
            continue
        keep.add(o.Name);stack.extend(o.OutList)
    removed=[]
    for o in reversed(doc.Objects):
        if o.Name not in keep:
            removed.append(o.Name);doc.removeObject(o.Name)
    doc.recompute()
    if any(doc.getObject(n) is not None for n in doors):
        raise RuntimeError('A protected non-door component unexpectedly depends on a door')
    print('OLD_DOORS_REMOVED', len(removed), 'objects; protected',len(keep), flush=True)

    def parameter(alias,value,note,formula=False):
        if alias in rows:
            raise ValueError('Unexpected duplicate parameter registration: '+alias)
        row=max(rows.values(),default=1)+1;rows[alias]=row
        sheet.set('A'+str(row),alias);sheet.set('B'+str(row),str(value))
        sheet.setAlias('B'+str(row),alias);sheet.set('C'+str(row),note)
        sheet.setBackground('B'+str(row),(0.84,0.94,0.88) if formula else (1.,0.94,0.70))

    ctx={'App':App,'Part':Part,'Sketcher':Sketcher,'math':math,'doc':doc,
         'sheet':sheet,'rows':rows,'parameter':parameter,'P':lambda n:'Parameters.'+n}
    builder=ROOT/'source/oca_rebuild/build_oca_t05.py'
    tree=ast.parse(builder.read_text())
    helper_names={'expr','hide','box','cylinder','fuse','cut','profile_pad','traced_pad'}
    nodes=[n for n in tree.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name in helper_names]
    if {n.name for n in nodes} != helper_names:
        raise RuntimeError('Bundled native helper interface changed')
    exec(compile(ast.Module(body=nodes,type_ignores=[]),str(builder),'exec'),ctx)
    module_file=ROOT/'source/oca_rebuild/t05_body_module.py'
    spec=importlib.util.spec_from_file_location('bass_r02_side_module',module_file)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    module.register_body_parameters(ctx);doc.recompute()
    # A resin wall edit must not resize the already accepted deck/end seats.
    # Their original .50 mm allowance becomes an independent native control.
    parameter('BodyRetainedSeatThickness','0.50 mm',
              'Accepted T05 structural deck/end seat allowance; independent of revised inward resin door wall')
    sheet.set('B'+str(rows['StructuralDeckWidth']),'=BodyInsideWidth + 2 * BodyRetainedSeatThickness')
    sheet.set('B'+str(rows['FloorInsertWidth']),'=2 * BodyPrintedInnerY - 2 * FloorEdgeClearance')
    sheet.set('C'+str(rows['FloorInsertWidth']),'R02 lift-out floor fits the inward printed door walls; original post notches and .10 mm clearance retained')
    end_dependencies=set();stack=[doc.getObject(n) for n in mf['end_parts']]
    while stack:
        o=stack.pop()
        if o.Name in end_dependencies:continue
        end_dependencies.add(o.Name);stack.extend(o.OutList)
    detached_expressions=[]
    for n in end_dependencies-{'Parameters'}:
        o=doc.getObject(n)
        for prop,value in list(o.ExpressionEngine):
            if 'Parameters.DoorWallThickness' in value:
                replacement=value.replace('Parameters.DoorWallThickness','Parameters.BodyRetainedSeatThickness')
                o.setExpression(prop,replacement)
                detached_expressions.append({'object':n,'property':prop,'before':value,'after':replacement})
    doc.recompute()
    changed_inputs={n:{'before':old,'after':sheet.getContents('B'+str(rows[n]))}
                    for n,old in old_inputs.items() if sheet.getContents('B'+str(rows[n]))!=old}
    permitted=set(getattr(module,'SIDE_PARAMETER_OVERRIDES',getattr(module,'R02_SIDE_OVERRIDES',[])))
    if not permitted:
        # Explicit bounded list; module may expose a narrower authoritative set.
        permitted={'BodySkinOuterY','BodySideProjection','BodyHingeProjection','BodyCatchProjection',
                   'BodyRibWidth','BodyRibLeg','BodyTopRailHeight','BodyTopRailThickness',
                   'BodyHingeWidth','BodyHingeThickness','BodyHingeHeight','BodyCatchRadius',
                   'BodyCatchPinRadius','BodyChainRadius','BodyChainWire','BodyChainLinkPitch'}
    permitted.add('StructuralDeckWidth')
    permitted.add('FloorInsertWidth')
    if not set(changed_inputs)<=permitted:
        raise RuntimeError('Unapproved non-side parameter changes: '+str(sorted(set(changed_inputs)-permitted)))
    print('BUILD_REVISED_DOORS', 'changed inputs', sorted(changed_inputs), flush=True)
    result=module.build_body(ctx,doors_only=True)
    posts=module.build_post_receivers(ctx)
    doc.recompute()
    made=[o.Name for o in result['doors']]
    if set(made)!=doors:
        raise RuntimeError('Revised door root names/count differ from the accepted assembly interface')
    revised=[]
    for n in made:
        o=doc.getObject(n);r=shape_record(o.Shape)
        if not r['valid'] or r['solids']!=1:
            raise RuntimeError(n+' is not one valid solid: '+str(r))
        revised.append({'name':n,'type':o.TypeId,**r})
        print('REVISED_DOOR',n,'faces',len(o.Shape.Faces),'volume',round(o.Shape.Volume,6),flush=True)

    revised_posts=[]
    for n,old in before_posts.items():
        current=doc.getObject(n).Shape
        lost=old.cut(current).Volume;added=current.cut(old).Volume
        if not current.isValid() or len(current.Solids)!=1 or abs(lost)>1e-8 or added<=0:
            raise RuntimeError('Post receiver did not preserve a valid original core: '+n+' '+str((lost,added)))
        revised_posts.append({'name':n,'retained_core_lost_volume_mm3':lost,'added_receiver_volume_mm3':added,
                              'shape':shape_record(current),'status':'PASS'})
    floor=doc.getObject(floor_name).Shape
    narrowing=before_floor.BoundBox.YLength-floor.BoundBox.YLength
    new_outside_old=floor.cut(before_floor).Volume
    if (not floor.isValid() or len(floor.Solids)!=1 or abs(narrowing-.8)>1e-6 or
        abs(floor.BoundBox.XLength-before_floor.BoundBox.XLength)>1e-7 or
        abs(floor.BoundBox.ZLength-before_floor.BoundBox.ZLength)>1e-7 or abs(new_outside_old)>1e-8):
        raise RuntimeError('Authorised lift-out floor narrowing changed an unintended datum')
    revised_floor={'name':floor_name,'narrowing_mm':narrowing,'new_outside_old_volume_mm3':new_outside_old,
                   'before':shape_record(before_floor),'after':shape_record(floor),
                   'retained':'Length, thickness, native grooves and original post-notch expressions retained; floor width follows printed inner door faces.',
                   'status':'PASS'}

    preserved=[]
    for n,old in before_shapes.items():
        current=doc.getObject(n).Shape
        oldr=shape_record(old);newr=shape_record(current)
        equal=oldr['brep_sha256']==newr['brep_sha256']
        delta=None
        if not equal:
            delta=[old.cut(current).Volume,current.cut(old).Volume]
            equal=all(abs(x)<=1e-8 for x in delta) and max(abs(a-b) for a,b in zip(oldr['bounds_mm'],newr['bounds_mm']))<=1e-7
        if not equal or not newr['valid']:
            raise RuntimeError('Protected part geometry changed: '+n+' '+str(delta))
        preserved.append({'name':n,'before':oldr,'after':newr,'exact_brep_equal':oldr['brep_sha256']==newr['brep_sha256'],
                          'symmetric_difference_mm3':delta,'status':'PASS'})
    doc.Label='OCA T05 | isolated Bass R02 side correction | underframe preserved'
    doc.recompute();doc.saveAs(str(OUTPUT));App.closeDocument(doc.Name)
    if sha(SOURCE)!=initial_sha:
        raise RuntimeError('Accepted source changed during bounded rebuild')
    report={'status':'PASS','source':str(SOURCE.relative_to(ROOT)),'source_sha256':initial_sha,
            'output':str(OUTPUT.relative_to(ROOT)),'output_sha256':sha(OUTPUT),
            'method':'Remove old door-only dependencies; preserve every non-door root dependency; rebuild native door roots and mirrors only.',
            'side_module_sha256':sha(module_file),'modified_parameter_inputs':changed_inputs,
            'new_parameter_aliases':sorted(set(rows)-set(old_inputs)),
            'retained_end_seat_expression_changes':detached_expressions,
            'removed_object_count':len(removed),'protected_object_count':len(keep),
            'protected_geometry':preserved,'revised_doors':revised,'revised_posts':revised_posts,'revised_floor':revised_floor,
            'parameter_rows':rows,'source_file_unchanged':True}
    (ROOT/'side_baseline_rebuild.json').write_text(json.dumps(report,indent=2)+'\n')
    print('SIDE_BASELINE_READY',OUTPUT,flush=True)


if __name__=='__main__':main()
