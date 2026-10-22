#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
ctest --preset dev
.venv/bin/python -m pytest ml/tests tests/unit -q
