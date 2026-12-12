#!/usr/bin/env bash
set -euo pipefail

app=org.freecad.FreeCAD
platform=org.kde.Platform//6.11
app_commit=b7e0947f142c4e263d2cf950a7decb5a96f7243b0bf5adc9fda60d8e8d1eb811
platform_commit=2c059c881e5059ea801dc963cc970b83d775de03b98e9f570b31790e1f92ab5d

if [[ $(flatpak info --system --show-commit "$app") != "$app_commit" ||
      $(flatpak info --system --show-commit "$platform") != "$platform_commit" ]]; then
    echo 'Install the pinned FreeCAD and KDE Platform Flatpak commits first.' >&2
    exit 1
fi

app_files=$(flatpak info --system --show-location "$app")/files
platform_files=$(flatpak info --system --show-location "$platform")/files
platform_lib="$platform_files/lib/x86_64-linux-gnu"
freecad_lib="$app_files/freecad/lib"

# Flatpak normally mounts this resource location at /app/share. Expose the
# pinned files to the native interpreter without requiring nested namespaces.
# Only the compiled resource prefix in a disposable library copy is relocated.
relocation=$(mktemp -d /tmp/XXX)
trap 'rm -rf -- "$relocation"' EXIT
ln -s "$app_files/share" "$relocation/a"
python3 - "$freecad_lib/libFreeCADApp.so" "$relocation" <<'PY'
from pathlib import Path
import sys

library = Path(sys.argv[1]).read_bytes()
location = Path(sys.argv[2])
original = b'/app/share'
replacement = str(location / 'a').encode()
if len(original) != len(replacement) or library.count(original) != 2:
    raise SystemExit('Unexpected compiled FreeCAD resource prefixes')
(location / 'libFreeCADApp.so').write_bytes(library.replace(original, replacement))
PY

export PYTHONHOME="$platform_files"
export PYTHONPATH="$freecad_lib:$app_files/freecad/Mod:$app_files/freecad/Ext:$app_files/lib/python3.13/site-packages"
export QT_PLUGIN_PATH="$platform_lib/qt6/plugins"
export QT_QPA_PLATFORM=offscreen
export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1
export XDG_CACHE_HOME="$relocation/cache" XDG_CONFIG_HOME="$relocation/config" XDG_DATA_HOME="$relocation/data"
"$platform_lib/ld-linux-x86-64.so.2" --library-path "$relocation:$freecad_lib:$app_files/lib:$app_files/lib/x86_64-linux-gnu:$platform_files/lib:$platform_lib" \
    "$platform_files/bin/python3.13" "$@"
