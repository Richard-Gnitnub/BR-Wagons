"""Screen adjacent rigid FPA wagons using envelopes from the saved native assembly."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path

import FreeCAD as App

RADII_MM = (505, 572, 600, 900, 1200)
GAPS_MM = tuple(3.0 + 0.25 * step for step in range(13))
REVERSE_SAMPLES = 121
CONSTANT_CURVE_SAMPLES = 1
EPSILON_MM = 1e-8
Point = tuple[float, float]


@dataclass(frozen=True)
class Rectangle:
    center: Point
    half_length: float
    half_width: float


@dataclass(frozen=True)
class Pose:
    center: Point
    forward: Point
    lateral: Point


def dot(a: Point, b: Point) -> float:
    return a[0] * b[0] + a[1] * b[1]


def track_point(arc: float, radius: float, reverse: bool) -> Point:
    angle = arc / radius
    y = radius * (1 - math.cos(angle))
    return radius * math.sin(angle), -y if reverse and arc < 0 else y


def axle_pose(position: float, wheelbase: float, radius: float, reverse: bool) -> Pose:
    rear = position - wheelbase / 2
    ax, ay = track_point(rear, radius, reverse)
    # Solve for the second arc position with the exact rigid wheelbase chord.
    low, high = rear + wheelbase * .99, rear + wheelbase * 1.03
    for _ in range(36):
        mid = (low + high) * .5
        bx, by = track_point(mid, radius, reverse)
        if math.hypot(bx - ax, by - ay) < wheelbase:
            low = mid
        else:
            high = mid
    bx, by = track_point((low + high) * .5, radius, reverse)
    length = math.hypot(bx - ax, by - ay)
    forward = (bx - ax) / length, (by - ay) / length
    return Pose(((ax + bx) / 2, (ay + by) / 2), forward, (-forward[1], forward[0]))


def world_center(box: Rectangle, pose: Pose) -> Point:
    x, y = box.center
    return (
        pose.center[0] + x * pose.forward[0] + y * pose.lateral[0],
        pose.center[1] + x * pose.forward[1] + y * pose.lateral[1],
    )


def projected_radius(box: Rectangle, pose: Pose, axis: Point) -> float:
    return box.half_length * abs(dot(pose.forward, axis)) + box.half_width * abs(dot(pose.lateral, axis))


def overlaps(a: Rectangle, b: Rectangle, first: Pose, second: Pose) -> bool:
    ax, ay = world_center(a, first)
    bx, by = world_center(b, second)
    spacing = bx - ax, by - ay
    for axis in (first.forward, first.lateral, second.forward, second.lateral):
        extent = projected_radius(a, first, axis) + projected_radius(b, second, axis)
        if abs(dot(spacing, axis)) >= extent - EPSILON_MM:
            return False
    return True


def screen(
    boxes: list[Rectangle], wheelbase: float, length: float, radius: float, gap: float, reverse: bool,
) -> dict[str, float | int | str]:
    pitch = length + gap
    reach = pitch + 50
    positions = ([-reach + 2 * reach * index / (REVERSE_SAMPLES - 1) for index in range(REVERSE_SAMPLES)]
                 if reverse else [0.0])
    collisions = 0
    for position in positions:
        first = axle_pose(position, wheelbase, radius, reverse)
        second = axle_pose(position + pitch, wheelbase, radius, reverse)
        collisions += any(overlaps(a, b, first, second) for a in boxes for b in boxes)
    return {"curve": "immediate reverse" if reverse else "constant",
            "radius_mm": radius, "nominal_tangent_gap_mm": gap,
            "samples": len(positions), "overlapping_poses": collisions}


def sha256(path: Path) -> str:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def run(master: Path) -> dict[str, object]:
    before = sha256(master)
    doc = App.openDocument(str(master.resolve()))
    try:
        doc.recompute()
        source = {
            link.LinkedObject.Label: link.Shape.BoundBox
            for link in doc.getObject("Empty_wagon").Group
        }
        frame = source["SAA_FPA_frame"]
        buffers = [source[f"Buffer_{suffix}"] for suffix in ("LA", "LB", "RA", "RB")]
        wheel_positions = sorted(source[f"Wheelset_{index}"].Center.x for index in (1, 2))
        wheelbase = wheel_positions[1] - wheel_positions[0]
        length = max(box.XMax for box in buffers) - min(box.XMin for box in buffers)
        boxes = [
            Rectangle(((box.XMin + box.XMax) / 2, (box.YMin + box.YMax) / 2),
                      box.XLength / 2, box.YLength / 2)
            for box in [frame, *buffers]
        ]
    finally:
        App.closeDocument(doc.Name)
    if sha256(master) != before:
        raise ValueError("Clearance screen changed the native document")
    results = [screen(boxes, wheelbase, length, radius, gap, reverse)
               for radius in RADII_MM for gap in GAPS_MM for reverse in (False, True)]
    first_clear = {
        str(radius): next(
            (gap for gap in GAPS_MM if all(
                row["overlapping_poses"] == 0 for row in results
                if row["radius_mm"] == radius and row["nominal_tangent_gap_mm"] == gap
            )),
            None,
        )
        for radius in RADII_MM
    }
    return {"scope": "provisional plan-envelope screen", "native_master_sha256": before,
            "wheelbase_mm": wheelbase, "length_over_buffers_mm": length,
            "pitch_basis": "length over buffers plus assumed straight gap, measured in track arc length",
            "envelopes": "native frame and four buffer bounding rectangles",
            "lowest_tested_gap_clear_on_both_routes_mm": first_clear,
            "constant_curve_samples": CONSTANT_CURVE_SAMPLES, "immediate_reverse_samples": REVERSE_SAMPLES,
            "results": results, "physical_running": "NOT RUN", "coupling_design": "BLOCKED"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("master", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    with args.report.open("x", encoding="utf-8") as handle:
        json.dump(run(args.master), handle, indent=2)
        handle.write("\n")


if __name__ == "__main__":
    main()
