# Changelog

## 4.0.0 — 2026-12-06

- Added a read-only performance advisor for CPU load, memory, swap, root-disk space and temperature observations.
- Added installed-package inventory with optional text filtering for APT, pacman, DNF, Zypper and APK systems.
- Expanded systemd views with all service units and systemd timers.
- Added extended battery telemetry from sysfs, including energy/charge values and estimated design capacity when available.
- Added self-contained offline HTML system reports alongside JSON reports.
- Added `--performance`, `--installed-packages [QUERY]` and `--export-html [PATH]` CLI options.
- Included performance observations in JSON/HTML reports.
- Expanded tests, diagnostics and documentation.

## 3.0.0 — 2026-12-03

- Added a System Health snapshot for root disk usage, memory, available thermal readings, battery level, failed systemd units and detectable firewall status.
- Added a process manager with CPU/memory sorting, search, PID inspection, SIGTERM and explicitly confirmed SIGKILL.
- Added a read-only network diagnostics summary for interfaces, default routes, DNS resolvers and NetworkManager state when available.
- Added `--health`, `--processes` and `--network-info` command-line options.
- Included health checks in local JSON reports.
- Fixed the JSON report trailing newline so exported reports remain valid JSON.
- Expanded tests and documentation.

## 2.0.0 — 2026-12-02

- Added live CPU, memory, network throughput, load, temperature and battery monitoring.
- Added local JSON system report export.
- Added read-only package update checks.
- Added DNS lookup to network tools.
- Added failed systemd service information to the security overview.
- Made package transactions safer by keeping package-manager confirmation prompts enabled.
- Fixed the Arch Linux update-check workflow: no unattended full upgrade and no partial `pacman -Sy`.
- Expanded diagnostics and documentation.

## 1.0.0

- Initial terminal system overview, hardware, process, storage, network, service, package, logs, security, maintenance and diagnostics panels.
