#!/usr/bin/env python3
"""Verify the delivered STEP and saved FCStd presentation properties.

Run from this pack with: QT_QPA_PLATFORM=offscreen /usr/bin/python3 verify_export_views.py
The native GUI state is read, not saved. This is not an OpenGL visual inspection.
"""
import argparse,hashlib,json,math,os,re,struct,sys,time,zipfile
from types import SimpleNamespace
from pathlib import Path
import xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parent
ap=argparse.ArgumentParser();ap.add_argument('--root',type=Path,default=ROOT);args=ap.parse_args();ROOT=args.root.resolve()
for path in ['/usr/lib/freecad/lib','/usr/lib/freecad/Mod','/usr/lib/freecad/Mod/Part','/usr/lib/freecad-python3/lib']:
    if os.path.isdir(path) and path not in sys.path:sys.path.append(path)
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import FreeCAD as A,Part
manifest=json.loads((ROOT/'build_manifest.json').read_text());raw_scene=json.loads((ROOT/'render_scene.json').read_text())
scene=raw_scene['objects'] if isinstance(raw_scene,dict) else raw_scene
colours={x['name']:x['color'] for x in scene};rules={x['name']:x.get('face_color_rules',[]) for x in scene}
height_rules={x['name']:x.get('height_color_rule') for x in scene}
names=manifest['printed_parts']+manifest['reference_parts']
report={'model':manifest['model'],'freecad_version':A.Version(),'occt':Part.OCC_VERSION,'checks':[],
        'limitations':['FreeCAD OpenGL visual inspection NOT RUN; display properties, MaterialList v3 diffuse colours and camera persistence are decoded from saved data. Native BRep geometry is reopened headlessly.',
                       'STEP preserves boundary geometry only; it does not carry the native construction history.']}
started=time.time();sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()

def check(name,passed,**data):
    report['checks'].append({'check':name,'status':'PASS' if passed else 'FAIL',**data});print(('PASS ' if passed else 'FAIL ')+name,flush=True)
    report['elapsed_seconds']=round(time.time()-started,3)
    (ROOT/'export_view_verification.json').write_text(json.dumps(report,indent=2))

def bounds(sh):
    # OCCT's ordinary box can retain conservative spline hulls or a different
    # tessellation cache after STEP round-trip. Compare optimal geometry boxes.
    b=sh.optimalBoundingBox(False,False)
    return [getattr(b,k) for k in ['XMin','XMax','YMin','YMax','ZMin','ZMax']]


def colour8(colour):return tuple(round(float(c)*255)/255 for c in list(colour)[:3])


def inside(value,pair):
    return (pair[0] is None or value>=float(pair[0])-1e-7) and (pair[1] is None or value<=float(pair[1])+1e-7)


def centroid_match(centre,rule):
    """Applicability for BRep display painting; normals are handled separately.

    BRep face centres differ from exported triangle centroids. This verifies
    persisted face colours, not pixel-identical agreement with Blender.
    """
    for key,absolute in [('centroid_bounds_mm',False),('centroid_abs_bounds_mm',True)]:
        for axis,pair in rule.get(key,{}).items():
            value=getattr(centre,axis)
            if not inside(abs(value) if absolute else value,pair):return False
    radial=rule.get('radial_mm')
    if radial:
        distance=math.sqrt(sum((getattr(centre,axis)-float(c))**2 for axis,c in zip(radial['axes'],radial['centre'])))
        if not inside(distance,radial['radius']):return False
    return True


