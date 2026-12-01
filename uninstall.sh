#!/usr/bin/env bash
set -euo pipefail
TARGET="${HOME}/.local/bin/termicore"
if [[ -f "${TARGET}" ]]; then
  rm -- "${TARGET}"
  echo "TermiCore was removed from ${TARGET}."
else
  echo "TermiCore was not found at ${TARGET}."
fi
