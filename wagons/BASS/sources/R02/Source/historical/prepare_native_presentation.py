#!/usr/bin/env python3
"""Save R02 native presentation using validated FreeCAD 1.0 GUI templates.

No OpenGL renderer runs. The saved R01 view-provider schema supplies matching
native object/type templates. R02 faces determine entirely new material lists;
no stale R01 face-index array is reused. Geometry and construction data stay
byte-identical. Only GUI entries and explicit display Visibility flags differ.
An independent decoder/reopen verifier must run after this script.
"""
import copy,hashlib,json,re,struct,sys,zipfile
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parent
for p in ('/usr/lib/freecad/lib','/usr/lib/freecad/Mod'):
    if p not in sys.path:sys.path.append(p)
import FreeCAD as App

sha=lambda b:hashlib.sha256(b).hexdigest()


def materials(data):
    count=struct.unpack_from('<I',data)[0]
    if count<1 or len(data)<4+24*count:raise ValueError('Invalid material list')
    records=[data[4+24*i:4+24*(i+1)] for i in range(count)]
    suffixes=[];offset=4+24*count
    for i in range(count):
        start=offset
        for j in range(3):
            length=struct.unpack_from('<I',data,offset)[0];offset+=4+length
            if offset>len(data):raise ValueError('Truncated material strings')
        suffixes.append(data[start:offset])
    if offset!=len(data):raise ValueError('Unexpected material suffix')
    return records,suffixes


def inside(value,pair):
    return (pair[0] is None or value>=pair[0]-1e-7) and (pair[1] is None or value<=pair[1]+1e-7)


def matched(face,rule):
    if rule.get('normal_bounds'):raise ValueError('BRep normal-colour matching not established')
    c=face.CenterOfMass
    for key,absolute in [('centroid_bounds_mm',False),('centroid_abs_bounds_mm',True)]:
        for axis,pair in rule.get(key,{}).items():
            v=getattr(c,axis)
            if not inside(abs(v) if absolute else v,pair):return False
    radial=rule.get('radial_mm')
    if radial:
        v=sum((getattr(c,a)-t)**2 for a,t in zip(radial['axes'],radial['centre']))**.5
        if not inside(v,radial['radius']):return False
    return True


def colours(obj,spec):
    base=tuple(round(float(c)*255) for c in spec['color'])
    rules=spec.get('face_color_rules',[]);hr=spec.get('height_color_rule')
    if not rules and not hr:return [base]
    result=[]
    for face in obj.Shape.Faces:
        colour=base
        for rule in rules:
            if matched(face,rule):colour=tuple(round(float(c)*255) for c in rule['color'])
        if hr and face.BoundBox.ZMax<=hr['below_z_mm']+1e-7:
            colour=tuple(round(float(c)*255) for c in hr['color'])
        result.append(colour)
    return result


def change_property(provider,name,tag,value,required=False):
    prop=provider.find('./Properties/Property[@name="'+name+'"]')
    if prop is None:
        if required:raise ValueError(provider.attrib['name']+': missing '+name)
        return
    child=prop.find(tag)
    if child is None:raise ValueError(name+': wrong saved property type')
    child.set('value',str(value))


def native_visibility(raw,visible,names):
    found=[];changed=[]
    blocks=re.compile(rb'(<Object\s+name="([^\"]+)"[^>]*>)(.*?)(</Object>)',re.S)
    flag=re.compile(rb'(<Property\b[^>]*\bname="Visibility"[^>]*>\s*<Bool\b[^>]*\bvalue=")(true|false)("[^>]*/>\s*</Property>)')
    def block(m):
        name=m.group(2).decode();found.append(name);wanted=b'true' if name in visible else b'false'
        count=0
        def replace(n):
            nonlocal count
            count+=1
            if n.group(2)!=wanted:changed.append(name)
            return n.group(1)+wanted+n.group(3)
        body=flag.sub(replace,m.group(3))
        if count!=1:raise ValueError(name+': expected one native Visibility flag, found '+str(count))
        return m.group(1)+body+m.group(4)
    result=blocks.sub(block,raw)
    if set(found)!=set(names) or len(found)!=len(names):raise ValueError('Native visibility object coverage differs')
    return result,changed


