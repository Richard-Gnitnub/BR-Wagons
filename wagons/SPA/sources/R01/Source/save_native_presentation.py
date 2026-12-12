"""Save real FreeCAD view providers for the compiled standalone document.

Run with the same FreeCAD-linked Python and a working Qt platform. Offscreen
mode can save colours, tree visibility and camera even without an OpenGL
rendering context. Actual raster previews use the separate CAD render script.
"""
import argparse
from pathlib import Path
import json
import FreeCAD as App
import FreeCADGui as Gui

def save(root, output):
    Gui.showMainWindow()
    Gui.getMainWindow().hide()
    doc=App.openDocument(str(root/"BR_SPA_R01.FCStd"))
    rows=json.loads((root/"records/manifest.json").read_text())
    for group in ("Features","Components","Coupons","Hardware","Exploded","Loaded"):
        doc.getObject(group).Visibility=False
    for obj in doc.Features.Group:
        obj.Visibility=False
    for row in rows:
        src=doc.getObject(row["name"])
        src.Visibility=False
        src.ViewObject.ShapeColor=tuple(row["colour"])
        src.ViewObject.LineColor=(0.12,0.10,0.09)
        src.ViewObject.Deviation=0.01
        src.ViewObject.AngularDeflection=5
        for i,name in enumerate(row["links"]):
            link=doc.getObject(name)
            hidden=row["name"].startswith("CouplerGauge")
            link.Visibility=i==0 and row["group"]!="load" and not hidden
    doc.recompute()
    view=Gui.activeDocument().activeView()
    view.setCameraOrientation(App.Rotation(App.Vector(0,0,1),-31).multiply(
        App.Rotation(App.Vector(1,0,0),61)).Q)
    view.fitAll()
    doc.saveAs(str(output.resolve()))
    print("Saved FreeCAD view providers and camera", flush=True)
    App.closeDocument(doc.Name)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    save(args.root.resolve(),args.output)
