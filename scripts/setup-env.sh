#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
interpreter=${BR_WAGONS_PYTHON:-python3.12}
"$interpreter" -c 'import sys; assert sys.version_info[:3] == (3, 12, 3), sys.version'
uv sync --locked --python "$interpreter" --dev --no-build-isolation-package br-wagons
.venv/bin/python -c 'import br_wagons, sys; print(sys.executable); print(br_wagons.__file__)'
