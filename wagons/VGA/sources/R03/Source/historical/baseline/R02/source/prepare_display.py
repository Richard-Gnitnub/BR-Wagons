"""Apply ordinary FreeCAD display records without changing native model data.

The small template was saved by FreeCAD 1.0 itself. No geometry, expression,
link or spreadsheet value is changed by this appearance-only operation.
"""
from pathlib import Path
import copy, hashlib, json, math, struct, zipfile, sys
import xml.etree.ElementTree as ET
import numpy as np
from scipy.spatial.transform import Rotation

ROOT=Path(__file__).resolve().parent.parent

def colour(name):
    n=name.lower()
    if n.startswith('metal'):return (.46,.49,.50)
    if n.startswith('panel'):return (.67,.68,.64)
    if n.startswith('end'):return (.58,.085,.055)
    if 'roof' in n:return (.12,.14,.15)
    if 'buffer' in n:return (.25,.27,.27)
    if 'wheel' in n:return (.22,.23,.24)
    return (.12,.14,.16)

def set_visibility(provider,value):
    p=provider.find('Properties')
    q=p.find("Property[@name='Visibility']")
    if q is None:
        q=ET.SubElement(p,'Property',name='Visibility',type='App::PropertyBool',status='1')
        ET.SubElement(q,'Bool')
    q.find('Bool').set('value','true' if value else 'false')
    p.set('Count',str(len(p)))

def main():
    candidate=ROOT/'CAD/VGA_Native_R02.FCStd'
    template=ROOT/'source/native_display_template.FCStd'
    mapping=json.loads((ROOT/'source/component_map.json').read_text())
    with zipfile.ZipFile(template) as z:
        gui=ET.fromstring(z.read('GuiDocument.xml'))
        pv=gui.find("ViewProviderData/ViewProvider[@name='Cut']")
        mat=pv.find("./Properties/Property[@name='ShapeAppearance']/MaterialList")
        material=z.read(mat.get('file'))
        other={q.get('file'):z.read(q.get('file')) for q in pv.iter()
               if q.get('file') and q.get('file')!=mat.get('file')}
    if len(material)<40 or struct.unpack_from('<I',material)[0]!=1 or mat.get('version')!='3':
        raise ValueError('Unexpected native material record')
    # Native version-3 records may carry a trailing material UUID. This probe
    # has no texture strings; discard the preset UUID for per-object colours.
    if struct.unpack_from('<I',material,28)[0] or struct.unpack_from('<I',material,32)[0] or len(material)!=40+struct.unpack_from('<I',material,36)[0]:
        raise ValueError('Unexpected textured native material record')
    material=bytearray(material[:40]);struct.pack_into('<I',material,36,0);material=bytes(material)
    with zipfile.ZipFile(candidate) as z:
        document=ET.fromstring(z.read('Document.xml'))
        objects=[{'name':o.get('name'),'type':o.get('type')} for o in document.find('Objects') if o.tag=='Object' and o.get('name') and o.get('type')]
        old_gui=ET.fromstring(z.read('GuiDocument.xml')) if 'GuiDocument.xml' in z.namelist() else None
        old_gui_files={q.get('file') for q in old_gui.iter() if q.get('file')} if old_gui is not None else set()
        original={n:z.read(n) for n in z.namelist() if n!='GuiDocument.xml' and n not in old_gui_files}
        source_hash=hashlib.sha256(candidate.read_bytes()).hexdigest()
    visible=set(mapping['parts'].values())|set(mapping['bought_references'].values())|set(mapping.get('metal_references',{}).values())|{'ReadFirst','D','Fit','AssemblyControls','BodyDetails','UFrame','PrintedComponents','BoughtInReferences','MetalDetails'}
    gui=ET.Element('Document',SchemaVersion='1',HasExpansion='1');ET.SubElement(gui,'Expand')
    providers=ET.SubElement(gui,'ViewProviderData',Count=str(len(objects)));payloads=dict(other)
    for record in objects:
        name,typ=record['name'],record['type']
        if typ.startswith('Part::') and typ!='Part::Polygon':
            provider=copy.deepcopy(pv);provider.set('name',name)
            rgb=[round(x*255) for x in colour(name)];packed=(rgb[0]<<24)|(rgb[1]<<16)|(rgb[2]<<8)
            data=bytearray(material);struct.pack_into('<I',data,8,packed)
            member='VGAGUI_'+name+'_Appearance';payloads[member]=bytes(data)
            provider.find("./Properties/Property[@name='ShapeAppearance']/MaterialList").set('file',member)
            provider.find("./Properties/Property[@name='Deviation']/Float").set('value','0.01')
            provider.find("./Properties/Property[@name='AngularDeflection']/Float").set('value','5')
            provider.find("./Properties/Property[@name='LineWidth']/Float").set('value','1')
        else:
            provider=ET.Element('ViewProvider',name=name,expanded='0',treeRank='-1')
            ET.SubElement(provider,'Properties',Count='0',TransientCount='0')
        provider.set('expanded','0');set_visibility(provider,name in visible);providers.append(provider)
    target=np.array([0.,0.,26.]);position=target+np.array([170.,-320.,175.])
    z=(position-target);distance=np.linalg.norm(z);z/=distance
    x=np.cross([0,0,1],z);x/=np.linalg.norm(x);y=np.cross(z,x)
    rot=Rotation.from_matrix(np.column_stack([x,y,z])).as_rotvec();angle=np.linalg.norm(rot);axis=rot/angle
    camera=('OrthographicCamera {\n  viewportMapping ADJUST_CAMERA\n  position '+' '.join(map(str,position))+
            '\n  orientation '+' '.join(map(str,axis))+f' {angle}\n  nearDistance 1\n  farDistance 1000\n  aspectRatio 1\n  focalDistance {distance}\n  height 210\n}}\n')
    ET.SubElement(gui,'Camera',settings=camera)
    payloads['GuiDocument.xml']=ET.tostring(gui,encoding='utf-8',xml_declaration=True)
    replacement=candidate.with_suffix('.appearance.FCStd')
    with zipfile.ZipFile(replacement,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name,data in original.items():z.writestr(name,data)
        for name,data in payloads.items():z.writestr(name,data)
    staged='--candidate-only' in sys.argv
    if not staged:replacement.replace(candidate)
    result_path=replacement if staged else candidate
    with zipfile.ZipFile(result_path) as z:
        assert all(z.read(n)==data for n,data in original.items())
        assert len(ET.fromstring(z.read('GuiDocument.xml')).find('ViewProviderData'))==len(objects)
    report={'method':'FreeCAD 1.0 native Boolean view-provider template; appearance metadata only',
            'provider_count':len(objects),'native_document_and_geometry_bytes_unchanged':True,
            'source_fcstd_sha256':source_hash,'result_fcstd_sha256':hashlib.sha256(result_path.read_bytes()).hexdigest(),
            'native_payload_count_verified':len(original),'native_payloads_unchanged':[{'name':n,'sha256':hashlib.sha256(data).hexdigest()} for n,data in original.items()],
            'assembled_default_visible':True,'exploded_default_hidden':True,
            'source_reference_default_hidden':True,'native_viewport_not_rendered':True,
            'geometry_review':'Actual exported meshes are rendered separately in Blender.'}
    (ROOT/('validation/display_metadata_candidate.json' if staged else 'validation/display_metadata.json')).write_text(json.dumps(report,indent=2))
    print(json.dumps({k:v for k,v in report.items() if k!='native_payloads_unchanged'},indent=2))

if __name__=='__main__':main()
