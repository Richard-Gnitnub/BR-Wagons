#!/usr/bin/env python3
"""Build the Holdall engineering guide and verification report from saved records.

Run with the normal Python environment (WeasyPrint required for PDF):
    python3 source/make_reports.py

This script never opens, alters or certifies the FreeCAD model. It reads the
actual build/verification records, embeds project-generated views in the HTML,
and prints the same HTML to PDF. Missing checks stay NOT RUN. It does not include
reference photographs, install fonts, access the network or require a custom
FreeCAD Python proxy. Run it again after final verification and rendering.
"""
from __future__ import annotations

import argparse
import base64
import csv
import datetime as dt
import hashlib
import html
import json
import math
import re
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
STATUSES = {"PASS", "FAIL", "NOT RUN", "NOT APPLICABLE"}


def load(name: str, fallback: Any = None) -> Any:
    p = ROOT / "records" / name
    return json.loads(p.read_text()) if p.exists() else fallback


def esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


def prose(value: Any) -> str:
    """Repair spacing in terse engineering source notes without altering data."""
    s = str(value)
    s = re.sub(r"(?<=[a-z])(?=[A-Z][a-z])", " ", s)
    s = re.sub(r"(?<=[a-z])(?=\d)", " ", s)
    s = re.sub(r"(?<=\d)(?=[a-z])", " ", s)
    s = re.sub(r"(?<=[.;:])(?=[A-Za-z])", " ", s)
    s = s.replace("+/-", "±").replace(" frombelow", " from below")
    return esc(s)


def human_key(key: str) -> str:
    return str(key).replace("_", " ").replace(" mm3", " mm³")


def number(value: Any, places: int = 3) -> str:
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, (float, int)):
        if not math.isfinite(value):
            return str(value)
        if places and 0 < abs(value) < 10 ** (-places):
            return f"{value:.3e}"
        return f"{value:,.{places}f}".rstrip("0").rstrip(".") if places else f"{value:,}"
    return str(value)


def compact(value: Any, depth: int = 0) -> str:
    """Readable, complete small verification evidence; large rows stay in JSON."""
    if value is None:
        return "—"
    if isinstance(value, (int, float, bool)):
        return esc(number(value, 6))
    if isinstance(value, dict):
        items = []
        for k, v in value.items():
            items.append(f"<span class='evidence-key'>{esc(human_key(k))}:</span> {compact(v, depth+1)}")
        return "<br>".join(items)
    if isinstance(value, list):
        if not value:
            return "none"
        if all(not isinstance(x, (list, dict)) for x in value):
            return "; ".join(compact(x, depth+1) for x in value)
        return "<br>".join(compact(x, depth+1) for x in value)
    text_value = str(value)
    if re.fullmatch(r"[0-9a-fA-F]{32,64}", text_value) or text_value.startswith(("https://", "http://")):
        return esc(text_value)
    if " " not in text_value and ("/" in text_value or text_value.endswith((".json", ".csv", ".FCStd", ".step", ".stl", ".3mf", ".png", ".py"))):
        return esc(text_value)
    return prose(text_value)


def para(text: str, cls: str = "") -> str:
    return f"<p{(' class='+repr(cls)) if cls else ''}>{text}</p>"


def table(headers: list[str], rows: list[list[Any]], cls: str = "") -> str:
    if not rows:
        return para("No completed record was available at report generation. Status: <strong>NOT RUN</strong>.", "notice")
    head = "".join(f"<th>{x}</th>" for x in headers)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in rows)
    return f"<table class='{cls}'><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def bullet(items: list[str]) -> str:
    return "<ul>" + "".join(f"<li>{x}</li>" for x in items) + "</ul>"


def section(title: str, content: str, ident: str = "", newpage: bool = False) -> str:
    return f"<section id='{esc(ident)}' class='{'newpage' if newpage else ''}'><h2>{esc(title)}</h2>{content}</section>"


def badge(status: str) -> str:
    s = status if status in STATUSES else "NOT RUN"
    return f"<span class='status {s.lower().replace(' ', '-')}'>{esc(s)}</span>"


def part_id(value: str) -> str:
    return "<span class='part-id'>" + esc(value).replace("_", "_<wbr>") + "</span>"


CSS = """
@page { size: A4; margin: 17mm 18mm 18mm;
 @top-left { content: 'BR 3D MODELS  /  NORSK HYDRO HOLDALL R01'; font-family: 'Nimbus Sans', sans-serif; font-size: 7.5pt; color: #4e5d64; }
 @bottom-left { content: 'OO 1:76.2  ·  Engineering candidate'; font-family: 'Nimbus Sans', sans-serif; font-size: 7.5pt; color: #4e5d64; }
 @bottom-right { content: counter(page) ' / ' counter(pages); font-family: 'Nimbus Sans', sans-serif; font-size: 7.5pt; color: #4e5d64; }
}
@page:first { @top-left { content: ''; } }
* { box-sizing: border-box; }
html { background: #e8edef; }
body { font-family: 'Nimbus Sans', Arial, sans-serif; font-size: 10pt; line-height: 1.36; color: #16252c; margin: 0 auto; background: white; }
main { max-width: 185mm; margin: auto; }
h1 { font-size: 30pt; line-height: 1.05; font-weight: 700; color: #003b5c; margin: 7mm 0 3mm; }
h2 { font-size: 17pt; line-height: 1.14; color: #003b5c; border-top: 2.5pt solid #003b5c; padding-top: 3mm; margin: 8mm 0 3mm; break-after: avoid; }
h3 { font-size: 11.5pt; line-height: 1.2; color: #003b5c; margin: 5mm 0 2mm; break-after: avoid; }
p { margin: 0 0 3mm; orphans: 3; widows: 3; }
ul, ol { margin: 2mm 0 4mm; padding-left: 5mm; }
li { margin-bottom: 1.5mm; }
.kicker { letter-spacing: 1.2pt; font-size: 10pt; color: #003b5c; margin: 3mm 0; }
.subtitle { font-size: 16pt; line-height: 1.2; color: #40545e; }
.strap { background: #003b5c; color: white; padding: 4mm 5mm; margin: 5mm 0; font-size: 11pt; }
.notice { border-left: 3pt solid #b94d32; padding: 3mm 4mm; background: #f6eee9; margin: 4mm 0; }
.neutral { background: #edf1f2; border-left-color: #8a999f; }
.small { font-size: 8.5pt; line-height: 1.3; }
.muted { color: #526670; }
.newpage { break-before: auto; }
#scope, #views, #assembly, #sources { break-before: page; }
section { margin-bottom: 4mm; }
table { border-collapse: collapse; width: 100%; margin: 3mm 0 5mm; table-layout: fixed; font-size: 8.5pt; line-height: 1.28; }
thead { display: table-header-group; }
tr { break-inside: avoid; }
th { text-align: left; vertical-align: top; color: white; background: #003b5c; padding: 2.3mm; font-weight: 700; }
td { padding: 2.1mm 2.3mm; border-bottom: .45pt solid #c8d1d6; vertical-align: top; overflow-wrap: anywhere; }
tbody tr:nth-child(even) { background: #f0f3f4; }
.identity th:nth-child(1) { width: 23%; }
.identity th:nth-child(2) { width: 31%; }
.identity th:nth-child(3) { width: 46%; }
.dimensions th:nth-child(1) { width: 30%; }
.dimensions th:nth-child(2) { width: 16%; }
.dimensions th:nth-child(3) { width: 16%; }
.dimensions th:nth-child(4) { width: 38%; }
.parts th:nth-child(1) { width: 27%; }
.parts th:nth-child(2) { width: 12%; }
.parts th:nth-child(3) { width: 19%; }
.parts th:nth-child(4) { width: 42%; }
.checks th:nth-child(1) { width: 22%; }
.checks th:nth-child(2) { width: 14%; }
.checks th:nth-child(3) { width: 64%; }
.fit th:nth-child(1) { width: 26%; }
.fit th:nth-child(2) { width: 24%; }
.fit th:nth-child(3) { width: 50%; }
.materials th:nth-child(1) { width: 24%; }
.materials th:nth-child(2) { width: 16%; }
.materials th:nth-child(3) { width: 60%; }
.status { font-weight: 700; }
.pass { color: #215541; }
.fail { color: #a72c23; }
.not-run { color: #8a4b17; }
.not-applicable { color: #526670; }
.evidence-key { color: #435e6b; }
.part-id { font-size: 8.5pt; }
code, pre { font-family: 'Nimbus Mono PS', monospace; font-size: 8.5pt; }
pre { padding: 3mm; background: #edf1f2; white-space: pre-wrap; overflow-wrap: anywhere; break-inside: avoid; }
figure { margin: 4mm 0 6mm; break-inside: avoid; }
figure img { width: 100%; max-height: 116mm; object-fit: contain; display: block; background: #edf1f2; }
figure.hero img { max-height: 115mm; }
figure.orthographic img { max-height: 82mm; }
figcaption { font-size: 8.5pt; color: #435965; margin-top: 2.5mm; line-height: 1.3; }
.caption-num { font-weight: 700; color: #003b5c; }
.source { margin: 0 0 4mm; break-inside: avoid; font-size: 9pt; }
.url { display: block; font-size: 8pt; overflow-wrap: anywhere; margin-top: 1mm; }
a { color: #003b5c; text-decoration: underline; }
.masthead { border-top: 8mm solid #003b5c; padding-top: 3mm; }
.cover-table { font-size: 10pt; }
.cover-table td:first-child { width: 32%; color: #003b5c; font-weight: 700; }
.step { break-inside: avoid; }
@media screen { body { padding: 12mm 18mm; margin: 12mm auto; width: 210mm; box-shadow: 0 3px 18px #a9b6bc; } }
@media print { html { background: white; } main { max-width: none; } a { text-decoration: none; } }
"""


