"""Persist FreeCAD presentation metadata without requiring OpenGL rendering.

Usage: QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/configure_view.py MODEL.FCStd
       --output COPY.FCStd --evidence evidence/view_configuration.json

The CLI wrapper replaces its interpreter with a stdin bootstrap and initialises
the GUI before loading task arguments. This avoids GUI startup interpreting
the original .py command line as a file to open/execute. The script sets native view properties only; it does not alter
part dimensions or create a Python proxy. Colours are illustrative CAD paint,
not calibrated Kronospan paint specifications or manufactured multi-material data.
"""
import argparse, os, sys, json, math, hashlib, traceback, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path


def arguments():
    p=argparse.ArgumentParser()
    p.add_argument('file',type=Path)
    p.add_argument('--output',type=Path)
    p.add_argument('--evidence',type=Path)
    p.add_argument('--hide-metal-references',action='store_true')
    return p.parse_args()


def main(args):
    source=args.file.resolve();target=(args.output or args.file).resolve()
    evidence=(args.evidence or target.with_name(target.stem+'_view_configuration.json')).resolve()
    sys.argv=['freecad']
    os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
    sys.path.insert(0,'/usr/lib/freecad-python3/lib')
    import FreeCAD as App
    for sub in ('Ext','Mod/Part','Mod/MeshPart','Mod/PartDesign'):
        sys.path.append(str(Path(App.getResourceDir())/sub))
    import FreeCADGui as Gui
    print('GUI_START',flush=True)
    if not App.GuiUp:Gui.showMainWindow()
    print('GUI_READY',flush=True)
    Gui.getMainWindow().hide()
    print('GUI_HIDDEN',flush=True)
    doc=App.openDocument(str(source))
    print('OPENED',doc.Name,len(doc.Objects),flush=True)
    original_hash=hashlib.sha256(source.read_bytes()).hexdigest()
    parts={o.Name:o for o in doc.Objects if 'PartID' in o.PropertiesList}
    before={name:(o.Shape.Volume,len(o.Shape.Faces)) for name,o in parts.items()}
    P=doc.getObject('Parameters')
    def val(name):
        q=getattr(P,name);return float(q.Value if hasattr(q,'Value') else q)
    frame=val('FrameLength');wb=val('Wheelbase');wheel=val('WheelDiameter');band=0
    red=(.28,.40,.52);grey=(.57,.60,.60);roof=(.36,.38,.38)
    black=(.115,.125,.13);steel=(.34,.36,.37);ochre=(.63,.53,.28)
    colours={};paint_notes=[];view_objects=[]
    for o in doc.Objects:
        vo=getattr(o,'ViewObject',None)
        if vo is None:continue
        vo.Visibility=False
        if hasattr(vo,'Deviation'):vo.Deviation=.01
        if hasattr(vo,'AngularDeflection'):vo.AngularDeflection=5.0
        if hasattr(vo,'LineColor'):vo.LineColor=(.08,.085,.09)
        if hasattr(vo,'LineWidth'):vo.LineWidth=.7
        if hasattr(vo,'PointSize'):vo.PointSize=1.5
        if hasattr(vo,'DisplayMode'):
            try:vo.DisplayMode='Flat Lines'
            except Exception:pass
        view_objects.append(o.Name)
    for name,o in parts.items():
        ident=o.PartID;vo=o.ViewObject;faces=o.Shape.Faces
        base=red if ident.startswith(('Retained_End_','Socket_Rail_')) else grey if ident.startswith('Stanchion_') else (.48,.40,.30) if ident.startswith('Deck_Panel_') else black
        if 'Coupon' in ident:base=(.35,.50,.63)
        vo.ShapeColor=base
        fc=[];crossing=0
        for f in faces:
            c=f.CenterOfMass;colour=base
            if ident.startswith('01_'):
                colour=red if (c.z>=band or abs(c.x)>frame/2-1.2) else grey
                bb=f.BoundBox
                if bb.ZMin<band-0.01 and bb.ZMax>band+0.01 and abs(c.x)<frame/2-1.2:crossing+=1
            elif ident.startswith('Hydraulic_Buffer_'):
                if abs(c.x)>frame/2+val('BufferProjection')-.7:colour=steel
            elif ident.startswith('Suspension_'):
                axle_x=-wb/2 if '_A' in ident else wb/2
                radial=math.hypot(c.x-axle_x,c.z-wheel/2)
                sy=val('BearingMouthSpacing')/2+val('BearingDepth')+val('BearingBackWall')+val('SuspensionClearance')
                if radial<1.58 and abs(c.y)>sy+1.8:colour=ochre
            fc.append(colour)
        # FreeCAD1.0 maps DiffuseColor to its native ShapeAppearance material list.
        vo.DiffuseColor=fc;colours[name]=fc
        if crossing:paint_notes.append({'object':name,'faces_crossing_paint_boundary':crossing,'scope':'Per-face CAD colouring approximates the paint boundary where one native face spans it. Paint masks/decals follow the source dimensions; no geometry changed for colour.'})
    for o in doc.Objects:
        if o.Name.startswith(('BoughtAxle','BoughtWheel','BoughtFlange')):
            o.ViewObject.ShapeColor=steel if o.Name.startswith(('BoughtWheel','BoughtFlange')) else black
            o.ViewObject.Visibility=True
        if o.TypeId=='App::Link' and o.Name.startswith(('Assembled_','Exploded_')):
            link_source=o.getLinkedObject()
            ident=getattr(link_source,'PartID','')
            is_ref=ident.endswith('_REFERENCE')
            o.ViewObject.Visibility=o.Name.startswith('Assembled_') and not (args.hide_metal_references and is_ref)
            # Keep source per-face material inheritance. No independent copied
            # shape or overwritten material array is created for the link.
            if hasattr(o.ViewObject,'OverrideMaterial'):o.ViewObject.OverrideMaterial=False
    for name in ('Construction','ComponentDefinitions','Exploded','TrialCoupons','LoadOptions','LoadReferences'):
        o=doc.getObject(name)
        if o:o.ViewObject.Visibility=False
    for name in ('Assembled','BoughtComponents','ModelNotes'):
        o=doc.getObject(name)
        if o:o.ViewObject.Visibility=True
    # Keep all definition and hardware-source objects hidden; assembled links
    # display the reference fittings, while wheel envelopes have no links.
    for o in parts.values():o.ViewObject.Visibility=False
    # The offscreen runtime has no usable OpenGL context. Persist a normal
    # Inventor orthographic camera record after the GUI saves its view data;
    # do not claim the viewport was visually inspected.
    direction=App.Vector(-1,-1,.72);direction.normalize()
    camera_x=App.Vector(0,0,1).cross(direction);camera_x.normalize()
    camera_y=direction.cross(camera_x)
    rotation=App.Rotation(camera_x,camera_y,direction,'ZXY')
    centre=App.Vector(0,0,(val('EndCrown')+1)/2)
    position=centre+direction*240.0
    axis=rotation.Axis
    camera_text=('OrthographicCamera {\n  viewportMapping ADJUST_CAMERA\n'
                 f'  position {position.x:.9f} {position.y:.9f} {position.z:.9f}\n'
                 f'  orientation {axis.x:.12f} {axis.y:.12f} {axis.z:.12f} {rotation.Angle:.12f}\n'
                 '  aspectRatio 1\n  nearDistance 1\n  farDistance 1000\n'
                 '  focalDistance 240\n  height 112\n}\n')
    camera={'status':'PASS','scope':'Numeric isometric orthographic camera record persisted in GuiDocument.xml. Opening visual inspection NOT RUN.','camera':camera_text}
    # Metadata only; all part dimensions and saved native definitions remain.
    target.parent.mkdir(parents=True,exist_ok=True);doc.saveAs(str(target))
    print('SAVED',str(target),flush=True)
    geometry_unchanged=all(abs(o.Shape.Volume-before[n][0])<1e-7 and len(o.Shape.Faces)==before[n][1] for n,o in parts.items())
    expected_visibility={o.Name:bool(o.ViewObject.Visibility) for o in doc.Objects if o.ViewObject}
    # Preserve every native document/geometry member byte-for-byte; replace
    # only the existing standard Camera element of the GUI XML.
    with zipfile.ZipFile(target) as z:
        archive=[(info,z.read(info.filename)) for info in z.infolist()];comment=z.comment
    gui_xml=ET.fromstring(dict((info.filename,data) for info,data in archive)['GuiDocument.xml'])
    camera_node=gui_xml.find('Camera')
    if camera_node is None:camera_node=ET.SubElement(gui_xml,'Camera')
    camera_node.set('settings',camera_text)
    xmlbytes=ET.tostring(gui_xml,encoding='utf-8',xml_declaration=True)
    tmp=target.with_suffix('.gui_tmp.FCStd')
    with zipfile.ZipFile(tmp,'w') as z:
        z.comment=comment
        for info,data in archive:z.writestr(info,xmlbytes if info.filename=='GuiDocument.xml' else data)
    os.replace(tmp,target)
    with zipfile.ZipFile(target) as z:
        xml=ET.fromstring(z.read('GuiDocument.xml'))
        providers={v.attrib['name']:v for v in xml.findall('.//ViewProvider')}
        xmlcheck=[]
        for name,o in parts.items():
            vals={p.attrib['name']:list(p)[0].attrib for p in providers[name].findall('Properties/Property') if len(p)}
            dev=float(vals['Deviation']['value']);ang=float(vals['AngularDeflection']['value'])
            mat=vals.get('ShapeAppearance',{}).get('file')
            xmlcheck.append({'object':name,'part_id':o.PartID,'deviation_percent':dev,'angular_degrees':ang,'material_file':mat,'material_bytes':len(z.read(mat)) if mat else 0,'passed':abs(dev-.01)<1e-10 and abs(ang-5)<1e-10 and bool(mat)})
        visibility=[]
        for name,wanted in expected_visibility.items():
            p=providers[name].find("Properties/Property[@name='Visibility']/Bool")
            if p is not None:
                got=p.attrib['value']=='true';visibility.append({'object':name,'expected':wanted,'actual':got,'passed':got==wanted})
        saved_camera=xml.find('Camera').attrib.get('settings','') if xml.find('Camera') is not None else ''
    # GUI colour deserialisation and opening visual inspection are explicitly
    # NOT RUN here. The release validator checks native reopen/recompute
    # separately without OpenGL. XML material records above are persisted.
    paint_notes.append({'scope':'Long stanchion faces span the yellow/grey boundary. Native per-face colour is approximate; separate CPU render applies the photographed lower yellow region without changing the native geometry. Unobserved lettering and weathering are not added.'})
    appearance=[{'object':name,'assigned_face_colours':len(fc),'status':'ASSIGNED; MATERIAL RECORD SAVED'} for name,fc in colours.items()]
    links=[o for o in doc.Objects if o.TypeId=='App::Link' and o.Name.startswith(('Assembled_','Exploded_'))]
    links_ok=all(o.getLinkedObject() is not None and 'PartID' in o.getLinkedObject().PropertiesList for o in links)
    result={'file':str(target),'source':str(source),'runtime':App.Version(),'geometry_unchanged':geometry_unchanged,'source_unchanged_when_copy':source==target or hashlib.sha256(source.read_bytes()).hexdigest()==original_hash,'camera':camera,'saved_camera':saved_camera,'display_xml_checks':xmlcheck,'visibility_xml_checks':visibility,'assigned_face_appearance':appearance,'gui_appearance_reopen':'NOT RUN','opening_visual_inspection':'NOT RUN','link_count':len(links),'links_preserved':links_ok,'paint_notes':paint_notes,'render_status':'NOT RUN: no OpenGL render/GUI screenshot. Mesh rendering is a separate check.'}
    result['status']='PASS' if geometry_unchanged and all(r['passed'] for r in xmlcheck+visibility) and links_ok else 'FAIL'
    evidence.parent.mkdir(parents=True,exist_ok=True);evidence.write_text(json.dumps(result,indent=2)+'\n')
    print('VIEW_METADATA_RESULT',result['status'],str(evidence),flush=True)
    return 0 if result['status']=='PASS' else 1

