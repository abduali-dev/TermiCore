# TermiCore

**TermiCore 7.1.0 FINAL — Project Frozen. A lightweight Linux terminal control center.**

A keyboard-driven TUI for Linux monitoring, administration and diagnostics. Written for Python 3.9+ using the standard library only: no `pip install` and no third-party Python dependencies.

## Final release status

**TermiCore 7.1.0 is the final official release. The project is frozen, and no further official feature or maintenance updates are planned.** The application remains available for use as released. Community forks may continue independently; review the project's applicable legal and licensing terms before redistributing modified copies. Community forks are not official TermiCore releases.

Use `termicore --about` to display the final status or `termicore --version-json` for machine-readable release metadata.

## What's new in 7.1.0 FINAL

- **Project freeze notice:** the final release and maintenance status are visible in the CLI, TUI About screen and structured diagnostics.
- **Machine-readable version metadata:** added `--version-json` with version, release status, project status, minimum Python version and dependency information.
- **Final project information:** added `--about` for a concise project and maintenance notice.
- **Final verification:** expanded regression tests for version metadata, final status and CLI output.

## What's new in 7.0.0

- **System baseline snapshots:** save a small, versioned JSON baseline of stable system facts and diagnostic check states.
- **Drift comparison:** compare a later system state against a saved baseline and identify changes to distribution, kernel, architecture, CPU, package/service manager, and `OK` / `WARN` / `FAIL` / `INFO` check states.
- **Privacy-minimized baseline:** snapshots omit hostname, username, home directory, IP/MAC addresses, logs, credentials, process command lines and personal files.
- **Safer baseline files:** writes are atomic and use owner-only permissions where supported; invalid or unsupported baseline files are rejected.
- **CLI and TUI:** added `--save-baseline [PATH]` and `--compare-baseline PATH`, plus corresponding menu actions.

## What's new in 6.2.0

- **TLS endpoint check:** verify the certificate chain and hostname for one explicitly supplied DNS name or IP address using Python's system CA trust store.
- **Certificate details:** display negotiated TLS version and cipher, certificate subject / issuer, subject alternative names and expiry status.
- **Safe failure handling:** distinguish invalid targets, DNS failures, timeouts, certificate-verification failures and TLS negotiation errors. The check does not disable certificate verification, scan ports or change system settings.
- **New CLI options:** `--tls-check HOST` and `--tls-port PORT` (default port 443); also available in the Network TUI.

## What's new in 6.1.0

- **Listening port audit:** inspect local TCP/UDP listening sockets with bind-scope classification (wildcard, loopback or interface-bound). This is local inspection only, not a remote port scan.
- **Safer interpretation:** clearly explains that wildcard binds are not proof of public Internet reachability; firewall, router/NAT and network policy still apply.
- **Support bundle update:** adds a redacted listening-port summary to the local privacy support ZIP.
- **New CLI option:** `--ports`.

## What's new in 6.0.0

- **SSH security baseline:** inspect effective OpenSSH server settings with `sshd -T`; flag root login, password authentication and unusually high authentication-attempt limits. This is read-only and is not a full security audit.
- **Privacy-redacted support bundles:** export a local ZIP containing system, health, network-summary and diagnostic information. Common hostname, username, home-directory, IPv4, MAC-address and email patterns are redacted.
- **Data-minimizing support export:** bundles intentionally exclude journal logs, shell history, environment variables, browser data, documents, credentials, private keys and personal files; review every bundle manually before sharing.
- **New CLI options:** `--security`, `--ssh-check` and `--export-bundle [PATH]`.

## What's new in 5.0.0

- **Gentoo / Portage support:** native `emerge` detection, package search, installation, dependency-aware removal, read-only world-update preview and confirmed world upgrades.
- **Portage repository sync:** an explicit, separately confirmed action; TermiCore never syncs repositories as a side effect of checking for updates.
- **Gentoo installed-package inventory:** reads the local Portage VDB (`/var/db/pkg`) directly, so `portage-utils` and `gentoolkit` are not required.
- **Gentoo dependency maintenance:** preview unused dependencies with `emerge --pretend --depclean`; actual cleanup requires confirmation and Portage's own `--ask` prompt.
- **Safer cache handling:** Gentoo distfiles and package archives are not deleted by the generic cache-clean action.
- **OpenRC service management:** detect the active init manager, list service states and runlevels, inspect crashed services, and manage service state / default-runlevel membership with confirmation.

