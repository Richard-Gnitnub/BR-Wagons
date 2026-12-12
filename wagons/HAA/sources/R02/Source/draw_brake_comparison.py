"""Draw the derived R01/R02 HAA handbrake comparison without source imagery.

Run from any directory with the project Python environment.  All geometry is in
model mm at 1:76.2.  This script does not open or modify a CAD document.
"""
from pathlib import Path
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyArrowPatch
from matplotlib.lines import Line2D

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output/HAA_Hopper_R02/previews"
OUT.mkdir(parents=True, exist_ok=True)

# R01: arithmetic midpoints of the six vertices in build/build_haa.py.
# FrameTop=16; tip edges Z12.7,13.6; intermediate edges Z8.9,9.8;
# root edges Z4.4,5.3. Tip X=HeadstockLength/2-4=48.5.
R01 = [(0.0, 4.85), (30.0, 9.35), (48.5, 13.15)]
R02 = [(13.5, 6.0), (21.5, 5.5), (47.8, 13.0), (51.5, 13.0)]
SPAN1 = R01[-1][0] - R01[0][0]
SPAN2 = R02[-1][0] - R02[0][0]
REDUCTION = 100 * (SPAN1-SPAN2)/SPAN1

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "svg.fonttype": "none",
    "pdf.fonttype": 42,
    "axes.linewidth": 0.7,
})
INK = "#23303A"
MUTED = "#53616B"
OLD = "#A14C3D"
NEW = "#086D91"
PALE = "#D7EBF2"
RULE = "#AEBBC2"

fig = plt.figure(figsize=(7.6, 5.8), facecolor="white")
fig.text(.09, .945, "HAA handbrake: R01 to R02", color=INK,
         fontsize=16, weight="bold", va="top")
fig.text(.09, .895, "Derived geometry  |  OO 1:76.2  |  Model dimensions in mm",
         color=MUTED, fontsize=10.2, va="top")

ax = fig.add_axes([.10, .315, .865, .47])
ax.set_xlim(-2.5, 55)
ax.set_ylim(-4.6, 19)
ax.set_aspect("equal", adjustable="box")
ax.set_xticks(range(0, 51, 10))
ax.set_yticks([0, 5, 10, 15])
ax.set_xlabel("X from wheelbase centre (mm)", labelpad=7, color=INK, fontsize=9.4)
ax.set_ylabel("Z above rail (mm)", labelpad=8, color=INK, fontsize=9.4)
ax.tick_params(axis="both", labelsize=9, colors=MUTED, length=3)
for side in ("top", "right"):
    ax.spines[side].set_visible(False)
for side in ("left", "bottom"):
    ax.spines[side].set_color(RULE)

# Rectangular location bounds preserve their actual X:Z proportions.
for x, z in R02:
    ax.add_patch(Rectangle((x-1.5, z-.8), 3, 1.6,
                          facecolor=PALE, edgecolor=NEW,
                          linewidth=.55, linestyle=(0,(2,2)), zorder=1))

x1, z1 = zip(*R01)
x2, z2 = zip(*R02)
ax.plot(x1, z1, color=OLD, lw=1.8, linestyle=(0,(5,3)), zorder=3)
ax.plot(x2, z2, color=NEW, lw=2.4, zorder=4,
        solid_capstyle="round", solid_joinstyle="round")
ax.scatter([R01[0][0]], [R01[0][1]], s=26, facecolor="white",
           edgecolor=OLD, linewidth=1.3, zorder=5)
ax.scatter(x2, z2, s=21, facecolor=NEW, edgecolor="white",
           linewidth=.7, zorder=5)

ax.text(-.8, 8.0, "R01 pivot", fontsize=9.2, color=OLD,
        ha="left", va="bottom",
        bbox=dict(facecolor="white", edgecolor="none", pad=2.0), zorder=8)
ax.plot([.0,.0],[5.3,7.45],color=OLD,lw=.7,zorder=2)

# Feature letters have dedicated clear space; the coordinate key sits below
# the drawing. No dimensional arrow passes beneath a label.
letter_positions = [(13.5,3.9),(21.5,3.25),(46.2,16.2),(53.0,16.2)]
for letter,(px,pz),(tx,tz) in zip("ABCD",R02,letter_positions):
    ax.text(tx,tz,letter,color=NEW,fontsize=10.5,weight="bold",
            ha="center",va="center",zorder=9,
            bbox=dict(facecolor="white",edgecolor="none",pad=4.5))
    if letter in "CD":
        ax.plot([tx,px],[tz-1.1,pz+.95],color=NEW,lw=.65,zorder=2)

