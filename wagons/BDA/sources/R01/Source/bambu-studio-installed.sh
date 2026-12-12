#!/usr/bin/env bash
# Use the existing local Flatpak payload with isolated diagnostic configuration.
set -euo pipefail
runtime=$(readlink -f /var/lib/flatpak/runtime/org.gnome.Platform/x86_64/51/active/files)
app=$(readlink -f /var/lib/flatpak/app/com.bambulab.BambuStudio/current/active/files)
scratch="${TMPDIR:-/tmp}/bda-bambu-runtime"
export XDG_CACHE_HOME="$scratch/cache" XDG_CONFIG_HOME="$scratch/config" XDG_DATA_HOME="$scratch/data"
exec "$runtime/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2" --argv0 "$app/bin/bambu-studio" \
    --library-path "$app/lib:$app/lib/x86_64-linux-gnu:$runtime/lib:$runtime/lib/x86_64-linux-gnu" \
    "$app/bin/bambu-studio" "$@"
