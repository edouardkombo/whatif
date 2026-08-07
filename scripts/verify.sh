#!/usr/bin/env bash
set -euo pipefail

python -m compileall -q cli whatif_core
python -m pytest -q
rm -rf dist build *.egg-info
python -m build
python -m pip install --force-reinstall --no-deps dist/*.whl >/dev/null
whatif --version
whatif doctor --provider none

echo "WhatIF verification passed."
