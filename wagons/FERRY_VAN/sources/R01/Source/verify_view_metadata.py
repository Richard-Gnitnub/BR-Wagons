"""Read-only audit of the saved display metadata and native geometry.

Use after configure_view.py or when an existing configured file only needs
readback. This script does not start the GUI or save the model.
"""
import sys,json,hashlib,zipfile
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,'/usr/lib/freecad/lib')
import FreeCAD as App,Part


def main():
    path=ROOT/'BR_Ferry_Van_R01.FCStd'
    manifest_path=ROOT/'records/build_manifest.json'
    manifest=json.loads(manifest_path.read_text())
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    initial_hash=sha(path)
    with zipfile.ZipFile(path) as archive:
        crc=archive.testzip()
        xml=ET.fromstring(archive.read('GuiDocument.xml'))
    providers={p.attrib['name']:p for p in xml.findall('.//ViewProvider')}
    def properties(name):
        return {p.attrib['name']:p for p in providers[name].findall('Properties/Property')}
    def xml_value(props,key):
        return list(props[key])[0].attrib['value']
    display=[]
    for p in manifest['parts']:
        props=properties(p['object_name'])
        deviation=float(xml_value(props,'Deviation'))
        angle=float(xml_value(props,'AngularDeflection'))
        display.append({'id':p['id'],'deviation_percent':deviation,'angular_deflection_degrees':angle,
                        'status':'PASS' if abs(deviation-.01)<1e-10 and abs(angle-5)<1e-10 else 'FAIL'})
    visibility=[]
    for name in providers:
        if not name.startswith(('A_','E_')):continue
        actual=xml_value(properties(name),'Visibility').lower() in ('true','1')
        expected=name.startswith('A_')
        visibility.append({'object':name,'visible':actual,'expected':expected,
                           'status':'PASS' if actual==expected else 'FAIL'})
    camera=xml.find('Camera').attrib.get('settings','')
    doc=App.openDocument(str(path));doc.recompute();shapes=[]
    for p in manifest['parts']:
        shape=doc.getObject(p['object_name']).Shape;b=shape.optimalBoundingBox(False,False)
        bounds=[b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]
        dv=shape.Volume-p['volume_mm3'];db=max(abs(a-b) for a,b in zip(bounds,p['bbox']))
        good=shape.isValid() and len(shape.Solids)==1 and abs(dv)<1e-5 and db<1e-6
        shapes.append({'id':p['id'],'valid':shape.isValid(),'solids':len(shape.Solids),
                       'volume_mm3':shape.Volume,'build_manifest_volume_delta_mm3':dv,
                       'build_manifest_max_bound_delta_mm':db,'status':'PASS' if good else 'FAIL'})
    App.closeDocument(doc.Name)
    unchanged=sha(path)==initial_hash
    good=(crc is None and unchanged and 'OrthographicCamera' in camera and
          all(r['status']=='PASS' for r in display+visibility+shapes))
    result={'status':'PASS' if good else 'FAIL','master_sha256':initial_hash,
      'master_unchanged_by_readback':unchanged,'archive_crc':'PASS' if crc is None else 'FAIL',
      'runtime':App.Version(),'validator_sha256':sha(Path(__file__)),
      'configure_script_sha256':sha(ROOT/'source/configure_view.py'),
      'build_manifest_sha256':sha(manifest_path),'saved_display_checks':display,
      'saved_link_visibility_checks':visibility,'camera':camera,'native_readback':shapes,
      'geometry_unchanged':all(r['status']=='PASS' for r in shapes),
      'geometry_comparison_basis':'Final build manifest; every printed part/coupon compared after fresh native reopen and ordinary recompute.',
      'native_reopen_after_view_configuration':'PASS' if all(r['status']=='PASS' for r in shapes) else 'FAIL',
      'opengl_opening_view':'NOT RUN','gui_appearance_reopen':'NOT RUN',
      'paint_scope':'Native per-face colours approximate the red/grey boundary where a face crosses it. Exact observed-side stencil placement is supplied separately as SVG and in actual-mesh previews; no raised lettering added.'}
    (ROOT/'records/view_configuration.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'status':result['status'],'sha256':initial_hash,'parts':len(shapes),
                      'display_checks':len(display),'link_visibility_checks':len(visibility),
                      'failures':[r for r in display+visibility+shapes if r['status']=='FAIL']},indent=2))
    return 0 if good else 2


if __name__=='__main__':
    sys.exit(main())
