# BR SDA R01

British Rail SDA 460920 as photographed by Paul Bartlett at Rotherham on 26 February 1989. OO, 1:76.2. BR design diagram SD001A Issue 1.

Open `cad/BR_SDA_R01.FCStd` in FreeCAD. The document opens with the empty deck and six removable stanchions. Show **Optional load** to add the representative slab stack. Hide **Removable stanchions** to view the open sockets. Hide the assembled links, the stanchions and the optional load before showing the **Exploded** links. The assembly and exploded view share the same definitions. X runs along the wagon, Y across it and Z up from rail top. The origin is halfway between the axles. The photographed near side is negative Y.

| Folder | Contents |
| --- | --- |
| `cad/` | Native multipart master and saved viewing arrangement |
| `step/` | Empty and loaded neutral CAD assemblies |
| `stl/` and `3mf/` | Oriented resin and FDM parts, plus fit coupons. All lengths use model millimetres |
| `renders/` | Five views rendered from final CAD |
| `docs/` | Illustrated assembly guide and digital running assessment |
| `references/` | Prototype evidence, dimension sources and donor decisions |
| `source/` | Regeneration, export and verification scripts, native donor input and dimensions |
| `verification/` | Readback results, release checks and physical running worksheet |

## Edit and print

Use the **SDA conversion dimensions** spreadsheet for bolster stations, post sockets, load geometry and fit allowances. Leave the green diagram datums at their release values to represent 460920. The yellow inputs control physical fits and alternate configurations. Keep each stanchion on a socket centre. For example, set **PostA1Y** to `=-(Clear4 + PostThickness)/2` and **PostA1Offset** to `0 mm` to move that post to the next inner socket. Recompute and check load clearance after changing post positions. Use the **SPA donor chassis datums** sheet for the inherited running gear and neutral coupling interface. The drawings give overall dimensions and the available stanchion positions. Exact socket shapes and detail finishing use the assumptions in the evidence notes.

Print the visible parts in fine-detail resin and the functional carriers and pockets on the X1C. The 3MF trays carry geometry only. Select printer, process, resin supports and settings in the slicer. Print the three interface coupon pairs first. The purchased wheelsets, bearings and coupling heads are assembly references. Follow the guide to fit them.

The X1C diagnostic checked two PETG HF FDM trays at 0.2 mm nozzle and 0.08 mm layers. Physical printing, wheelset fit, load retention and running trials remain **NOT RUN**. The digital matrix gives 505 mm steady and 900 mm immediate-reverse limits at nominal model coupling reach for the three requested pairings. Check the supplied cases for shorter coupling heads.

## Reproduce

Use FreeCAD 1.1.4 or a compatible FreeCAD-linked Python, OpenCASCADE and DejaVu Sans Bold. The Linux wrapper uses the installed Flatpak. Run from the unpacked project root. Keep all Python source files and the verified SPA donor together in `source/`.

```sh
source/run_freecad.sh source/build_sda.py /tmp/SDA_rebuilt
source/run_freecad.sh source/verify_native_sda.py . /tmp/SDA_rebuilt/cad/BR_SDA_R01.FCStd
source/run_freecad.sh source/verify_sda_running_cad.py
python3 source/verify_sda_running.py --help
source/run_freecad.sh source/export_sda.py --help
python3 source/verify_3mf_sda.py --help
python3 source/verify_slicer_sda.py --help
source/run_blender.sh -b --python source/render_sda.py -- --help
python3 source/make_assembly_guide.py --help
sha256sum -c SHA256SUMS.txt
```

Add `--gui` to the builder in a Qt-capable session to save the display colours, assembly visibility and camera. The automatic independent regeneration uses a separate output directory and compares geometry, component inventory and dimensions. The release archive and sidecar checksum cover the supplied production files.