def document(title: str, body: str, generated: str) -> str:
    return ("<!doctype html><html lang='en-GB'><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width, initial-scale=1'>"
            f"<meta name='description' content='Norsk Hydro Holdall R01 engineering candidate and evidence record'>"
            f"<title>{esc(title)}</title><style>{CSS}</style></head><body><main>{body}"
            "<p class='small muted'>Revision R01. Prepared from the packaged records; execution timestamps are retained in the machine audit metadata. "
            "Nimbus Sans / Nimbus Sans Bold provide the report typeface; no Rail Alphabet font or BR logo asset is claimed. "
            "The blue and grey document palette is a working report style, not a measured wagon paint specification.</p>"
            "</main></body></html>")


def figure(path: Path | None, caption: str, hero: bool = False, kind: str = "") -> str:
    if not path or not path.exists():
        return ""
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    return (f"<figure class='{'hero' if hero else esc(kind)}'><img src='data:image/png;base64,{data}' "
            f"alt='{esc(caption)}'><figcaption>{esc(caption)}</figcaption></figure>")


def select_view(views: list[Path], terms: list[str], used: set[str]) -> Path | None:
    for term in terms:
        for p in views:
            if p.name not in used and term.lower() in p.stem.lower():
                used.add(p.name)
                return p
    return None


def param_records(manifest: dict) -> list[dict]:
    rows = []
    for row in manifest.get("parameter_rows", []):
        if isinstance(row, dict):
            rows.append(row)
        else:
            name, value, category, description = (list(row) + [""] * 4)[:4]
            rows.append({"name": name, "value_or_expression": value,
                         "category": category, "description": description,
                         "control": "derived expression" if str(value).startswith("=") else
                                    "presentation" if category == "PRESENTATION" else "driving parameter"})
    return rows


def resolve_params(rows: list[dict]) -> dict:
    """Evaluate a tiny whitelisted arithmetic subset for readable tables only."""
    raw = {r["name"]: r.get("value_or_expression", r.get("value")) for r in rows}
    values = {}
    for key, val in raw.items():
        if isinstance(val, (int, float)):
            values[key] = val
        elif isinstance(val, str) and re.fullmatch(r"[-+0-9.e ]+", val):
            try:
                values[key] = float(val)
            except ValueError:
                pass
    for _ in range(10):
        for key, val in raw.items():
            if key in values or not isinstance(val, str) or not val.startswith("="):
                continue
            expr = val[1:]
            if not re.fullmatch(r"[A-Za-z0-9_+*/(). -]+", expr):
                continue
            names = re.findall(r"[A-Za-z_][A-Za-z0-9_]*", expr)
            if not all(n in values for n in names):
                continue
            # Only a validated numeric expression and local numeric aliases.
            values[key] = float(eval(expr, {"__builtins__": {}}, values))
    return values


def list_checks(record: dict | None, label: str) -> list[dict]:
    if not record:
        return [{"id": label + " record unavailable", "status": "NOT RUN",
                 "method": "No completed record was present at report generation."}]
    checks = record.get("checks", [])
    if isinstance(checks, dict):
        checks = [({"id": k} | v) if isinstance(v, dict) else
                  {"id": k, "status": v if v in STATUSES else "NOT RUN"}
                  for k, v in checks.items()]
    if checks:
        return checks
    if "mesh_checks" in record:
        output = []
        methods = {
            "mesh_checks": "Read the actual delivered STL / 3MF meshes; inspect connectivity, closed manifold topology, index validity, degeneracy, orientation, self-intersections and agreement with the rigidly oriented native source.",
            "step_checks": "Read the actual STEP files; inspect units, valid solids, component mapping, bounds and volumes against their native definitions.",
            "three_mf_structure": "Read each 3MF package structure, explicit units, named objects and build items.",
            "layout_checks": "Read the actual separated 3MF layouts; inspect object order, transformations, decoded geometry, overlap and reserved printer envelope.",
        }
        for group, method in methods.items():
            entries = record.get(group, [])
            counts = Counter(x.get("status", "NOT RUN") for x in entries)
            status = "FAIL" if counts["FAIL"] else "PASS" if entries and counts["PASS"] == len(entries) else "NOT RUN"
            measured = {"records": len(entries), "status_counts": dict(counts),
                        "failed_files": [x.get("file", "Unnamed file") for x in entries if x.get("status") == "FAIL"]}
            if group == "mesh_checks" and entries:
                comparisons = [x["source_comparison"] for x in entries if x.get("source_comparison")]
                measured["total_triangles_across_readback_records"] = sum(x.get("topology", {}).get("triangles", 0) for x in entries)
                if comparisons:
                    measured["max_bound_delta_mm"] = max(x.get("maximum_bound_delta_mm", 0) for x in comparisons)
                    measured["max_relative_volume_delta_percent"] = 100 * max(x.get("relative_volume_delta", 0) for x in comparisons)
                    measured["recorded_bound_tolerances_mm"] = sorted({x.get("bound_tolerance_mm") for x in comparisons if x.get("bound_tolerance_mm") is not None})
            if group == "step_checks" and entries:
                measured["max_bound_delta_mm"] = max(x.get("maximum_bound_delta_mm", 0) for x in entries)
                measured["max_volume_delta_mm3"] = max(x.get("absolute_volume_delta_mm3", 0) for x in entries)
            output.append({"id": human_key(group), "status": status, "method": method, "measured": measured,
                           "notes": "Readback records may include multiple representations of the same component; these counts are not unique printed-part counts." if group == "mesh_checks" else
                                    "Geometry-only layout. Supports, sliced layers and physical process remain NOT RUN." if group == "layout_checks" else ""})
        missing = record.get("unverified_export_files", [])
        output.append({"id": "Delivered export-file coverage", "status": "FAIL" if missing else "PASS" if record.get("verified_export_files", 0) else "NOT RUN",
                       "method": "Compare actual delivered files with completed readback records", "measured": {"verified_files": record.get("verified_export_files", 0), "unverified_files": missing}})
        unchanged = record.get("native_unchanged")
        output.append({"id": "Native preserved during readback", "status": "PASS" if unchanged is True else "FAIL" if unchanged is False else "NOT RUN",
                       "method": "Compare the native master hash before and after read-only export verification", "measured": {"unchanged": unchanged, "native_sha256": record.get("native_sha256")}})
        return output
    if record.get("status") in STATUSES:
        return [{"id": label, "status": record["status"],
                 "method": record.get("scope", "Read the full JSON record for its exact scope."),
                 "measured": record.get("summary", record.get("results", "No summary supplied."))}]
    return [{"id": label + " completed checks absent", "status": "NOT RUN",
             "method": "The record exists but contains no standard-status checks."}]


def check_table(checks: list[dict]) -> str:
    rows = []
    for c in checks:
        evidence = []
        for key in ("method", "measured", "expected", "notes", "reason"):
            if key in c and c[key] not in (None, "", [], {}):
                label = "" if key == "method" else f"<strong>{esc(key.capitalize())}:</strong> "
                value = c[key]
                if key == "measured" and c.get("id") == "N11_restoration" and isinstance(value, dict):
                    value = {k: v for k, v in value.items() if k != "parts"} | {
                        "component_restoration_records": len(value.get("parts", [])),
                        "detail_location": "Complete per-component comparisons are in native_verification.json, N11 measured.parts."}
                if key == "measured" and c.get("id") == "N04_live_parameter_edits" and isinstance(value, list):
                    value = {"tested_controls": len(value), "status_counts": dict(Counter(t.get("status", "NOT RUN") for t in value)),
                             "failed_controls": [t.get("parameter", "Unnamed") for t in value if t.get("status") == "FAIL"],
                             "detail_location": "The measured parameter-change table below and native_verification.json preserve each edit and effect."}
                if key == "measured" and c.get("id") == "N06_hood_wall_samples" and isinstance(value, list):
                    lengths = [v["total_material_mm"] for v in value if isinstance(v.get("total_material_mm"), (int, float))]
                    value = {"line_samples": len(value),
                             "longitudinal_stations_mm": sorted({v["point_mm"][0] for v in value if v.get("point_mm")}),
                             "facet_indices": sorted({v.get("facet") for v in value}),
                             "sides": sorted({v.get("side") for v in value}),
                             "minimum_sampled_normal_wall_mm": min(lengths) if lengths else None,
                             "maximum_sampled_normal_wall_mm": max(lengths) if lengths else None,
                             "max_difference_from_nominal_mm": max((abs(x - c["expected"]) for x in lengths), default=None) if isinstance(c.get("expected"), (int, float)) else None,
                             "coverage": "One mid-bay longitudinal station on Hood A; four facets on each side. No global minimum-wall claim.",
                             "detail_location": "Exact line points, normals and material intervals are in native_verification.json, N06."}
                evidence.append(label + compact(value))
        rows.append([prose(c.get("id", c.get("name", "Unnamed check"))),
                     badge(c.get("status", "NOT RUN")), "<br>".join(evidence)])
    return table(["Check", "Result", "Method and measured evidence"], rows, "checks")


def status_count(checks: list[dict]) -> str:
    counts = Counter(c.get("status", "NOT RUN") for c in checks)
    return "; ".join(f"{counts[s]} {s}" for s in ("PASS", "FAIL", "NOT RUN", "NOT APPLICABLE") if counts[s])


