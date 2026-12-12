#!/usr/bin/python3
"""Independent, non-destructive verification of the delivered TTA FreeCAD file.

Run only after the parent has finished saving the candidate.  The input file is
never overwritten: save/reopen and edit tests use a copy in the result folder.
Uses FreeCAD itself, ordinary spreadsheet edits and ordinary document recompute.
"""
import argparse
import hashlib
import itertools
import json
import math
from pathlib import Path
import sys
import traceback
from types import SimpleNamespace

sys.path.insert(0, "/usr/lib/freecad/lib")
import FreeCAD as App
import Part


def vector(v):
    return [float(v.x), float(v.y), float(v.z)]


def close(a, b, atol=1e-6, rtol=1e-8):
    return abs(a - b) <= atol + rtol * max(abs(a), abs(b))


def fingerprint(obj):
    shape = obj.Shape
    if shape.isNull():
        return {"null": True}
    bb = shape.BoundBox
    if hasattr(shape, "CenterOfMass"):
        centre = shape.CenterOfMass
    elif shape.Solids and shape.Volume:
        centre = App.Vector()
        for solid in shape.Solids:
            centre += solid.CenterOfMass * solid.Volume
        centre = centre / shape.Volume
    else:
        centre = bb.Center
    coordinates = []
    for vertex in shape.Vertexes:
        point = []
        for value in vector(vertex.Point):
            value = round(value, 5)
            point.append(0.0 if value == 0 else value)
        coordinates.append(point)
    coordinates.sort()
    signature = hashlib.sha256(json.dumps(coordinates, separators=(",", ":")).encode()).hexdigest()
    return {
        "null": False,
        "volume": float(shape.Volume),
        "area": float(shape.Area),
        "bounds": [bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax],
        "centre": vector(centre),
        "solids": len(shape.Solids),
        "faces": len(shape.Faces),
        "edges": len(shape.Edges),
        "vertices": len(shape.Vertexes),
        "vertex_position_signature": signature,
        "signature_quantisation_mm": 1e-5,
    }


def same_geometry(a, b):
    if a.get("null") or b.get("null"):
        return a == b
    for k in ("volume", "area"):
        if not close(a[k], b[k]):
            return False
    for k in ("bounds", "centre"):
        if any(not close(x, y) for x, y in zip(a[k], b[k])):
            return False
    return all(a[k] == b[k] for k in ("solids", "faces", "edges", "vertices", "vertex_position_signature"))


def linked_name(obj):
    target = obj.LinkedObject
    if isinstance(target, (list, tuple)):
        target = target[0]
    return target.Name if target else None


def record_components(raw):
    if isinstance(raw, list):
        items = raw
    elif isinstance(raw, dict):
        items = raw.get("components", raw.get("parts", []))
        if isinstance(items, dict):
            items = list(items.values())
    else:
        raise ValueError("Unknown component manifest structure")
    if not items or not all(isinstance(x, dict) and "source_name" in x for x in items):
        raise ValueError("Every component must identify its final source_name")
    return items


def aliases(sheet):
    result = {}
    for name in ("Wheelbase", "TankDiameter", "TankWall", "JointClearance", "BearingBore", "ExplodeGap"):
        cell = sheet.getCellFromAlias(name)
        if not cell:
            raise ValueError("Missing parameter alias " + name)
        value = getattr(sheet, name)
        result[name] = {
            "cell": cell,
            "contents": sheet.getContents(cell),
            "value_mm": float(value.Value if hasattr(value, "Value") else value),
            "unit_type": value.Unit.Type if hasattr(value, "Unit") else "Dimensionless",
        }
    return result


def snapshot(doc, sources):
    return {o.Name: fingerprint(o) for o in doc.Objects
            if o.Name in sources or (o.TypeId == "App::Link" and o.Name.startswith(("A_", "E_")))}


def changed(before, after):
    return sorted(n for n in before if n not in after or not same_geometry(before[n], after[n]))


def error_states(doc):
    found = []
    for obj in doc.Objects:
        state = [str(x) for x in obj.State]
        if any(any(bad in s.lower() for bad in ("error", "invalid")) for s in state):
            found.append({"name": obj.Name, "state": state})
    return found


