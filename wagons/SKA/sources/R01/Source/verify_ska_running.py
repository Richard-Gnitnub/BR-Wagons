#!/usr/bin/env python3
"""Apply the BR SDA R01 running solver to SKA, SPA and SDA in OO scale."""

from argparse import ArgumentParser
from hashlib import sha256
import json
import math
from pathlib import Path


HERE = Path(__file__).resolve().parent
CURVE_TYPES = ("steady_curve", "immediate_reversal")
PRIMARY = "SKA"
PAIRS = ("SKA", "SPA", "SDA")


def add(a, b):
    return a[0] + b[0], a[1] + b[1]


def sub(a, b):
    return a[0] - b[0], a[1] - b[1]


def mul(a, n):
    return a[0] * n, a[1] * n


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1]


def left(a):
    return -a[1], a[0]


def norm(a):
    return math.hypot(*a)


def angle(a, b):
    return math.degrees(math.atan2(abs(dot(left(a), b)), dot(a, b)))


def solve_station(function, lo, hi):
    """Find a bracketed station with secant steps and a bisection fallback."""
    tolerance = 1e-9
    low_value, high_value = function(lo), function(hi)
    if low_value > tolerance or high_value < -tolerance:
        raise ValueError(f"Root is not bracketed between {lo} and {hi}")
    for iteration in range(42):
        if abs(low_value) <= tolerance:
            return lo
        if abs(high_value) <= tolerance:
            return hi
        station = (lo * high_value - hi * low_value) / (high_value - low_value)
        if iteration >= 8:
            station = (lo + hi) / 2
        value = function(station)
        if value < 0:
            lo, low_value = station, value
        else:
            hi, high_value = station, value
    return (lo + hi) / 2


def track(radius, reversal):
    def position(station):
        if radius is None:
            return station, 0.0
        phase = station / radius
        sign = -1 if reversal and station > 0 else 1
        return radius * math.sin(phase), sign * radius * (1 - math.cos(phase))

    def tangent(station):
        if radius is None:
            return 1.0, 0.0
        phase = station / radius
        sign = -1 if reversal and station > 0 else 1
        return math.cos(phase), sign * math.sin(phase)

    return position, tangent


def pose(v, centre_station, radius, reversal, position):
    span = v["support_span_mm"]
    halfarc = span / 2 if radius is None else radius * math.asin(span / (2 * radius))
    if reversal and abs(centre_station) < halfarc:
        # For supports on opposite arcs, the squared chord divided by (2R)^2 is
        # (1 - cos(centre))² + 4 cos(centre) sin²(halfarc / 2R).
        cos_centre = math.cos(centre_station / radius)
        sin_squared = ((span / (2 * radius)) ** 2 - (1 - cos_centre) ** 2) / (4 * cos_centre)
        halfarc = 2 * radius * math.asin(math.sqrt(sin_squared))
    rear_station, front_station = centre_station - halfarc, centre_station + halfarc
    rear, front = position(rear_station), position(front_station)
    axis = mul(sub(front, rear), 1 / span)
    centre = mul(add(rear, front), 0.5)
    return centre, axis, rear_station, front_station


def point(p, x, y=0.0):
    return add(p[0], add(mul(p[1], x), mul(left(p[1]), y)))


def individual(v, radius):
    h = math.sqrt(radius ** 2 - (v["support_span_mm"] / 2) ** 2)
    buffer_end = math.hypot(h, v["buffer_face_x_mm"]) - radius
    body_end = math.hypot(h, v["body_half_length_mm"]) - radius
    body_outer = math.hypot(h + v["body_half_width_mm"], v["body_half_length_mm"]) - radius
    body_inner = radius - h + v["body_half_width_mm"]
    result = {
        "centre_throw_in_mm": radius - h,
        "body_end_centre_throw_out_mm": body_end,
        "buffer_plane_centre_throw_out_mm": buffer_end,
        "body_envelope_in_mm_from_track_centre": body_inner,
        "body_envelope_out_mm_from_track_centre": body_outer,
        "body_corner_out_mm_beyond_straight_half_width": body_outer - v["body_half_width_mm"],
        "support_angle_deg": math.degrees(math.asin(v["support_span_mm"] / (2 * radius))),
    }
    if v["bogie_wheelbase_mm"]:
        result["bogie_axle_attack_deg"] = math.degrees(math.asin(v["bogie_wheelbase_mm"] / (2 * radius)))
    return result


