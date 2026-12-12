#!/usr/bin/env bash
# Resolve the active Blender Flatpak and keep headless rendering settings isolated.
set -euo pipefail
app=$(readlink -f /var/lib/flatpak/app/org.blender.Blender/current/active/files || true)
if [[ ! -x "$app/blender/blender" ]]; then
  exec blender "$@"
fi
runtime_ref=$(sed -n 's/^runtime=//p' "$app/../metadata")
runtime=$(readlink -f "/var/lib/flatpak/runtime/$runtime_ref/active/files")
resources=$(find "$app/blender" -mindepth 1 -maxdepth 1 -type d -name '[0-9]*.[0-9]*' | sort -V | tail -n 1)
profile=${BFA_BLENDER_PROFILE:-/tmp/br-bfa-blender}
export XDG_CACHE_HOME="$profile/cache"
export XDG_CONFIG_HOME="$profile/config"
export XDG_DATA_HOME="$profile/data"
export BLENDER_SYSTEM_RESOURCES="$resources"
export BLENDER_SYSTEM_SCRIPTS="$resources/scripts"
export BLENDER_SYSTEM_DATAFILES="$resources/datafiles"
export BLENDER_SYSTEM_PYTHON="$resources/python"
exec "$runtime/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2" --argv0 "$app/blender/blender" \
  --library-path "$app/lib:$app/lib/x86_64-linux-gnu:$runtime/lib:$runtime/lib/x86_64-linux-gnu" \
  "$app/blender/blender" "$@"