def geometry_audit(doc, component_rows):
    out = []
    for c in component_rows:
        name = c["source_name"]
        obj = doc.getObject(name)
        if obj is None:
            out.append({"source_name": name, "pass": False, "error": "Missing source object"})
            continue
        rec = {"source_name": name, "type": obj.TypeId, "role": c.get("role"),
               "quantity": c.get("quantity"), **fingerprint(obj)}
        rec["valid"] = not rec["null"] and obj.Shape.isValid()
        rec["single_solid"] = not rec["null"] and rec["solids"] == 1
        rec["pass"] = rec["valid"] and rec["single_solid"] and rec["volume"] > 0
        out.append(rec)
    return out


def link_audit(doc, component_rows):
    known = {c["source_name"]: c for c in component_rows}
    records = []
    for obj in doc.Objects:
        if obj.TypeId != "App::Link" or not obj.Name.startswith(("A_", "E_")):
            continue
        target_name = linked_name(obj)
        target = doc.getObject(target_name) if target_name else None
        rec = {"name": obj.Name, "source_name": target_name,
               "view": "assembled" if obj.Name.startswith("A_") else "exploded",
               "known_source": target_name in known, **fingerprint(obj)}
        rec["volume_matches_source"] = target is not None and close(obj.Shape.Volume, target.Shape.Volume)
        rec["area_matches_source"] = target is not None and close(obj.Shape.Area, target.Shape.Area)
        if target is not None:
            expected = target.Shape.copy()
            expected.Placement = obj.Placement.multiply(expected.Placement)
            rec["source_placement_position"] = vector(target.Placement.Base)
            rec["geometry_matches_placed_source"] = same_geometry(fingerprint(obj), fingerprint(SimpleNamespace(Shape=expected)))
        else:
            rec["geometry_matches_placed_source"] = False
        rec["pass"] = (rec["known_source"] and rec["volume_matches_source"] and rec["area_matches_source"]
                       and rec["geometry_matches_placed_source"])
        records.append(rec)
    counts = {}
    for name, c in known.items():
        a = sum(r["source_name"] == name and r["view"] == "assembled" for r in records)
        e = sum(r["source_name"] == name and r["view"] == "exploded" for r in records)
        quantity = int(c.get("quantity", a))
        standalone = c.get("assembly_part") is False or "not an assembly part" in str(c.get("notes", "")).lower()
        expected = 0 if standalone else quantity
        counts[name] = {"quantity": quantity, "standalone": standalone,
                        "expected_assembly_occurrences": expected,
                        "assembled": a, "exploded": e, "pass": a == e == expected}
    return {"links": records, "counts": counts,
            "pass": bool(records) and all(x["pass"] for x in records) and all(x["pass"] for x in counts.values())}


def wheelbase_pairs(doc, baseline, wheelbase):
    candidates = []
    names = [n for n in baseline if n.startswith("A_")]
    for a, b in itertools.combinations(names, 2):
        if linked_name(doc.getObject(a)) != linked_name(doc.getObject(b)):
            continue
        pa, pb = baseline[a]["centre"], baseline[b]["centre"]
        if close(abs(pa[0] - pb[0]), wheelbase, atol=1e-4) and close(pa[1], pb[1], atol=1e-4) and close(pa[2], pb[2], atol=1e-4):
            candidates.append([a, b])
    return candidates