def half_face_width(v, height):
    return math.sqrt(max(0, v["buffer_radius_mm"] ** 2 - (height - v["buffer_height_mm"]) ** 2))


def support_angle(v, p, radius, reversal, position, tangent):
    if not v["bogie_wheelbase_mm"]:
        return max(angle(p[1], tangent(station)) for station in p[2:])
    bogie = {"support_span_mm": v["bogie_wheelbase_mm"]}
    return max(angle(p[1], pose(bogie, station, radius, reversal, position)[1]) for station in p[2:])


def pose_metrics(a, b, p, q, radius, reversal, position, tangent):
    vector = sub(point(q, -b["coupler_pivot_x_mm"]), point(p, a["coupler_pivot_x_mm"]))
    along = mul(vector, 1 / norm(vector))
    across = left(along)
    height = (a["buffer_height_mm"] + b["buffer_height_mm"]) / 2
    face_widths = half_face_width(a, height), half_face_width(b, height)
    side_a, side_b = left(p[1]), left(q[1])
    full_axial_extent = a["buffer_radius_mm"] * abs(dot(side_a, along)) + b["buffer_radius_mm"] * abs(dot(side_b, along))
    width_a = face_widths[0] * abs(dot(side_a, across))
    width_b = face_widths[1] * abs(dot(side_b, across))
    min_gap, min_registration = math.inf, math.inf
    for side in (-1, 1):
        pa = point(p, a["buffer_face_x_mm"], side * a["buffer_half_spacing_mm"])
        pb = point(q, -b["buffer_face_x_mm"], side * b["buffer_half_spacing_mm"])
        d = sub(pb, pa)
        # Signed overlap of matching longitudinal buffer-face pairs, viewed from the coupler.
        registration = min(2 * min(width_a, width_b), width_a + width_b - abs(dot(d, across)))
        min_gap = min(min_gap, dot(d, along) - full_axial_extent)
        min_registration = min(min_registration, registration)
    body_planes = sub(point(q, -b["body_half_length_mm"]), point(p, a["body_half_length_mm"]))
    body_extents = a["body_half_width_mm"] * abs(dot(side_a, along)) + b["body_half_width_mm"] * abs(dot(side_b, along))
    return {
        "buffer_gap_mm": min_gap,
        "buffer_registration_mm": min_registration,
        "body_end_gap_mm": dot(body_planes, along) - body_extents,
        "coupler_yaw_a_deg": angle(along, p[1]),
        "coupler_yaw_b_deg": angle(along, q[1]),
        "support_angle_a_deg": support_angle(a, p, radius, reversal, position, tangent),
        "support_angle_b_deg": support_angle(b, q, radius, reversal, position, tangent),
    }


MINIMUM_METRICS = {"buffer_gap_mm", "buffer_registration_mm", "body_end_gap_mm"}


