"""Save native FreeCAD display properties and an opening camera.

Offscreen GUI view metadata is verified in the FCStd XML. Rendered previews
use exported meshes separately; this does not claim an OpenGL screen test.
"""
import os,sys,json,zipfile,hashlib,math,subprocess
from pathlib import Path
import xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parents[1]

def configure(root):
    import FreeCAD as App,FreeCADGui as Gui
    for sub in ('Ext','Mod/Part','Mod/MeshPart','Mod/PartDesign'):
        sys.path.append(str(Path(App.getResourceDir())/sub))
    root=Path(root);path=root/'BR_Ferry_Van_R01.FCStd'
    print('VIEW_OPEN',flush=True);doc=App.openDocument(str(path));doc.recompute();print('VIEW_OPENED',flush=True)
    man=json.loads((root/'records/build_manifest.json').read_text());P=doc.Parameters
    frame=P.FrameLength.Value;band=P.RailfreightBandBottom.Value
    before={p['id']:doc.getObject(p['object_name']).Shape.Volume for p in man['parts']}
    palette={'body':(.53,.56,.55),'red':(.62,.19,.145),'roof':(.29,.31,.31),'frame':(.115,.125,.13),'metal':(.32,.34,.35),'coupon':(.35,.50,.63)}
    for o in doc.Objects:
        vo=o.ViewObject
        if vo is None:continue
        vo.Visibility=False
        for k,v in [('Deviation',.01),('AngularDeflection',5.0),('LineWidth',.65)]:
            if hasattr(vo,k):setattr(vo,k,v)
        if hasattr(vo,'LineColor'):vo.LineColor=(.07,.075,.08)
        if hasattr(vo,'DisplayMode'):
            try:vo.DisplayMode='Flat Lines'
            except Exception:pass
    for p in man['parts']+man['references']:
        o=doc.getObject(p['object_name']);ident=p['id'];vo=o.ViewObject
        c=palette['roof'] if ident.startswith('02_') else palette['body'] if ident.startswith(('01_','03_')) else palette['coupon'] if p.get('coupon') else palette['metal'] if ident.startswith('REF_') else palette['frame']
        vo.ShapeColor=c
        fc=[]
        for f in o.Shape.Faces:
            centre=f.CenterOfMass;colour=c
            if ident.startswith(('01_','03_')):
                if centre.z>=band or abs(centre.x)>frame/2-.8:colour=palette['red']
            if ident.startswith('24_') and abs(centre.x)>frame/2+P.BufferProjection.Value-.56:colour=palette['metal']
            fc.append(colour)
        vo.DiffuseColor=fc
    for o in doc.Objects:
        if o.TypeId=='App::Link' and o.Name.startswith(('A_','E_')):
            o.ViewObject.Visibility=o.Name.startswith('A_')
            if hasattr(o.ViewObject,'OverrideMaterial'):o.ViewObject.OverrideMaterial=False
    for name in ('Construction','ComponentDefinitions','Exploded','BoughtReferences','TrialCoupons'):doc.getObject(name).ViewObject.Visibility=False
    doc.Assembled.ViewObject.Visibility=True;doc.ReadMe.ViewObject.Visibility=True
    doc.recompute();print('VIEW_SAVING',flush=True);doc.save();print('VIEW_SAVED',flush=True)
    direction=App.Vector(.85,-1,.64);direction.normalize();cx=App.Vector(0,0,1).cross(direction);cx.normalize();cy=direction.cross(cx);rot=App.Rotation(cx,cy,direction,'ZXY');pos=App.Vector(0,0,24)+direction*300
    camera=('OrthographicCamera {\n viewportMapping ADJUST_CAMERA\n position %.8f %.8f %.8f\n orientation %.12f %.12f %.12f %.12f\n aspectRatio 1\n nearDistance 1\n farDistance 1000\n focalDistance 300\n height 150\n}\n')%(pos.x,pos.y,pos.z,rot.Axis.x,rot.Axis.y,rot.Axis.z,rot.Angle)
    App.closeDocument(doc.Name)
    with zipfile.ZipFile(path) as z:members=[(i,z.read(i.filename)) for i in z.infolist()];comment=z.comment
    xml=ET.fromstring(dict((i.filename,d) for i,d in members)['GuiDocument.xml']);cn=xml.find('Camera')
    if cn is None:cn=ET.SubElement(xml,'Camera')
    cn.set('settings',camera);data=ET.tostring(xml,encoding='utf-8',xml_declaration=True)
    temp=path.with_suffix('.view_tmp.FCStd')
    with zipfile.ZipFile(temp,'w') as z:
        z.comment=comment
        for info,d in members:z.writestr(info,data if info.filename=='GuiDocument.xml' else d)
    os.replace(temp,path)
    with zipfile.ZipFile(path) as z:
        gx=ET.fromstring(z.read('GuiDocument.xml'));providers={p.attrib['name']:p for p in gx.findall('.//ViewProvider')};checks=[]
        for p in man['parts']:
            props={v.attrib['name']:v for v in providers[p['object_name']].findall('Properties/Property')}
            deviation=float(list(props['Deviation'])[0].attrib['value']);angle=float(list(props['AngularDeflection'])[0].attrib['value'])
            checks.append({'id':p['id'],'deviation_percent':deviation,'angular_deflection_degrees':angle,'status':'PASS' if abs(deviation-.01)<1e-10 and abs(angle-5)<1e-10 else 'FAIL'})
    # Reopen in a fresh stock-FreeCAD process. A second offscreen GUI reopen
    # can wait on an OpenGL context that this environment cannot provide.
    # The independent native readback checks the actual saved geometry while
    # the GUI XML check above verifies its persisted presentation properties.
    print('VIEW_NATIVE_READBACK_START',flush=True)
    validation_code=("import sys,json\nsys.path.insert(0,'/usr/lib/freecad/lib')\n"
      "import FreeCAD as App,Part\npayload=json.loads(sys.stdin.read())\n"
      "d=App.openDocument(sys.argv[1]);d.recompute();rows=[]\n"
      "for p in payload['parts']:\n"
      " s=d.getObject(p['object_name']).Shape\n"
      " rows.append({'id':p['id'],'volume_mm3':s.Volume,'volume_delta_mm3':s.Volume-payload['before'][p['id']],'valid':s.isValid(),'solids':len(s.Solids)})\n"
      "App.closeDocument(d.Name)\nprint('VIEW_NATIVE_JSON '+json.dumps(rows),flush=True)\n")
    child=subprocess.run([sys.executable,'-c',validation_code,str(path)],
                         input=json.dumps({'parts':man['parts'],'before':before}),
                         capture_output=True,text=True,timeout=45)
    if child.returncode:
        raise RuntimeError('Native view readback failed: '+child.stderr+'\n'+child.stdout)
    readback=json.loads(next(line.split('VIEW_NATIVE_JSON ',1)[1] for line in child.stdout.splitlines() if line.startswith('VIEW_NATIVE_JSON ')))
    same=all(abs(r['volume_delta_mm3'])<1e-6 and r['valid'] and r['solids']==1 for r in readback)
    result={'status':'PASS' if same and all(c['status']=='PASS' for c in checks) else 'FAIL','runtime':App.Version(),'geometry_unchanged':same,'saved_display_checks':checks,'camera':camera,'native_reopen_after_view_configuration':'PASS' if same else 'FAIL','native_readback':readback,'master_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'opengl_opening_view':'NOT RUN','paint_scope':'Native per-face colours approximate the red/grey boundary where a face crosses it. Exact observed-side stencil placement is supplied separately as SVG and in actual-mesh previews; no raised lettering added.'}
    (root/'records/view_configuration.json').write_text(json.dumps(result,indent=2));print('VIEW_CONFIGURATION',result['status'],flush=True)
    return 0 if result['status']=='PASS' else 1

if __name__=='__main__':
    # Start GUI from stdin so FreeCAD cannot re-execute a .py command-line file.
    script=str(Path(__file__).resolve());root=str(ROOT)
    # FreeCAD inspects argv and can redirect Python's streams when its main
    # window starts. Give it a neutral argv, initialise Qt explicitly and keep
    # the original command-line streams for a reviewable unattended log.
    code=("import sys,os,importlib.util\nfrom pathlib import Path\n"
          "sys.argv=['freecad']\nlog_out,log_err=sys.stdout,sys.stderr\n"
          "sys.path.insert(0,'/usr/lib/freecad/lib')\nimport FreeCAD as App\n"
          "for sub in ('Ext','Mod/Part','Mod/MeshPart','Mod/PartDesign'):sys.path.append(str(Path(App.getResourceDir())/sub))\n"
          "from PySide2 import QtWidgets\nqt_app=QtWidgets.QApplication.instance() or QtWidgets.QApplication(['freecad'])\n"
          "import FreeCADGui as Gui\nGui.showMainWindow()\n"
          "sys.stdout,sys.stderr=log_out,log_err\nGui.getMainWindow().hide()\nprint('GUI_BOOTSTRAP_READY',flush=True)\n"
          "spec=importlib.util.spec_from_file_location('view_setup',"+repr(script)+")\n"
          "m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)\n"
          "rc=m.configure("+repr(root)+")\nsys.stdout.flush();sys.stderr.flush();os._exit(rc)\n")
    os.environ.setdefault('QT_QPA_PLATFORM','offscreen');r,w=os.pipe();os.write(w,code.encode());os.close(w);os.dup2(r,0);os.close(r);os.execv(sys.executable,[sys.executable,'-'])