def run():
    mf=json.loads((ROOT/'build_manifest.json').read_text())
    raw=json.loads((ROOT/'render_scene.json').read_text());specs={x['name']:x for x in (raw['objects'] if isinstance(raw,dict) else raw)}
    master=ROOT/mf['native_file'];source_bytes=master.read_bytes()
    template_path=ROOT/'source/Bass_ZDA_R01_Baseline.FCStd'
    cameras=json.loads((ROOT/'source/r01_saved_cameras.json').read_text())
    print('PRESENTATION_OPEN_NATIVE',master.name,flush=True)
    doc=App.openDocument(str(master),True)
    names=[o.Name for o in doc.Objects];objects={o.Name:o for o in doc.Objects}
    final_names=mf['printed_parts']+mf['reference_parts']
    expected_colours={n:colours(objects[n],specs[n]) for n in final_names}
    print('PRESENTATION_NATIVE_FACES_READY',len(final_names),flush=True)
    with zipfile.ZipFile(template_path) as template:
        td=ET.fromstring(template.read('Document.xml'));tg=ET.fromstring(template.read('GuiDocument.xml'))
        types={x.attrib['name']:x.attrib['type'] for x in td.find('Objects') if 'name' in x.attrib}
        providers={x.attrib['name']:x for x in tg.iter('ViewProvider')}
        by_type={}
        for n,t in types.items():
            if n in providers:by_type.setdefault(t,providers[n])
        base_providers=[];payloads={};mapping=[];material_records=[]
        for index,obj in enumerate(doc.Objects):
            name=obj.Name
            same=providers.get(name) if types.get(name)==obj.TypeId else None
            template_provider=same if same is not None else by_type.get(obj.TypeId)
            # Both new native types use the ordinary Part shape display schema.
            # Ellipse has the primitive attach extension; Extrusion uses the
            # generic shape provider. No construction or proxy data comes here.
            compatible={'Part::Ellipse':'Part::Box','Part::Extrusion':'Part::Cut'}
            compatible_type=None
            if template_provider is None and obj.TypeId in compatible:
                compatible_type=compatible[obj.TypeId]
                template_provider=by_type[compatible_type]
            if template_provider is None:raise ValueError('No proved native GUI template for '+obj.TypeId+' '+name)
            provider=copy.deepcopy(template_provider);provider.set('name',name)
            provider.set('expanded','0');provider.set('treeRank','-1')
            change_property(provider,'Visibility','Bool','false',True)
            change_property(provider,'Deviation','Float','0.0100000000000000')
            change_property(provider,'AngularDeflection','Float','2.0000000000000000')
            if name in specs:
                change_property(provider,'DisplayMode','Integer','0',True)
                change_property(provider,'LineWidth','Float','0.7500000000000000')
                change_property(provider,'LineColor','PropertyColor',str((31<<24)|(36<<16)|(38<<8)))
            if obj.TypeId=='App::Link':change_property(provider,'OverrideMaterial','Bool','false',True)
            payload_index=0
            for child in provider.iter():
                old_file=child.attrib.get('file')
                if not old_file:continue
                new_file='R02Gui_'+str(index)+'_'+str(payload_index)+'_'+child.tag;payload_index+=1
                if new_file in payloads:raise ValueError('GUI payload-name collision')
                data=template.read(old_file)
                if child.tag=='MaterialList':
                    if child.attrib.get('version')!='3':raise ValueError('Unsupported native material version')
                    records,suffixes=materials(data)
                    rgb=expected_colours.get(name)
                    if rgb is None:
                        data=struct.pack('<I',1)+records[0]+suffixes[0]
                    else:
                        fixed=[]
                        for colour in rgb:
                            rec=bytearray(records[0])
                            for offset,value in zip([7,6,5],colour):rec[offset]=value
                            fixed.append(bytes(rec))
                        data=struct.pack('<I',len(rgb))+b''.join(fixed)+suffixes[0]*len(rgb)
                        parsed,strings=materials(data)
                        if [tuple(r[k] for k in [7,6,5]) for r in parsed]!=rgb:raise ValueError('Colour readback mismatch')
                        material_records.append({'name':name,'native_face_count':len(obj.Shape.Faces),'material_count':len(rgb),
                                                 'palette_rgb8':sorted(set(rgb)),'payload':new_file,'sha256':sha(data)})
                payloads[new_file]=data;child.set('file',new_file)
            base_providers.append(provider)
            mapping.append({'name':name,'type':obj.TypeId,'template':template_provider.attrib['name'],
                            'same_name_and_type':same is not None,'compatible_common_part_view_schema':compatible_type})
    App.closeDocument(doc.Name)
    report={'model':mf['model'],'method':'FreeCAD 1.0 saved native GUI/type templates plus current R02 BRep face colours; native geometry payloads unchanged.',
            'template':str(template_path.relative_to(ROOT)),'template_sha256':sha(template_path.read_bytes()),
            'before_master_sha256':sha(source_bytes),'provider_mapping':mapping,'materials':material_records,'files':[],
            'limitations':['FreeCAD OpenGL visual inspection NOT RUN.','Native height paint covers only complete BRep faces below floor; renderer shader clips at exact height.']}
    before_copy=ROOT/'source'/('Bass_ZDA_R02_Before_Presentation.FCStd')
    if before_copy.exists() and before_copy.read_bytes()!=source_bytes:
        old_copy=before_copy.read_bytes()
        archive=before_copy.with_name(before_copy.stem+'_'+sha(old_copy)[:16]+'.FCStd')
        if archive.exists() and archive.read_bytes()!=old_copy:raise RuntimeError('Pre-presentation archive name collision')
        if not archive.exists():archive.write_bytes(old_copy)
        report['previous_pre_presentation_copy_archived_as']=str(archive.relative_to(ROOT))
    before_copy.write_bytes(source_bytes)
    report['pre_presentation_copy']=str(before_copy.relative_to(ROOT))
    with zipfile.ZipFile(master) as source:
        source_data={n:source.read(n) for n in source.namelist()}
        native_members={n:b for n,b in source_data.items() if n!='GuiDocument.xml' and not n.startswith(('ShapeAppearance','LineColorArray','PointColorArray','R02Gui_'))}
        for suffix,key,prefix,group in [('', 'assembled','Assembled_','AssembledView'),('_Exploded','exploded','Exploded_','ExplodedView')]:
            visible={prefix+n for n in final_names}|{group}
            gui=ET.Element('Document',{'SchemaVersion':'1','HasExpansion':'1'});ET.SubElement(gui,'Expand')
            pdata=ET.SubElement(gui,'ViewProviderData',{'Count':str(len(base_providers))})
            for original in base_providers:
                provider=copy.deepcopy(original)
                change_property(provider,'Visibility','Bool','true' if provider.attrib['name'] in visible else 'false',True)
                pdata.append(provider)
            ET.SubElement(gui,'Camera',{'settings':cameras[key]})
            gui_data=b'<?xml version="1.0" encoding="UTF-8"?>\n'+ET.tostring(gui,encoding='utf-8')+b'\n'
            document_data,visibility_changes=native_visibility(source_data['Document.xml'],visible,names)
            out_path=ROOT/(mf['model']+suffix+'.FCStd');temp=out_path.with_name(out_path.stem+'_pending.FCStd')
            with zipfile.ZipFile(temp,'w',compression=zipfile.ZIP_DEFLATED) as out:
                for info in source.infolist():
                    n=info.filename
                    if n not in native_members:continue
                    out.writestr(copy.copy(info),document_data if n=='Document.xml' else source_data[n])
                out.writestr('GuiDocument.xml',gui_data)
                for n,data in payloads.items():out.writestr(n,data)
            with zipfile.ZipFile(temp) as test:
                if test.testzip() is not None:raise ValueError('Native archive CRC failed')
                for n,data in native_members.items():
                    expected=document_data if n=='Document.xml' else data
                    if test.read(n)!=expected:raise ValueError('Unexpected native data mutation: '+n)
                g=ET.fromstring(test.read('GuiDocument.xml'))
                if len(list(g.iter('ViewProvider')))!=len(names):raise ValueError('Saved view-provider coverage mismatch')
                for child in g.iter():
                    if child.attrib.get('file') and child.attrib['file'] not in test.namelist():raise ValueError('Missing GUI material payload')
            temp.replace(out_path)
            report['files'].append({'file':out_path.name,'sha256':sha(out_path.read_bytes()),'native_geometry_and_construction_members_byte_identical':True,
                                    'native_visibility_changes':visibility_changes,'gui_provider_count':len(names),'visible_link_count':len(final_names),
                                    'camera_source':'Preserved accepted R01 '+key+' camera numeric settings'})
            print('PRESENTATION_SAVED',out_path.name,flush=True)
    report['status']='PASS';(ROOT/'native_presentation_update.json').write_text(json.dumps(report,indent=2)+'\n')
    print('NATIVE_PRESENTATION_COMPLETE',flush=True)


if __name__=='__main__':run()
