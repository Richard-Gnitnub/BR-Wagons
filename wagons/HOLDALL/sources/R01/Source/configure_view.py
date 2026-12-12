"""Persist native FreeCAD display metadata without an OpenGL-render claim.

Adapted from the inspected VBA R01 configure_view.py. It sets ordinary native
view properties and the standard camera XML; geometry and driving controls
remain unchanged. Run only after the final native verification save.

QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/configure_view.py MODEL.FCStd
    --evidence records/view_configuration.json
"""
import argparse, os, sys, json, hashlib, zipfile
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path


def arguments():
    p=argparse.ArgumentParser()
    p.add_argument('file',type=Path)
    p.add_argument('--output',type=Path)
    p.add_argument('--evidence',type=Path)
    return p.parse_args()


def archive_shapes(path):
    with zipfile.ZipFile(path) as z:
        return {n:hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist() if n.lower().endswith(('.brp','.brep'))}


def colour_for(ident):
    blue=(.065,.23,.47);silver=(.68,.70,.70);dark=(.095,.105,.12)
    steel=(.38,.40,.42);yellow=(.95,.75,.12);white=(.88,.88,.84)
    if ident.startswith('Hood_'):return silver
    if ident.startswith(('Operating_Wheel_','Yellow_')):return yellow
    if ident.startswith('SideL_Guide_Rail_'):return dark
    if ident.startswith('REF_EndB_Handrail_'):return blue
    if ident=='16_Handbrake_L':return white
    if ident.startswith(('Fixed_End_','End_Step_','Upper_Guide_','10_Frame_','11_Splice_','12_Solebar_')):return blue
    if 'BoughtWheelset' in ident or 'Washer' in ident:return steel
    if 'BoughtBearing' in ident:return (.64,.52,.27)
    if ident=='REF_AirPipe':return (.20,.22,.23)
    if ident.startswith(('Coupon_','91_','92_')):return (.36,.52,.63)
    return dark


