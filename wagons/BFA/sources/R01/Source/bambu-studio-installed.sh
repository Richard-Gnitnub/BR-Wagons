#!/usr/bin/env bash
# Run the installed Bambu Studio CLI with isolated diagnostic settings.
set -euo pipefail
app=$(readlink -f /var/lib/flatpak/app/com.bambulab.BambuStudio/current/active/files)
runtime_ref=$(sed -n 's/^runtime=//p' "$app/../metadata")
runtime=$(readlink -f "/var/lib/flatpak/runtime/$runtime_ref/active/files")
scratch="${BFA_BAMBU_PROFILE:-${TMPDIR:-/tmp}/bfa-bambu-runtime}"
export XDG_CACHE_HOME="$scratch/cache"
export XDG_CONFIG_HOME="$scratch/config"
export XDG_DATA_HOME="$scratch/data"
exec "$runtime/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2" --argv0 "$app/bin/bambu-studio" \
  --library-path "$app/lib:$app/lib/x86_64-linux-gnu:$runtime/lib:$runtime/lib/x86_64-linux-gnu" \
  "$app/bin/bambu-studio" "$@"