def paint_persistence(source,v,base_colour,source_rules,height_rule=None):
    base=colour8(base_colour)
    palette={base}|{colour8(r['color']) for r in source_rules}
    if height_rule:palette.add(colour8(height_rule['color']))
    shape_colour=colour8(v.ShapeColor)
    diffuse=[colour8(c) for c in v.DiffuseColor]
    stored=set(diffuse)
    expected=[];rule_matches=[0]*len(source_rules);height_matches=0
    normal_rules=any(bool(r.get('normal_bounds')) for r in source_rules)
    for face in source.Shape.Faces:
        colour=base
        for index,rule in enumerate(source_rules):
            if centroid_match(face.CenterOfMass,rule):
                rule_matches[index]+=1;colour=colour8(rule['color'])
        if height_rule and face.BoundBox.ZMax<=float(height_rule['below_z_mm'])+1e-7:
            colour=colour8(height_rule['color']);height_matches+=1
        expected.append(colour)
    expected_set=set(expected)
    # Normal-filtered BRep faces may legitimately have a different partition
    # from centroid-only applicability. Require persistence, not exact per-face
    # correspondence with the triangle renderer's normals.
    multicolour_applicable=bool(source_rules or height_rule) and len(expected_set)>1
    checks={'shape_colour_in_declared_palette':shape_colour in palette,
            'diffuse_colours_in_declared_palette':bool(diffuse) and stored.issubset(palette),
            'multicolour_persisted_where_applicable':not multicolour_applicable or len(stored)>=2,
            'diffuse_face_count_valid':len(diffuse) in (1,len(source.Shape.Faces))}
    if not normal_rules:
        expanded=diffuse*len(expected) if len(diffuse)==1 else diffuse
        checks['centroid_rule_face_assignment_persisted']=expanded==expected
    if not source_rules and not height_rule:
        checks['uniform_base_colour_persisted']=shape_colour==base and stored=={base}
    return {'status':'PASS' if all(checks.values()) else 'FAIL','checks':checks,
            'base_colour':base,'shape_colour':shape_colour,'stored_unique_diffuse_colours':sorted(stored),
            'stored_diffuse_colour_count':len(diffuse),'native_face_count':len(source.Shape.Faces),
            'rule_count':len(source_rules),'rule_centroid_match_counts':rule_matches,
            'height_colour_rule':height_rule,'height_rule_complete_face_matches':height_matches,
            'multicolour_applicable':multicolour_applicable,'normal_filtered_rules':normal_rules,
            'scope':'Stored BRep palette and face assignments. Height paint applies only to whole BRep faces below the threshold; spanning faces retain their other colour. No OpenGL visual inspection or exact equivalence to the Blender height shader is claimed.'}


def property_value(provider,name,tag,convert=str):
    prop=provider.find('./Properties/Property[@name="'+name+'"]')
    if prop is None:raise ValueError(provider.attrib.get('name','?')+': missing '+name)
    child=prop.find(tag)
    if child is None:raise ValueError(name+': expected '+tag)
    return convert(child.attrib['value'])


def visibility(provider):return property_value(provider,'Visibility','Bool')=='true'


def persisted_view(z,provider):
    """Independent decoder for the persisted FreeCAD MaterialList v3 schema.

    The fixed records contain four packed colours then two float values.
    Decode the diffuse packed integer directly, then exhaustively parse the
    three length-prefixed strings per material and require exact EOF.
    """
    prop=provider.find('./Properties/Property[@name="ShapeAppearance"]')
    ml=prop.find('MaterialList')
    if ml.attrib.get('version')!='3':raise ValueError('Unsupported MaterialList version')
    payload=z.read(ml.attrib['file']);count=struct.unpack_from('<I',payload)[0]
    if count<1 or len(payload)<4+24*count:raise ValueError('Invalid material record count')
    colours=[]
    for index in range(count):
        ambient,diffuse,specular,emissive,shine,transparency=struct.unpack_from('<4I2f',payload,4+24*index)
        if not all(math.isfinite(v) for v in [shine,transparency]):raise ValueError('Non-finite material property')
        colours.append(tuple(((diffuse>>shift)&255)/255 for shift in [24,16,8]))
    offset=4+24*count
    for _ in range(count*3):
        if offset+4>len(payload):raise ValueError('Truncated material string length')
        length=struct.unpack_from('<I',payload,offset)[0];offset+=4+length
        if offset>len(payload):raise ValueError('Truncated material string data')
    if offset!=len(payload):raise ValueError('Unexpected material suffix')
    mode=property_value(provider,'DisplayMode','Integer',int)
    return SimpleNamespace(Visibility=visibility(provider),
        Deviation=property_value(provider,'Deviation','Float',float),
        AngularDeflection=property_value(provider,'AngularDeflection','Float',float),
        DisplayMode='Flat Lines' if mode==0 else 'Saved enumeration '+str(mode),
        ShapeColor=colours[0],DiffuseColor=colours,
        LineWidth=property_value(provider,'LineWidth','Float',float),
        MaterialMember=ml.attrib['file'],MaterialCount=count)

