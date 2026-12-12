#!/usr/bin/env python3
"""Build the running assessment and blank physical trial sheet from verified results."""

from argparse import ArgumentParser
import csv
import json
from pathlib import Path


PROJECT = Path(__file__).resolve().parents[1]
ROUTES = {"steady_curve": "Steady", "immediate_reversal": "Immediate reversal"}


def pair_label(row):
    return "–".join(row["pair"])


def result(row, key):
    return row["extrema"][key]["value"]


def add_matrix(lines, rows, pairs):
    lines.extend([
        "| Radius, mm | Track | " + " | ".join(pairs) + " |",
        "|---:|---|---|---|---|",
    ])
    labels = {"CANDIDATE": "Candidate", "RESTRICT": "Restrict"}
    cells = {(row["radius_mm"], row["route"], pair_label(row)): labels[row["geometry_screen"]]
             for row in rows if row["radius_mm"] is not None}
    for radius in sorted({row["radius_mm"] for row in rows if row["radius_mm"] is not None}):
        for route, label in ROUTES.items():
            values = " | ".join(cells[radius, route, pair] for pair in pairs)
            lines.append(f"| {radius:,} | {label} | {values} |")


def add_measurements(lines, rows, pairs):
    lines.extend([
        "",
        "## Nominal geometry at the tight steady arc and two reverse cases",
        "",
        "| Pair | Straight face gap, mm | 505 mm steady edge gap, mm | 505 mm reverse registration, mm | SKA / peer yaw on 505 mm reverse | 900 mm reverse registration, mm |",
        "|---|---:|---:|---:|---:|---:|",
    ])
    index = {(pair_label(row), row["route"], row["radius_mm"]): row for row in rows}
    for pair in pairs:
        steady = index[pair, "steady_curve", 505]
        reverse = index[pair, "immediate_reversal", 505]
        reverse_900 = index[pair, "immediate_reversal", 900]
        lines.append(
            f"| {pair} | {steady['straight_face_gap_mm']:.2f} | "
            f"{result(steady, 'buffer_gap_mm'):+.2f} | {result(reverse, 'buffer_registration_mm'):+.2f} | "
            f"{result(reverse, 'coupler_yaw_a_deg'):.2f}° / {result(reverse, 'coupler_yaw_b_deg'):.2f}° | "
            f"{result(reverse_900, 'buffer_registration_mm'):+.2f} |"
        )