## What's new in 4.0.0

- **Performance advisor:** read-only observations for CPU load, memory, swap, root-disk space and temperature, with cautious next-step suggestions.
- **Installed application inventory:** list installed packages and filter the result without changing the package database.
- **Expanded systemd browser:** view running services, all service units and systemd timers.
- **Battery details:** inspect battery model, status, charge/energy values, cycle count and estimated capacity when the kernel exposes those fields.
- **Offline HTML reports:** export a self-contained HTML system report in addition to JSON. No remote fonts, scripts or automatic uploads.
- **New CLI options:** `--performance`, `--installed-packages [QUERY]` and `--export-html [PATH]`.

## Features

- System overview: distribution, kernel, CPU, memory, storage, uptime and package manager.
- System health snapshot with conservative `OK`, `WARN` and `INFO` indicators.
- Performance advisor for CPU load, memory pressure, swap, disk space and available temperature sensors.
- Hardware inventory: CPU, memory, block devices, partitions and optional PCI device listing.
- Process manager: CPU/memory sorting, search, inspection, confirmed `SIGTERM` and explicitly confirmed `SIGKILL`.
- Live monitor: CPU and memory meters, load average, network throughput, temperature, battery status and uptime.
- Storage: block devices, filesystems, mount points and disk usage.
- Network: interfaces, routes, listening sockets, local listener bind-scope audit, ping, DNS lookup, verified TLS certificate checks and read-only diagnostics.
- Services: systemd units and timers or OpenRC services and runlevels; status, start, stop, restart and boot enablement.
- Packages: search, installed-package inventory, update check, install, remove and upgrade.
- Logs: recent journal entries and kernel warnings/errors.
- Security overview: firewall tools, listening sockets, SSH status and effective OpenSSH authentication baseline, plus failed systemd / crashed OpenRC services.
- Maintenance: package-cache cleanup.
- Local JSON and self-contained HTML system reports, privacy-redacted support ZIP bundles, and privacy-minimized system baselines with drift comparison.

### Supported package managers

APT (Debian/Ubuntu/Linux Mint), pacman (Arch and derivatives), DNF, Zypper, APK and Gentoo Portage (`emerge`). Gentoo is detected from `/etc/os-release` so Portage is preferred even if compatibility package managers are installed. Service management supports systemd and OpenRC. Some inventory views depend on local package databases.

## Requirements

- Linux
- Python 3.9 or newer
- Interactive terminal with `curses` support
- `sudo` for administrative actions when not running as root

Optional utilities enrich the output: `ip`, `ss`, `lsblk`, `ps`, `lspci`, `ping`, `journalctl`, `systemctl`, `rc-status`, `rc-service`, `rc-update`, `emerge`, `emaint`, `nmcli`, `checkupdates`, `dpkg-query` and `rpm`.

## Quick start

```bash
git clone https://github.com/abduali-dev/TermiCore.git
cd TermiCore
python3 termicore.py
```

## Install for the current user

```bash
chmod +x install.sh uninstall.sh
./install.sh
```

The installer places the command at `~/.local/bin/termicore`. If that directory is not in `PATH`, add it to your shell configuration:

```bash
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc
source ~/.bashrc
```

For Fish:

```fish
fish_add_path ~/.local/bin
```

Run with `termicore`. Uninstall the command (local reports are kept) with `./uninstall.sh`.

## Command-line options

```bash
termicore --version
termicore --version-json
termicore --about
termicore --doctor
termicore --doctor-json
termicore --save-baseline
termicore --save-baseline ./baseline.json
termicore --compare-baseline ./baseline.json
termicore --info
termicore --health
termicore --performance
termicore --processes
termicore --network-info
termicore --ports
termicore --tls-check example.com
termicore --tls-check example.com --tls-port 8443
termicore --installed-packages
termicore --installed-packages python
termicore --check-updates
termicore --export-report
termicore --export-report ./termicore-report.json
termicore --export-html
termicore --export-html ./termicore-report.html
termicore --security
termicore --ssh-check
termicore --export-bundle
termicore --export-bundle ./termicore-support.zip
```

Reports and support bundles are saved by default to `~/.local/share/termicore/reports/`. Baselines are saved by default to `~/.local/share/termicore/baselines/`. JSON/HTML reports include local machine details. Support bundles redact common identifiers but redaction is best-effort; review them manually before sharing. TermiCore does not upload reports.

## Controls