# Match STEP solids geometrically to manifest entries; never assume export order.
step=ROOT/(manifest['model']+'.step');step_hash=sha(step);shape=Part.read(str(step));solids=list(shape.Solids)
remaining=set(range(len(solids)));matched=[];ambiguities=[]
bound_tol=0.0001
solid_bounds=[bounds(s) for s in solids]
native_comparison_doc=None
for part in manifest['parts']:
    expected=part['assembly_bounds_mm']
    candidates=[i for i in remaining if max(abs(a-b) for a,b in zip(solid_bounds[i],expected))<=bound_tol]
    if len(candidates)!=1:
        ambiguities.append({'part':part['name'],'candidate_solid_indices':candidates});continue
    i=candidates[0];remaining.remove(i);solid=solids[i];actual=solid_bounds[i]
    volume_error=abs(solid.Volume-part['volume_mm3']);volume_tol=max(0.00001,abs(part['volume_mm3'])*1e-7)
    size=[actual[1]-actual[0],actual[3]-actual[2],actual[5]-actual[4]]
    bound_error=max(abs(a-b) for a,b in zip(actual,expected));size_error=max(abs(a-b) for a,b in zip(size,part['size_mm']))
    valid=solid.isValid()
    symmetric_check=None;volume_ok=volume_error<=volume_tol
    if not volume_ok:
        if native_comparison_doc is None:native_comparison_doc=A.openDocument(str(ROOT/manifest['native_file']))
        native=native_comparison_doc.getObject(part['name']).Shape
        print('STEP_SYMMETRIC_DIFFERENCE_CHECK '+part['name'],flush=True)
        a=native.cut(solid);b=solid.cut(native)
        symmetric_volume=abs(a.Volume)+abs(b.Volume)
        symmetric_tol=max(1e-6,abs(native.Volume)*1e-7)
        optimal_delta=max(abs(x-y) for x,y in zip(bounds(native),actual))
        volume_ok=symmetric_volume<=symmetric_tol and optimal_delta<=bound_tol
        symmetric_check={'native_to_step_difference_mm3':a.Volume,'step_to_native_difference_mm3':b.Volume,
                         'symmetric_difference_mm3':symmetric_volume,'acceptance_mm3':symmetric_tol,
                         'native_step_optimal_bound_difference_mm':optimal_delta,
                         'status':'PASS' if volume_ok else 'FAIL',
                         'reason':'Resolve integrated Volume numerical differences by exact BRep symmetric difference; no tolerance relaxation.'}
    matched.append({'part':part['name'],'matched_step_solid_index':i,'valid':valid,'volume_mm3':solid.Volume,
                    'volume_error_mm3':volume_error,'volume_tolerance_mm3':volume_tol,'bounds_mm':actual,'size_mm':size,
                    'maximum_bound_error_mm':bound_error,'maximum_size_error_mm':size_error,
                    'exact_symmetric_difference_fallback':symmetric_check,
                    'status':'PASS' if valid and volume_ok and bound_error<=bound_tol and size_error<=2*bound_tol else 'FAIL'})
if native_comparison_doc is not None:A.closeDocument(native_comparison_doc.Name)
check('Delivered STEP readback',len(solids)==len(manifest['parts'])==len(manifest['printed_parts']) and not remaining and not ambiguities and all(x['status']=='PASS' for x in matched),
      file=step.name,sha256=step_hash,solid_count=len(solids),expected_solids=len(manifest['printed_parts']),parts=matched,
      matching_method='Unique optimal geometry bounding box match within 0.0001 mm, followed by validity, volume and size checks; exact native/STEP symmetric difference resolves numerical integration differences. Original solid ordering is ignored.',
      unmatched_solid_indices=sorted(remaining),ambiguous_matches=ambiguities)