def write_report(path, data):
    pairs = list(data["summary_limits"])
    nominal = [row for row in data["pairings"] if row["scenario"] == "nominal"]
    vehicle = data["vehicles"]["SKA"]
    measured = data["sources"]["SKA"]["measured_plan_envelopes_mm"]
    lines = [
        "# BR SKA R01 digital running assessment",
        "",
        "The geometry screen covers each combination of pair, radius and track arrangement. A candidate has clearance, buffer registration and yaw within the stated modelling margins. Physical trials are **NOT RUN**.",
        "",
        "## Nominal geometry screen",
        "",
    ]
    add_matrix(lines, nominal, pairs)
    add_measurements(lines, nominal, pairs)
    lines.extend([
        "",
        f"Negative registration flags potential lateral buffer bypass under compression. The native SKA pocket and gauge sweep covers ±{vehicle['coupler_yaw_limit_deg']:g}°.",
        "",
        "## First tested candidate radius, mm",
        "",
        "| Pair | Head reach arrangement | Steady | Immediate reverse |",
        "|---|---|---:|---:|",
    ])
    labels = {"nominal": "Nominal", "compressed": "0.25 mm shorter per coupled end",
              "short_SPA_ends": "1.25 mm pulling-face offset at both coupled ends"}
    for pair, scenarios in data["summary_limits"].items():
        for name, routes in scenarios.items():
            cells = []
            for route in ROUTES:
                radius = routes[route]["first_tested_candidate_radius_mm"]
                cells.append(f"{radius:,}" if radius is not None else "None")
            lines.append(f"| {pair} | {labels[name]} | {' | '.join(cells)} |")
    lines.extend([
        "",
        "## Inputs and scope",
        "",
        f"The reopened SKA measures {2 * vehicle['buffer_face_x_mm']:.3f} mm over buffers "
        f"and runs on an {vehicle['support_span_mm']:.3f} mm axle chord. "
        f"Its model coupling gauge reaches {vehicle['coupler_face_offset_mm']:.2f} mm beyond each buffer plane. "
        "The released SPA and SDA use the same effective reach and yaw limits from their archived running records. "
        "The mixed pairs assume compatible heads at these reaches. Measure the installed heads, slack, yaw and heights at the bench.",
        "",
        f"The empty and loaded SKA have measured plan half-lengths of {measured['empty']['half_length_mm']:.3f} and "
        f"{measured['loaded']['half_length_mm']:.3f} mm, with respective half-widths of "
        f"{measured['empty']['half_width_mm']:.3f} and {measured['loaded']['half_width_mm']:.3f} mm. "
        f"The solver uses the loaded envelope widened as necessary to cover the conservative SPA donor outline "
        f"({vehicle['body_half_length_mm']:.3f} mm half-length and {vehicle['body_half_width_mm']:.3f} mm half-width).",
        "",
        "The SDA R01 calculation holds each wagon on its axle chord and solves the distance between the end pivots at the specified paired pulling-face reach. The immediate reverse joins opposing arcs of equal radius with a common tangent. The movement uses 0.25 mm station increments. A 0.50 mm repeat gives the same classifications.",
        "",
        "The calculation projects each buffer head onto the common coupling axis for longitudinal clearance and across that axis for face registration at mean buffer height. Negative registration indicates a possible sideways bypass under compression. The body calculation bounds the fixed plan with a conservative rectangle. The geometry screen requires 0.50 mm clearance and registration margins, plus travel within the model yaw limits. Loading within the fixed plan leaves the planar assessment unchanged. The same calculation covers mirror-image layouts and travel in either direction under the symmetric envelope assumptions.",
        "",
        "Track gauge tolerance, flange guidance, curves with vertical changes, buffer cushioning, bought-head engagement, vehicle dynamics and load retention need bench or running trials.",
        "",
        "## Reproduce",
        "",
        "Run from the project root with Python 3.",
        "",
        "```sh",
        "source/run_freecad.sh source/verify_ska_running_cad.py",
        "python3 source/verify_ska_running.py",
        "python3 source/document_ska_running.py",
        "```",
        "",
        "The [full matrix](../verification/running_verification.json) gives the inputs, extrema, worst locations, classifications and method checks. The [physical trial register](../verification/physical_running_trials.csv) records the pending bench and running checks. Use the approved head reach and begin with the larger candidate radii. Record the empty and loaded tests in both directions under pull and propulsion.",
        "",
        "The [native readback](../verification/native_running_datums.json) ties the calculation to the exact master and manifest. It checks axle positions, buffer alignment and coupling reaches. It sweeps both pockets and head gauges through ±15° in 1° steps against the assembled wagon and lift-out load.",
        "",
        "The SKA prototype diagram gives 41 m singly and 50 m close coupled, equivalent to 538 mm and 656 mm at 1:76.2. The digital screening uses the model's axle, buffer and coupling datums.",
        "",
        "[SKA SK003A Issue 1](https://www.barrowmoremrg.co.uk/BRBDocuments/Book320part4Issue.pdf#page=12) · [SPA SP020A Issue 3](https://www.barrowmoremrg.co.uk/BRBDocuments/Book320part4Issue.pdf#page=20) · [SDA SD001A Issue 1](https://www.barrowmoremrg.co.uk/BRBDocuments/Book320part4Issue.pdf#page=10)",
    ])
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_trials(path, data):
    headings = ["trial", "pair", "radius_mm", "track", "nominal_digital_screen",
                "physical_status", "measurement_or_observations"]
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(headings)
        for title, notes in (
            ("Wheel and brake clearance", "Measure back-to-back and endfloat. Check free rotation across endfloat."),
            ("Buffer and coupling alignment", "Measure buffer height, face alignment, neutral head reach and free yaw both ways."),
            ("Saddle seat coupons", "Measure both mating parts. Record clearance, seating depth, contact and repeatability."),
            ("Load seat and lift-out", "Fit all locators, check for rocking, lift vertically, inspect locators and repeat."),
        ):
            writer.writerow([title, "", "", "Bench", "", "NOT RUN", notes])
        for row in data["pairings"]:
            if row["scenario"] == "nominal":
                writer.writerow(["Coupled running", pair_label(row), row["radius_mm"],
                                 ROUTES.get(row["route"], "Straight"), row["geometry_screen"],
                                 "NOT RUN", "Record installed couplers, direction, pull or push, load and symptoms."])


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=PROJECT / "verification/running_verification.json")
    parser.add_argument("--report", type=Path, default=PROJECT / "docs/Digital_Running_Assessment.md")
    parser.add_argument("--trials", type=Path, default=PROJECT / "verification/physical_running_trials.csv")
    args = parser.parse_args()
    data = json.loads(args.input.read_text(encoding="utf-8"))
    write_report(args.report, data)
    write_trials(args.trials, data)


if __name__ == "__main__":
    main()