def main(args):
    source=args.file.resolve();target=(args.output or args.file).resolve()
    evidence=(args.evidence or target.parent/'records/view_configuration.json').resolve()
    sys.argv=['freecad'];os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
    sys.path.insert(0,'/usr/lib/freecad-python3/lib')
    import FreeCAD as App
    for sub in ('Ext','Mod/Part','Mod/MeshPart','Mod/PartDesign'):
        sys.path.append(str(Path(App.getResourceDir())/sub))
    import FreeCADGui as Gui
    if not App.GuiUp:Gui.showMainWindow()
    Gui.getMainWindow().hide()
    original_hash=hashlib.sha256(source.read_bytes()).hexdigest()
    original_shape_members=archive_shapes(source)
    with zipfile.ZipFile(source) as original_zip:
        original_archive={n:original_zip.read(n) for n in original_zip.namelist()}
    old_gui_files={'GuiDocument.xml','thumbnails/Thumbnail.png'}
    if 'GuiDocument.xml' in original_archive:
        old_xml=ET.fromstring(original_archive['GuiDocument.xml'])
        old_gui_files.update(e.get('file') for e in old_xml.iter() if e.get('file'))
    native_payload={n:data for n,data in original_archive.items() if n not in old_gui_files}
    doc=App.openDocument(str(source))
    print('VIEW_OPENED',doc.Name,len(doc.Objects),flush=True)
    parts={o.Name:o for o in doc.Objects if 'PartID' in o.PropertiesList}
    before={name:(o.Shape.Volume,len(o.Shape.Faces)) for name,o in parts.items()}
    colours={};appearance_providers={}
    for o in doc.Objects:
        vo=getattr(o,'ViewObject',None)
        if vo is None:continue
        vo.Visibility=False
        if 'Deviation' in vo.PropertiesList:vo.Deviation=.01
        if 'AngularDeflection' in vo.PropertiesList:vo.AngularDeflection=5.0
        if 'LineColor' in vo.PropertiesList:vo.LineColor=(.07,.075,.08)
        if 'LineWidth' in vo.PropertiesList:vo.LineWidth=.7
        if 'PointSize' in vo.PropertiesList:vo.PointSize=1.5
        if hasattr(vo,'DisplayMode'):
            try:vo.DisplayMode='Flat Lines'
            except Exception:pass
    for name,o in parts.items():
        colour=colour_for(o.PartID)
        provider=o.getLinkedObject(True) if o.TypeId=='App::Link' else o
        appearance_providers[name]=provider.Name
        provider.ViewObject.ShapeColor=colour
        if o.TypeId=='App::Link':o.ViewObject.OverrideMaterial=False
        face_colours=[colour for _ in o.Shape.Faces]
        if o.PartID=='16_Handbrake_L':
            P=doc.Parameters;wheel_y=-float(P.BodyWidth.Value)/2-.92
            wheel_x=float(P.HandbrakeX.Value);wheel_z=float(P.HandbrakeZ.Value);radius=float(P.HandbrakeDiameter.Value)/2+.1
            face_colours=[]
            for face in o.Shape.Faces:
                c=face.CenterOfMass;radial=((c.x-wheel_x)**2+(c.z-wheel_z)**2)**.5
                face_colours.append((.88,.88,.84) if abs(c.y-wheel_y)<=.17 and radial<=radius else (.065,.23,.47))
        provider.ViewObject.DiffuseColor=face_colours
        colours[name]={'part_id':o.PartID,'base_rgb':colour,'faces':len(face_colours),
                       'face_rgb_counts':dict(Counter(str(tuple(rgb)) for rgb in face_colours))}
        if o.PartID=='16_Handbrake_L':
            colours[name]['rule']='White only for face centroids within0.17mm of the wheel plane and within outside radius+0.10mm inXZ; support faces blue.'
    for o in doc.Objects:
        if o.TypeId=='App::Link' and o.Name.startswith(('Assembled_','Exploded_')):
            o.ViewObject.Visibility=o.Name.startswith('Assembled_')
            if hasattr(o.ViewObject,'OverrideMaterial'):o.ViewObject.OverrideMaterial=False
    for name in ('Construction','ComponentDefinitions','Exploded','Coupons','HardwareReferences'):
        o=doc.getObject(name)
        if o:o.ViewObject.Visibility=False
    for name in ('Assembled','ModelNotes'):
        o=doc.getObject(name)
        if o:o.ViewObject.Visibility=True
    for o in parts.values():o.ViewObject.Visibility=False
    # Numeric isometric orthographic camera; no viewport rendering is attempted.
    direction=App.Vector(1,-1,.72);direction.normalize()
    camera_x=App.Vector(0,0,1).cross(direction);camera_x.normalize()
    camera_y=direction.cross(camera_x)
    rotation=App.Rotation(camera_x,camera_y,direction,'ZXY')
    height=float(doc.Parameters.OverallHeight.Value)
    centre=App.Vector(0,0,height/2);position=centre+direction*400
    axis=rotation.Axis
    camera_text=('OrthographicCamera {\n  viewportMapping ADJUST_CAMERA\n'
        f'  position {position.x:.9f} {position.y:.9f} {position.z:.9f}\n'
        f'  orientation {axis.x:.12f} {axis.y:.12f} {axis.z:.12f} {rotation.Angle:.12f}\n'
        '  aspectRatio 1\n  nearDistance 1\n  farDistance 1500\n'
        '  focalDistance 400\n  height 240\n}\n')
    target.parent.mkdir(parents=True,exist_ok=True);doc.saveAs(str(target))
    geometry_unchanged=all(abs(o.Shape.Volume-before[n][0])<1e-7 and len(o.Shape.Faces)==before[n][1] for n,o in parts.items())
    expected_visibility={o.Name:bool(o.ViewObject.Visibility) for o in doc.Objects if o.ViewObject}
    with zipfile.ZipFile(target) as z:
        archive=[(info,z.read(info.filename)) for info in z.infolist()];comment=z.comment
    gui_xml=ET.fromstring(dict((info.filename,data) for info,data in archive)['GuiDocument.xml'])
    camera_node=gui_xml.find('Camera')
    if camera_node is None:camera_node=ET.SubElement(gui_xml,'Camera')
    camera_node.set('settings',camera_text)
    xmlbytes=ET.tostring(gui_xml,encoding='utf-8',xml_declaration=True)
    # GUI save reserialises native BRep/element-map records even without edits.
    # Preserve the verified original native payload byte-for-byte and merge only
    # standard GUI resources. No geometry is reconstructed, cleaned or repaired.
    new_gui_files={'GuiDocument.xml','thumbnails/Thumbnail.png'}
    new_gui_files.update(e.get('file') for e in gui_xml.iter() if e.get('file'))
    new_native_names={info.filename for info,data in archive if info.filename not in new_gui_files}
    if new_native_names!=set(native_payload):
        raise RuntimeError('GUI save changed the native archive member set; refusing metadata-only merge')
    tmp=target.with_suffix('.gui_tmp.FCStd')
    with zipfile.ZipFile(tmp,'w') as z:
        z.comment=comment
        for info,data in archive:
            chosen=xmlbytes if info.filename=='GuiDocument.xml' else native_payload.get(info.filename,data)
            z.writestr(info,chosen)
    os.replace(tmp,target)
    with zipfile.ZipFile(target) as z:
        xml=ET.fromstring(z.read('GuiDocument.xml'))
        providers={v.attrib['name']:v for v in xml.findall('.//ViewProvider')}
        display=[]
        for name,o in parts.items():
            vals={p.attrib['name']:list(p)[0].attrib for p in providers[appearance_providers[name]].findall('Properties/Property') if len(p)}
            dev=float(vals['Deviation']['value']);ang=float(vals['AngularDeflection']['value'])
            material=vals.get('ShapeAppearance',{}).get('file')
            display.append({'object':name,'part_id':o.PartID,'appearance_provider':appearance_providers[name],'deviation_percent':dev,'angular_degrees':ang,
                'material_file':material,'material_bytes':len(z.read(material)) if material else 0,
                'status':'PASS' if abs(dev-.01)<1e-10 and abs(ang-5)<1e-10 and bool(material) else 'FAIL'})
        visibility=[]
        for name,wanted in expected_visibility.items():
            p=providers[name].find("Properties/Property[@name='Visibility']/Bool")
            if p is not None:
                got=p.attrib['value']=='true';visibility.append({'object':name,'expected':wanted,'actual':got,'status':'PASS' if got==wanted else 'FAIL'})
        saved_camera=xml.find('Camera').attrib.get('settings','')
    links=[o for o in doc.Objects if o.TypeId=='App::Link' and o.Name.startswith(('Assembled_','Exploded_'))]
    links_ok=all(o.LinkedObject is not None and 'PartID' in o.LinkedObject.PropertiesList for o in links)
    final_shape_members=archive_shapes(target)
    changed_members=sorted(k for k in set(original_shape_members)|set(final_shape_members) if original_shape_members.get(k)!=final_shape_members.get(k))
    with zipfile.ZipFile(target) as final_zip:
        changed_payload=[n for n,data in native_payload.items() if final_zip.read(n)!=data]
    result={'file':str(target),'source':str(source),'source_sha256_before':original_hash,
        'file_sha256_after':hashlib.sha256(target.read_bytes()).hexdigest(),'runtime':App.Version(),
        'geometry_volume_and_face_counts_unchanged':geometry_unchanged,
        'native_brep_member_count':len(final_shape_members),'changed_native_brep_members':changed_members,
        'native_payload_member_count':len(native_payload),'changed_native_payload_members':changed_payload,
        'save_method':'Preserved verified native archive payload byte-for-byte; merged standard GUI view/material/camera resources only. GUI reserialisation of native members is deliberately not retained.',
        'source_unchanged_when_copy':source==target or hashlib.sha256(source.read_bytes()).hexdigest()==original_hash,
        'display_xml_checks':display,'visibility_xml_checks':visibility,'assigned_colours':colours,
        'saved_camera':saved_camera,'camera_scope':'Native numeric orthographic camera record. GUI visual opening NOT RUN.',
        'gui_appearance_reopen':'NOT RUN','opening_visual_inspection':'NOT RUN','link_count':len(links),'links_preserved':links_ok,
        'colour_scope':'Illustrative CAD colours from source photographs; no calibrated paint-match or printed colour claim.',
        'render_status':'NOT RUN: no OpenGL viewport render or GUI screenshot. Separate model renders are independent.'}
    result['status']='PASS' if geometry_unchanged and not changed_members and not changed_payload and links_ok and saved_camera==camera_text and all(x['status']=='PASS' for x in display+visibility) else 'FAIL'
    evidence.parent.mkdir(parents=True,exist_ok=True);evidence.write_text(json.dumps(result,indent=2)+'\n')
    print('VIEW_METADATA_RESULT',result['status'],str(evidence),flush=True)
    return 0 if result['status']=='PASS' else 1


