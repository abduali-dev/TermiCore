# Changelog

## 7.1.0 — 2026-12-16 — FINAL PROJECT FREEZE

- Declared TermiCore 7.1.0 as the final official release; no further official feature or maintenance releases are planned.
- Added `--about` to display the final release and frozen-project status.
- Added `--version-json` for machine-readable application version, release status, project status, minimum Python version and dependency metadata.
- Included final release metadata in structured `--doctor-json` diagnostics.
- Updated the TUI About screen, README, release notes and maintenance policy to clearly mark the project as frozen.
- Added regression tests for release metadata and final-status CLI output.

## 7.0.0 — 2026-12-16 — System Baselines and Drift Detection

- Added local system baseline snapshots with a versioned JSON schema.
- Added baseline comparison for stable system facts and `OK` / `WARN` / `FAIL` / `INFO` health, performance and diagnostic states.
- Added `--save-baseline [PATH]` and `--compare-baseline PATH` CLI commands plus matching TUI actions.
- Baselines deliberately omit hostname, username, home directory, IP/MAC addresses, logs, credentials and personal files.
- Baselines are written atomically with owner-only permissions where supported; comparisons are read-only.
- Added validation for malformed, unrelated and unsupported baseline files, with meaningful CLI exit codes.
- Updated documentation, help text and regression tests for the 7.0 release.

## 6.3.0 — 2026-12-16 — END OF 6.x SERIES

- Added `--doctor-json` for structured, machine-readable diagnostics suitable for scripts and support workflows.
- Added per-check `OK`, `WARN`, `FAIL` and `INFO` states, an overall status and a compact summary count.
- Kept the diagnostics read-only; JSON output includes platform and Python context without collecting shell history, credentials or personal files.
- Hardened the user installer: validation and tests run before installation, the executable is staged separately, and replacement is atomic.
- Updated version metadata, documentation and regression tests for the final 6.x release.


## 6.2.0 — 2026-12-16

- Added a TLS endpoint check for one explicitly supplied hostname or IP address, with optional TCP port selection.
- Verifies certificate trust and hostname using Python's system CA store and standard TLS hostname validation; no insecure verification mode is used.
- Displays negotiated TLS version, cipher, certificate subject / issuer, SAN entries and expiry status.
- Added `--tls-check HOST` and `--tls-port PORT` CLI options and a matching Network TUI action.
- Handles invalid hostnames, DNS failures, timeouts, certificate errors and TLS negotiation failures without changing system configuration.
- Added automated tests for target validation, port bounds, certificate errors, DNS errors and successful verified handshakes.

## 6.1.0 — 2026-12-16

- Added a read-only local TCP/UDP listening-port audit using `ss -H -lntup`.
- Classified local bind addresses as wildcard, loopback or interface-bound, including IPv4 and IPv6 endpoints.
- Documented that wildcard binds are not proof of public reachability; firewall, router/NAT and upstream policy still determine access.
- Added the port audit to the TUI, `--ports` CLI command and privacy-redacted support bundles.
- Added parser, classification, bounds, missing-tool and support-bundle redaction tests.

## 6.0.0 — 2026-12-13

- Added a read-only OpenSSH server baseline using effective `sshd -T` settings, checking root login, password authentication and unusually high `MaxAuthTries` values.
- Added SSH baseline information to the security overview and system-health snapshot.
- Added a privacy-redacted support ZIP containing local system, health, network-summary and diagnostic data.
- Support bundles intentionally exclude journal logs, shell history, environment variables, browser data, documents, credentials, private keys and personal files.
- Added best-effort redaction for hostname, username, home-directory, IPv4, MAC-address and email patterns; bundles receive restrictive user-only file permissions where supported.
- Added `--security`, `--ssh-check` and `--export-bundle [PATH]` CLI options and matching TUI actions.
- Expanded README, safety notes and automated tests.

## 5.0.0 — 2026-12-13

- Added native Gentoo Linux / Portage (`emerge`) package-manager detection, preferring Portage on Gentoo and Gentoo-derived distributions.
- Added Gentoo package search and installation using Portage's native commands and confirmation prompts.
- Added a dependency-aware package removal action using `emerge --depclean --ask` rather than unsafe raw unmerge.
- Added a read-only `@world` update preview and an explicitly confirmed `@world` upgrade.
- Added a separately confirmed Portage repository synchronization action; update checks never sync repositories implicitly.
- Added an installed-package inventory from the Portage VDB at `/var/db/pkg`, without requiring optional helper packages.
- Added a read-only preview and a confirmed cleanup action for unused Portage dependencies.
- Disabled generic cache deletion for Gentoo and documented dedicated Portage cache tools instead.
- Added OpenRC service support alongside systemd: status and runlevel inventory, crashed-service checks, and confirmed start/stop/restart/enable/disable operations.
- Updated documentation, installer version, diagnostics and automated tests.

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
