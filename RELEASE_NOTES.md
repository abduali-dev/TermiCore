# TermiCore 6.3.0 — Final 6.x Release

TermiCore 6.3.0 closes the 6.x release line with structured diagnostics and a safer installation flow.

## What's new
- Added `--doctor-json` for machine-readable diagnostics.
- Added per-check `OK`, `WARN`, `FAIL`, and `INFO` states, an overall status, and summary counts.
- Kept diagnostics read-only; the JSON output contains runtime and platform context without collecting shell history, credentials, or personal files.
- Hardened the installer: compile and test before install, stage the executable separately, then replace the previous command atomically.
- Updated version information, documentation, and regression tests.

## Usage
```bash
termicore --doctor-json
```

## Requirements
- Linux
- Python 3.9 or newer
- Standard library only; no third-party Python packages

## Testing
- 59 automated unit tests passed.
- Python compilation passed.
- Bash syntax checks passed.
- Installation and installed CLI smoke tests passed in an isolated test home.

## Notes
This is the final planned release in the TermiCore 6.x series. Diagnostics are local observations, not a complete security audit. TermiCore does not upload reports automatically.

Developed by Abduali.
