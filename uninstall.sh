#!/usr/bin/env bash
set -euo pipefail
TARGET="${HOME}/.local/bin/termicore"
if [[ -f "${TARGET}" ]]; then
  rm -- "${TARGET}"
  echo "TermiCore command removed from ${TARGET}."
  echo "Local reports in ~/.local/share/termicore/ were kept."
else
  echo "TermiCore was not found at ${TARGET}."
fi
