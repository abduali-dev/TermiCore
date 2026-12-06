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
python3 -c 'import sys; sys.exit("TermiCore requires Python 3.9 or newer") if sys.version_info < (3, 9) else None'
python3 -m py_compile "${SOURCE_DIR}/termicore.py"
python3 -m unittest discover -s "${SOURCE_DIR}/tests" -v
mkdir -p "${TARGET_DIR}"
install -m 755 "${SOURCE_DIR}/termicore.py" "${TARGET}"
echo "TermiCore 4.0.0 installed: ${TARGET}"
case ":${PATH}:" in
  *":${TARGET_DIR}:"*) echo "Run it with: termicore" ;;
  *)
    echo "Add to Bash/Zsh: echo 'export PATH=\"\$HOME/.local/bin:\$PATH\"' >> ~/.bashrc && source ~/.bashrc"
    echo "For Fish: fish_add_path ~/.local/bin"
    echo "Or run directly: ${TARGET}"
    ;;
esac