def dimension(xa, xb, za, zb, height, label, colour):
    # Extent lines stop just beyond the dimensional line. These are annotation
    # lines, not additional lever geometry.
    for x,z in ((xa,za),(xb,zb)):
        ax.plot([x,x],[z-.4,height-.5],color=colour,alpha=.45,lw=.65,zorder=0)
    ax.add_patch(FancyArrowPatch((xa,height),(xb,height),
        arrowstyle="<->", mutation_scale=9, lw=.9, color=colour,zorder=2))
    ax.text((xa+xb)/2,height,label,ha="center",va="center",color=colour,
        fontsize=9.5,weight="bold",zorder=10,
        bbox=dict(facecolor="white",edgecolor="none",pad=5))

dimension(R01[0][0],R01[-1][0],R01[0][1],R01[-1][1],.8,
          "R01 span 48.5 mm",OLD)
dimension(R02[0][0],R02[-1][0],R02[0][1],R02[-1][1],-2.2,
          "R02 span 38.0 mm",NEW)

legend_handles = [
    Line2D([0],[0],color=OLD,lw=1.8,linestyle=(0,(5,3)),label="R01 centreline"),
    Line2D([0],[0],color=NEW,lw=2.4,label="R02 centreline"),
    Rectangle((0,0),1,1,facecolor=PALE,edgecolor=NEW,lw=.55,
              linestyle=(0,(2,2)),label="Photo uncertainty"),
]
fig.legend(handles=legend_handles,loc="upper left",bbox_to_anchor=(.08,.852),
           ncol=3,frameon=False,fontsize=9.3,handlelength=2.4,
           columnspacing=1.5,borderaxespad=0)

key = [("A", "Fulcrum", "(13.5, 6.0)"),
       ("B", "Low dogleg", "(21.5, 5.5)"),
       ("C", "End of rise", "(47.8, 13.0)"),
       ("D", "Handle tip", "(51.5, 13.0)")]
for x,(letter,name,coord) in zip([.09,.315,.54,.765],key):
    fig.text(x,.222,letter,color=NEW,fontsize=10.5,weight="bold",va="top")
    fig.text(x+.025,.222,name,color=INK,fontsize=9.6,weight="bold",va="top")
    fig.text(x+.025,.191,coord,color=MUTED,fontsize=9.4,va="top")

fig.text(.09,.133,
         "Pivot-to-tip X span reduced by 10.5 mm (21.6%, approximately 22%).",
         color=INK,fontsize=9.5,weight="bold",va="top")
fig.text(.09,.100,
         "Working bounds: ±1.5 mm in X and ±0.8 mm in Z; not survey tolerances.",
         color=MUTED,fontsize=9.0,va="top")
fig.text(.09,.068,
         "Trace: NWPG 354966 and LTSV 9343 / 9345. See brake_trace.json for assumptions.",
         color=MUTED,fontsize=8.4,va="top")
fig.text(.09,.038,
         "Equal X and Z scale. Centrelines omit material thickness, rack and surrounding rigging.",
         color=MUTED,fontsize=8.4,va="top")

stem = OUT / "HAA_R02_brake_comparison"
for extension in ("png", "svg", "pdf"):
    fig.savefig(stem.with_suffix("."+extension),dpi=300,facecolor="white")
plt.close(fig)

record = {
    "status": "Derived linework; no source photograph reproduced.",
    "units": "model mm at 1:76.2",
    "R01_centreline_xz": R01,
    "R02_centreline_xz": R02,
    "R01_span_mm": SPAN1,
    "R02_span_mm": SPAN2,
    "span_reduction_percent": REDUCTION,
    "uncertainty_xz_mm": [1.5,.8],
    "aspect": "equal X and Z scale",
    "R01_source": "build/build_haa.py: mean of opposite profile edges; FrameTop16, HeadstockLength105.",
    "R02_source": "research/r02/brake_trace.json: recommended_native_controls.handbrake_path_xz",
    "outputs": [str(stem.with_suffix('.'+ext)) for ext in ('png','svg','pdf')],
}
(OUT/"HAA_R02_brake_comparison_record.json").write_text(json.dumps(record,indent=2)+"\n")
print("Wrote",stem.with_suffix(".png"))