def export_setting_text(manifest: dict) -> str:
    settings = Counter()
    for part in manifest.get("parts", []):
        s = part.get("meshing")
        if s:
            settings[(s.get("linear_mm"), s.get("angular_degrees"), s.get("relative"))] += 1
    if not settings:
        return "Actual meshing settings are not yet present in the build / export manifest. Export verification: NOT RUN."
    return "; ".join(f"{number(lin)} mm absolute / {number(ang)}°; Relative={rel}; {count} definitions" for (lin, ang, rel), count in sorted(settings.items()))


def meshing_adjustment_text() -> str:
    application = load("reference_pack_application.json", {})
    adjustments = application.get("meshing_adjustments", [])
    if adjustments:
        return " ".join(str(a.get("summary", "")) for a in adjustments if a.get("summary"))
    return ("Buffer tessellation uses 0.005 mm linear deflection with 5° angular deflection after crossing facets were found in the 2° attempt. "
            "Actual readback governs acceptance; no repaired mesh substitutes for native geometry.")


def readable_sources(sources: list[dict]) -> str:
    return "".join(
        f"<div class='source'><strong>[{esc(s['id'])}] {esc(s['title'])}</strong><br>"
        f"{esc(s['kind'])}. {esc(s['inspection'])}"
        f"<a class='url' href='{esc(s['url'])}'>{esc(s['url'])}</a>"
        + (f"<a class='url' href='{esc(s['additional_url'])}'>Additional source: {esc(s['additional_url'])}</a>" if s.get('additional_url') else "")
        + "</div>"
        for s in sources)


def input_hashes() -> list[dict]:
    wanted = ["prototype_record.json", "manufacturing_plan.json", "build_manifest.json",
              "native_verification.json", "export_verification.json", "curve_assessment.json",
              "geometry_layouts.json", "donor_audit.json", "donor_preservation_final.json", "feature_inventory.csv",
              "regeneration_verification.json", "view_configuration.json", "interference_scan.json",
              "end_catch_brep_correction.json", "extended_brep_check.json", "export_mesh_diagnostics.json",
              "render_provenance.json", "render_lettering_placement.json", "reference_pack_application.json"]
    wanted.append("parameter_values.json")
    result = []
    for name in wanted:
        p = ROOT / "records" / name
        result.append({"file": "records/" + name, "exists": p.exists(),
                       "sha256": hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None})
    return result


def record_consistency(manifest: dict, native: dict | None, exports: dict | None,
                       curve: dict | None) -> list[dict]:
    """Expose stale development records rather than silently mixing revisions."""
    checks = []
    part_ids = {p["id"] for p in manifest.get("parts", [])}
    native_count = None
    if native:
        for c in native.get("checks", []):
            if c.get("id") == "N01_native_validity":
                native_count = c.get("measured", {}).get("components")
    checks.append({"id": "Native record matches returned component count",
                   "status": "NOT RUN" if native_count is None or not part_ids else "PASS" if native_count == len(part_ids) else "FAIL",
                   "method": "Compare the build manifest with the native validity record",
                   "measured": {"manifest_components": len(part_ids), "native_verified_components": native_count},
                   "notes": "A count match is an association check, not an independent geometry test."})
    regen = load("regeneration_verification.json")
    regen_ids = {p.get("id") for p in regen.get("parts", [])} if regen else set()
    checks.append({"id": "Regeneration record matches component identities",
                   "status": "NOT RUN" if not regen_ids or not part_ids else "PASS" if regen_ids == part_ids else "FAIL",
                   "method": "Compare exact returned identifiers in the current manifest and regeneration result",
                   "measured": {"current_components": len(part_ids), "regenerated_components": len(regen_ids),
                                "missing_from_regeneration": sorted(part_ids - regen_ids), "unexpected_in_regeneration": sorted(regen_ids - part_ids)}})
    master = ROOT / manifest.get("native_file", "__missing_native__")
    current_hash = hashlib.sha256(master.read_bytes()).hexdigest() if master.is_file() else None
    view = load("view_configuration.json")
    for label, recorded in [
        ("Export readback", exports.get("native_sha256") if exports else None),
        ("Curve assessment", curve.get("native_sha256_after") if curve else None),
        ("Saved display configuration", view.get("file_sha256_after") if view else None),
    ]:
        display_chain = bool(recorded and current_hash and view and
                             view.get("source_sha256_before") == recorded and
                             view.get("file_sha256_after") == current_hash and
                             view.get("geometry_volume_and_face_counts_unchanged") is True and
                             view.get("changed_native_brep_members") == [])
        same = recorded == current_hash and bool(recorded)
        checks.append({"id": label + " refers to the delivered native file",
                       "status": "NOT RUN" if not recorded or not current_hash else "PASS" if same or display_chain else "FAIL",
                       "method": "Compare native SHA-256 values; where applicable, follow the verified display-only save with unchanged native BRep members",
                       "measured": {"recorded_sha256": recorded, "current_sha256": current_hash,
                                    "identical_file_hash": same, "verified_display_only_save_chain": display_chain},
                       "notes": "A changed ZIP hash can be accounted for by the exact source / output hashes and unchanged BRep members in view_configuration.json. An unaccounted mismatch remains FAIL."})
    (ROOT / "records/report_input_consistency.json").write_text(json.dumps({"checks": checks, "scope": "Report input association only; does not repeat native geometry tests."}, indent=2) + "\n")
    return checks


def write_auxiliary_records(manifest: dict, params: list[dict], plan: dict, values: dict) -> None:
    if params:
        with (ROOT / "records/parameter_inventory.csv").open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["alias", "value_or_expression", "resolved_report_value_mm_unless_angle_or_multiplier", "role", "evidence_category", "description"])
            for r in params:
                w.writerow([r["name"], r.get("value_or_expression"), values.get(r["name"], ""),
                            r.get("control", ""), r.get("category", ""), r.get("description", "")])
    if manifest.get("parts"):
        with (ROOT / "records/component_provenance.csv").open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["part_id", "native_object", "decision", "process", "reference_only", "coupon", "source_and_reason"])
            for p in manifest["parts"]:
                ref = bool(p.get("reference"))
                decision = "NEW REFERENCE ENVELOPE" if ref else "NEW GEOMETRY"
                reason = ("Bought hardware nominal envelope; no unchanged donor geometry. Consult hardware evidence and provisional fit dimensions."
                          if ref else "New subject-specific geometry. Native authoring, linked presentation, hidden-joint and verification methods adapted from inspected VBB R02, VBA R01, VGA R03 and BR Ferry Van R01. No dimensional/equipment match justified unchanged reuse.")
                if p.get("definition"):
                    reason += " Native definition: " + str(p["definition"]) + "."
                w.writerow([p["id"], p.get("object_name", ""), decision, p.get("process", ""), ref, bool(p.get("coupon")), reason])
    text = ["# Norsk Hydro Holdall R01 — manufacturing brief", "",
            "Status: provisional manufacturing candidate. Printing, washing, curing, fit, transfer application and track running are **NOT RUN**.", "",
            "The saved native model and final parameter inventory govern the current interface values. The values below are stated trials and must not be read as measured process compensation.", ""]
    for p in plan["printers"]:
        text += ["## " + p["printer"], "", "- Envelope: " + " × ".join(map(str, p["envelope_mm"])) + " mm.",
                 "- Material: " + p["material"] + ".", "- Proposed settings: " + p["layers"] + ".",
                 "- Parts: " + p["parts"] + ".", "", p["orientation"], "", p["supports"], ""]
    text += ["## Manufacturing controls", ""] + ["- " + x for x in plan["controls"]]
    text += ["", "## Fits", "", "| Interface | Trial value | Meaning | Required check |", "|---|---:|---|---|"]
    for f in plan["fits"]:
        val = values.get(f.get("alias"), f["nominal_mm"])
        text.append(f"| {f['interface']} | {val:.3f} mm | {f['definition']} | {f['action']} |")
    text += ["", "## Materials and hardware", "", "| Item | Quantity | Specification and qualification |", "|---|---|---|"]
    for h in plan["hardware"]:
        text.append(f"| {h['item']} | {h['quantity']} | {h['specification']}. {h['status']}. [{h['source']}] |")
    text += ["", "## Assembly and access", ""]
    for s in plan["assembly"]:
        text += [f"### {s['step']}. {s['title']}", "", "Parts: " + s["parts"] + ".", "", s["instruction"], ""]
    text += ["## Physical checks", ""] + ["- " + p["id"] + ": " + p["status"] for p in plan["physical_checks"]]
    (ROOT / "records/manufacturing_brief.md").write_text("\n".join(text) + "\n")


