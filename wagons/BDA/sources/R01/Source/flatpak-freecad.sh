#!/usr/bin/env bash
# Run FreeCAD Python against the application currently installed by Flatpak.
set -euo pipefail
project_path=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
flatpak run --filesystem="$project_path" --command=sh org.freecad.FreeCAD -c '
  export PYTHONPATH="/app/freecad/lib:/app/freecad/Mod:/app/lib/python3.13/site-packages${PYTHONPATH:+:$PYTHONPATH}"
  export LD_LIBRARY_PATH="/app/freecad/lib:/app/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
  exec python3 "$@"
' _ "$@"
