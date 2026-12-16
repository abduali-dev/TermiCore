# TermiCore 7.1.0 FINAL — Project Frozen

TermiCore 7.1.0 is the final planned official release of the lightweight Linux Terminal Control Center. The upstream project is now frozen; no further official updates are planned.

## Final release updates

- Added `--about` to show the final release and frozen project status.
- Added `--version-json` for scripting and release inventory.
- Added release metadata to `--doctor-json`.
- Updated the TUI About screen and documentation with the final maintenance policy.
- Added regression tests for final release metadata and CLI output.

## Included capabilities

- System monitoring, health checks and performance advisor.
- Hardware, process, storage and network diagnostics.
- Local TCP/UDP listening-port audit.
- Verified TLS certificate and hostname inspection.
- SSH security baseline and privacy-redacted support bundles.
- systemd and OpenRC service management.
- APT, pacman, DNF, Zypper, APK and Gentoo Portage package support.
- JSON/HTML reports and privacy-minimized baseline snapshots with drift comparison.

## Requirements

- Linux
- Python 3.9 or newer
- Python standard library only; no third-party Python dependencies

## Install

```bash
chmod +x install.sh
./install.sh
termicore
```

## Verify

```bash
sha256sum -c TermiCore-v7.1.0.sha256
python3 -m py_compile termicore.py
python3 -m unittest discover -s tests -v
bash -n install.sh uninstall.sh
```

## Project status

**FINAL / FROZEN.** No further official feature or maintenance releases are planned. Independent forks may continue separately, subject to applicable project permissions.

Developed by Abduali.