if __name__=='__main__':
    args=arguments()
    # Replace the file-script interpreter with a stdin bootstrap. Its main module
    # has no script filename for FreeCAD GUI startup to reopen/execute.
    # Initialise the GUI before loading this module or restoring task arguments.
    payload={'file':str(args.file.resolve()),'output':str(args.output.resolve()) if args.output else None,
             'evidence':str(args.evidence.resolve()) if args.evidence else None,'hide_metal_references':args.hide_metal_references}
    script=str(Path(__file__).resolve())
    code=("import sys,os,importlib.util\nfrom pathlib import Path\nfrom types import SimpleNamespace\n"
          "sys.path.insert(0,'/usr/lib/freecad-python3/lib')\n"
          "import FreeCAD as App,FreeCADGui as Gui\nGui.showMainWindow()\nGui.getMainWindow().hide()\n"
          "spec=importlib.util.spec_from_file_location('ota_view_metadata',"+repr(script)+")\n"
          "module=importlib.util.module_from_spec(spec)\nspec.loader.exec_module(module)\n"
          "payload="+repr(payload)+"\n"
          "payload={k:Path(v) if k in ('file','output','evidence') and v is not None else v for k,v in payload.items()}\n"
          "rc=module.main(SimpleNamespace(**payload))\nsys.stdout.flush()\nsys.stderr.flush()\nos._exit(rc)\n")
    read_fd,write_fd=os.pipe()
    os.write(write_fd,code.encode('utf-8'));os.close(write_fd)
    os.dup2(read_fd,0);os.close(read_fd)
    os.execv(sys.executable,[sys.executable,'-'])