def assess(a, b, radius, kind, offsets, step, min_margin):
    reversal = kind == "immediate_reversal"
    position, tangent = track(radius, reversal)
    span = a["coupler_pivot_x_mm"] + b["coupler_pivot_x_mm"]
    gap = sum(offsets)
    centre_distance = a["buffer_face_x_mm"] + b["buffer_face_x_mm"] + gap
    link_span = centre_distance - span

    # Include both wagons fully established on each side of the joint.
    sweep = math.ceil((centre_distance + max(a["support_span_mm"], b["support_span_mm"]) / 2 + 5) / step)
    stations = (i * step for i in range(-sweep, sweep + 1)) if reversal else (0.0,)
    extrema = {}
    for station in stations:
        p = pose(a, station, radius, reversal, position)
        anchor = point(p, a["coupler_pivot_x_mm"])
        if radius is None:
            other_station = station + centre_distance
        else:
            def distance_residual(s):
                q = pose(b, s, radius, reversal, position)
                return norm(sub(point(q, -b["coupler_pivot_x_mm"]), anchor)) - link_span

            other_station = solve_station(distance_residual, station + centre_distance - 25, station + centre_distance + 25)
        q = pose(b, other_station, radius, reversal, position)
        metrics = pose_metrics(a, b, p, q, radius, reversal, position, tangent)
        for key, value in metrics.items():
            old = extrema.get(key)
            if old is None or (value < old["value"] if key in MINIMUM_METRICS else value > old["value"]):
                extrema[key] = {"value": value, "first_wagon_track_station_mm": station}

    flags = []
    for key in sorted(MINIMUM_METRICS):
        value = extrema[key]["value"]
        if value < -1e-8:
            flags.append(f"{key}: negative geometry margin")
        elif value < min_margin:
            flags.append(f"{key}: below {min_margin:g} mm planning reserve")
    unknown_limits = []
    for datum, letter in ((a, "a"), (b, "b")):
        coupler_limit = datum["coupler_yaw_limit_deg"]
        if coupler_limit is None:
            unknown_limits.append(f"vehicle {letter.upper()} coupling swing")
        elif extrema[f"coupler_yaw_{letter}_deg"]["value"] > coupler_limit:
            flags.append(f"vehicle {letter.upper()} coupling travel exceeds {coupler_limit:g} degrees")
        bogie_limit = datum["bogie_yaw_limit_deg"]
        if bogie_limit is not None and extrema[f"support_angle_{letter}_deg"]["value"] > bogie_limit:
            flags.append(f"vehicle {letter.upper()} bogie travel exceeds {bogie_limit:g} degrees")

    for record in extrema.values():
        record["value"] = round(record["value"], 5)
    return {
        "straight_face_gap_mm": round(gap, 5),
        "coupler_face_offsets_per_end_mm": [round(value, 5) for value in offsets],
        "samples": 2 * sweep + 1 if reversal else 1,
        "extrema": extrema,
        "geometry_screen": "RESTRICT" if flags else "CANDIDATE",
        "restrictions": flags,
        "unverified_limits": unknown_limits,
        "physical_trials": "NOT RUN",
    }


def pulling_face_offsets(pair, vehicles, scenario):
    delta = scenario["face_offset_delta_per_end_mm"] + scenario["spa_family_extra_offset_mm"]
    return [vehicles[name]["coupler_face_offset_mm"] + delta for name in pair]


def symmetric_curve_check(vehicle, radius, row):
    """Compare the numerical pose with the closed form for two equal chords."""
    offset = row["straight_face_gap_mm"] / 2
    h = math.sqrt(radius ** 2 - (vehicle["support_span_mm"] / 2) ** 2)
    pivot = vehicle["coupler_pivot_x_mm"]
    buffer_x = vehicle["buffer_face_x_mm"]
    reach = buffer_x - pivot + offset
    yaw = math.atan2(pivot, h) + math.asin(reach / math.hypot(h, pivot))
    inside = vehicle["buffer_half_spacing_mm"] + vehicle["buffer_radius_mm"]
    buffer_gap = 2 * ((h - inside) * math.sin(yaw) - buffer_x * math.cos(yaw))
    for key, value in (("buffer_gap_mm", buffer_gap),
                       ("coupler_yaw_a_deg", math.degrees(yaw)),
                       ("coupler_yaw_b_deg", math.degrees(yaw))):
        if abs(row["extrema"][key]["value"] - value) > 1e-5:
            raise AssertionError(f"SKA–SKA {radius:g} mm {key} differs from the closed form")


def summarise(results, scenarios, peers):
    summary = {}
    for peer in peers:
        pair = [PRIMARY, peer]
        name = "–".join(pair)
        summary[name] = {}
        for scenario in scenarios:
            summary[name][scenario] = {}
            for route in CURVE_TYPES:
                rows = [row for row in results if row["pair"] == pair
                        and row["scenario"] == scenario and row["route"] == route]
                candidates = [row["radius_mm"] for row in rows if row["geometry_screen"] == "CANDIDATE"]
                restrictions = [row["radius_mm"] for row in rows if row["geometry_screen"] == "RESTRICT"]
                summary[name][scenario][route] = {
                    "first_tested_candidate_radius_mm": min(candidates, default=None),
                    "candidates_mm": candidates,
                    "restricted_mm": restrictions,
                }
    return summary