def curve_section(curve: dict | None, concise: bool = False) -> str:
    intro = para("The initial comparison radii are 600, 900 and 1,200 mm. Sweeps describe the stated rigid geometry and assumed wheel / coupling envelopes. They do not demonstrate that the printed model will run, that a chosen coupling will retain, or that a reverse curve will be traversable.")
    intro += para("The planar sweep uses centred pivots and nominal fits. The 0.20 mm diametral pivot allowance permits up to 0.10 mm radial displacement, which is not deducted from the reported clearances. Print and assembly variation, the 0.15 mm axial play, cant and track twist also remain outside this sweep.", "small")
    if not curve:
        return intro + para("No completed curve-assessment record was available at report generation. Status: <strong>NOT RUN</strong>.", "notice")
    result = intro
    for key in (("scope",) if concise else ("scope", "assumptions", "limitations", "method")):
        if curve.get(key):
            result += f"<h3>{esc(human_key(key).capitalize())}</h3>" + para(compact(curve[key]))
    if concise:
        result += para("The engineering guide retains the full assumptions and per-gap measurements; records/curve_assessment.json retains every transformation and native pair test. The condensed results here use the same rigid virtual links, nominal wheel envelopes and stated endpoint / angular samples.", "small")
    if curve.get("radii") and all(isinstance(x, dict) and "bogie_yaw_deg" in x for x in curve["radii"]):
        result += table(["Radius / mm", "Bogie yaw / °", "Centre inset / mm", "End-centre throw / mm", "Nominal body corner radial reach / mm"], [[
            number(r["radius_mm"]), number(r["bogie_yaw_deg"]), number(r["centre_inset_mm"]),
            number(r["buffer_plane_centre_endthrow_mm"]), number(r["outer_end_corner_throw_mm"])] for r in curve["radii"]])
        result += para("Inset and end-centre throw describe chord geometry relative to the stated track-centre radius. The last column is the corner’s radial reach beyond that track centreline: hypot(body-centre radius + BodyWidth/2, LengthOverBuffers/2) − track radius. It includes half the nominal body width; it is not additional throw beyond a straight body edge. This rectangle excludes projecting fittings and is not a loading-gauge or infrastructure-clearance assessment. Internal native collision samples include the final component definitions; physical running remains untested.", "small")
        bogie_rows, coupling_rows, coupling_summary = [], [], []
        for r in curve["radii"]:
            for b in r.get("bogie_clearance", []):
                contacts = b.get("positive_volume_contacts", [])
                details = (f"{len(b.get('sample_angles_deg', []))} angular samples; maximum step {number(b.get('angular_step_deg', '—'))}°; "
                           f"{b.get('exact_candidate_pairs', '—')} exact candidate-pair checks; {len(contacts)} positive-volume contacts.")
                endpoint_pairs = [x for x in b.get("endpoint_near_contacts", [])
                                  if x.get("minimum_distance_mm", 0) > 1e-7
                                  and "Washer" not in str(x.get("fixed", ""))]
                if endpoint_pairs:
                    nearest = min(endpoint_pairs, key=lambda x: x["minimum_distance_mm"])
                    details += (f" Smallest listed endpoint gap excluding retaining washers: {number(nearest['minimum_distance_mm'], 6)} mm "
                                f"({nearest.get('moving', '')} / {nearest.get('fixed', '')}). "
                                "This is an endpoint distance, not a continuous minimum.")
                if contacts:
                    pairs = sorted({(c.get("moving", ""), c.get("fixed", "")) for c in contacts})
                    details += " Interfering pairs: " + "; ".join(a + " / " + z for a, z in pairs) + "."
                bogie_rows.append([number(r["radius_mm"]) + " / bend " + str(b.get("bend", "—")), badge(b.get("status", "NOT RUN")), prose(details)])
            for label, key in [("Constant", "equal_Holdalls_constant_curve"), ("Reverse", "equal_Holdalls_reverse_curve")]:
                groups: dict[Any, list[dict]] = {}
                for c in r.get(key, []):
                    groups.setdefault(c.get("straight_buffer_gap_mm", "—"), []).append(c)
                for gap, cases in groups.items():
                    evidence = []
                    for c in cases:
                        volumes = [p.get("volume_mm3", 0) for p in c.get("native_buffer_pairs", [])]
                        hits = [h for d in c.get("drawbar_clearance", []) for h in d.get("positive_volume_contacts", [])]
                        evidence.append(
                            f"Bend {c.get('bend', '—')}: {badge(c.get('status', 'NOT RUN'))}; "
                            f"projected gap {number(c.get('buffer_plane_projected_centre_gap_mm', '—'))} mm; "
                            f"lateral offset {number(c.get('buffer_plane_lateral_offset_mm', '—'))} mm; "
                            f"maximum buffer intersection {number(max(volumes, default=0), 6)} mm³; "
                            f"{len(hits)} drawbar contacts; matching-head projection overlap "
                            f"{number(c.get('corresponding_buffer_head_transverse_projection_overlap_mm', '—'))} mm.")
                        if c.get("inner_axles_remain_on_respective_arcs") is False:
                            evidence.append("<strong>Placement qualification: an inner axle does not remain on its assumed arc.</strong>")
                        if hits:
                            evidence.append("Drawbar contacts: " + "; ".join(esc(str(h.get("part", ""))) for h in hits))
                    coupling_rows.append([number(r["radius_mm"]) + " / " + label, number(gap) + " mm", "<br>".join(evidence)])
                all_cases = [c for cases in groups.values() for c in cases]
                gap_results = []
                for gap, cases in groups.items():
                    gap_results.append(number(gap) + " mm: " + "; ".join("bend " + str(c.get("bend", "—")) + " " + badge(c.get("status", "NOT RUN")) for c in cases))
                volumes = [p.get("volume_mm3", 0) for c in all_cases for p in c.get("native_buffer_pairs", [])]
                overlap = [c["corresponding_buffer_head_transverse_projection_overlap_mm"] for c in all_cases if c.get("corresponding_buffer_head_transverse_projection_overlap_mm") is not None]
                hits = [h for c in all_cases for d in c.get("drawbar_clearance", []) for h in d.get("positive_volume_contacts", [])]
                summary = f"{len(all_cases)} cases; maximum buffer intersection {number(max(volumes, default=0), 6)} mm³; {len(hits)} drawbar contacts."
                if overlap:
                    summary += f" Matching-head transverse overlap range {number(min(overlap))} to {number(max(overlap))} mm."
                coupling_summary.append([number(r["radius_mm"]) + " / " + label, "<br>".join(gap_results), summary])
        result += "<h3>Sampled bogie clearance</h3>" + table(["Radius / direction", "Result", "Measured scope"], bogie_rows, "checks")
        result += "<h3>Coupled identical Holdalls</h3>"
        result += para("Each row below retains both bend directions. The straight buffer gap is an assumed calibration for a rigid virtual link between drawbar pivots; it is not a selected coupling SKU. Negative transverse projection overlap flags that corresponding buffer heads no longer overlap in that projection, even when no solid penetration occurs.")
        if concise:
            result += table(["Radius / curve", "Straight gap / both bends", "Measured limits across the group"], coupling_summary)
        else:
            result += table(["Radius / curve", "Assumed straight gap", "Native buffer / drawbar results"], coupling_rows, "checks")
        mixed = curve.get("VBA_comparison")
        if mixed:
            result += "<h3>Representative VBA comparison</h3>"
            # Keep the donor identity, actual measured dimensions and placement
            # qualifications while giving individual contact meshes to JSON.
            if concise:
                result += para(esc(mixed.get("qualification", "Read the full mixed-stock placement qualification in the curve record.")))
            else:
                result += para(compact({k: v for k, v in mixed.items() if k not in {"cases", "native_file", "donor_file", "source_sha256", "native_sha256_before", "native_sha256_after"}}))
            if mixed.get("cases"):
                case_rows = []
                for c in mixed["cases"]:
                    cc = {k: v for k, v in c.items() if k not in {"native_buffer_pairs", "buffer_pairs"}}
                    pairs = c.get("native_buffer_pairs", c.get("buffer_pairs", []))
                    if pairs:
                        cc["maximum_native_buffer_intersection_mm3"] = max(p.get("volume_mm3", 0) for p in pairs)
                    if concise:
                        distances = [p.get("minimum_distance_mm", 0) for p in pairs]
                        case_rows.append([str(c.get("radius_mm", "—")), badge(c.get("status", "NOT RUN")),
                                          f"Assumed projected central gap {number(c.get('assumed_projected_central_buffer_gap_mm', '—'))} mm; minimum buffer distance {number(min(distances, default=0), 6)} mm; maximum intersection {number(cc.get('maximum_native_buffer_intersection_mm3', 0), 6)} mm³."])
                    else:
                        case_rows.append([str(c.get("radius_mm", "—")), compact(cc)])
                result += table(["Radius / mm", "Result", "Measured mixed-stock comparison"] if concise else ["Radius / mm", "Measured mixed-stock comparison"], case_rows)
        other_checks = [c for c in curve.get("checks", []) if not str(c.get("id", "")).startswith("curve_")
                        and not (concise and str(c.get("id", "")).startswith("VBA_buffer_comparison_"))]
        if other_checks:
            result += "<h3>Preservation and untested behaviour</h3>" + check_table(other_checks)
        result += para("Full native pair distances, sample angles, virtual-link transformations and individual case records are preserved in records/curve_assessment.json. FAIL applies to the particular radius, bend, spacing and virtual-link assumption shown. A revised chosen arrangement needs its own assessment; this summary does not upgrade a recorded result.")
        return result
    rows = curve.get("rows", curve.get("cases", curve.get("radii", curve.get("results", []))))
    if isinstance(rows, dict):
        rows = [{"case": k} | v if isinstance(v, dict) else {"case": k, "result": v} for k, v in rows.items()]
    if isinstance(rows, list) and rows:
        # Two columns retain every supplied field without narrow numerical cells.
        rr = []
        for i, row in enumerate(rows):
            if not isinstance(row, dict):
                rr.append([str(i + 1), compact(row)])
                continue
            radius = row.get("radius_mm", row.get("radius", row.get("case", f"Case {i+1}")))
            detail = {k: v for k, v in row.items() if k not in ("radius_mm", "radius", "case")}
            rr.append([esc(str(radius)) + (" mm" if isinstance(radius, (int, float)) else ""), compact(detail)])
        result += table(["Radius / case", "Calculated result and scope"], rr)
    if curve.get("checks"):
        result += check_table(list_checks(curve, "Curve geometry"))
    if not rows and not curve.get("checks"):
        result += para("The complete machine-readable assessment is in records/curve_assessment.json; its fields are reproduced here without assigning a new acceptance status.")
        result += table(["Field", "Record"], [[esc(human_key(k)), compact(v)] for k, v in curve.items() if k not in {"scope", "assumptions", "limitations", "method"}])
    return result


