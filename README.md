# BR-Wagons

Independent engineering projects for British Rail wagon models. Each wagon owns its requirements, revision, native
CAD, manufacturing evidence and release status. Shared components use exact, separately governed revisions.

[Models created](#models-created) · [Models remaining](#models-remaining) · [Modelling workflow](#modelling-workflow) · [Workstation setup](#workstation)

## Models created

The 32 models below have native FreeCAD masters. Select a thumbnail to open the CAD render.
Native readback covers opening and recomputing the master. Physical trials remain outstanding for all 32.

| Preview | Model | Revision | Digital verification |
| --- | --- | --- | --- |
| [![CAD render of BAA 900276 — steel carrier](docs/thumbnails/baa.webp)](wagons/BAA/sources/R01/Views/assembled.png) | [BAA 900276 — steel carrier](wagons/BAA/) | R01 | Native readback passed |
| [![CAD render of ZDA Bass DC112006](docs/thumbnails/bass.webp)](wagons/BASS/sources/R02/Views/render_isometric.png) | [ZDA Bass DC112006](wagons/BASS/) | R02 | Native readback passed |
| [![CAD render of BBA 910570 — steel carrier](docs/thumbnails/bba.webp)](wagons/BBA/sources/R01/Views/assembled.png) | [BBA 910570 — steel carrier](wagons/BBA/) | R01 | Native readback passed |
| [![CAD render of BDA 950423 — Bogie Bolster D](docs/thumbnails/bda.webp)](wagons/BDA/sources/R01/Views/assembled.png) | [BDA 950423 — Bogie Bolster D](wagons/BDA/) | R01 | Native readback passed |
| [![CAD render of BFA 950544 — Steel-Bar Carrier](docs/thumbnails/bfa.webp)](wagons/BFA/sources/R01/Views/assembled.png) | [BFA 950544 — Steel-Bar Carrier](wagons/BFA/) | R01 | Native readback passed |
| [![CAD render of Ferry van — B787148 VJX](docs/thumbnails/ferry-van.webp)](wagons/FERRY_VAN/sources/R01/Views/assembled_clean.png) | [Ferry van — B787148 VJX](wagons/FERRY_VAN/) | R01 | Native readback passed |
| [![CAD render of FPA 400193 with empty Russell coal container](docs/thumbnails/fpa.webp)](wagons/FPA/sources/R02/Views/empty-container.png) | [FPA 400193 — Russell coal container flat](wagons/FPA/) | R02 | Native CAD and export geometry passed |
| [![CAD render of HAA hopper](docs/thumbnails/haa.webp)](wagons/HAA/sources/R02/Views/HAA_R02_assembled.png) | [HAA hopper](wagons/HAA/) | R02 | Native readback passed |
| [![CAD render of HFA 358764 with its aerodynamic canopy](docs/thumbnails/hfa.webp)](wagons/HFA/sources/R01/Views/assembled.png) | [HFA 358764 — aerodynamic-canopy coal hopper](wagons/HFA/) | R01 | Native CAD and export geometry passed |
| [![CAD render of Norsk Hydro–Isis Holdall](docs/thumbnails/holdall.webp)](wagons/HOLDALL/sources/R01/Views/assembled.png) | [Norsk Hydro–Isis Holdall](wagons/HOLDALL/) | R01 | Native readback passed |
| [![CAD render of OBA 110678 — Shildon production](docs/thumbnails/oba.webp)](wagons/OBA/sources/R01/Views/assembled.png) | [OBA 110678 — Shildon production](wagons/OBA/) | R01 | Native readback passed |
| [![CAD render of OCA open wagon](docs/thumbnails/oca.webp)](wagons/OCA/sources/T05/Source/historical/render_assembled.png) | [OCA open wagon](wagons/OCA/) | T05 | Native readback blocked by Python proxies |
| [![CAD render of OTA-C 112380 — Thames Board](docs/thumbnails/ota-c.webp)](wagons/OTA_C/sources/T02/Views/assembled.png) | [OTA-C 112380 — Thames Board](wagons/OTA_C/) | T02 | Native CAD and export geometry passed |
| [![CAD render of OTA T200945 — ex-VDA timber](docs/thumbnails/ota-ex-vda.webp)](wagons/OTA_EX_VDA/sources/R01/Views/01_empty_assembled.png) | [OTA T200945 — ex-VDA timber](wagons/OTA_EX_VDA/) | R01 | Native readback passed |
| [![CAD render of Plasmor OBA 110535](docs/thumbnails/plasmor-oba.webp)](wagons/PLASMOR_OBA/sources/R01/Views/assembled.png) | [Plasmor OBA 110535](wagons/PLASMOR_OBA/) | R01 | Native readback passed |
| [![CAD render of SDA 460920 — Shildon slab carrier](docs/thumbnails/sda.webp)](wagons/SDA/sources/R01/Views/BR_SDA_R01_Empty.png) | [SDA 460920 — Shildon slab carrier](wagons/SDA/) | R01 | Native readback passed |
| [![CAD render of SEA 461005 with the extended hood](docs/thumbnails/sea.webp)](wagons/SEA/sources/R02/Views/closed-assembled.png) | [SEA 461005 — Slideflex hooded rod-coil carrier](wagons/SEA/) | R02 | Native CAD and export geometry passed |
| [![CAD render of ZCA Seahorse DC112040](docs/thumbnails/seahorse.webp)](wagons/SEAHORSE/sources/R01/Views/render_isometric.png) | [ZCA Seahorse DC112040](wagons/SEAHORSE/) | R01 | Native readback passed |
| [![CAD render of SHA 460726 with three removable coils](docs/thumbnails/sha.webp)](wagons/SHA/sources/R02/Views/loaded-assembled.png) | [SHA 460726 — tinplate coil carrier](wagons/SHA/) | R02 | Native CAD and export geometry passed |
| [![CAD render of SKA 460659 — Coil O rod-coil carrier](docs/thumbnails/ska.webp)](wagons/SKA/sources/R01/Views/BR_SKA_R01_Empty.png) | [SKA 460659 — Coil O rod-coil carrier](wagons/SKA/) | R01 | Native readback passed |
| [![CAD render of SPA 460770 — Shildon steel plate wagon](docs/thumbnails/spa.webp)](wagons/SPA/sources/R01/Views/BR_SPA_R01_Empty.png) | [SPA 460770 — Shildon steel plate wagon](wagons/SPA/) | R01 | Native CAD and export geometry passed |
| [![CAD render of Hays TEA STL 85706](docs/thumbnails/tea-hays.webp)](wagons/TEA_HAYS/sources/R02/Views/hays-colour-study.png) | [Hays TEA STL 85706 — bogie sulphuric-acid tanker](wagons/TEA_HAYS/) | R02 | Native CAD and export geometry passed |
| [![CAD render of TTA tanker — CAIB 55503](docs/thumbnails/tta.webp)](wagons/TTA/sources/R01/Source/historical/images/TTA_R01_Hero.png) | [TTA tanker — CAIB 55503](wagons/TTA/) | R01 | Native readback passed |
| [![CAD render of VAA ventilated van — 200116](docs/thumbnails/vaa.webp)](wagons/VAA/sources/R01/Views/assembled.png) | [VAA ventilated van — 200116](wagons/VAA/) | R01 | Native readback passed |
| [![CAD render of VBA sliding-door van — 200586](docs/thumbnails/vba.webp)](wagons/VBA/sources/R01/Views/assembled.png) | [VBA sliding-door van — 200586](wagons/VBA/) | R01 | Native readback passed |
| [![CAD render of VBB sliding-door van](docs/thumbnails/vbb.webp)](wagons/VBB/sources/R02/Views/assembled.png) | [VBB sliding-door van](wagons/VBB/) | R02 | Native opened. Recompute timed out |
| [![CAD render of VCA centre-door van](docs/thumbnails/vca.webp)](wagons/VCA/sources/R01/Views/assembled.png) | [VCA centre-door van](wagons/VCA/) | R01 | Native opened. Recompute timed out |
| [![CAD render of VDA mixed-door van](docs/thumbnails/vda.webp)](wagons/VDA/sources/R01/Views/assembled.png) | [VDA mixed-door van](wagons/VDA/) | R01 | Native readback passed |
| [![CAD render of VEA Vanwide](docs/thumbnails/vea.webp)](wagons/VEA/sources/R02/Views/VEA_Vanwide_R02_overview.png) | [VEA Vanwide](wagons/VEA/) | R02 | Native readback passed |
| [![CAD render of VGA sliding-wall van](docs/thumbnails/vga.webp)](wagons/VGA/sources/R03/Views/assembled_overview.png) | [VGA sliding-wall van](wagons/VGA/) | R03 | Native readback passed |
| [![CAD render of ZAA Pike DC460315 empty](docs/thumbnails/zaa-pike.webp)](wagons/ZAA_PIKE/sources/R02/Views/empty-assembled.png) | [ZAA Pike DC460315 — closed dropside ballast wagon](wagons/ZAA_PIKE/) | R02 | Native CAD and export geometry passed |
| [![CAD render of ZCA Seahare 460165](docs/thumbnails/zca-seahare.webp)](wagons/ZCA_SEAHARE/sources/R01/Views/assembled.png) | [ZCA Seahare 460165 — fixed-side ballast wagon](wagons/ZCA_SEAHARE/) | R01 | Native CAD and export geometry passed |

## Models remaining

| Model | What remains |
| --- | --- |
| Hays tanker on Target 57 | Confirm the photographed wagon's number and build variant. [Target 57 on 14 July 1989](docs/maryport-traffic-register.md#target-57-on-14-july-1989) |
| Further variants in the HAA and TTA families | Confirm which variants are in scope and whether source packages exist. |

The [Maryport traffic register](docs/maryport-traffic-register.md) links dated workings to wagon requirements and model revisions. The [migration register](docs/migration-register.md) records archive provenance and verification status.

## Modelling workflow

Pick one wagon and one task. Find the current master and build instructions in the wagon's records, preserve the
last useful revision, inspect the edit and check the affected outputs. Record the result and next task in the
wagon's project state. The [repository instructions](AGENTS.md) link the skills and
[project profile](.agents/skills/PROJECT_PROFILE.md). Open a pull request to `main` for the aggregate check.

## Workstation

Open the checkout in PyCharm. Set the project interpreter to `.venv/bin/python`. Shared configurations are in
`.run/`. Linux uses CPython 3.12.3 and the two Class-97302 Flatpak commits for FreeCAD. The CAD runtime has an
independent Python and is validated separately. The setup script requires uv. Install the pinned FreeCAD runtime
with `engineering/runtime/install_ci_runtime.sh` if it is missing.

```bash
scripts/setup-env.sh
. .venv/bin/activate
python -m br_wagons doctor
python -m br_wagons list
python -m br_wagons affected
python -m br_wagons regression --model SPA --report reports/spa.json
python -m br_wagons regression --affected
python -m br_wagons manufacture --model SPA
python -m br_wagons traceability --model SPA
python -m br_wagons baseline --model SPA
python -m br_wagons release --model SPA
python -m br_wagons quality
```

Supply `--base <commit>` to `affected` or `regression --affected` to compare an explicit Git range. Run full-fleet
regression manually with `python -m br_wagons regression --all`. Reports require a clean checkout. Use a new
report filename under the ignored `reports/` directory to retain commit-bound results and worker logs.

Read [verification controls](docs/control-parity.md), [selector rules and demonstrations](docs/selection.md),
[release control](docs/release-control.md), [governance](docs/github-governance.md) and [Wagon Family Reference integration](integration/README.md).
See [project state](PROJECT_STATE.md) for current readiness.

Historical revision inventory files record import identity. Approved baseline acceptance requires owner evidence.
A digital check can pass while approval, slicing or physical evidence remains open.
