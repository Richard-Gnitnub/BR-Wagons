"""Independent VBB release checks; saved native geometry is the authority.

This script never imports the model's build helpers and never saves over the
delivery document. Native and mesh tests use stock FreeCAD; exchange checks
also use NumPy. Run with /usr/bin/python3; use --meshes for STL and 3MF checks.
"""
from pathlib import Path
import argparse
import hashlib
import json
import math
import shutil
import sys
import time
import traceback
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, data):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(data, indent=2) + "\n")


def bbox(shape):
    # Ordinary OCC bounds can overestimate a trimmed spherical face by 0.15 mm.
    # Use the exact extrema API for dimensional and export-placement checks.
    b = shape.optimalBoundingBox()
    return [b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax]


def native_checks(args):
    # In particular, do not allow feature deserialisation to find our builders.
    source_dir = str(Path(__file__).parent)
    sys.path[:] = [p for p in sys.path if p not in (source_dir, "")]
    sys.path.insert(0, "/usr/lib/freecad-python3/lib")
    import FreeCAD as App
    import Part
    import Sketcher
    path = Path(args.file).resolve()
    started = time.time()
    evidence = ROOT / "evidence"
    outpath = evidence / ("body_independent_validation.json" if "body_test" in path.name else "independent_validation.json")
    report = {"file": str(path), "sha256": sha(path), "runtime": App.Version(),
              "occ": Part.OCC_VERSION, "status": "RUNNING", "checks": [],
              "method": "Close and reopen a file copy in stock FreeCAD, with project source directory removed from import path. No build helper is imported.",
              "physical_checks": "NOT RUN: printer, resin, bought-item fits, rolling/curve trials and PreForm support validation."}
    write_json(outpath, report)
    work = evidence / "validation_work"
    work.mkdir(exist_ok=True)
    copied = work / path.name
    shutil.copy2(path, copied)
    d = None

    def check(name, passed, **facts):
        entry = dict(name=name, passed=bool(passed), **facts)
        report["checks"].append(entry)
        print(json.dumps(entry), flush=True)
        return passed

    def near(name, measured, expected, tol=0.001):
        return check(name, abs(measured - expected) <= tol, measured=measured, expected=expected, tolerance=tol)

    def metrics(o):
        q = o.Shape
        return {"name": o.Name, "label": o.Label, "type": o.TypeId,
                "valid": (not q.isNull()) and q.isValid(), "solids": len(q.Solids),
                "volume_mm3": q.Volume, "bbox": bbox(q)}

    try:
        first = App.openDocument(str(copied))
        # Preserve the restored on-disk shape state before an explicit recompute.
        # This catches dimensional expressions that change when serialised and
        # parsed again, such as a literal quantity raised to a power.
        restored_part_volumes = {o.PartID: o.Shape.Volume for o in first.Objects
                                 if "PartID" in o.PropertiesList and hasattr(o, "Shape")}
        first.recompute()
        App.closeDocument(first.Name)
        d = App.openDocument(str(copied))
        for o in d.Objects:
            o.enforceRecompute()
        d.recompute()
        print("REOPENED_AND_RECOMPUTED", len(d.Objects), flush=True)
        p = d.getObject("Parameters")
        all_parts = {o.PartID: o for o in d.Objects if "PartID" in o.PropertiesList}
        manifest=json.loads((ROOT/"evidence"/"build_manifest.json").read_text())
        coupons={x["id"] for x in manifest["parts"] if x.get("coupon")}
        reference_ids={x["id"] for x in manifest.get("references",[])}
        components={k:o for k,o in all_parts.items() if k not in reference_ids}
        vehicle_parts={k:o for k,o in components.items() if k not in coupons}
        link_parts={k:o for k,o in all_parts.items() if k not in coupons}
        body_only = "Headstock_A" not in vehicle_parts
        report["body_only"] = body_only
        report["coupon_ids"]=sorted(coupons)
        report["reference_ids"]=sorted(reference_ids)
        report["parts"] = {ident: metrics(o) for ident, o in components.items()}
        settled_deltas = {k: o.Shape.Volume-restored_part_volumes[k]
                          for k, o in all_parts.items()}
        check("saved component volumes remain stable through enforced recompute",
              all(abs(v)<1e-5 for v in settled_deltas.values()),
              volume_deltas_mm3=settled_deltas,
              maximum_absolute_delta_mm3=max(abs(v) for v in settled_deltas.values()))
        if hasattr(p, "AxleboxDomeRise") and d.getObject("AxleboxDomeSphereAL") is not None:
            rise = float(p.AxleboxDomeRise.Value)
            expected_radius = (1.55*1.55+rise*rise)/(2*rise)
            dome_radii = {}
            for tag in ("AL", "AR", "BL", "BR"):
                dome = d.getObject("AxleboxDomeSphere"+tag)
                dome_radii[tag] = max(f.Surface.Radius for f in dome.Shape.Faces
                                      if hasattr(f.Surface, "Radius"))
            check("axlebox dome geometry preserves explicit quantity multiplication",
                  all(abs(r-expected_radius)<1e-8 for r in dome_radii.values()),
                  measured_radii_mm=dome_radii, expected_radius_mm=expected_radius,
                  dome_rise_mm=rise)
        check("printable components reopen as valid single solids", bool(components) and all(v["valid"] and v["solids"] == 1 for v in report["parts"].values()), count=len(components))
        bad = [{"name": o.Name, "state": list(o.State), "status": o.getStatusString()}
               for o in d.Objects if any(x in o.State for x in ("Error", "Invalid"))]
        check("no native feature errors", not bad, errors=bad)
        proxy = [{"name": o.Name, "type": o.TypeId} for o in d.Objects
                 if "Python" in o.TypeId or ("Proxy" in o.PropertiesList and getattr(o, "Proxy", None) is not None)]
        imported = [x for x in ("native", "vbb_body", "vbb_chassis", "build_vbb") if x in sys.modules]
        check("no custom feature proxies or builder imports", not proxy and not imported, proxy_objects=proxy, imported_builder_modules=imported)
        sketches = [{"name": o.Name, "fully_constrained": o.FullyConstrained} for o in d.Objects if o.TypeId == "Sketcher::SketchObject"]
        check("native outline sketches fully constrained", all(x["fully_constrained"] for x in sketches), sketches=sketches)
        links = [o for o in d.Objects if o.TypeId == "App::Link" and o.Name.startswith(("Assembled_", "Exploded_"))]
        links_ok = len(links) == 2 * len(link_parts) and all(o.getLinkedObject() in link_parts.values() for o in links)
        check("assembled and exploded links share authoritative components", links_ok, links=len(links), vehicle_printable_components=len(vehicle_parts), reference_components=len(reference_ids), separate_coupons=len(coupons))
        import xml.etree.ElementTree as ET
        with zipfile.ZipFile(path) as archive:
            gui=ET.fromstring(archive.read("GuiDocument.xml"))
        gui_providers={o.attrib["name"]:o for o in gui.findall(".//ViewProvider")}
        display=[]
        for ident,o in components.items():
            provider=gui_providers[o.Name]
            vals={q.attrib["name"]:list(q)[0].attrib.get("value") for q in provider.findall("Properties/Property") if len(q)}
            display.append({"part":ident,"deviation":float(vals["Deviation"]),"angular_deflection_degrees":float(vals["AngularDeflection"])})
        check("explicit display tessellation saved",all(abs(v["deviation"]-0.01)<1e-8 and abs(v["angular_deflection_degrees"]-5)<1e-8 for v in display),settings=display,
              caveat="Saved GUI metadata checked; this does not claim successful OpenGL viewport rendering.")
        body = components["01_BodyShell"]
        roof = components["02_Roof"]
        near("roof overall width", roof.Shape.optimalBoundingBox().YLength, 2692/76.2)
        near("roof crown above rail", roof.Shape.optimalBoundingBox().ZMax, 3746/76.2)
        if not body_only:
            # The published datum is the beam face, not its projecting bolt
            # heads or lower bracket. Measure the actual native web faces.
            a = d.getObject("HeadstockWebA").Shape.optimalBoundingBox()
            b = d.getObject("HeadstockWebB").Shape.optimalBoundingBox()
            near("length over headstock beam faces", b.XMax-a.XMin, 10211/76.2)
            buffers = [v for k, v in components.items() if k.startswith("Hydraulic_Buffer_")]
            near("length over buffers", max(o.Shape.BoundBox.XMax for o in buffers)-min(o.Shape.BoundBox.XMin for o in buffers), 11251/76.2)
            near("floor top above rail", components["Structural_Floor"].Shape.BoundBox.ZMax,1194/76.2)
            for k in ("Hydraulic_Buffer_AL", "Hydraulic_Buffer_AR"):
                near(k+" centre above rail", components[k].Shape.optimalBoundingBox().Center.z, 1054/76.2)
                near(k+" head diameter", components[k].Shape.optimalBoundingBox().YLength,457/76.2)
            near("buffer lateral spacing", components["Hydraulic_Buffer_AR"].Shape.BoundBox.Center.y-components["Hydraulic_Buffer_AL"].Shape.BoundBox.Center.y,1714/76.2)
        wheels = [o for o in d.Objects if o.Name.startswith("BoughtWheel")]
        near("bought wheel envelope tread diameter", wheels[0].Shape.BoundBox.XLength,12.5)
        wheel_x = [o.Shape.BoundBox.Center.x for o in wheels]
        near("wheelbase from bought wheel envelopes",max(wheel_x)-min(wheel_x),6325/76.2)

        collisions=[]
        boxes={k:o.Shape.BoundBox for k,o in vehicle_parts.items()}
        pairs=list(vehicle_parts.items())
        for i,(ka,oa) in enumerate(pairs):
            for kb,ob in pairs[i+1:]:
                aa,bb=boxes[ka],boxes[kb]
                if not all(min(getattr(aa,u+"Max"),getattr(bb,u+"Max"))-max(getattr(aa,u+"Min"),getattr(bb,u+"Min"))>1e-7 for u in "XYZ"):
                    continue
                v=oa.Shape.common(ob.Shape).Volume
                if v>1e-6:collisions.append({"a":ka,"b":kb,"overlap_mm3":v})
        check("separate printable components do not penetrate",not collisions,collisions=collisions)
        bought_collisions=[]
        bought=[o for o in d.Objects if o.Name.startswith(("BoughtWheel","BoughtFlange","BoughtAxle"))]
        for env in bought:
            eb=env.Shape.BoundBox
            for k,o in vehicle_parts.items():
                bb=boxes[k]
                if not all(min(getattr(eb,u+"Max"),getattr(bb,u+"Max"))-max(getattr(eb,u+"Min"),getattr(bb,u+"Min"))>1e-7 for u in "XYZ"):
                    continue
                v=env.Shape.common(o.Shape).Volume
                if v>1e-6:bought_collisions.append({"envelope":env.Name,"part":k,"overlap_mm3":v})
        hard=[x for x in bought_collisions if not (x["envelope"].startswith("BoughtAxle") and x["part"].startswith("Bearing_Block_"))]
        check("wheel and flange envelopes clear printed components",not hard,collisions=hard,
              conservative_axle_tip_overlaps=[x for x in bought_collisions if x not in hard],
              caveat="Bought axle tips are represented as full cylinders, not actual tapered pinpoints. Bearing and axle physical fits remain unverified.")

        if not args.no_edits:
            def value(k):
                v=getattr(p,k)
                return float(v.Value if hasattr(v,"Value") else v)
            def cell(k):
                address=p.getCellFromAlias(k)
                if not address:raise KeyError(k)
                return address
            def wall_width():
                y=value("BodyWidth")/2
                z=value("FloorHeight")+1.7
                line=Part.makeLine(App.Vector(10,y-2,z),App.Vector(10,y+0.8,z))
                return sum(e.Length for e in body.Shape.common(line).Edges)
            def recess_width():
                y=value("BodyWidth")/2-value("RecessDepth")/2
                z=value("FloorHeight")+value("RecessBottom")+value("RecessHeight")-0.8
                candidates=[o for o in d.Objects if "LatchWell1" in o.Name and o.Shape.BoundBox.Center.y>0]
                xc=candidates[0].Shape.BoundBox.Center.x
                line=Part.makeLine(App.Vector(xc-4,y,z),App.Vector(xc+4,y,z))
                edges=body.Shape.common(line).Edges
                intervals=sorted((min(v.Point.x for v in e.Vertexes),max(v.Point.x for v in e.Vertexes)) for e in edges)
                return max(intervals[i+1][0]-intervals[i][1] for i in range(len(intervals)-1))
            def state():
                return {"parts":{k:metrics(o) for k,o in components.items()},
                        "wheel_centres":[o.Shape.BoundBox.Center.x for o in wheels],
                        "links":{o.Name:{"bbox":bbox(o.Shape),"placement":[o.LinkPlacement.Base.x,o.LinkPlacement.Base.y,o.LinkPlacement.Base.z]} for o in links},
                        "wall_width":wall_width(),"recess_width":recess_width()}
            baseline=state()
            report["edit_tests"]=[]
            for alias,new_value in [("Wheelbase",value("Wheelbase")+1),("WallThickness",1.05),("RecessWidth",4.0),("JointClearance",0.2),("RoofRise",5.5),("Explode",1.3)]:
                addr=cell(alias);old=p.getContents(addr);before=value(alias)
                print("EDIT",alias,before,"TO",new_value,flush=True)
                p.set(addr,str(new_value)+( "" if alias=="Explode" else " mm"))
                d.recompute()
                after=state()
                ok=all(x["valid"] and x["solids"]==1 for x in after["parts"].values())
                measurements={}
                if alias=="Wheelbase":
                    movements=[b-a for a,b in zip(baseline["wheel_centres"],after["wheel_centres"])]
                    ok=ok and all(abs(abs(x)-0.5)<1e-5 for x in movements)
                    movements_parts={k:after["parts"][k]["bbox"][0]-baseline["parts"][k]["bbox"][0] for k in components if k.startswith(("Bearing_Block_","Suspension_","Tread_Brakes_"))}
                    ok=ok and all(abs(abs(x)-0.5)<1e-5 for x in movements_parts.values())
                    measurements={"wheel_centres_delta_mm":movements,"running_gear_x_delta_mm":movements_parts}
                elif alias=="WallThickness":
                    ok=ok and abs(after["wall_width"]-new_value)<1e-5 and after["parts"]["01_BodyShell"]["volume_mm3"]>baseline["parts"]["01_BodyShell"]["volume_mm3"]
                    measurements={"actual_wall_line_width_mm":after["wall_width"],"body_volume_delta_mm3":after["parts"]["01_BodyShell"]["volume_mm3"]-baseline["parts"]["01_BodyShell"]["volume_mm3"]}
                elif alias=="RecessWidth":
                    ok=ok and abs(after["recess_width"]-new_value)<1e-5 and after["parts"]["01_BodyShell"]["volume_mm3"]<baseline["parts"]["01_BodyShell"]["volume_mm3"]
                    measurements={"actual_recess_line_width_mm":after["recess_width"],"body_volume_delta_mm3":after["parts"]["01_BodyShell"]["volume_mm3"]-baseline["parts"]["01_BodyShell"]["volume_mm3"]}
                elif alias=="JointClearance":
                    delta=after["parts"]["01_BodyShell"]["bbox"][5]-baseline["parts"]["01_BodyShell"]["bbox"][5]
                    rv=after["parts"]["02_Roof"]["volume_mm3"]-baseline["parts"]["02_Roof"]["volume_mm3"]
                    ok=ok and abs(delta+(new_value-before))<0.005 and rv<0
                    measurements={"body_crown_delta_mm":delta,"roof_volume_delta_mm3":rv}
                elif alias=="RoofRise":
                    dzmin=after["parts"]["02_Roof"]["bbox"][2]-baseline["parts"]["02_Roof"]["bbox"][2]
                    dzmax=after["parts"]["02_Roof"]["bbox"][5]-baseline["parts"]["02_Roof"]["bbox"][5]
                    ok=ok and abs(dzmin+(new_value-before))<0.002 and abs(dzmax)<0.001
                    measurements={"roof_lower_edge_delta_mm":dzmin,"crown_delta_mm":dzmax}
                else:
                    changed=[];fixed=[]
                    for name,b in baseline["links"].items():
                        a=after["links"][name]
                        target=[v*new_value/before for v in b["placement"]]
                        if name.startswith("Exploded_"):
                            pos_ok=max(abs(x-y) for x,y in zip(a["placement"],target))<1e-6
                            # Check the actual linked geometry translates too.
                            for axis in range(3):
                                expected=target[axis]-b["placement"][axis]
                                pos_ok=pos_ok and abs((a["bbox"][axis]-b["bbox"][axis])-expected)<1e-5
                            changed.append(pos_ok)
                        else:fixed.append(max(abs(x-y) for x,y in zip(a["bbox"],b["bbox"]))<1e-5)
                    ok=ok and all(changed) and all(fixed)
                    measurements={"exploded_link_geometry_updated":all(changed),"assembled_geometry_unchanged":all(fixed)}
                edit={"parameter":alias,"baseline":before,"trial":new_value,"passed":bool(ok),"measured":measurements}
                report["edit_tests"].append(edit);print(json.dumps(edit),flush=True)
                p.set(addr,old);d.recompute()
                restored=state()
                restored_ok=all(abs(restored["parts"][k]["volume_mm3"]-baseline["parts"][k]["volume_mm3"])<1e-4 and max(abs(x-y) for x,y in zip(restored["parts"][k]["bbox"],baseline["parts"][k]["bbox"]))<1e-5 for k in components)
                edit["restored_geometry"]=restored_ok
                if not restored_ok:raise RuntimeError("Restoration mismatch after "+alias)
                write_json(outpath,report)
            check("representative native edits propagate and restore",all(x["passed"] and x["restored_geometry"] for x in report["edit_tests"]))

        step=ROOT/"exports"/"VBB_R02_assembled.step"
        if step.exists() and not body_only:
            q=Part.read(str(step))
            expected=sum(o.Shape.Volume for o in vehicle_parts.values())
            report["step"]={"sha256":sha(step),"valid":q.isValid(),"solids":len(q.Solids),"volume_mm3":q.Volume,"native_volume_sum_mm3":expected,"bbox":bbox(q)}
            check("STEP reimport preserves solids and volume",q.isValid() and len(q.Solids)==len(vehicle_parts) and abs(q.Volume-expected)<max(0.01,expected*1e-6),**report["step"])
        else:report["step"]={"status":"NOT RUN"}
        report["status"]="PASS" if all(x["passed"] for x in report["checks"]) else "FAIL"
    except Exception:
        report["status"]="ERROR";report["exception"]=traceback.format_exc();print(report["exception"],flush=True)
    finally:
        if d is not None:App.closeDocument(d.Name)
        report["elapsed_seconds"]=time.time()-started
        report["source_file_unchanged"]=sha(path)==report["sha256"]
        if not report["source_file_unchanged"]:report["status"]="STALE_SOURCE_CHANGED_DURING_VALIDATION"
        write_json(outpath,report)
        print("VALIDATION_RESULT",str(outpath),report["status"],flush=True)
    return 0 if report["status"]=="PASS" else 1


