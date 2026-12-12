"""Attach the recorded native view metadata without starting OpenGL.

The supplied view template contains GUI XML and its referenced appearance
assets only. It contains no geometry. Object names and types must match;
every native document/geometry archive member is preserved byte for byte.
Use configure_view.py to author a fresh template when topology changes.
"""
import argparse,hashlib,json,os,zipfile
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]


def digest(data):return hashlib.sha256(data).hexdigest()


def object_types(xml):
    return {o.attrib['name']:o.attrib['type'] for o in ET.fromstring(xml).findall('Objects/Object')}


def gui_assets(xml):
    return sorted({v for e in ET.fromstring(xml).iter() for k,v in e.attrib.items()
                   if k.lower() in ('file','filename') and v})


def main(reference=None):
    model=ROOT/'BR_Ferry_Van_R01.FCStd'
    template=ROOT/'records/view_metadata_template.zip'
    if json.loads((ROOT/'records/build_errors.json').read_text()):
        raise RuntimeError('The current native build records errors; no metadata will be attached.')
    if reference:
        reference=Path(reference)
        with zipfile.ZipFile(reference) as source:
            if source.testzip() is not None:raise RuntimeError('Reference archive CRC failed')
            gui=source.read('GuiDocument.xml');assets=gui_assets(gui)
            payload={name:source.read(name) for name in assets}
            manifest={'schema':'BR-Ferry-view-template-1','reference_sha256':digest(reference.read_bytes()),
                      'object_types':object_types(source.read('Document.xml')),
                      'assets':{name:digest(data) for name,data in payload.items()},
                      'scope':'Recorded nominal view metadata only; no native document or geometry in this template.'}
        with zipfile.ZipFile(template,'w',compression=zipfile.ZIP_DEFLATED) as output:
            output.writestr('GuiDocument.xml',gui)
            output.writestr('view_template_manifest.json',json.dumps(manifest,indent=2))
            for name,data in payload.items():output.writestr(name,data)
    with zipfile.ZipFile(template) as source:
        if source.testzip() is not None:raise RuntimeError('Template archive CRC failed')
        gui=source.read('GuiDocument.xml');manifest=json.loads(source.read('view_template_manifest.json'))
        assets=gui_assets(gui);payload={name:source.read(name) for name in assets}
    if set(assets)!=set(manifest['assets']) or any(digest(data)!=manifest['assets'][name] for name,data in payload.items()):
        raise RuntimeError('View template references/assets do not match their manifest.')
    before_sha=digest(model.read_bytes())
    with zipfile.ZipFile(model) as original:
        if original.testzip() is not None:raise RuntimeError('Native input archive CRC failed')
        current_types=object_types(original.read('Document.xml'))
        if current_types!=manifest['object_types']:
            raise RuntimeError('Native object names/types differ from the recorded view template.')
        provider_names={p.attrib['name'] for p in ET.fromstring(gui).findall('.//ViewProvider')}
        if provider_names!=set(current_types):
            raise RuntimeError('View-provider bindings do not cover exactly the current native objects.')
        members=[(item,original.read(item.filename)) for item in original.infolist()]
        comment=original.comment
    replace={'GuiDocument.xml'}|set(assets)
    protected={info.filename:digest(data) for info,data in members if info.filename not in replace}
    temp=model.with_suffix('.view_restore.FCStd')
    with zipfile.ZipFile(temp,'w',compression=zipfile.ZIP_DEFLATED) as output:
        output.comment=comment
        for info,data in members:
            if info.filename not in replace:output.writestr(info,data)
        output.writestr('GuiDocument.xml',gui)
        for name,data in payload.items():output.writestr(name,data)
    with zipfile.ZipFile(temp) as checked:
        if checked.testzip() is not None:raise RuntimeError('Restored archive CRC failed')
        if any(digest(checked.read(name))!=sha for name,sha in protected.items()):
            raise RuntimeError('A protected native member changed; output has not been installed.')
    os.replace(temp,model)
    report={'status':'PASS','before_sha256':before_sha,'after_sha256':digest(model.read_bytes()),
            'template_sha256':digest(template.read_bytes()),'reference_sha256':manifest['reference_sha256'],
            'view_provider_bindings_checked':len(provider_names),'referenced_gui_assets_checked':len(assets),
            'protected_native_members_unchanged':len(protected),
            'geometry_change':'NONE: every protected native archive member remains byte-identical.',
            'opengl_visual_inspection':'NOT RUN',
            'appearance_scope':'Nominal recorded per-face appearance. The locally altered solebar/handbrake definitions carry uniform frame colour; rendered livery and stencil placement are separate evidence.'}
    (ROOT/'records/view_metadata_restore.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--reference',type=Path,help='Optional configured FCStd from which to create the view-only template.')
    main(p.parse_args().reference)