def step_audit(folder, component_audit, links, doc=None):
    records = []
    for item in component_audit:
        path = folder / (item["source_name"] + ".step")
        rec = {"source_name": item["source_name"], "file": str(path)}
        if not path.is_file():
            rec.update({"pass": False, "error": "Missing STEP export"})
            records.append(rec)
            continue
        shape = Part.Shape()
        shape.read(str(path))
        rec.update({"valid": shape.isValid(), "solids": len(shape.Solids),
                    "volume": float(shape.Volume), "native_volume": item["volume"]})
        rec["volume_error"] = rec["volume"] - rec["native_volume"]
        rec["volume_check_pass"] = close(rec["volume"], rec["native_volume"], atol=0.001, rtol=1e-6)
        rec["accepted_by_geometric_equivalence"] = False
        if not rec["volume_check_pass"] and doc is not None:
            native = doc.getObject(item["source_name"]).Shape.copy()
            bound = native.BoundBox
            native.translate(App.Vector(-(bound.XMin + bound.XMax) / 2,
                                        -(bound.YMin + bound.YMax) / 2, -bound.ZMin))
            left = native.cut(shape)
            right = shape.cut(native)
            equivalence = {"native_minus_step_volume": 0.0 if left.isNull() else left.Volume,
                           "step_minus_native_volume": 0.0 if right.isNull() else right.Volume,
                           "native_minus_step_solids": len(left.Solids),
                           "step_minus_native_solids": len(right.Solids)}
            rec["geometric_equivalence"] = equivalence
            rec["accepted_by_geometric_equivalence"] = (equivalence["native_minus_step_solids"] == 0 and
                                                         equivalence["step_minus_native_solids"] == 0 and
                                                         abs(equivalence["native_minus_step_volume"]) < 1e-8 and
                                                         abs(equivalence["step_minus_native_volume"]) < 1e-8)
        rec["pass"] = rec["valid"] and rec["solids"] == 1 and (rec["volume_check_pass"] or rec["accepted_by_geometric_equivalence"])
        records.append(rec)
    assembly_files = list(folder.glob("*_Assembly.step"))
    assembly = {"pass": False}
    if len(assembly_files) == 1:
        shape = Part.Shape()
        shape.read(str(assembly_files[0]))
        assembled = [r for r in links["links"] if r["view"] == "assembled"]
        expected = sum(r["volume"] for r in assembled)
        sum_volume = sum(solid.Volume for solid in shape.Solids)
        assembly = {"file": str(assembly_files[0]), "valid": shape.isValid(), "solids": len(shape.Solids),
                    "expected_solids": len(assembled), "volume": sum_volume, "expected_volume": expected,
                    "volume_error": sum_volume - expected,
                    "raw_occt_compound_volume": shape.Volume,
                    "raw_compound_minus_sum_of_solids": shape.Volume - sum_volume,
                    "measurement_method": "Sum of individual solid volumes; avoids OCCT compound integration discrepancy"}
        assembly["pass"] = (assembly["valid"] and assembly["solids"] == assembly["expected_solids"]
                            and close(assembly["volume"], expected, atol=0.01, rtol=1e-6))
    else:
        assembly["error"] = "Exactly one *_Assembly.step was not found"
    return {"components": records, "assembly": assembly,
            "notes": ["STEP volume checks retain a 0.001 mm³ absolute plus 1 ppm relative allowance for each component, and 0.01 mm³ plus 1 ppm for the assembly sum.",
                      "Where a valid single solid narrowly exceeds the volume comparison, both native-minus-STEP and STEP-minus-native Boolean differences must contain no solids and zero volume within 1e-8 mm³ before geometric equivalence is accepted.",
                      "Raw OCCT compound volume is recorded separately; it may differ numerically from the sum of the exact same imported solids."],
            "pass": all(r["pass"] for r in records) and assembly["pass"]}


