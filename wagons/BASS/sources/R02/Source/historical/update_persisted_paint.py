#!/usr/bin/env python3
"""Update existing FreeCAD v3 face-material RGB bytes without opening a GL view.

This bounded presentation-only update requires an already valid saved native
assembly and its exploded companion. It preserves Document.xml, BRep members,
GuiDocument.xml, cameras and visibility. Existing per-face materials change only
their diffuse RGB bytes. If a uniform material needs different face colours,
its complete record and string fields are cloned per face before changing RGB.
It first proves the colour record mapping against the native faces and the
declared pre-height paint rules.
Run with /usr/bin/python3; no custom proxy is installed or required by the model.
"""
import copy,hashlib,json,os,struct,sys,zipfile
from pathlib import Path
import xml.etree.ElementTree as ET
for p in ['/usr/lib/freecad/lib','/usr/lib/freecad/Mod']:
    if p not in sys.path:sys.path.append(p)
import FreeCAD as App

ROOT=Path(__file__).resolve().parent
sha=lambda b:hashlib.sha256(b).hexdigest()


def inside(v,pair):
    return (pair[0] is None or v>=pair[0]-1e-7) and (pair[1] is None or v<=pair[1]+1e-7)


def match(face,rule):
    c=face.CenterOfMass
    if rule.get('normal_bounds'):
        raise ValueError('Native normal-filtered paint needs a separately established face rule.')
    for key,absolute in [('centroid_bounds_mm',False),('centroid_abs_bounds_mm',True)]:
        for axis,pair in rule.get(key,{}).items():
            value=getattr(c,axis)
            if not inside(abs(value) if absolute else value,pair):return False
    radial=rule.get('radial_mm')
    if radial:
        distance=sum((getattr(c,a)-v)**2 for a,v in zip(radial['axes'],radial['centre']))**.5
        if not inside(distance,radial['radius']):return False
    return True


def rgb8(c):return tuple(round(float(v)*255) for v in c[:3])