def mesh_checks(args):
    import numpy as np
    import struct
    sys.path.insert(0,"/usr/lib/freecad-python3/lib")
    import FreeCAD as App
    import Mesh
    import xml.etree.ElementTree as ET
    class AuditedMesh:
        def __init__(self,path=None,vertices=None,faces=None):
            # Keep indexed 3MF topology intact. The triangle-list constructor
            # can duplicate points even for exact, otherwise valid STL facets.
            self.mesh=Mesh.Mesh(str(path)) if path is not None else None
            if self.mesh is not None:
                raw_vertices,raw_faces=self.mesh.Topology
                self.vertices=np.array([tuple(v) for v in raw_vertices])
                self.faces=np.array(raw_faces,dtype=np.int64)
            else:
                self.vertices=np.asarray(vertices)
                self.faces=np.asarray(faces,dtype=np.int64)
            self.bounds=np.vstack((self.vertices.min(0),self.vertices.max(0)))
            self.extents=np.ptp(self.vertices,axis=0)
            self.components=self.mesh.countComponents() if self.mesh is not None else None
            edges=np.vstack((self.faces[:,[0,1]],self.faces[:,[1,2]],self.faces[:,[2,0]]))
            canonical=np.sort(edges,axis=1)
            _,inverse,counts=np.unique(canonical,axis=0,return_inverse=True,return_counts=True)
            balance=np.bincount(inverse,weights=np.where(edges[:,0]<edges[:,1],1,-1),minlength=len(counts))
            self.is_watertight=bool(np.all(counts==2)) and (self.mesh is None or (self.mesh.isSolid() and not self.mesh.hasNonManifolds()))
            self.is_winding_consistent=bool(np.all(counts==2) and np.all(balance==0))
            triangles=self.vertices[self.faces]
            self.volume=float(np.einsum('ij,ij->i',triangles[:,0],np.cross(triangles[:,1],triangles[:,2])).sum()/6)
    manifest=json.loads((ROOT/"evidence"/"build_manifest.json").read_text())
    manifest_by_id={p["id"]:p for p in manifest["parts"]}
    retained_imports={}
    if args.three_mf_import_evidence:
        evidence_path=Path(args.three_mf_import_evidence)
        retained_imports={p["file"]:p for p in json.loads(evidence_path.read_text())}
    native_path=ROOT/"evidence"/"independent_validation.json"
    native=json.loads(native_path.read_text())
    result={"native_sha256":native["sha256"],"files":[],"three_mf":[],"status":"RUNNING"}
    if args.three_mf_only:
        prior=json.loads((ROOT/"evidence"/"mesh_exchange_validation.json").read_text())
        assert prior["native_sha256"]==native["sha256"],"Prior STL checks refer to another native release."
        assert len(prior["files"])==len(manifest["parts"]) and all(p["passed"] and sha(ROOT/p["path"])==p["sha256"] for p in prior["files"]),"STL inputs changed or did not previously pass."
        result["files"]=prior["files"]
        result["stl_check_basis"]="Retained passing independent STL checks after verifying every current STL hash unchanged; only 3MF serialisation changed."
    for part in ([] if args.three_mf_only else manifest["parts"]):
        path=ROOT/part["stl"]
        mesh=AuditedMesh(path=path)
        expected=native["parts"][part["id"]]
        eb=np.array(expected["bbox"]);sizes=eb[3:]-eb[:3]
        rotation=part.get("print_rotation_axis_angle")
        if rotation:
            import itertools
            corners=np.array(list(itertools.product(*[(eb[i],eb[i+3]) for i in range(3)])))
            rot=App.Rotation(App.Vector(*rotation[:3]),rotation[3])
            rotated=np.array([tuple(rot.multVec(App.Vector(*p))) for p in corners])
            sizes=np.ptp(rotated,axis=0)
        volume_error=abs(mesh.volume-expected["volume_mm3"])/expected["volume_mm3"]
        dimensions_error=float(np.max(np.abs(mesh.extents-sizes)))
        row={"id":part["id"],"path":str(path.relative_to(ROOT)),"sha256":sha(path),"watertight":bool(mesh.is_watertight),"winding_consistent":bool(mesh.is_winding_consistent),"connected_components":mesh.components,"positive_volume":bool(mesh.volume>0),"volume_mm3":float(mesh.volume),"volume_relative_error":float(volume_error),"dimensions_max_error_mm":dimensions_error,"minimum_z_mm":float(mesh.bounds[0,2]),"triangles":len(mesh.faces)}
        row["passed"]=row["watertight"] and row["winding_consistent"] and row["connected_components"]==1 and row["positive_volume"] and volume_error<0.02 and dimensions_error<0.012 and abs(row["minimum_z_mm"])<0.01
        result["files"].append(row)
        print(json.dumps(row),flush=True)
    for path in sorted((ROOT/"exports").glob("*.3mf")):
        file_hash=sha(path)
        if retained_imports:
            native_import=retained_imports[path.name].copy()
            assert native_import["sha256"]==file_hash,"Retained native 3MF import refers to changed geometry."
            assert native_import["import_method"]=="FreeCAD Mesh.Mesh(3MF path)","Unsupported retained import method."
            native_import["basis"]="Retained executed stock 3MF file-import probe; current file SHA256 verified unchanged."
        else:
            imported=Mesh.Mesh(str(path))
            native_import={"file":path.name,"sha256":file_hash,"import_method":"FreeCAD Mesh.Mesh(3MF path)",
                           "solid":imported.isSolid(),"nonmanifolds":imported.hasNonManifolds(),
                           "components":imported.countComponents(),"points":imported.CountPoints,"facets":imported.CountFacets}
            del imported
        with zipfile.ZipFile(path) as z:
            model_names=[n for n in z.namelist() if n.endswith(".model")]
            objects=[];units=[];build_items=0;bad_triangles=[]
            for name in model_names:
                doc=ET.fromstring(z.read(name));units.append(doc.attrib.get("unit","millimeter"))
                ns={"m":doc.tag.split("}")[0].strip("{")}
                for obj in doc.findall(".//m:object",ns):
                    mesh=obj.find("m:mesh",ns)
                    if mesh is None:continue
                    verts=mesh.findall("m:vertices/m:vertex",ns);tris=mesh.findall("m:triangles/m:triangle",ns)
                    vertices=np.array([[float(v.attrib[k]) for k in ("x","y","z")] for v in verts])
                    triangles=np.array([[int(t.attrib[k]) for k in ("v1","v2","v3")] for t in tris])
                    invalid=bool(np.any(triangles<0) or np.any(triangles>=len(vertices)))
                    if invalid:bad_triangles.append(obj.attrib["id"])
                    m=None if invalid else AuditedMesh(vertices=vertices,faces=triangles)
                    item={"name":obj.attrib.get("name"),"id":obj.attrib["id"],"vertices":len(verts),"triangles":len(tris),
                          "watertight":False if m is None else bool(m.is_watertight),
                          "winding_consistent":False if m is None else bool(m.is_winding_consistent),
                          "positive_volume":False if m is None else bool(m.volume>0),
                          "volume_mm3":None if m is None else float(m.volume)}
                    # Exchange identity check, not a repeat of STL geometry tests:
                    # every XML facet must reproduce its unchanged source float32
                    # values, in the original facet order, without any tolerance.
                    source_part=manifest_by_id[item["name"]]
                    data=(ROOT/source_part["stl"]).read_bytes()
                    n=struct.unpack_from("<I",data,80)[0]
                    dtype=np.dtype([("normal","<f4",(3,)),("vertices","<f4",(3,3)),("attribute","<u2")])
                    source_triangles=np.frombuffer(data,dtype=dtype,count=n,offset=84)["vertices"]
                    exact=not invalid and n==len(triangles)
                    max_error=0.0
                    if exact:
                        for start in range(0,n,65536):
                            xml_triangles=vertices[triangles[start:start+65536]]
                            original=source_triangles[start:start+65536]
                            exact &= bool(np.array_equal(xml_triangles.astype(np.float32),original))
                            max_error=max(max_error,float(np.max(np.abs(xml_triangles-original))))
                    item["exact_source_float32_facets"]=bool(exact)
                    item["xml_max_coordinate_error_mm"]=max_error
                    item["topology_method"]="Direct indexed XML edge incidence and orientation; native file importer checked separately for the whole plate."
                    item["passed"]=not invalid and item["watertight"] and item["winding_consistent"] and item["positive_volume"] and exact
                    del source_triangles,data
                    objects.append(item)
                build_items+=len(doc.findall("m:build/m:item",ns))
            native_import["passed"]=bool(native_import["solid"] and not native_import["nonmanifolds"] and native_import["components"]==len(objects) and native_import["facets"]==sum(o["triangles"] for o in objects))
            row={"path":str(path.relative_to(ROOT)),"sha256":file_hash,"units":units,"mesh_objects":objects,"build_items":build_items,"bad_triangle_objects":bad_triangles,"native_import":native_import}
            row["passed"]=bool(objects) and all(u=="millimeter" for u in units) and build_items==len(objects) and not bad_triangles and all(o["passed"] for o in objects) and native_import["passed"]
            result["three_mf"].append(row)
    result["status"]="PASS" if all(x["passed"] for x in result["files"]+result["three_mf"]) else "FAIL"
    result["three_mf_status"]="CHECKED" if result["three_mf"] else "NOT AVAILABLE AT VALIDATION TIME"
    result["native_current"]=sha(ROOT/"VBB_R02.FCStd")==native["sha256"]
    if retained_imports:
        result["retained_native_3mf_import_evidence"]={"path":str(evidence_path),"sha256":sha(evidence_path),"method":"Executed file importer results retained by matching each final 3MF SHA256; XML checks executed in this run."}
    write_json(ROOT/"evidence"/"mesh_exchange_validation.json",result)
    print("MESH_VALIDATION",result["status"],flush=True)
    return 0 if result["status"]=="PASS" else 1


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--file",default=str(ROOT/"VBB_R02.FCStd"))
    parser.add_argument("--no-edits",action="store_true")
    parser.add_argument("--meshes",action="store_true")
    parser.add_argument("--three-mf-only",action="store_true",help="Recheck 3MF after requiring unchanged, already passing STL hashes.")
    parser.add_argument("--three-mf-import-evidence",help="Reuse an executed stock 3MF file-import probe only when each current 3MF SHA256 matches; still run independent XML topology and exact source-facet checks.")
    parsed=parser.parse_args()
    sys.exit(mesh_checks(parsed) if parsed.meshes or parsed.three_mf_only else native_checks(parsed))