if __name__=='__main__':
    args=arguments()
    # Start GUI before task arguments, avoiding FreeCAD startup interpreting the
    # authoring script as a document or recursively executing it.
    payload={'file':str(args.file.resolve()),'output':str(args.output.resolve()) if args.output else None,
             'evidence':str(args.evidence.resolve()) if args.evidence else None}
    script=str(Path(__file__).resolve())
    code=("import sys,os,importlib.util\nfrom pathlib import Path\nfrom types import SimpleNamespace\n"
        "sys.path.insert(0,'/usr/lib/freecad-python3/lib')\n"
        "import FreeCAD as App\n"
        "for sub in ('Ext','Mod/Part','Mod/PartDesign','Mod/Sketcher'):sys.path.append(str(Path(App.getResourceDir())/sub))\n"
        "import FreeCADGui as Gui\nGui.showMainWindow()\nGui.getMainWindow().hide()\n"
        "spec=importlib.util.spec_from_file_location('holdall_view_metadata',"+repr(script)+")\n"
        "module=importlib.util.module_from_spec(spec)\nspec.loader.exec_module(module)\n"
        "payload="+repr(payload)+"\n"
        "payload={k:Path(v) if v is not None else None for k,v in payload.items()}\n"
        "rc=module.main(SimpleNamespace(**payload))\nsys.stdout.flush()\nsys.stderr.flush()\nos._exit(rc)\n")
    read_fd,write_fd=os.pipe();os.write(write_fd,code.encode());os.close(write_fd)
    os.dup2(read_fd,0);os.close(read_fd);os.execv(sys.executable,[sys.executable,'-'])
