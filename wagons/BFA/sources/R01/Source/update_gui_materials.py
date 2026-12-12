"""Refresh FreeCAD view colours and retain every original non-GUI member."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree
from zipfile import ZipFile

import FreeCAD as App
import FreeCADGui as Gui
import Part
import Sketcher


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def gui_members(archive):
    names = {'GuiDocument.xml'}
    doc = ElementTree.fromstring(archive.read('GuiDocument.xml'))
    names.update(element.attrib['file'] for element in doc.iter() if 'file' in element.attrib)
    return names


def data_digest(archive, names):
    digest = hashlib.sha256()
    for name in sorted(names):
        digest.update(name.encode('utf-8'))
        digest.update(b'\0')
        digest.update(hashlib.sha256(archive.read(name)).digest())
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    path = root / 'native/BR_BFA_R01.FCStd'
    manifest = json.loads((root / 'records/native-manifest.json').read_text())
    previous = sha(path)
    Gui.showMainWindow()
    doc = App.openDocument(str(path))
    doc.recompute()
    for row in manifest['components']:
        doc.getObject(row['name']).ViewObject.ShapeColor = tuple(row['rgb'])
    with TemporaryDirectory(prefix='bfa-presentation-') as work:
        gui_path = Path(work) / path.name
        doc.saveAs(str(gui_path))
        new_path = path.with_suffix('.FCStd.pending')
        with ZipFile(path) as original, ZipFile(gui_path) as gui, ZipFile(new_path, 'w') as out:
            shared = set(original.namelist()) - gui_members(original)
            new_gui = gui_members(gui)
            if shared & new_gui or 'Document.xml' not in shared:
                raise ValueError('FreeCAD GUI members overlap native data')
            original_digest = data_digest(original, shared)
            for item in original.infolist():
                if item.filename in shared:
                    out.writestr(item, original.read(item))
            for item in gui.infolist():
                if item.filename in new_gui:
                    out.writestr(item, gui.read(item))
        with ZipFile(new_path) as release:
            exact_digest = data_digest(release, shared)
            if release.testzip() or exact_digest != original_digest:
                raise ValueError('Native-data archive changed during view-only correction')
        digest = sha(new_path)
        new_path.replace(path)
    result = {
        'status': 'PASS', 'operation': 'FreeCAD-written GUI materials only',
        'verified_geometry_native_sha256': previous, 'released_native_sha256': digest,
        'before_non_gui_data_sha256': original_digest, 'after_non_gui_data_sha256': exact_digest,
        'non_gui_members_exact': len(shared),
        'native_edit_dependencies_preserved': True,
        'method': 'Compared named SHA-256 digests of every unchanged non-GUI member, '
                  'including Document.xml, expressions, BRep data, datums and link placements. '
                  'Replaced only the saved view XML and its referenced colour and material data.',
    }
    (root / 'records/presentation-equivalence.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2), flush=True)
    os._exit(0)


if __name__ == '__main__':
    main()