def interference_audit(doc, threshold=1e-5):
    objects = [o for o in doc.Objects if o.TypeId == "App::Link" and o.Name.startswith(("A_", "HW_"))]
    rows, failures = [], []
    candidates = 0
    touching = 0
    for left, right in itertools.combinations(objects, 2):
        a, b = left.Shape, right.Shape
        aa, bb = a.BoundBox, b.BoundBox
        overlap = [min(getattr(aa, axis + "Max"), getattr(bb, axis + "Max")) -
                   max(getattr(aa, axis + "Min"), getattr(bb, axis + "Min"))
                   for axis in ("X", "Y", "Z")]
        if any(x < -1e-7 for x in overlap):
            continue
        candidates += 1
        try:
            common = a.common(b)
            volume = float(common.Volume) if not common.isNull() else 0.0
            if volume > threshold:
                bound = common.BoundBox
                rows.append({"pair": [left.Name, right.Name],
                             "sources": [linked_name(left), linked_name(right)],
                             "common_volume_mm3": volume,
                             "common_bounds": [bound.XMin, bound.YMin, bound.ZMin, bound.XMax, bound.YMax, bound.ZMax],
                             "classification": "Positive volume overlap; engineering review required"})
            elif not common.isNull():
                touching += 1
        except Exception as exc:
            failures.append({"pair": [left.Name, right.Name], "error": repr(exc)})
    rows.sort(key=lambda row: row["common_volume_mm3"], reverse=True)
    return {"objects": len(objects), "bounding_box_candidates": candidates,
            "positive_volume_threshold_mm3": threshold, "positive_volume_overlaps": rows,
            "zero_volume_contact_pairs": touching, "boolean_failures": failures,
            "classification_note": "No overlap is automatically accepted. Review adhesives, mating joints, sockets and hardware clearances against the design intent."}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("model")
    parser.add_argument("manifest")
    parser.add_argument("--output", required=True)
    parser.add_argument("--step-directory")
    parser.add_argument("--interference", action="store_true")
    args = parser.parse_args()
    model = Path(args.model).resolve()
    result_dir = Path(args.output).resolve()
    result_dir.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(Path(args.manifest).read_text())
    rows = record_components(manifest)
    names = {r["source_name"] for r in rows}
    result = {"model": str(model), "model_sha256": hashlib.sha256(model.read_bytes()).hexdigest(),
              "manifest_sha256": hashlib.sha256(Path(args.manifest).read_bytes()).hexdigest(),
              "freecad_version": list(App.Version()), "exceptions": [],
              "pass_scope": "Native solid validity, link identity, parameter propagation/restoration and requested export readback. Assembly overlaps require a separate engineering judgement."}
    doc = None
    try:
        print("VERIFY opening saved native model", flush=True)
        doc = App.openDocument(str(model))
        doc.recompute()
        result["initial_error_states"] = error_states(doc)
        result["parameters"] = aliases(doc.getObject("Parameters"))
        result["components"] = geometry_audit(doc, rows)
        result["links"] = link_audit(doc, rows)
        print("VERIFY baseline solids and linked occurrences checked", flush=True)
        result["custom_proxy_objects"] = [{"name": o.Name, "type": o.TypeId}
                                           for o in doc.Objects if o.TypeId.endswith("Python") or
                                           (hasattr(o, "Proxy") and o.Proxy is not None)]
        result["object_type_counts"] = {t: sum(o.TypeId == t for o in doc.Objects)
                                        for t in sorted({o.TypeId for o in doc.Objects})}
        result["generic_part_features"] = [o.Name for o in doc.Objects if o.TypeId == "Part::Feature"]
        first = snapshot(doc, names)
        roundtrip = result_dir / "native_roundtrip.FCStd"
        print("VERIFY save, close and reopen", flush=True)
        doc.saveAs(str(roundtrip))
        App.closeDocument(doc.Name)
        doc = App.openDocument(str(roundtrip))
        doc.recompute()
        baseline = snapshot(doc, names)
        roundtrip_changes = changed(first, baseline)
        result["save_close_reopen"] = {"changed_geometry": roundtrip_changes,
                                        "error_states": error_states(doc),
                                        "pass": not roundtrip_changes and not error_states(doc)}
        params = aliases(doc.getObject("Parameters"))
        pairs = wheelbase_pairs(doc, baseline, params["Wheelbase"]["value_mm"])
        result["wheelbase_candidate_pairs"] = pairs
        expected_targets = manifest.get("verification_targets", manifest.get("parameter_tests", {})) if isinstance(manifest, dict) else {}
        expected_targets.setdefault("TankDiameter", [n for n in ("TankBarrel", "TankEndCap", "TankCradle", "RoofWalkway", "MushroomVent", "AuxiliaryRoofCover", "SingleActionManlid", "AccessLadders") if n in names])
        changes = {"Wheelbase": params["Wheelbase"]["value_mm"] + 1.0,
                   "TankDiameter": params["TankDiameter"]["value_mm"] + 0.2,
                   "TankWall": 1.2, "BearingBore": 2.1, "JointClearance": 0.2,
                   "ExplodeGap": 25.0}
        results = []
        for alias, value in changes.items():
            print("VERIFY parameter " + alias + " -> " + str(value), flush=True)
            rec = {"alias": alias, "original_mm": params[alias]["value_mm"], "edited_mm": value}
            if close(value, rec["original_mm"]):
                rec.update({"pass": False, "error": "Requested test value equals baseline"})
                results.append(rec)
                continue
            sheet = doc.getObject("Parameters")
            suffix = " mm" if params[alias]["unit_type"] == "Length" else ""
            sheet.set(params[alias]["cell"], f"{value:.12g}" + suffix)
            doc.recompute()
            after = snapshot(doc, names)
            delta = changed(baseline, after)
            source_delta = [n for n in delta if n in names]
            a_delta = [n for n in delta if n.startswith("A_")]
            e_delta = [n for n in delta if n.startswith("E_")]
            geom = geometry_audit(doc, rows)
            links = link_audit(doc, rows)
            rec.update({"changed_sources": source_delta, "changed_assembled_links": a_delta,
                        "changed_exploded_links": e_delta, "invalid_components": [r["source_name"] for r in geom if not r["pass"]],
                        "links_pass": links["pass"], "error_states": error_states(doc),
                        "geometry_deltas": {n: {"volume_before": baseline[n].get("volume"),
                                                "volume_after": after[n].get("volume"),
                                                "bounds_before": baseline[n].get("bounds"),
                                                "bounds_after": after[n].get("bounds")}
                                            for n in delta}})
            propagation = bool(a_delta and e_delta) if alias == "Wheelbase" else bool(source_delta and a_delta and e_delta)
            if alias == "ExplodeGap":
                propagation = bool(e_delta) and not source_delta and not a_delta
            if alias == "Wheelbase":
                measured = [{"objects": [a, b],
                             "before": abs(baseline[a]["centre"][0] - baseline[b]["centre"][0]),
                             "after": abs(after[a]["centre"][0] - after[b]["centre"][0])}
                            for a, b in pairs]
                rec["measured_separations"] = measured
                rec["dimension_measurement_available"] = bool(measured)
                if measured:
                    propagation = propagation and all(close(x["after"], value, atol=1e-4) for x in measured)
            targets = expected_targets.get(alias, [])
            if isinstance(targets, str):
                targets = [targets]
            rec["expected_targets"] = targets
            affected_sources = set(source_delta)
            affected_sources.update(linked_name(doc.getObject(n)) for n in a_delta + e_delta)
            rec["expected_targets_changed"] = all(n in affected_sources or n in delta for n in targets)
            rec["propagation_pass"] = propagation and rec["expected_targets_changed"]
            sheet.set(params[alias]["cell"], params[alias]["contents"])
            doc.recompute()
            restored = snapshot(doc, names)
            restoration_changes = changed(baseline, restored)
            rec["restoration_changed_geometry"] = restoration_changes
            rec["restoration_pass"] = not restoration_changes
            rec["pass"] = (rec["propagation_pass"] and rec["restoration_pass"] and not rec["invalid_components"]
                           and not rec["error_states"] and rec["links_pass"])
            results.append(rec)
            print("VERIFY parameter " + alias + " result " + str(rec["pass"]), flush=True)
        result["edit_tests"] = results
        result["final_error_states"] = error_states(doc)
        result["final_restoration_changes"] = changed(baseline, snapshot(doc, names))
        result["model_sha256_at_completion"] = hashlib.sha256(model.read_bytes()).hexdigest()
        result["input_file_unchanged"] = result["model_sha256_at_completion"] == result["model_sha256"]
        if args.step_directory:
            print("VERIFY STEP readback", flush=True)
            result["step_exports"] = step_audit(Path(args.step_directory), result["components"], result["links"], doc)
        if args.interference:
            print("VERIFY assembled component interference", flush=True)
            result["assembly_interferences"] = interference_audit(doc)
            interferences = result["assembly_interferences"]
            result["assembly_clearance_status"] = ("REVIEW_REQUIRED" if interferences["positive_volume_overlaps"] or interferences["boolean_failures"]
                                                   else "NO_POSITIVE_VOLUME_OVERLAPS_FOUND")
        result["pass"] = (all(x["pass"] for x in result["components"]) and result["links"]["pass"]
                          and result["save_close_reopen"]["pass"] and all(x["pass"] for x in results)
                          and not result["custom_proxy_objects"] and not result["initial_error_states"]
                          and not result["final_error_states"] and not result["final_restoration_changes"]
                          and result["input_file_unchanged"])
        if args.step_directory:
            result["pass"] = result["pass"] and result["step_exports"]["pass"]
        # Persist only the restored verification copy, never the delivered file.
        doc.save()
    except Exception:
        result["pass"] = False
        result["exceptions"].append(traceback.format_exc())
    finally:
        if doc is not None:
            App.closeDocument(doc.Name)
        (result_dir / "native_verification.json").write_text(json.dumps(result, indent=2))
    print(json.dumps({"pass": result.get("pass"), "output": str(result_dir / "native_verification.json"),
                      "component_count": len(result.get("components", [])),
                      "failed_components": [r["source_name"] for r in result.get("components", []) if not r["pass"]],
                      "edit_tests": [{k: r.get(k) for k in ("alias", "pass", "changed_sources", "changed_assembled_links", "changed_exploded_links", "invalid_components", "restoration_pass")} for r in result.get("edit_tests", [])],
                      "assembly_clearance_status": result.get("assembly_clearance_status"),
                      "positive_overlaps": [{k: r[k] for k in ("pair", "common_volume_mm3")} for r in result.get("assembly_interferences", {}).get("positive_volume_overlaps", [])],
                      "exceptions": result["exceptions"]}, indent=2))
    return 0 if result.get("pass") else 1


if __name__ == "__main__":
    sys.exit(main())
