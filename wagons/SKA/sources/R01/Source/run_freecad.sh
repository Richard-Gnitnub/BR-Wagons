#!/usr/bin/env bash
# Use the active, installed FreeCAD Flatpak without creating another installation.
set -euo pipefail
app=$(readlink -f /var/lib/flatpak/app/org.freecad.FreeCAD/current/active/files)
runtime_ref=$(sed -n 's/^runtime=//p' "$app/../metadata")
runtime=$(readlink -f "/var/lib/flatpak/runtime/$runtime_ref/active/files")
python_bin=$(find "$runtime/bin" -maxdepth 1 -name 'python3.*' -type f | sort | head -n 1)
python_version=$(basename "$python_bin")
isolated_config=${SKA_FREECAD_PROFILE:-/tmp/br-ska-freecad}
export XDG_CACHE_HOME="$isolated_config/cache"
export XDG_CONFIG_HOME="$isolated_config/config"
export XDG_DATA_HOME="$isolated_config/data"
material_dir="$XDG_DATA_HOME/FreeCAD/v1-1/Material"
mkdir -p "$material_dir"
if [[ ! -f "$material_dir/Default.FCMat" ]]; then
  cp "$app/share/Mod/Material/Resources/Materials/Standard/Default.FCMat" "$material_dir/"
fi
export PYTHONHOME="$runtime"
export PYTHONPATH="$app/freecad/lib:$app/freecad/Mod:$app/lib/$python_version/site-packages${PYTHONPATH:+:$PYTHONPATH}"
export QT_PLUGIN_PATH="$runtime/lib/x86_64-linux-gnu/qt6/plugins"
exec "$runtime/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2" --library-path \
  "$app/freecad/lib:$app/lib:$app/lib/x86_64-linux-gnu:$runtime/lib:$runtime/lib/x86_64-linux-gnu" \
  "$python_bin" "$@"
