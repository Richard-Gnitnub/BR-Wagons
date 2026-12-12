# BR SPA R01

Editable OO (1:76.2) model of Shildon SPA 460770, documented in Railfreight red at Llanwern Steelworks on 3 November 1988. The British Rail SP020A Issue 3 diagram establishes the production body and main datums. The photographed wagon carried baled scrap. The removable plate stack, packing and banding reconstruct a representative steel traffic option.

## Open and edit

Open `BR_SPA_R01.FCStd`. The origin sits at rail height halfway between the axles. X runs along the wagon, Y across it and Z upwards. End A and Side L use negative X and Y. The primary photo shows Side L.

Edit the yellow values in **Parameters | OO millimetres** and recompute. Green cells calculate OO length over buffers and wheelbase from prototype figures. Native primitives and booleans drive the main surfaces, assembly interfaces and print bodies. The assembled and exploded trees link to the same definitions. Expand **Native construction** to edit an individual feature. Detail solids, text faces, decorative relief and some suspension profiles retain their source geometry in `source/`; their saved placements or parent components remain editable in FreeCAD. The script regenerates these details for broader redesigns.

The empty state uses the two flush deck plugs. To show the load, hide both plug links in **Assembled** and enable **Optional load** plus its child. To see the exploded state, hide the assembled group and enable **Exploded** and its children. Wheelsets, cups, brake-disc and coupler reach gauges represent hardware and clearances. The coupler reach gauges can be shown from the exploded tree. Use the separate assembly guide for the print and trial sequence.

## Files

| Folder or file | Contents |
| --- | --- |
| `BR_SPA_R01_Assembly_Guide.pdf` | Illustrated editing, fabrication, assembly and alongside-track checks |
| `exports/` | Neutral STEP, oriented STL parts and coupons, geometry-only 3MF trays |
| `views/` | Empty, loaded, side, underframe and exploded views generated from CAD |
| `references/` | Prototype evidence, BR drawing transcriptions, SDA conversion interfaces and source drawing links |
| `records/` | Parameters, component manifest, digital checks, donor comparison and running schedule |
| `source/` | Native builder, detailing, export and readback, running analysis, render and guide scripts |
| `SHA256SUMS.txt` | File hashes for this release |

The part layout, print angles and fit allowances provide starting settings. Physical printing, cure, wheelset fit, coupler behaviour, load retention and running trials remain **NOT RUN**. Empty and loaded STEP encode display geometry and bought-wheelset clearance envelopes. Print from the named STL files or split 3MF trays, which contain geometry and placement only. The display-only embossed chequer texture and lettering guide painting and decal placement. The timber battens and door fittings have printable geometry.

## Reproduction

The installed FreeCAD on the execution machine reported **1.0.0** with OpenCASCADE **7.8.1**. The native edit, export and build checks use that installation. The project did not require a newer FreeCAD download. Test in the user's FreeCAD 1.1.x separately if that is the intended editing runtime.

Use the Python interpreter matched to the FreeCAD installation and keep the supplied source files together. On the tested Linux machine:

```sh
export PYTHONPATH=/usr/lib/freecad/lib:/usr/share/freecad/Mod/Part
export LD_LIBRARY_PATH=/usr/lib/freecad/lib
/usr/bin/python3 source/build_spa.py /tmp/SPA_clean --scene /tmp/SPA_scene.json
/usr/bin/python3 source/verify_native.py . --rebuilt /tmp/SPA_clean/BR_SPA_R01.FCStd
/usr/bin/python3 source/export_spa.py --phase export
/usr/bin/python3 source/export_spa.py --phase verify
python3 source/verify_3mf_spa.py
python3 source/verify_running.py --inputs source/running_inputs.json --output records/running_verification.json
```

The builder uses DejaVu Sans for the model lettering if present. The PDF requires ReportLab. Blender recreates the CAD renders from the tessellated assembly with `blender -b -t 6 --python source/render_spa.py -- --help`. Independent 3MF validation uses lib3mf. FreeCAD reopens and edits the master without these tools or a custom proxy. Preserve the release by writing regenerated geometry and local design changes to separate folders.
