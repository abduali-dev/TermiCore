#!/usr/bin/env bash
set -euo pipefail

APP="termicore"
SOURCE_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
TARGET_DIR="${HOME}/.local/bin"
TARGET="${TARGET_DIR}/${APP}"

if ! command -v python3 >/dev/null 2>&1; then
  echo "Error: python3 is required. Install Python 3.9 or newer first." >&2
  exit 1
fi

python3 - <<'PY'
import sys
if sys.version_info < (3, 9):
    raise SystemExit("Error: TermiCore requires Python 3.9 or newer.")
PY

mkdir -p "${TARGET_DIR}"
install -m 755 "${SOURCE_DIR}/termicore.py" "${TARGET}"
echo "TermiCore installed: ${TARGET}"

case ":${PATH}:" in
  *":${TARGET_DIR}:"*) echo "Run it with: termicore" ;;
  *)
    echo "Add this directory to PATH to run it from anywhere:"
    echo '  echo '\''export PATH="$HOME/.local/bin:$PATH"'\'' >> ~/.bashrc'
    echo '  source ~/.bashrc'
    echo "Or run it directly: ${TARGET}"
    ;;
esac
