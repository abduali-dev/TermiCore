# TermiCore

**TermiCore 3.0.0 — Linux Control Center for the terminal.**

A keyboard-driven terminal interface for monitoring and administering Linux systems. Built with Python's standard library: no `pip install` and no third-party Python dependencies.

## What's new in 3.0.0

- **System Health snapshot:** read-only overview of root disk usage, memory pressure, readable temperature sensors, battery level, failed systemd units and detectable firewall status.
- **Process manager:** sort processes by CPU or memory, search by process/user/PID, inspect process details, send `SIGTERM`, or force-stop with `SIGKILL` after explicit confirmation.
- **Network diagnostics:** inspect interfaces, default routes, DNS resolver entries and NetworkManager device state when available.
- **Expanded CLI:** `--health`, `--processes` and `--network-info` for quick terminal reports without opening the TUI.
- **Better JSON reports:** the local report now includes health checks and remains valid JSON with a proper trailing newline.

## Features

- System overview: distribution, kernel, CPU, memory, storage, uptime and package manager.
- System health snapshot with conservative `OK`, `WARN` and `INFO` indicators; this is not a full security audit.
- Hardware: CPU, memory, block devices, partitions and optional PCI device listing.
- Process manager: top CPU/memory lists, search, details and confirmed process signals.
- Live monitor: CPU and memory meters, load average, network throughput, temperature (when exposed by the driver), battery status and uptime; refreshes once per second.
- Storage: block devices, filesystems, mount points and disk usage.
- Network: interfaces, routes, listening sockets, ping, DNS lookup and read-only diagnostics.
- Services: list, inspect, start, stop, restart, enable and disable systemd units.
- Packages: search, check updates, install, remove and upgrade.
- Logs: recent journal entries and kernel warnings/errors.
- Security overview: firewall tools, listening sockets, SSH status and failed systemd services.
- Maintenance: package cache cleanup.
- Local JSON system report export.

### Supported package managers

APT (Debian/Ubuntu/Linux Mint), pacman (Arch and derivatives), DNF (Fedora), Zypper (openSUSE) and APK (Alpine). Availability depends on commands installed on the host.

## Requirements

- Linux
- Python 3.9 or newer
- Interactive terminal with `curses` support
- `sudo` for administrative actions when not running as root

Optional utilities enrich the output: `ip`, `ss`, `lsblk`, `ps`, `lspci`, `ping`, `journalctl`, `systemctl`, `nmcli` and `checkupdates`.

## Quick start

```bash
git clone https://github.com/abduali-dev/TermiCore.git
cd TermiCore
python3 termicore.py
```

## Install for the current user

```bash
chmod +x install.sh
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
termicore --doctor
termicore --info
termicore --health
termicore --processes
termicore --network-info
termicore --check-updates
termicore --export-report
termicore --export-report ./termicore-report.json
```

The report is saved by default to `~/.local/share/termicore/reports/`. It contains host and system details; review it before sharing. Reports stay local and are never uploaded automatically.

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

- Monitoring and read-only screens do not need root privileges.
- TermiCore does not run the whole application as root.
- Administrative commands request `sudo` only when needed.
- System changes require typing `YES`; package managers also show their normal transaction confirmation.
- Process signalling is limited to explicit PID selection; PID 1 and TermiCore itself are blocked. `SIGKILL` requires an additional explicit confirmation.
- The app does not format disks, edit partitions, change bootloaders, delete personal files or change firewall rules.
- Health and security summaries are local quick checks, not a complete security audit or vulnerability scanner.
- JSON reports stay on the local machine unless the user chooses to share them.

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
python3 termicore.py --health
python3 termicore.py --processes
python3 termicore.py --network-info
```

## Troubleshooting

- **`curses` unavailable:** install the terminal/curses support package supplied by your distribution.
- **`systemctl` unavailable:** service management and journal inspection require systemd; other modules can still work.
- **Arch update check says `checkupdates` is missing:** install `pacman-contrib`; update checks remain read-only.
- **Temperature unavailable:** not every kernel/driver exposes a readable thermal sensor.
- **Firewall is `INFO`:** TermiCore could not confirm firewall state from installed tools; inspect your distribution's firewall manager manually.
- **Terminal is too small:** increase the terminal size and restart TermiCore.

---

Made for Linux users who prefer one practical control panel over a pile of separate commands.