| Key | Action |
|---|---|
| `↑` / `↓` or `J` / `K` | Move through menus and output |
| `Enter` | Select |
| `1`–`9` | Select a visible menu item |
| `PgUp` / `PgDn` | Scroll output |
| `Home` / `End` | Jump to beginning/end |
| `Q` / `Esc` | Back or exit |

## Safety model

- Monitoring, inventory and read-only screens do not need root privileges.
- TermiCore does not run the whole application as root.
- Administrative commands request `sudo` only when needed.
- System changes require typing `YES`; package managers also show their normal transaction confirmation.
- Arch upgrades use a full `pacman -Syu`; TermiCore never runs a partial `pacman -Sy` or disables package-manager confirmations.
- Process signalling blocks PID 1 and TermiCore's own PID. `SIGKILL` requires an additional explicit confirmation.
- The app does not format disks, edit partitions, change bootloaders, delete personal files or change firewall rules.
- Performance and health summaries are basic local observations, not a benchmark, complete security audit or vulnerability scanner.
- JSON, HTML and support-bundle exports stay on the local machine unless the user chooses to share them. Support-bundle redaction is best-effort and must not be treated as a guarantee that all sensitive information has been removed. Baselines omit common direct identifiers by design, but should still be reviewed before sharing.

**Important:** System upgrades and process termination can interrupt work or change system behavior. Review prompts carefully and keep backups of important data.

## Project structure

```text
TermiCore/
├── termicore.py
├── install.sh
├── uninstall.sh
├── README.md
├── CHANGELOG.md
└── tests/
    └── test_termicore.py
```

## Development checks

```bash
python3 -m py_compile termicore.py
python3 -m unittest discover -s tests -v
bash -n install.sh uninstall.sh
python3 termicore.py --version
python3 termicore.py --doctor
python3 termicore.py --doctor-json
python3 termicore.py --save-baseline ./baseline.json
python3 termicore.py --compare-baseline ./baseline.json
python3 termicore.py --health
python3 termicore.py --performance
python3 termicore.py --processes
python3 termicore.py --network-info
python3 termicore.py --ports
python3 termicore.py --tls-check example.com
python3 termicore.py --security
python3 termicore.py --ssh-check
```

## Troubleshooting

- **`curses` unavailable:** install the terminal/curses support package supplied by your distribution.
- **`systemctl` unavailable:** service management, timer viewing and journal inspection require systemd; other modules can still work.
- **Arch update check says `checkupdates` is missing:** install `pacman-contrib`; update checks remain read-only.
- **Gentoo package inventory:** TermiCore reads `/var/db/pkg`; if the VDB is unavailable, confirm that Portage is installed and the database is readable.
- **Gentoo update check:** it previews against the existing repository metadata. Use the separate Portage sync action to refresh repository metadata before upgrading.
- **Gentoo package removal:** TermiCore uses dependency-aware `emerge --depclean --ask`; review the Portage removal plan carefully before accepting it.
- **OpenRC services:** timers are not exposed as systemd timer units on OpenRC. Service membership is shown by runlevel, and changes to the `default` runlevel require confirmation.
- **SSH baseline:** the check uses effective settings from `sshd -T` when OpenSSH server is installed. It does not change `sshd_config`, validate every SSH policy, or replace a security audit.
- **TLS endpoint checks:** one explicitly selected host and TCP port are contacted. Certificate chain and hostname verification remain enabled through Python's system trust store; no remote port scan is performed.
- **Support bundles:** common identifiers are redacted on a best-effort basis. Inspect the ZIP before sharing; no automatic upload occurs.
- **Temperature unavailable:** not every kernel/driver exposes a readable thermal sensor.
- **Battery fields are missing:** support depends on the laptop firmware and Linux power-supply driver.
- **Terminal is too small:** increase the terminal size and restart TermiCore.

---

Made for Linux users who prefer one practical control panel over a pile of separate commands.

TermiCore 7.0 adds baseline and drift comparison. Comparing a baseline returns exit code `0` when no recorded drift is found, `1` when recorded changes are found, and `2` when the baseline cannot be read or validated.


## Final maintenance policy

TermiCore 7.1.0 FINAL is the last planned official release. The upstream project is frozen: no additional official versions, feature work or maintenance releases are planned. Users who need future changes can maintain a private fork or create a community fork under the applicable repository license. A frozen project may become less compatible or secure as Linux distributions, kernels and dependencies evolve; use it with that limitation in mind.