def make_guide(proto: dict, plan: dict, manifest: dict, native: dict | None, exports: dict | None,
               curve: dict | None, donor: dict, params: list[dict], values: dict,
               features: list[dict], views: list[Path], generated: str) -> str:
    used: set[str] = set()
    hero = select_view(views, ["assembled", "overview", "hero", "three_quarter", "threequarter"], used)
    physical = [p for p in manifest.get("parts", []) if not p.get("reference") and not p.get("coupon")]
    coupons = [p for p in manifest.get("parts", []) if p.get("coupon")]
    refs = [p for p in manifest.get("parts", []) if p.get("reference")]
    nchecks, echecks = list_checks(native, "Native verification"), list_checks(exports, "Export readback")
    cover = "<div class='masthead'><p class='kicker'>BR 3D MODELS / ENGINEERING GUIDE</p>"
    cover += "<h1>Norsk Hydro<br>Holdall R01</h1><p class='subtitle'>Multipart OO model · 1:76.2<br>Construction, evidence and assembly</p></div>"
    cover += "<div class='strap'>Intended identity: 83 80 4741 012-4P<br>Tyne Yard · 12 April 1988</div>"
    cover += figure(hero, "Assembled digital candidate. The view illustrates the delivered geometry; it does not establish the selected wagon’s dated historical fidelity.", True)
    cover += para("<strong>Historical acceptance: NOT RUN.</strong> The preferred wagon remains the target, but its photograph pixels and original ILE690 drawing were not inspected. The model uses later family dimensions and clearly identified comparative photographs. Exact 1988 classification, works identity, ratings, some equipment and second-side markings remain unresolved.", "notice")
    scope_summary = table(["Scope", "Record at report generation"], [
        ["Native construction", f"{len(physical)} printable assembly components; {len(coupons)} coupons; {len(refs)} hardware reference envelopes." if manifest else "Build manifest absent; NOT RUN."],
        ["Recorded native checks", esc(status_count(nchecks))],
        ["Recorded export checks", esc(status_count(echecks))],
        ["Physical process and running", "NOT RUN — printing, washing, curing, fit, transfers and track trials."],
    ], "cover-table")
    cover += para("<strong>Physical manufacturing and running: NOT RUN.</strong> The editable FCStd is the master. STEP provides geometry exchange; separated STL and geometry-only 3MF provide manufacturing representations. The latter contain no supported or sliced printer job.", "small")

    scope = scope_summary + para("The BR 3D Modelling Reference Pack R01 core and Fine-Detail Railway Models profile govern evidence, native recompute, linked presentations, fit definitions, tessellation and verification. The job-specific resin-first manufacturing choice replaces the profile’s general FDM defaults where appropriate.")
    scope += table(["Decision", "Applied rule"], [
        ["Scale and datums", "Millimetres at 1:76.2. X is longitudinal, Y transverse and Z vertical. Z = 0 is railhead; X = 0 is vehicle midpoint. End A is negative X, end B positive X; side L is negative Y."],
        ["Condition", "Closed running presentation with two removable hoods. No working miniature opening mechanism is claimed."],
        ["Editable geometry", "Native features and spreadsheet expressions; no custom Python proxy required for ordinary recompute. Authoring scripts are regeneration tools."],
        ["Presentation", "Assembled and exploded App::Links share the same definitions. The Explode control changes placements only."],
        ["Display", "0.01% View Deviation and 5° Angular Deflection. Display deviation is a percentage, not a millimetre tolerance."],
        ["Actual mesh export", esc(export_setting_text(manifest)) + ". Angular input is converted to radians. The profile starts at 0.01 mm / 5°, with 0.005 mm / 2° as its selective finer option."],
        ["Acceptance language", "PASS, FAIL, NOT RUN and NOT APPLICABLE refer to the stated check only. A valid solid does not prove historical accuracy, printability or running capability."],
    ])
    scope += para("No official Rail Alphabet font or authenticated Double Arrow asset was supplied for this report. Nimbus Sans and Nimbus Sans Bold provide a restrained blue / grey study-report style; no BR endorsement is implied.", "small")
    scope += para(esc(meshing_adjustment_text()), "small")
    body = cover + section("01 / Scope and construction standard", scope, "scope", True)

    identity = table(["Identity field", "Current finding", "Evidence and limit"], [
        [esc(r["field"]), esc(r["value"]), f"<strong>{esc(r['evidence_status'])}</strong> {esc(r['source'])}<br>{esc(r['qualification'])}"]
        for r in proto["identity"]], "identity")
    body += section("02 / One wagon, with separate identity fields", identity, "identity", True)
    comparator = table(["Comparator", "Inspected evidence", "Use and limit"], [
        [esc(c["registration"]) + "<br>" + esc(c["date"]), esc(c["place"]) + "<br>" + ("Image inspected" if c["image_inspected"] else "Caption only") + " [" + esc(c["source"]) + "]", esc(c["role"])]
        for c in proto["comparators"]])
    comparator += para("The accessible unbranded or Cargowaggon wagons do not resolve the requested Norsk Hydro–Isis identity. The preferred 012-4P was therefore retained as the target, with its historical gate left open rather than silently changing the subject.")
    body += section("03 / Reference selection and conflicts", comparator, "comparators")

    dimensions = para("Values below are published on the later TOUAX Sfins 2 sheet [S04]. They are useful family dimensions; their application to 012-4P in 1988 remains provisional. Model millimetres equal full-size millimetres divided by 76.2.")
    dimensions += table(["Dimension", "Full size / mm", "OO / mm", "Meaning of endpoints"], [[esc(r["dimension"]), number(r["prototype_mm"]), number(r["scale_mm"]), esc(r["qualification"])] for r in proto["published_family_dimensions"]], "dimensions")
    if native and native.get("principal_dimensions"):
        dims = native["principal_dimensions"]
        labels = [
            ("length_over_buffer_faces_mm", "Actual buffer-face separation"),
            ("max_body_width_mm", "Maximum hood / rib envelope width"),
            ("extreme_width_including_fittings_mm", "Assembled extreme width including fittings"),
            ("overall_crown_above_rail_mm", "Crown above the railhead datum"),
            ("frame_reference_length_mm", "Structural frame reference length"),
            ("floor_top_mm", "Measured floor top — stated local coverage"),
            ("bogie_centres_mm", "Actual reference axle-midpoint separation"),
            ("bogie_wheelbase_mm", "Actual reference axle-centre spacing within a bogie"),
            ("buffer_centre_height_mm", "Buffer centre above rail"),
            ("buffer_centre_spacing_mm", "Transverse buffer centres"),
            ("bought_tread_diameter_mm", "Bought wheelset reference tread diameter"),
        ]
        dimensions += "<h3>Measured delivered model geometry</h3>"
        dimensions += table(["Model measurement", "Millimetres"], [[esc(label), number(dims[key])] for key, label in labels if key in dims])
        dimensions += para("These measurements establish model consistency only. Projecting fittings can make the assembled width exceed the drawn hood envelope. The wheelset / bearing geometry remains a bought-hardware reference, and local floor / wall checks have the coverage stated in the native verification record.", "small")
    keys = ["FrameLength", "BufferProjection", "BogieCentres", "BogieWheelbase", "WheelDiameter", "AxleLength", "BufferHeight", "BufferSpacing", "ShoulderZ", "Shoulder2Z", "Shoulder3Z", "HoodWall", "RibWidth", "RibRelief", "FloorThickness", "PivotHeight"]
    byname = {p["name"]: p for p in params}
    rows = []
    for key in keys:
        if key in byname:
            p = byname[key]
            rows.append([part_id(key), esc(number(values.get(key, p.get("value_or_expression")))), prose(p.get("category", "")), prose(p.get("description", ""))])
    dimensions += "<h3>Current model controls with inferred or manufacturing content</h3>"
    dimensions += table(["Alias", "Model value", "Evidence category", "Meaning / limit"], rows)
    dimensions += bullet([esc(x) for x in proto["geometry_qualification"]])
    dimensions += para("Later family capacity figures are retained for research only: 26,500 kg tare, 63,500 kg payload at a 22.5 t axle load, 51 m² loading area and 117 m³ volume [S04]. No 1988 tare, load grid or restriction stencil has been inferred from them.")
    body += section("04 / Geometry, datums and dimensional evidence", dimensions, "geometry", True)

    fidelity = para("The inventory distinguishes observed production-family features, engineering interpretations and uninspected candidate surfaces. Every candidate-specific photographic comparison remains NOT RUN. The model views are approximate comparison angles, not calibrated photographic overlays.")
    fidelity += table(["Zone / feature", "Model and evidence", "Unresolved detail"], [
        [esc(f["zone"]) + "<br><strong>" + esc(f["feature"]) + "</strong>", esc(f["model_definition_or_scope"]) + "<br>" + esc(f["evidence_category"]) + " [" + esc(f["sources"] or "no source view") + "]", esc(f["qualification"])]
        for f in features])
    body += section("05 / Defining-feature audit", fidelity, "features", True)
    orthos = ""
    for terms, caption in [
        (["photo_comparison"], "Approximate comparison angle towards the photographed end. This is a model view based on the comparator’s general viewpoint, not a calibrated photographic overlay and not the inaccessible 012-4P image."),
        (["side_left", "side_l", "left_side", "side"], "Side view. The rib count and general hood form follow inspected production comparators; no calibrated comparison to the selected 1988 photograph is available."),
        (["side_right", "side_r", "right_side"], "Opposite side. Unknown marking and equipment asymmetries remain unresolved; no opposite-side decal layout has been fabricated."),
        (["end_a", "front"], "End A, negative X. Framing and operating-wheel arrangement are family interpretations; exact candidate fastening and mechanism details remain unverified."),
        (["end_b", "rear"], "End B, positive X. Separate definitions permit correction when candidate-specific evidence becomes available."),
        (["top", "roof"], "Top / roof view. Native section breaks remain part of the geometry; a finer mesh cannot turn an inferred section into an inspected original profile."),
        (["underside", "bottom"], "Underside view. Concealed structural joints are model engineering; brake layout and pipe routing retain their stated inference."),
    ]:
        p = select_view(views, terms, used)
        orthos += figure(p, caption, kind="orthographic")
    if orthos:
        body += section("06 / Comparable model views", orthos, "views", True)

    editing = para("Open Norsk_Hydro_Holdall_R01.FCStd and change a named driving cell in Parameters. Recompute through the normal FreeCAD command. Derived expressions follow their parent controls; metadata in ModelNotes does not drive a shape. Meaningful edit / restoration tests are reported from native_verification.json, including measured effects rather than a successful function return alone.")
    editing += table(["Tree group", "Purpose"], [
        ["00 Read first / ModelNotes", "Identity, evidence limits, manufacturing scope and coordinate conventions."],
        ["01 Native feature history / Construction", "Saved native primitives, profiles, extrusions, booleans and dependent features."],
        ["02 Physical component definitions", "Authoritative final printable geometry; export from here."],
        ["03 Assembled / 04 Exploded", "Linked arrangements with shared definitions. Explosion changes presentation offsets only."],
        ["05 Bought hardware / reference only", "Candidate metal wheelset, bearing and wire envelopes; not functional printed hardware."],
        ["06 Fit and process trials / Coupons", "Samples linked to the real interfaces or explicit bearing-fit matrix."],
    ])
    editing += para("The complete alias inventory is records/parameter_inventory.csv. It separates driving parameters, derived expressions, presentation controls and evidence categories. Useful ranges are bounded by the actual edit tests and source notes; no claim is made that every possible value or topology will regenerate.")
    editing += para("Underlying cylinders, cones and buffer-face curvature must be inspected independently of their display triangles. The hood’s intentional planar shoulder segments are native geometry; unknown prototype bend radii cannot be repaired by display refinement.")
    body += section("07 / Editing the native model", editing, "editing", True)

    provenance = para("The accepted donor projects were treated as existing models and inspected read-only. None of their vehicle geometry was reused unchanged: the Holdall’s bogie mounting, body proportions, hood mechanism and equipment differ. Native authoring, linked arrangements, removable carriers, hidden joints and verification methods were adapted where useful.")
    provenance += table(["Donor method source", "Contribution and compatibility decision"], [[esc(m["source"]), esc(m["contribution"]) + "<br>" + esc(m["decision"])] for m in donor.get("method_sources", [])])
    preservation = donor.get("preservation", {})
    if preservation:
        provenance += para("<strong>Recorded donor preservation:</strong> " + badge(preservation.get("status", "NOT RUN")) + ". " + compact({k: v for k, v in preservation.items() if k != "status"}))
    provenance += para("Full hashes and the exact read-only inspection scope remain in records/donor_audit.json and records/donor_preservation_final.json. The new component-by-component decision record is records/component_provenance.csv. Reusing a construction method has not been described as reusing a physical component.")
    body += section("08 / Donor compatibility and preservation", provenance, "provenance")

    component = para("Every row below is a separate component definition. Bought references are listed separately and excluded from the print parts. Bounding boxes are the assembled definition’s extents; actual print rotations and platform layouts are recorded in the final export manifest.")
    component += table(["Part identifier", "Process", "Bounds / mm", "Description"], [
        [part_id(p["id"]), esc(p.get("process", "")), " × ".join(number(p["bbox"][i+3] - p["bbox"][i], 2) for i in range(3)) if len(p.get("bbox", [])) == 6 else "—", prose(p.get("description", ""))]
        for p in physical], "parts")
    component += "<h3>Fit and process coupons</h3>"
    component += table(["Coupon", "Process", "Purpose"], [[part_id(p["id"]), esc(p.get("process", "")), prose(p.get("description", ""))] for p in coupons])
    component += "<h3>Bought reference envelopes</h3>" + para(", ".join(part_id(p["id"]) for p in refs) or "No completed reference list available.", "small")
    body += section("09 / Component register", component, "components", True)

    manufacture = ""
    for p in plan["printers"]:
        manufacture += f"<h3>{esc(p['printer'])} / {esc(p['process'])}</h3>"
        manufacture += table(["Field", "Proposed manufacturing brief"], [
            ["Nominal build envelope", " × ".join(map(str, p["envelope_mm"])) + " mm"],
            ["Material and layers", esc(p["material"]) + ". " + esc(p["layers"]) + "."],
            ["Intended components", esc(p["parts"])],
            ["Orientation and surfaces", esc(p["orientation"])],
            ["Support / handling space", esc(p["supports"])],
            ["Confirmation limit", esc(p["confirmed"])],
        ])
    manufacture += bullet([esc(x) for x in plan["controls"]])
    layouts = load("geometry_layouts.json", [])
    if layouts:
        manufacture += "<h3>Recorded geometry-only platform layouts</h3>"
        manufacture += table(["Layout", "Envelope and reserved margin", "Scope"], [
            [part_id(Path(l.get("file", "layout")).name), esc(" × ".join(map(str, l.get("envelope_mm", [])))) + " mm; " + esc(str(l.get("reserved_margin_mm", "—"))) + " mm margin", badge(l.get("status", "NOT RUN")) + " — " + esc(l.get("scope", "Geometry-only layout; physical / slicer checks NOT RUN."))]
            for l in layouts])
    manufacture += para("Native wall inspections cover only the regions actually measured in the verification report. A handful of thickness samples is not a global minimum-wall proof. The operating-wheel rim and leaf-spring layers require a fine-detail coupon; replace them with formed metal if the selected resin and handling trial do not support them.", "notice neutral")
    body += section("10 / Manufacturing and part protection", manufacture, "manufacture", True)

    fits = para("All allowances are nominal design differences before printing and paint. Their interpretation is stated explicitly. Do not apply a global shrinkage scale to compensate for an unmeasured bearing fit.")
    fits += table(["Interface", "Current trial and meaning", "Required check"], [[
        esc(f["interface"]), number(values.get(f.get("alias"), f["nominal_mm"])) + " mm<br><strong>" + esc(f["definition"]) + "</strong>", esc(f["action"])] for f in plan["fits"]], "fit")
    body += section("11 / Joints, fits and positive retention", fits, "fits")
    materials = table(["Material / hardware", "Quantity", "Specification and outstanding measurement"], [[
        esc(h["item"]), esc(h["quantity"]), esc(h["specification"]) + "<br>" + esc(h["status"]) + " [" + esc(h["source"]) + "]"] for h in plan["hardware"]], "materials")
    materials += para("Catalogue nominal dimensions establish a purchase candidate, not the fit of an unmeasured specimen. The 4M63 bearing cup dimensions, tyre / flange shape, coupling clips, screw lengths and washers must be measured before claiming a physical assembly fit.")
    body += section("12 / Short materials list", materials, "materials", True)

    exploded = select_view(views, ["exploded"], used)
    assembly = figure(exploded, "Linked exploded presentation. Offsets separate the same component definitions for identification; these are not printing placements.")
    for s in plan["assembly"]:
        assembly += f"<div class='step'><h3>{s['step']}. {esc(s['title'])}</h3>"
        assembly += para("<strong>Parts:</strong> " + esc(s["parts"]) + ".", "small") + para(esc(s["instruction"])) + "</div>"
    for terms, caption in [
        (["bogie_detail", "bogie", "bearing"], "Bogie detail. The FDM carrier supports real brass bearings and metal wheelsets; resin sideframes provide appearance detail. Exact prototype bogie subtype remains unresolved."),
        (["joint", "interface", "hood_detail"], "Interface detail. The concealed joint and screw access are model manufacturing features; their physical fit remains NOT RUN."),
    ]:
        assembly += figure(select_view(views, terms, used), caption)
    body += section("13 / Illustrated assembly and servicing", assembly, "assembly", True)
    body += section("14 / Curve and coupling assessment", curve_section(curve), "curves", True)

    paint = table(["Area", "Evidence and proposed interpretation"], [[esc(human_key(k).capitalize()), esc(v)] for k, v in proto["livery"].items() if k != "source"])
    paint += para("The supplied artwork follows the observed side of 010-8P in 1990 [S05]. The HYDRO ship and ISIS GROUP symbols were locally rectified and contour-traced. This is an approximate comparative tracing, not a calibrated photographic overlay or a measured corporate artwork master.")
    paint += para("Artwork dimensions and stations are given in artwork/Lettering_Placement_Provisional.csv. They follow the final native bay centres and the observed comparative bay arrangement. An earlier loading-length calibration was only a design anchor, not a new photographic measurement. HYDRO panels are uniformly scaled to 12.909091 × 20 mm; registration uses a 12.1 × 8.2 mm viewport with uniformly scaled, bottom-aligned ink. Recalculate placement after a dimensional edit and check the delivered hood bays before printing. Do not mirror the artwork to the unseen side.")
    paint += para("Registration digits 83 80 4741 012-4P come from the selected caption and the check digit is consistent. Typeface, line spacing, DB / boxed-P arrangement and dimensions remain comparative. The sheet deliberately withholds unverified TOPS, Sfins suffix, tare, load, works and maintenance markings.")
    paint += para("Print the A4 SVG at 100% without fit-to-page and measure its 20 mm scale bar. White symbols need an appropriate white-capable transfer process. Paper, coating, transfer film, colour, adhesion and application tests remain NOT RUN.")
    body += section("15 / Paint, lettering and placement", paint, "lettering", True)

    verification = para("The concise companion report reproduces the recorded native, export and curve checks. It separates historical and physical gates from digital results. Native tolerances and mesh tolerances are engineering acceptance choices for this project, not the claimed accuracy of the photograph or printer.")
    verification += table(["Check group", "Recorded result"], [
        ["Native geometry, edits and reopening", esc(status_count(nchecks))],
        ["Actual delivered export readback", esc(status_count(echecks))],
        ["Selected dated prototype", badge("NOT RUN")],
        ["Physical manufacturing and running", badge("NOT RUN")],
    ])
    verification += para("Requested mesh deflection is a meshing target. Bounding-box and volume agreement do not independently prove a global maximum surface deviation. Any exporter warning, rejected mesh or native repair must remain visible in the verification records; meshes must not be repaired to conceal native defects.")
    verification += "<h3>Remaining historical evidence</h3>" + bullet([esc(x) for x in proto["outstanding_historical_checks"]])
    verification += "<h3>Remaining physical work</h3>" + table(["Trial", "Status"], [[esc(p["id"]), badge(p["status"])] for p in plan["physical_checks"]])
    body += section("16 / Acceptance and outstanding checks", verification, "acceptance", True)

    regeneration = para("Ordinary editing uses the delivered FCStd and FreeCAD recompute. For the full sequence below, copy the complete project into a new working directory and run from that copy. Preserve the accepted master and donor projects. The verified runtime and exact command results appear in the machine-readable records.")
    regeneration += "<pre>QT_QPA_PLATFORM=offscreen /usr/bin/python3 source/build_holdall.py\nQT_QPA_PLATFORM=offscreen /usr/bin/python3 source/verify_native.py\nQT_QPA_PLATFORM=offscreen /usr/bin/python3 source/configure_view.py Norsk_Hydro_Holdall_R01.FCStd --evidence records/view_configuration.json\nQT_QPA_PLATFORM=offscreen /usr/bin/python3 source/scan_interference.py\nQT_QPA_PLATFORM=offscreen /usr/bin/python3 source/export_holdall.py\nQT_QPA_PLATFORM=offscreen /usr/bin/python3 source/curve_assessment.py\nQT_QPA_PLATFORM=offscreen /usr/bin/python3 source/verify_exports.py\nQT_QPA_PLATFORM=offscreen /usr/bin/python3 source/verify_regeneration.py\npython3 source/render_holdall.py\npython3 source/make_reports.py</pre>"
    regeneration += para("The build scripts expect FreeCAD’s Python modules, including Part and MeshPart; the supplied report builder expects Python 3 and WeasyPrint. Rendering and verification entry points are documented beside their source. Read the project README for the tested sequence and any runtime-specific paths.")
    regeneration += para("Build-time authoring scripts are not a dependency of the saved model’s normal parameter editing. Exported STL uses millimetres by project convention; 3MF explicitly declares millimetres. Individual print meshes are oriented and translated as recorded in the manifest; STEP retains the model datum.")
    regeneration += table(["Record / output", "Role"], [
        ["Norsk_Hydro_Holdall_R01.FCStd", "Editable native master."],
        ["source/", "Complete authoring, export, rendering, verification and report source."],
        ["records/", "Identity, parameters, component decisions, dimensions, fits, measured tests and exact limitations."],
        ["exports/", "Assembly / part STEP, separated STL, individual 3MF and geometry-only platform layouts."],
        ["views/", "Assembled, exploded, orthographic and detail views from the delivered geometry."],
        ["artwork/", "Comparative one-side branding and caption-based registration with dimensions and qualifications."],
        ["reports/", "Self-contained editable HTML and matching PDF companions."],
        ["Checksum manifest", "Use the final packaged checksum file to detect changes; report input hashes are also recorded."],
    ])
    body += section("17 / Regeneration and package map", regeneration, "regeneration", True)
    body += section("18 / Sources and inspection record", readable_sources(proto["sources"]), "sources", True)
    return document("Norsk Hydro Holdall R01 — Engineering Guide", body, generated)


