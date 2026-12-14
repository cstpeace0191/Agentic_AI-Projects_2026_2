#!/usr/bin/env bash
# The keyless tests in src/tests (48: the original project, the evidence scripts and saga/).
source "$(dirname "$0")/_setup.sh"
"$PY" -m unittest discover -s tests -v
