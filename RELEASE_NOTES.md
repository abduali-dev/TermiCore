# TermiCore 7.0.0 — System Baselines and Drift Detection

TermiCore 7.0.0 introduces local system baselines and drift comparison while preserving existing monitoring, diagnostics, package management and security features.

## What's new
- Save a versioned JSON baseline of stable system facts and current diagnostic states.
- Compare later system state against the saved baseline.
- Detect changes to distribution, kernel, architecture, CPU, package manager and service manager.
- Detect changes in health, performance and diagnostic check states.
- Add `--save-baseline [PATH]` and `--compare-baseline PATH` CLI commands.
- Add Save / Compare Baseline actions to the terminal interface.
- Write baseline files atomically with owner-only permissions where supported.

## Privacy
Baseline snapshots omit hostname, username, home directory, IP/MAC addresses, logs, credentials, process command lines and personal files. Baselines stay local and are not uploaded. Review files before sharing.

## Compare exit codes
- `0`: no recorded drift.
- `1`: recorded system facts or check statuses changed.
- `2`: baseline file could not be read or validated.

## Requirements
- Linux
- Python 3.9 or newer
- Standard library only; no third-party Python packages

## Testing
- Automated unit tests: see the release build test result.
- Python compilation and Bash syntax checks.
- CLI baseline save / compare tests.
- Atomic write and file-permission tests on POSIX.

Developed by Abduali.