def make_verification(proto: dict, plan: dict, manifest: dict, native: dict | None,
                      exports: dict | None, curve: dict | None, donor: dict, generated: str) -> str:
    nc, ec = list_checks(native, "Native verification"), list_checks(exports, "Export readback")
    body = "<div class='masthead'><p class='kicker'>BR 3D MODELS / MEASURED VERIFICATION RECORD</p><h1>Norsk Hydro<br>Holdall R01</h1><p class='subtitle'>Digital checks and open acceptance gates</p></div>"
    body += para("<strong>Requested dated fidelity has not been established.</strong> Historical acceptance remains NOT RUN because the selected 012-4P image, original ILE690 drawing and several identity / equipment fields are unverified. A digital PASS below applies only to its stated method and measurement.", "notice")
    body += table(["Scope", "Summary"], [
        ["Intended wagon / date", "83 80 4741 012-4P · Tyne Yard · 12 April 1988"],
        ["Native checks", esc(status_count(nc))],
        ["Export readback checks", esc(status_count(ec))],
        ["Historical acceptance", badge("NOT RUN")],
        ["Physical trials", badge("NOT RUN")],
        ["FreeCAD runtime", compact(manifest.get("runtime", "No completed build manifest"))],
        ["Open Cascade", compact(manifest.get("occ", "Not recorded"))],
    ])
    body += para("The construction standard is BR 3D Modelling Reference Pack R01, including its Fine-Detail Railway Models profile. Numerical check tolerances below are project engineering choices; the standard itself does not impose a universal geometry or print-fit tolerance.")
    mesh_tols = sorted({x.get("source_comparison", {}).get("bound_tolerance_mm") for x in (exports or {}).get("mesh_checks", []) if x.get("source_comparison", {}).get("bound_tolerance_mm") is not None})
    body += table(["Comparison", "Target / interpretation"], [
        ["Native restored volume", "Absolute 0.000001 mm³ / relative 0.00000001 where used by the verification routine; the exact check records govern."],
        ["Native placements / lengths", "0.00001 mm numerical tolerance for native transformations where used; not a statement of source or manufacturing precision."],
        ["Mesh bounding box", ("Recorded per-part absolute tolerances: " + ", ".join(number(x, 6) + " mm" for x in mesh_tols) + ". Actual maxima are reported below.") if mesh_tols else "No completed per-part tolerance record present. Readback remains NOT RUN until supplied."],
        ["Mesh volume", "0.5% target maximum difference; watertightness, components and topology checked independently."],
        ["Display / export", "Saved display target: 0.01% and 5°. Actual export manifest: " + esc(export_setting_text(manifest)) + ". " + esc(meshing_adjustment_text())],
    ])
    body += section("Record association with the delivered file", check_table(record_consistency(manifest, native, exports, curve)), "record-association")
    body += section("01 / Native geometry and saved-file behaviour", check_table(nc), "native")
    extended = load("extended_brep_check.json")
    if extended:
        body += section("Extended native BRep inspection", check_table([{
            "id": "Extended component checks", "status": extended.get("status", "NOT RUN"),
            "method": "Recorded extended native BRep check of the returned component definitions, supplementing isValid and single-solid tests",
            "measured": {k: v for k, v in extended.items() if k != "status"},
            "notes": "This check was required after an exact tangent end-sheet bore escaped the basic validity test."}]), "extended-native")
    if native and native.get("parameter_tests"):
        tests = native["parameter_tests"]
        if isinstance(tests, dict):
            tests = [{"parameter": k} | v for k, v in tests.items()]
        rows = []
        for t in tests:
            key = t.get("parameter", t.get("alias", t.get("id", "Parameter test")))
            effect = prose(t.get("measurement", "Recorded geometry")) + "<br>" + esc(number(t.get("before"), 6)) + " → " + esc(number(t.get("after"), 6)) + " " + esc(str(t.get("units", "")))
            effect += "<br>Measured change: " + esc(number(t.get("delta"), 6)) + "."
            if t.get("expected_delta") is not None:
                effect += " Expected: " + esc(number(t["expected_delta"], 6)) + "."
            result = badge(t.get("status", "NOT RUN")) + "<br>Shapes valid: " + esc(str(t.get("shapes_valid", "not recorded")))
            rows.append([part_id(str(key)), esc(number(t.get("old"), 6)) + " → " + esc(number(t.get("new"), 6)) + " mm", effect, result])
        body += section("02 / Measured parameter changes", table(["Control", "Driving edit", "Measured geometry", "Recorded result"], rows) + para("Each listed control was edited through the saved document and ordinary recompute. The separate restoration / reopening checks establish return to the delivery baseline; the full per-component restoration list remains in native_verification.json.", "small"), "edits")
    if native and native.get("issues"):
        body += section("Native issues and qualifications", para(compact(native["issues"])), "native-issues")
    body += section("03 / Actual delivered exports", check_table(ec), "exports", True)
    if exports:
        for key in ("summary", "warnings", "issues", "repairs", "readback_scope", "export_warnings_console", "failures"):
            if exports.get(key):
                body += f"<h3>{esc(human_key(key).capitalize())}</h3>" + para(compact(exports[key]))
        body += para("Per-file measured readback data remain in records/export_verification.json. Files that were not read back must retain NOT RUN; successful export alone is insufficient. No geometry-only 3MF is a prepared slicer job.")
    diagnostics = load("export_mesh_diagnostics.json")
    catch = load("end_catch_brep_correction.json")
    if diagnostics or catch:
        diagnostic_rows = []
        if diagnostics:
            for c in diagnostics.get("checks", []):
                if not str(c.get("part", "")).startswith("13_Buffer"):
                    continue
                trials = c.get("fresh_tessellation_trials", [])
                detail = "; ".join(f"{number(t.get('linear_mm'))} mm / {number(t.get('angle_degrees'))}°: {t.get('self_intersection_pairs', '—')} crossing pairs, {t.get('triangles', '—')} triangles" for t in trials)
                diagnostic_rows.append([part_id(c.get("part", "Buffer")), "Native analytic buffer valid in the recorded extended check. " + prose(detail) + ". Fine linear deflection retained; angular setting changed to 5°."])
            for key, label in [("small_fitting_volume_diagnosis", "Small-fitting volume measurement"),
                               ("solebar_tangency", "Tangent solebar bores"),
                               ("export_links", "Linked assembly STEP export"),
                               ("final_handbrake_native_resolution", "Handbrake native construction")]:
                if diagnostics.get(key):
                    diagnostic_rows.append([label, compact(diagnostics[key])])
        if catch:
            diagnostic_rows.append(["End B upper-catch bore", compact(catch)])
        for adjustment in load("reference_pack_application.json", {}).get("meshing_adjustments", []):
            if adjustment.get("scope") == "Buffers":
                continue  # Detailed buffer trials are already listed above.
            diagnostic_rows.append([esc(adjustment.get("scope", "Selective tessellation")), compact(adjustment)])
        body += section("Warning investigation and corrections", para("The following records preserve development faults and their corrections. The current native and export readback results above govern the delivered files. Native corrections and fresh tessellation were used; a repaired mesh was not substituted for defective native construction.") + table(["Finding", "Recorded investigation / correction"], diagnostic_rows) + para("Full diagnostic data remain in records/export_mesh_diagnostics.json and records/end_catch_brep_correction.json. Development file counts and hashes describe their recorded iteration, not an additional set of deliverable components."), "warning-resolution")
    regeneration = load("regeneration_verification.json")
    body += section("Clean source regeneration", check_table(list_checks(regeneration, "Clean source regeneration")), "regeneration-checks")
    overlap = load("interference_scan.json")
    if overlap:
        overlap_check = {"id": "Assembled native intersections", "status": overlap.get("status", "NOT RUN"),
                         "method": overlap.get("scope", "Exact native BRep intersection check"),
                         "measured": {k: v for k, v in overlap.items() if k not in {"status", "scope", "seconds"}}}
        body += section("Assembly interference", check_table([overlap_check]), "assembly-checks")
    view = load("view_configuration.json")
    if view:
        display = view.get("display_xml_checks", [])
        visibility = view.get("visibility_xml_checks", [])
        view_checks = [
            {"id": "Saved native display configuration", "status": view.get("status", "NOT RUN"),
             "method": "Write native view properties, reopen the saved document / archive and inspect the recorded display, visibility, camera and BRep preservation fields",
             "measured": {"display_objects": len(display), "display_pass": sum(x.get("status") == "PASS" for x in display),
                          "visibility_objects": len(visibility), "visibility_pass": sum(x.get("status") == "PASS" for x in visibility),
                          "changed_native_brep_members": view.get("changed_native_brep_members"),
                          "links_preserved": view.get("links_preserved"),
                          "geometry_unchanged": view.get("geometry_volume_and_face_counts_unchanged")},
             "notes": "Saved metadata is distinct from an OpenGL viewport visual inspection. No pixel-based GUI result is inferred."},
            {"id": "FreeCAD GUI opening appearance", "status": view.get("opening_visual_inspection", "NOT RUN"),
             "method": view.get("camera_scope", "Native camera metadata only")},
        ]
        body += section("Display and appearance scope", check_table(view_checks), "display-checks")
    else:
        body += section("Display and appearance scope", check_table([{"id": "Saved display / GUI appearance", "status": "NOT RUN", "method": "Completed view_configuration.json was not present at report generation."}]), "display-checks")
    body += section("04 / Curve and clearance scope", curve_section(curve, concise=True), "curves", True)
    body += section("05 / Historical and physical gates", table(["Check", "Status", "Reason"], [
        ["Selected 1988 image comparison", badge("NOT RUN"), "The candidate’s image pixels could not be inspected; catalogue text only."],
        ["Original ILE690 / revisions", badge("NOT RUN"), "Original diagram and manufacturer drawings not obtained."],
        ["Exact 1988 identity and equipment", badge("NOT RUN"), "Works / batch, owner or lessor, TOPS, continental suffix, ratings, bogie subtype and exact brake layout remain unresolved."],
        ["Full both-side / both-end fidelity", badge("NOT RUN"), "Production comparators give partial coverage; unknown asymmetries have not been certified."],
        ["Physical process and fit", badge("NOT RUN"), "No printing, washing, curing, assembled fit or measured hardware sample."],
        ["Paint and transfer application", badge("NOT RUN"), "Comparative artwork and colour interpretation only; no application trial."],
        ["Track running", badge("NOT RUN"), "No straight, curve, reverse-curve or coupled-stock running trial."],
        ["Working miniature hood opening", badge("NOT APPLICABLE"), "R01 scope is closed running configuration with removable hoods; no working opening mechanism is claimed."],
    ], "checks"), "gates", True)
    if donor.get("preservation"):
        body += section("06 / Accepted donor preservation", para(compact(donor["preservation"])) + para("The audit inspected actual donor native files and records read-only. It did not newly certify their printing or running. Full file hashes and scope are retained in records/donor_audit.json and records/donor_preservation_final.json."), "donors")
    body += section("07 / What constitutes completion", para("Digital checks can establish native validity, bounded edits, restored saved files, export quality and the sampled clearances. They cannot establish the missing 1988 evidence or physical performance. The project remains an engineering candidate until the historical and physical gates relevant to the requested fidelity are closed.") + para("See the engineering guide for the full feature inventory, source roles, manufacturing brief, materials list, assembly order and remaining evidence requests. This report reads the recorded results without creating additional PASS claims."), "completion")
    return document("Norsk Hydro Holdall R01 — Verification Report", body, generated)