def run():
    manifest=json.loads((ROOT/'build_manifest.json').read_text())
    raw=json.loads((ROOT/'render_scene.json').read_text());scene=raw['objects'] if isinstance(raw,dict) else raw
    specs={x['name']:x for x in scene}
    report={'method':'Native headless face inspection; bounded diffuse RGB update in existing FreeCAD MaterialList v3 entries; every other ZIP member preserved bytewise.',
            'freecad_version':App.Version(),'files':[],
            'limitations':['FreeCAD OpenGL visual inspection NOT RUN.','Whole BRep faces below floor are dark; spanning faces keep their other colour, as documented.']}
    for suffix in ['', '_Exploded']:
        path=ROOT/(manifest['model']+suffix+'.FCStd');before=path.read_bytes()
        d=App.openDocument(str(path),True);updates={};part_records=[]
        print('HEADLESS_PAINT_READ',path.name,flush=True)
        with zipfile.ZipFile(path) as z:
            gui=ET.fromstring(z.read('GuiDocument.xml'))
            providers={v.attrib['name']:v for v in gui.iter('ViewProvider')}
            for name in manifest['printed_parts']+manifest['reference_parts']:
                spec=specs[name];rules=spec.get('face_color_rules',[]);hr=spec.get('height_color_rule')
                if not rules and not hr:continue
                faces=d.getObject(name).Shape.Faces
                prop=next(p for p in providers[name].iter('Property') if p.attrib.get('name')=='ShapeAppearance')
                field=prop.find('MaterialList')
                if field is None or field.attrib.get('version')!='3':raise ValueError(name+': unsupported material storage version')
                member=field.attrib['file'];data=z.read(member);n=struct.unpack_from('<I',data,0)[0]
                if n not in (1,len(faces)):raise ValueError(name+': existing material count is neither uniform nor per-face')
                if len(data)<4+24*n:raise ValueError(name+': truncated fixed material records')
                decoded=[tuple(data[4+24*i+j] for j in [7,6,5]) for i in range(n)]
                if n==1:decoded=decoded*len(faces)
                old=[];new=[];height_faces=[]
                for i,face in enumerate(faces):
                    colour=rgb8(spec['color'])
                    for rule in rules:
                        if match(face,rule):colour=rgb8(rule['color'])
                    old.append(colour)
                    if hr and face.BoundBox.ZMax<=hr['below_z_mm']+1e-7:
                        colour=rgb8(hr['color']);height_faces.append(i)
                    new.append(colour)
                old_matches=decoded==old;already_new=decoded==new
                if not old_matches and not already_new:
                    bad=[i for i,(a,b,c) in enumerate(zip(decoded,old,new)) if a!=b and a!=c]
                    raise ValueError(name+': stored colours do not prove the expected v3 diffuse mapping; indices '+str(bad[:20]))
                changed=[i for i,(a,b) in enumerate(zip(decoded,new)) if a!=b]
                expanded_uniform=bool(changed) and n==1 and len(faces)>1
                if expanded_uniform:
                    # Version 3 has a count, N fixed 24-byte records, then
                    # N triples of length-prefixed strings (image, path, UUID).
                    # Prove the single-template suffix before cloning it.
                    offset=28
                    for _ in range(3):
                        length=struct.unpack_from('<I',data,offset)[0];offset+=4+length
                    if offset!=len(data):raise ValueError(name+': unsupported uniform material suffix')
                    candidate=bytearray(struct.pack('<I',len(faces))+data[4:28]*len(faces)+data[28:]*len(faces))
                else:candidate=bytearray(data)
                if changed:
                    for i,colour in enumerate(new):
                        for offset,value in zip([7,6,5],colour):candidate[4+24*i+offset]=value
                if not expanded_uniform:
                    permitted={4+24*i+j for i in changed for j in [7,6,5]}
                    actual_changes={i for i,(a,b) in enumerate(zip(data,candidate)) if a!=b}
                    if not actual_changes.issubset(permitted):raise RuntimeError('Unexpected material bytes changed')
                if changed:updates[member]=bytes(candidate)
                part_records.append({'part':name,'material_member':member,'face_count':len(faces),
                    'pre_height_mapping_proved':old_matches,'already_final_colours':already_new,
                    'changed_face_indices':changed,'height_selected_face_indices':height_faces,
                    'old_palette_rgb8':sorted(set(decoded)),'new_palette_rgb8':sorted(set(new)),
                    'old_material_count':n,'uniform_template_expanded_to_faces':expanded_uniform,
                    'only_diffuse_rgb_changed_or_uniform_template_repeated':True,
                    'old_material_sha256':sha(data),'new_material_sha256':sha(candidate)})
            temp=path.with_name(path.stem+'_paint_pending.FCStd')
            with zipfile.ZipFile(temp,'w') as out:
                for info in z.infolist():out.writestr(copy.copy(info),updates.get(info.filename,z.read(info.filename)))
            with zipfile.ZipFile(temp) as check:
                if check.testzip() is not None:raise RuntimeError('ZIP CRC verification failed')
                changed_members=[name for name in z.namelist() if z.read(name)!=check.read(name)]
                if set(changed_members)!=set(updates):raise RuntimeError('Unexpected ZIP member changes')
                for member,data in updates.items():
                    if check.read(member)!=data:raise RuntimeError('Colour payload readback mismatch')
        App.closeDocument(d.Name)
        os.replace(temp,path)
        report['files'].append({'file':path.name,'before_sha256':sha(before),'after_sha256':sha(path.read_bytes()),
             'changed_members':changed_members,'all_other_members_byte_identical':True,'parts':part_records})
        print('PAINT_PUBLISHED',path.name,'changed_members',len(changed_members),flush=True)
    report['status']='PASS'
    (ROOT/'native_paint_update.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PERSISTED_PAINT_COMPLETE',flush=True)


if __name__=='__main__':run()
