#!/usr/bin/env bash
set -euo pipefail
runtime=$(readlink -f /var/lib/flatpak/runtime/org.kde.Platform/x86_64/6.11/active/files)
app=$(readlink -f /var/lib/flatpak/app/org.freecad.FreeCAD/current/active/files)
export XDG_CACHE_HOME=/tmp/bda-fc/cache XDG_CONFIG_HOME=/tmp/bda-fc/config XDG_DATA_HOME=/tmp/bda-fc/data
export PYTHONHOME="$runtime" PYTHONPATH="$app/freecad/lib:$app/freecad/Mod:$app/lib/python3.13/site-packages${PYTHONPATH:+:$PYTHONPATH}"
export QT_PLUGIN_PATH="$runtime/lib/x86_64-linux-gnu/qt6/plugins"
exec "$runtime/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2" --library-path "$app/freecad/lib:$app/lib:$app/lib/x86_64-linux-gnu:$runtime/lib:$runtime/lib/x86_64-linux-gnu" "$runtime/bin/python3.13" "$@"