def main(html_only: bool = False) -> None:
    proto, plan = load("prototype_record.json"), load("manufacturing_plan.json")
    if not proto or not plan:
        raise SystemExit("prototype_record.json and manufacturing_plan.json are required")
    manifest = load("build_manifest.json", {})
    native = load("native_verification.json")
    exports = load("export_verification.json")
    curve = load("curve_assessment.json")
    donor = load("donor_audit.json", {})
    final_preservation = load("donor_preservation_final.json")
    if final_preservation:
        archives = final_preservation.get("archives", [])
        donor["preservation"] = {
            "status": final_preservation.get("status", "NOT RUN"),
            "scope": final_preservation.get("scope", "Final read-only donor hash comparison"),
            "accepted_archives": len(archives),
            "checked_extracted_files": sum(a.get("checked_extracted_files", 0) for a in archives),
            "changed_extracted_files": sum(len(a.get("changed_extracted_files", [])) for a in archives),
            "archives_with_matching_hashes": sum(a.get("before_sha256") == a.get("after_sha256") and bool(a.get("before_sha256")) for a in archives),
            "detail_location": "records/donor_preservation_final.json",
        }
    features = []
    feature_path = ROOT / "records/feature_inventory.csv"
    if feature_path.exists():
        with feature_path.open(newline="") as f:
            features = list(csv.DictReader(f))
    params = param_records(manifest)
    values = resolve_params(params)
    native_values = load("parameter_values.json", {})
    numeric_drivers = {p["name"]: p.get("value_or_expression") for p in params if isinstance(p.get("value_or_expression"), (int, float))}
    cache_agrees = bool(native_values) and all(k in native_values and abs(float(native_values[k]) - float(v)) < 1e-8 for k, v in numeric_drivers.items())
    if cache_agrees:
        current_names = {p["name"] for p in params}
        values.update({k: v for k, v in native_values.items() if k in current_names and isinstance(v, (int, float))})
    write_auxiliary_records(manifest, params, plan, values)
    views = sorted((ROOT / "views").glob("*.png"))
    generated = dt.datetime.now(dt.timezone.utc).strftime("%d %B %Y, %H:%M UTC")
    reports = ROOT / "reports"
    reports.mkdir(exist_ok=True)
    documents = {
        "Norsk_Hydro_Holdall_R01_Engineering_Guide": make_guide(proto, plan, manifest, native, exports, curve, donor, params, values, features, views, generated),
        "Norsk_Hydro_Holdall_R01_Verification_Report": make_verification(proto, plan, manifest, native, exports, curve, donor, generated),
    }
    results = []
    for name, content in documents.items():
        hpath = reports / (name + ".html")
        hpath.write_text(content)
        row = {"html": str(hpath.relative_to(ROOT)), "html_sha256": hashlib.sha256(hpath.read_bytes()).hexdigest()}
        if not html_only:
            from weasyprint import HTML
            ppath = reports / (name + ".pdf")
            HTML(string=content, base_url=str(ROOT)).write_pdf(ppath)
            row.update(pdf=str(ppath.relative_to(ROOT)), pdf_sha256=hashlib.sha256(ppath.read_bytes()).hexdigest())
        results.append(row)
        print("WROTE", name, flush=True)
    record = {"generated_utc": generated, "generator": "source/make_reports.py", "font": "Nimbus Sans / Nimbus Sans Bold",
              "source_content": "Each PDF is printed from its same self-contained editable HTML; external photographs are excluded.",
              "inputs": input_hashes(), "available_project_view_files": [str(p.relative_to(ROOT)) for p in views],
              "outputs": results, "visual_review": "NOT RUN by this generator; render and inspect the actual final PDFs separately.",
              "scope": "Report production only. No geometry, history, export or physical check is newly certified by report generation."}
    (ROOT / "records/report_generation.json").write_text(json.dumps(record, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--html-only", action="store_true", help="Generate HTML without WeasyPrint PDF")
    args = parser.parse_args()
    main(args.html_only)
