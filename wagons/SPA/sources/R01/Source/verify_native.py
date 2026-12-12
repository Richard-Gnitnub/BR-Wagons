"""Reopen SPA and test editable native geometry and key assembly interfaces."""
from pathlib import Path
import argparse
import json
import FreeCAD as App
import Part

V = App.Vector

def dims(shape):
    b=shape.BoundBox
    return [b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax]

def distance(shape_a, shape_b):
    return round(shape_a.distToShape(shape_b)[0],6)

def volume_intersection(shape_a, shape_b):
    return round(shape_a.common(shape_b).Volume,7)

def inspect(root, rebuilt):
    manifest=json.loads((root/"records/manifest.json").read_text())
    native=root/"BR_SPA_R01.FCStd"
    doc=App.openDocument(str(native))
    doc.recompute()
    records=[]
    def record(name, condition, detail):
        records.append(dict(check=name,status="PASS" if condition else "FAIL",detail=detail))

    def shape(name):
        return doc.getObject(name).Shape

    def component_data():
        return {r["name"]: (len(shape(r["name"]).Solids), round(shape(r["name"]).Volume,6),
                            [round(q,6) for q in dims(shape(r["name"]))])
                for r in manifest}

    base=component_data()
    problems=[]
    for r in manifest:
        solid=shape(r["name"])
        if not solid.isValid() or (r["process"] in ("resin","fdm") and len(solid.Solids)!=1):
            problems.append(r["name"])
    record("Native reopen and BRep fabrication components", not problems, problems)

    link_problems=[]
    for r in manifest:
        if not r["links"]:
            continue
        for idx,name in enumerate(r["links"]):
            b=dims(shape(name))
            a=dims(shape(r["name"]))
            want_shift=[0,0,0] if idx==0 else r["explode"]
            if max(abs(b[i]-a[i]-want_shift[i%3]) for i in range(6))>0.001:
                link_problems.append([name,[round(b[i]-a[i],4) for i in range(6)]])
    record("Single source linked to actual assembled and exploded placements",not link_problems,link_problems)

    lob=shape("BufferBL").BoundBox.XMax-shape("BufferAL").BoundBox.XMin
    wb=shape("AxleB").BoundBox.Center.x-shape("AxleA").BoundBox.Center.x
    buf_y=shape("BufferBR").BoundBox.Center.y-shape("BufferBL").BoundBox.Center.y
    buf_z=shape("BufferBR").BoundBox.Center.z
    geom_dims={"length_over_buffer_faces":lob,"axle_centres":wb,"buffer_centres":buf_y,"buffer_rail_height":buf_z}
    record("Prototype reference datums scaled 1:76.2", all(abs(a-b/76.2)<1e-5 for a,b in zip(geom_dims.values(),[11490,6320,1714,1060])),geom_dims)

    # Use aliases to map to exact cells, preserving future table row changes.
    sheet=doc.Dims
    for alias,value,new,primitive,component,measure,expected in [
        ("ProtoWB","6320","6420","AxleB","WheelsetB","shiftx",100/(76.2*2)),
        ("DoorWall","0.7","0.81","SkinL2","DropsideL2","width",0.11),
        ("BearingHole","2.12","2.22","BoreAL","CarrierAL","width_x",0.10),
        ("LoadClearance","0.25","0.36","LoadSeat0","DeckSolebarAssembly","width_x",0.11),
    ]:
        cell=sheet.getCellFromAlias(alias)
        def measured():
            b=shape(primitive).BoundBox
            return b.Center.x if measure=="shiftx" else b.YLength if measure=="width" else b.XLength
        before=measured()
        before_volume=shape(component).Volume
        sheet.set(cell,new)
        doc.recompute()
        actual=measured()-before
        model_change=shape(component).Volume-before_volume
        rows=[r for r in manifest if r["name"]==component]
        link_error=max(abs(shape(x).Volume-shape(component).Volume) for x in rows[0]["links"])
        record("Native edit "+alias, abs(actual-expected)<1e-5 and (measure=="shiftx" or abs(model_change)>1e-6) and link_error<1e-5,
               {"primitive_change_mm":actual,"expected_mm":expected,"component_volume_change_mm3":model_change,"linked_volume_delta":link_error})
        sheet.set(cell,value)
        doc.recompute()
    record("All baseline shapes restored",component_data()==base,
           [k for k,v in component_data().items() if v!=base[k]])

    fit = {}
    for t in ("A","B"):
        wheel=shape("Wheelset"+t)
        for name in ("DeckSolebarAssembly","BrakeCarrier"+t,"Carrier"+t+"L","Carrier"+t+"R","BrassCup"+t+"L","BrassCup"+t+"R"):
            target=shape(name)
            fit[t+":"+name]={"clearance_mm":distance(wheel,target),
                              "intersection_mm3":volume_intersection(wheel,target)}
    record("Wheelset body and brake clearance at nominal seating",
           all(v["intersection_mm3"]<1e-5 for v in fit.values()),fit)

    load=shape("PlateLoad")
    deck=shape("DeckSolebarAssembly")
    pins_mm=doc.Dims.LoadPinDia.Value if hasattr(doc.Dims.LoadPinDia,"Value") else float(doc.Dims.LoadPinDia)
    socket_mm=shape("LoadSeat0").BoundBox.XLength
    load_fit={"peg_diameter_mm":pins_mm,"socket_diameter_mm":socket_mm,"installed_overlap_mm3":volume_intersection(load,deck)}
    raised=load.copy()
    raised.translate(V(0,0,1.0))
    load_fit["lift_1mm_overlap_mm3"]=volume_intersection(raised,deck)
    record("Removable load peg registration and extraction",
           abs(socket_mm-pins_mm-0.25)<1e-5 and load_fit["installed_overlap_mm3"]<1e-5 and load_fit["lift_1mm_overlap_mm3"]<1e-5,load_fit)

    App.closeDocument(doc.Name)
    if rebuilt:
        independent=App.openDocument(str(rebuilt))
        independent.recompute()
        mismatches=[k for k,v in component_data_using(independent,manifest).items() if v != base[k]]
        App.closeDocument(independent.Name)
        record("Independent clean regeneration",not mismatches,mismatches)

    records.extend([
        dict(check="Physical print and curing", status="NOT RUN"),
        dict(check="Physical hardware and running trials",status="NOT RUN"),
    ])
    report={"runtime":{"FreeCAD":list(App.Version()), "OCCT":Part.OCC_VERSION},"checks":records}
    (root/"records/native_verification.json").write_text(json.dumps(report,indent=2)+"\n")
    for r in records:
        print(r["status"],r["check"], r.get("detail") if r["status"]=="FAIL" else "",flush=True)
    return all(r["status"]!="FAIL" for r in records)

def component_data_using(doc, manifest):
    result={}
    for r in manifest:
        s=doc.getObject(r["name"]).Shape
        result[r["name"]]=(len(s.Solids),round(s.Volume,6),[round(q,6) for q in dims(s)])
    return result

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    parser.add_argument("--rebuilt",type=Path)
    args=parser.parse_args()
    raise SystemExit(0 if inspect(args.root.resolve(),args.rebuilt) else 1)
