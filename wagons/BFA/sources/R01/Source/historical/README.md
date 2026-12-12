# BR BFA R01

OO 1:76.2 multipart steel-bar carrier. The native master represents BFA 950544, former BD006C BDA and previously B927106. The 1 August 1994 fleet entry establishes its BF002A design code. The original BR BF002A Issue 2 drawing controls the conversion geometry. The model interprets an early-service condition. Individual conversion date, 1987–89 markings, paint and hidden equipment details remain open. Actual period steel traffic and related case evidence appear in the evidence register.

| Open | Use |
| --- | --- |
| `native/BR_BFA_R01.FCStd` | Editable FreeCAD master. The empty wagon is the opening arrangement. |
| `docs/BR_BFA_R01_Assembly_Guide.pdf` | Illustrated assembly, finishing, fit coupons, running limits and trial sequence. |
| `exports/` | Assembly and component STEP, individual oriented STL and geometry-only 3MF plates. |
| `views/` | Renders from the exact saved CAD geometry. |
| `records/` | Evidence, exact-file verification, release gate and trial logs. |
| `source/` | Native construction, verification, export, rendering and guide scripts. |
| `SHA256SUMS.txt` | Archive-content checksums, relative to this directory. |

Edit the yellow spreadsheet controls and recompute. X is longitudinal, Y is transverse, Z is above rail top. X = 0 at wagon midpoint. The positive X end carries the paired hand levers. To show the removable load alongside the empty arrangement, enable its group and select its child links if the viewer retains their individual hidden state. Hide assembled before using the exploded arrangements. The model uses ordinary FreeCAD stock objects and same-document links. The separately bought hardware and donor-derived cosmetic representations follow the component manifest.

Use resin for visible deck, bolsters, stanchions, fittings and load. Use X1C FDM for the structural core and functional carriers. Use the guide for support choice, physical hardware, print fit and the assembly order. The 3MF files contain geometry only. The digital running exhibits show where tight curves and reversals exceed the evaluated limits. Physical trials are **NOT RUN**.

## Rebuild

Use the installed FreeCAD 1.1.4 Flatpak, or a Python runtime from a compatible installed FreeCAD. On a Linux Flatpak installation, the bundled runner selects the active installed files and seeds an isolated profile from the installed default material. It leaves normal FreeCAD settings alone.

```sh
source/run_freecad.sh source/build_bfa.py --output /tmp/BR_BFA_R01-rebuilt
source/run_freecad.sh source/verify_native_fit.py "$PWD" --regenerated /tmp/BR_BFA_R01-rebuilt
source/run_freecad.sh source/export_bfa.py --render-dir /tmp/BR_BFA_R01-render
source/run_blender.sh -b --python-exit-code 1 --python source/render_bfa.py -- render /tmp/BR_BFA_R01-render/scenes.json /tmp/BR_BFA_R01-render/raw --samples 24 --threads 8
python3 source/render_bfa.py finish /tmp/BR_BFA_R01-render/scenes.json /tmp/BR_BFA_R01-render/raw views
```

For a saved graphical opening arrangement, run `build_bfa.py --gui` from graphical FreeCAD or its linked graphical runtime. Headless builds retain numerical properties and geometry. Build timestamps and compressed FCStd bytes can differ. The independent regeneration check compares geometry and the component and occurrence manifest. CAD editing after reopening does not need these source scripts.

The self-contained builder reuses BDA body, bogie, winch and native helper scripts in `source/donor_bda/`. In the copied link authoring function, an optional position callback allows the BFA to change conversion stations without changing the original donor project. Original donor and compatibility evidence appear in `records/donor_audit.md`.

The final master received a saved-view colour refresh after the full geometry sweep, exports and renders. The presentation equivalence record compares every non-GUI FCStd member, including native shape and expression data. The released master also passed its own reopening, edit, fit and independent build comparison.
