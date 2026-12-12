"""Check visibility and view properties on the saved FreeCAD master."""
import argparse
import hashlib
import json
import os
from pathlib import Path

import FreeCAD as App
import FreeCADGui as Gui
import Part
import Sketcher


def verify(root):
    model = root / 'native/BR_BFA_R01.FCStd'
    manifest = json.loads((root / 'records/native-manifest.json').read_text())
    Gui.showMainWindow()
    doc = App.openDocument(str(model))
    doc.recompute()
    view = Gui.activeDocument().activeView()
    groups = {name: bool(doc.getObject(name).Visibility)
              for name in ('Assembled', 'Loaded', 'Exploded', 'Bogie', 'Coupons')}
    visible_links = sum(bool(doc.getObject(row['name']).Visibility)
                        for row in manifest['arrangements']['assembled'])
    definitions = [doc.getObject(item['name']) for item in manifest['components']]
    hidden_defs = sum(not bool(obj.Visibility) for obj in definitions)
    colour_errors = []
    for obj, row in zip(definitions, manifest['components']):
        actual = tuple(obj.ViewObject.ShapeColor)[:3]
        if max(abs(expected - found) for expected, found in zip(row['rgb'], actual)) > .006:
            colour_errors.append(obj.Name)
    passed = (view is not None and visible_links == len(manifest['arrangements']['assembled'])
              and hidden_defs == len(definitions) and groups['Assembled']
              and sum(groups.values()) == 1 and not colour_errors)
    result = dict(
        status='PASS' if passed else 'FAIL',
        native_sha256=hashlib.sha256(model.read_bytes()).hexdigest(),
        visible_assembly_links=visible_links, hidden_definitions=hidden_defs,
        scene_group_visibility=groups, colour_mismatches=colour_errors,
        scope='FreeCAD graphical document reopened. Checks saved visibility and material colours. '
              'OpenGL framebuffer inspection is unavailable in this headless Qt session. '
              'Independent CAD tessellation renders record visual inspection.',
    )
    (root / 'records/native-presentation.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2), flush=True)
    # FreeCAD's offscreen Qt widget teardown can run after Python finalisation.
    # This read-only check has flushed its sole result and holds no unwritten document.
    os._exit(0 if passed else 1)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    verify(parser.parse_args().root.resolve())
