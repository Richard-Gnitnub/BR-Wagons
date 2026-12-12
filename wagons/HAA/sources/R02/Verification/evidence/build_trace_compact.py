#!/usr/bin/env python3
"""Make the compact HAA upper-hopper trace figure from existing JSON.

Usage: python build_trace_compact.py [--source trace_evidence.json]
                                   [--output-dir .]
Requires Python 3 and Matplotlib. No photographs, network or CAD are needed.
Coordinates and top-rim centring reproduce build_trace_evidence.py exactly;
the view crops to the upper hopper, omitting the earlier contextual wheels.
"""

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def main():
    base = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=base / "trace_evidence.json")
    parser.add_argument("--output-dir", type=Path, default=base)
    args = parser.parse_args()
    data = json.loads(args.source.read_text())
    model = data["model_proposal"]
    args.output_dir.mkdir(parents=True, exist_ok=True)

    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 9.5,
        "axes.labelsize": 9.5,
        "xtick.labelsize": 9,
        "ytick.labelsize": 9,
        "legend.fontsize": 9.5,
        "svg.fonttype": "none",
        "axes.linewidth": 0.6,
    })
    fig = plt.figure(figsize=(7.15, 2.9), facecolor="white")
    ax = fig.add_axes([0.105, 0.25, 0.875, 0.60])
    ax.set_aspect("equal", adjustable="box")
    ax.set_xlim(-55, 55)
    ax.set_ylim(20, 46.5)
    colours = {"model": "#162b40", "350002": "#007f83", "354966": "#b54d0d"}

    half_top = model["body_top_length_mm"] / 2
    half_belt = model["belt_length_mm"] / 2
    top_z = model["body_top_z_mm"]
    belt_z = model["belt_z_mm"]
    fold_x = model["lower_corner_chamfer_x_mm"]
    model_line, = ax.plot(
        [-half_top, half_top, half_belt, -half_belt, -half_top],
        [top_z, top_z, belt_z, belt_z, top_z],
        color=colours["model"], lw=1.55, label="R01 model", zorder=3,
    )
    for sign in [-1, 1]:
        ax.plot([sign * (half_belt - fold_x), sign * half_top],
                [belt_z, top_z], color=colours["model"], lw=0.9, zorder=2)

    handles = [model_line]
    centred = {}
    for identity in ["350002", "354966"]:
        q = data[f"photo_{identity}"]["traced_coordinates_mm"]
        # Identical centring to the existing evidence figure: do not recalculate
        # calibration, alter photo landmarks or symmetrise the lower outline.
        centre_x = (q["top_left"][0] + q["top_right"][0]) / 2
        c = {key: (value[0] - centre_x, value[2]) for key, value in q.items()}
        centred[identity] = c
        keys = ["top_left", "top_right", "belt_right", "belt_left", "top_left"]
        xy = [c[key] for key in keys]
        line, = ax.plot([p[0] for p in xy], [p[1] for p in xy],
                        color=colours[identity], lw=1.1,
                        ls=(0, (4, 2)) if identity == "350002" else (0, (1.3, 2)),
                        marker="o", ms=2.5, markerfacecolor="white",
                        markeredgewidth=0.65,
                        label=f"{identity} trace", zorder=4)
        handles.append(line)
        ax.plot([c["top_left"][0], c["fold_left"][0]],
                [c["top_left"][1], c["fold_left"][1]],
                color=colours[identity], ls=":", lw=0.8, zorder=2)

    # Emphasise the second photograph's lower edge using its unchanged points.
    left = centred["354966"]["belt_left"]
    right = centred["354966"]["belt_right"]
    ax.plot([left[0], right[0]], [left[1], right[1]],
            color=colours["354966"], lw=1.45, ls=(0, (1.3, 2)), zorder=5)
    callout_x = 22
    callout_z = left[1] + (right[1] - left[1]) * (callout_x - left[0]) / (right[0] - left[0])
    ax.annotate("354966 lower outline: parallax affected",
                xy=(callout_x, callout_z), xytext=(3, 21.35),
                ha="center", va="center", color=colours["354966"], fontsize=9.5,
                arrowprops={"arrowstyle": "-", "lw": 0.65,
                            "color": colours["354966"], "shrinkA": 4, "shrinkB": 3})

    ax.set_xlabel("Longitudinal position (model mm)", labelpad=4)
    ax.set_ylabel("Height above rail\n(model mm)", labelpad=6)
    ax.set_xticks([-50, -25, 0, 25, 50])
    ax.set_yticks([20, 25, 30, 35, 40, 45])
    ax.tick_params(length=3, width=0.6, colors="#4b5560")
    ax.grid(color="#dfe4e8", lw=0.45, zorder=0)
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color("#7c8793")
    legend = fig.legend(handles=handles, loc="upper center",
                        bbox_to_anchor=(0.55, 0.99), ncol=3,
                        frameon=False, handlelength=3.0,
                        columnspacing=1.7, handletextpad=0.6)

    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    box = fig.bbox
    checked = [ax.xaxis.label, ax.yaxis.label, legend,
               *ax.get_xticklabels(), *ax.get_yticklabels(), *ax.texts]
    for artist in checked:
        bounds = artist.get_window_extent(renderer)
        assert bounds.x0 >= box.x0 and bounds.y0 >= box.y0, "Clipped annotation"
        assert bounds.x1 <= box.x1 and bounds.y1 <= box.y1, "Clipped annotation"

    fig.savefig(args.output_dir / "trace_compact.png", dpi=200)
    fig.savefig(args.output_dir / "trace_compact.svg")
    fig.savefig(args.output_dir / "trace_compact_report_preview.png", dpi=100)
    plt.close(fig)
    print("Saved trace_compact.png (1430 × 580 px), trace_compact.svg and review preview")


if __name__ == "__main__":
    main()