def run(config):
    vehicles = config["vehicles"]
    radii = config["radii_mm"]
    scenarios = config["coupling_scenarios"]
    step = config["station_step_mm"]
    refinement = config["refinement_step_mm"]
    margin = config["minimum_screening_margin_mm"]
    routes = [(None, "straight")]
    routes += [(r, kind) for r in radii for kind in CURVE_TYPES]
    results = []
    maximum_refinement_delta = 0.0
    for peer in PAIRS:
        pair = (PRIMARY, peer)
        a, b = (vehicles[key] for key in pair)
        for radius, kind in routes:
            for name, scenario in scenarios.items():
                offsets = pulling_face_offsets(pair, vehicles, scenario)
                row = assess(a, b, radius, kind, offsets, step, margin)
                if kind == "immediate_reversal":
                    refined = assess(a, b, radius, kind, offsets, refinement, margin)
                    delta = max(abs(row["extrema"][key]["value"] - refined["extrema"][key]["value"])
                                for key in row["extrema"])
                    maximum_refinement_delta = max(delta, maximum_refinement_delta)
                    if row["geometry_screen"] != refined["geometry_screen"] or delta > 0.03:
                        raise AssertionError(f"Reversal screen failed resolution check for {pair}, {radius}, {name}")
                    row = refined
                results.append(dict(pair=list(pair), radius_mm=radius, route=kind, scenario=name, **row))
    checks = []
    for row in results:
        if row["route"] != "straight":
            continue
        extrema = row["extrema"]
        if abs(extrema["buffer_gap_mm"]["value"] - row["straight_face_gap_mm"]) > 1e-5:
            raise AssertionError(f"Straight buffer separation differs from the specified reach in {row['pair']}")
        if max(extrema["coupler_yaw_a_deg"]["value"], extrema["coupler_yaw_b_deg"]["value"]) > 1e-5:
            raise AssertionError(f"Unexpected coupler yaw on straight track in {row['pair']}")
    checks.append({"name": "Straight gaps and yaw", "status": "PASS"})
    for row in results:
        if row["route"] == "steady_curve" and row["pair"] == [PRIMARY, PRIMARY]:
            symmetric_curve_check(vehicles[PRIMARY], row["radius_mm"], row)
    checks.append({"name": "SKA–SKA closed-form yaw and buffer gap", "status": "PASS"})
    checks.append({"name": "Immediate reversal refinement", "status": "PASS",
                   "screening_step_mm": step, "reported_step_mm": refinement,
                   "maximum_absolute_margin_or_angle_change": round(maximum_refinement_delta, 5)})
    expected_rows = len(PAIRS) * len(routes) * len(scenarios)
    tested = {(tuple(row["pair"]), row["route"], row["radius_mm"], row["scenario"]) for row in results}
    if len(results) != expected_rows or len(tested) != expected_rows:
        raise AssertionError("The running matrix has missing or repeated cases")
    checks.append({"name": "Pair, radius, route and reach coverage", "status": "PASS",
                   "nominal_curve_cases": len(PAIRS) * len(radii) * len(CURVE_TYPES),
                   "total_cases_including_straights_and_reach_variants": expected_rows})
    return {
        "status": "PASS",
        "physical_trials": "NOT RUN",
        "checks": checks,
        "method": "Rigid chord poses solving support and articulated pulling-face distances. Projected buffer registration at mean buffer axis height; conservative axial gap uses complete projected face radii. Conservative rectangular body ends. Signed margins use the common coupler axis. Uniform reversal sampling, no easing spiral or interposed straight.",
        "limits": [
            "Ideal pivots and effective reach describe geometric demand. Coupler-head compatibility, engagement, slack, height tolerances and centring forces require the installed hardware.",
            "The screening reserve is 0.50 mm. Stock geometry requires separate checks for cushioning, flange guidance, ride, track tolerance, gradients and turnouts.",
            "A CANDIDATE result identifies a tested digital trial configuration. Establish an operating radius with physical trials."
        ],
        "screening_margin_mm": margin,
        "sources": config["evidence"],
        "vehicles": vehicles,
        "summary_limits": summarise(results, scenarios, PAIRS),
        "single_vehicle_steady": {
            key: {str(r): individual(v, r) for r in radii} for key, v in vehicles.items()
        },
        "pairings": results,
    }