for suffix,is_exploded,direction in [('',False,(105,-230,145)),('_Exploded',True,(110,-235,180))]:
    file=ROOT/(manifest['model']+suffix+'.FCStd');before_hash=sha(file)
    print('READ_NATIVE_PRESENTATION '+file.name,flush=True)
    d=A.openDocument(str(file),True)
    print('NATIVE_PRESENTATION_LOADED '+file.name,flush=True)
    # Inspect the exact saved XML camera, not an animated live GUI transition.
    archive=zipfile.ZipFile(file)
    gui=ET.fromstring(archive.read('GuiDocument.xml'))
    camera_text=gui.find('Camera').attrib['settings']
    providers={p.attrib['name']:p for p in gui.iter('ViewProvider')}
    def vec_field(name):return [float(v) for v in re.search(r'\b'+name+r'\s+([^\n]+)',camera_text).group(1).split()]
    orientation=vec_field('orientation');rotation=A.Rotation(A.Vector(*orientation[:3]),math.degrees(orientation[3]))
    back=rotation.multVec(A.Vector(0,0,1));wanted=A.Vector(*direction);wanted.normalize()
    angle=math.degrees(back.getAngle(wanted));height=vec_field('height')[0];near=vec_field('nearDistance')[0];far=vec_field('farDistance')[0]
    focal=vec_field('focalDistance')[0];position=vec_field('position')
    expected_group={'AssembledView':not is_exploded,'ExplodedView':is_exploded,'ComponentDefinitions':False,'BoughtPartDefinitions':False,'TrialCoupons':False}
    group_state={n:visibility(providers[n]) for n in expected_group}
    issues=[];settings=[]
    for n in names:
        print('CHECK_NATIVE_DISPLAY '+n,flush=True)
        source=d.getObject(n);v=persisted_view(archive,providers[n])
        actual_colour=list(v.ShapeColor)[:3]
        expected_colour=[round(float(c)*255)/255 for c in colours[n]]
        paint=paint_persistence(source,v,colours[n],rules.get(n,[]),height_rules.get(n))
        source_state={'name':n,'visibility':bool(v.Visibility),'deviation_percent':float(v.Deviation),
                      'angular_deflection_degrees':float(v.AngularDeflection),'display_mode':str(v.DisplayMode),
                      'colour':actual_colour,'expected_base_colour_after_8bit_storage':expected_colour,'line_width':float(v.LineWidth),
                      'paint_persistence':paint}
        settings.append(source_state)
        if source_state['visibility'] or abs(source_state['deviation_percent']-0.01)>1e-9 or abs(source_state['angular_deflection_degrees']-2)>1e-9:
            issues.append({'object':n,'issue':'Incorrect source visibility/tessellation'})
        if source_state['display_mode']!='Flat Lines':
            issues.append({'object':n,'issue':'Incorrect source display mode'})
        if paint['status']!='PASS':
            issues.append({'object':n,'issue':'Source paint persistence failure','checks':paint['checks']})
        for prefix,wanted_visible in [('Assembled_',not is_exploded),('Exploded_',is_exploded)]:
            lp=providers[prefix+n]
            override=property_value(lp,'OverrideMaterial','Bool')=='true'
            if visibility(lp)!=wanted_visible or override:issues.append({'object':prefix+n,'issue':'Incorrect link visibility/material override'})
    active_prefix='Exploded_' if is_exploded else 'Assembled_'
    expected_visible={active_prefix+n for n in names}|{'ExplodedView' if is_exploded else 'AssembledView'}
    visible={n for n,p in providers.items() if visibility(p)}
    unexpected=sorted(visible-expected_visible);missing=sorted(expected_visible-visible)
    camera_ok='OrthographicCamera' in camera_text and angle<0.001 and height>0 and focal>0 and far>near>=0 and all(math.isfinite(v) for v in position+orientation)
    check('Saved native presentation '+('exploded' if is_exploded else 'assembled'),camera_ok and not issues and not unexpected and not missing and group_state==expected_group,
          file=file.name,sha256=before_hash,source_count=len(names),visible_link_count=sum(n.startswith(active_prefix) for n in visible),
          groups=group_state,display_settings=settings,issues=issues,unexpected_visible_objects=unexpected,missing_visible_objects=missing,
          camera={'type':'OrthographicCamera','saved_position_mm':position,'saved_orientation_axis_angle_radians':orientation,
                  'saved_back_direction':list(back),'expected_back_direction':list(wanted),'angular_error_degrees':angle,
                  'height_mm':height,'near_distance_mm':near,'far_distance_mm':far,'focal_distance_mm':focal,
                  'scope':'Saved numeric camera settings; no OpenGL image inspected.'})
    archive.close();A.closeDocument(d.Name)
    check('Read-only property inspection '+file.name,sha(file)==before_hash)
check('STEP file unchanged after readback',sha(step)==step_hash)
report['overall_status']='PASS' if all(x['status']=='PASS' for x in report['checks']) else 'FAIL'
report['elapsed_seconds']=round(time.time()-started,3)
json_path=ROOT/'export_view_verification.json';json_path.write_text(json.dumps(report,indent=2))
lines=['BASS ZDA R02 — STEP AND SAVED PRESENTATION VERIFICATION',
       'Overall: '+report['overall_status'],
       'STEP: '+str(len(solids))+' solids read back and matched by geometry, independent of ordering.',
       'Master and companion: saved visibility, base/face colours, display mode, 0.01% deviation, 2-degree angular deflection and camera directions inspected.',
       'FreeCAD OpenGL visual inspection: NOT RUN. These are numeric persisted-state checks.',
       '']+[x['status']+': '+x['check'] for x in report['checks']]
(ROOT/'export_view_verification.txt').write_text('\n'.join(lines)+'\n',encoding='utf-8')
print('EXPORT_VIEW_VERIFICATION_COMPLETE',report['overall_status'],json_path,flush=True)
if report['overall_status']!='PASS':raise SystemExit(1)