def read_record(path):
    return json.loads(path.read_text(encoding="utf-8"))


def fingerprint(path):
    return sha256(path.read_bytes()).hexdigest()


def require_hash(path, expected):
    if fingerprint(path) != expected:
        raise ValueError(f"Fingerprint differs: {path}")


def verified_config(inputs, native, master, manifest):
    basis = read_record(inputs)
    measured = read_record(native)
    for path, key in ((inputs, "input_sha256"), (master, "master_sha256"),
                      (manifest, "manifest_sha256"), (HERE / "verify_ska_running_cad.py", "source_sha256")):
        require_hash(path, measured[key])
    if measured["status"] != "PASS" or any(result != "PASS" for result in measured["checks"].values()):
        raise ValueError("The exact native SKA running audit must pass before solving")

    baselines = HERE / "running_baselines"
    peers = {}
    evidence = dict(basis["evidence"])
    for peer in ("SPA", "SDA"):
        paths = {kind: baselines / f"{peer.lower()}_{kind}.json"
                 for kind in ("running_inputs", "native_datums")}
        for kind, path in paths.items():
            require_hash(path, evidence[peer][f"{kind}_sha256"])
        native_record = read_record(paths["native_datums"])
        if (native_record["master_sha256"] != evidence[peer]["native_master_sha256"]
                or native_record["input_sha256"] != evidence[peer]["running_inputs_sha256"]
                or any(check != "PASS" for check in native_record["checks"].values())):
            raise ValueError(f"Archived native {peer} running evidence does not reconcile")
        peers[peer] = read_record(paths["running_inputs"])["vehicles"][peer]

    geometry = measured["actual_native_datums"]
    max_plan = geometry["body_plan_envelope_mm"]["loaded"]
    actual_vehicle = dict(basis["vehicle"])
    actual_vehicle.update(
        support_span_mm=geometry["support_span_mm"],
        buffer_face_x_mm=max(geometry["buffer_face_x_mm"]),
        buffer_half_spacing_mm=max(geometry["buffer_spacing_mm"]) / 2,
        buffer_height_mm=max(geometry["buffer_heights_mm"]),
        buffer_radius_mm=max(geometry["buffer_head_diameters_mm"]) / 2,
        coupler_pivot_x_mm=max(geometry["coupler_pivot_x_mm"]),
        coupler_face_offset_mm=min(geometry["coupler_face_offset_mm"]),
        coupler_yaw_limit_deg=measured["native_coupling_yaw_limit_deg"],
        body_half_length_mm=max(max_plan["half_length_mm"], peers["SPA"]["body_half_length_mm"]),
        body_half_width_mm=max(max_plan["half_width_mm"], peers["SPA"]["body_half_width_mm"]),
    )
    evidence["SKA"] = {
        "native_master_sha256": measured["master_sha256"],
        "native_running_datums_sha256": fingerprint(native),
        "native_manifest_sha256": measured["manifest_sha256"],
        "measured_plan_envelopes_mm": geometry["body_plan_envelope_mm"],
    }
    baseline = read_record(baselines / "sda_running_inputs.json")
    return {
        **{name: baseline[name] for name in ("radii_mm", "station_step_mm", "refinement_step_mm",
                                             "minimum_screening_margin_mm", "coupling_scenarios")},
        "vehicles": {PRIMARY: actual_vehicle, **peers},
        "evidence": evidence,
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, default=HERE / "ska_running_basis.json")
    parser.add_argument("--native", type=Path, default=HERE.parent / "verification/native_running_datums.json")
    parser.add_argument("--master", type=Path, default=HERE.parent / "cad/BR_SKA_R01.FCStd")
    parser.add_argument("--manifest", type=Path, default=HERE / "export_inputs.json")
    parser.add_argument("--output", type=Path, default=HERE.parent / "verification/running_verification.json")
    args = parser.parse_args()
    config = verified_config(args.inputs, args.native, args.master, args.manifest)
    results = run(config)
    results["inputs_sha256"] = fingerprint(args.inputs)
    results["solver_sha256"] = fingerprint(Path(__file__))
    args.output.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
