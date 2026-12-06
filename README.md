# TermiCore

**TermiCore 4.0.0 — a lightweight Linux terminal control center.**

A keyboard-driven TUI for Linux monitoring, administration and diagnostics. Written for Python 3.9+ using the standard library only: no `pip install` and no third-party Python dependencies.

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
- Network: interfaces, routes, listening sockets, ping, DNS lookup and read-only diagnostics.
- Services: running units, all service units, timers, status, start, stop, restart, enable and disable.
- Packages: search, installed-package inventory, update check, install, remove and upgrade.
- Logs: recent journal entries and kernel warnings/errors.
- Security overview: firewall tools, listening sockets, SSH status and failed systemd services.
- Maintenance: package-cache cleanup.
- Local JSON and self-contained HTML system reports.

### Supported package managers

APT (Debian/Ubuntu/Linux Mint), pacman (Arch and derivatives), DNF, Zypper and APK. Some inventory views depend on the package tools installed on the host.

## Requirements

- Linux
- Python 3.9 or newer
- Interactive terminal with `curses` support
- `sudo` for administrative actions when not running as root

Optional utilities enrich the output: `ip`, `ss`, `lsblk`, `ps`, `lspci`, `ping`, `journalctl`, `systemctl`, `nmcli`, `checkupdates`, `dpkg-query` and `rpm`.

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
termicore --doctor
termicore --info
termicore --health
termicore --performance
termicore --processes
termicore --network-info
termicore --installed-packages
termicore --installed-packages python
termicore --check-updates
termicore --export-report
termicore --export-report ./termicore-report.json
termicore --export-html
termicore --export-html ./termicore-report.html
```

Reports are saved by default to `~/.local/share/termicore/reports/`. They contain local machine details, including hostname; review them before sharing. TermiCore does not upload reports.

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
- JSON and HTML reports stay on the local machine unless the user chooses to share them.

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
python3 termicore.py --performance
python3 termicore.py --processes
python3 termicore.py --network-info
```

## Troubleshooting

- **`curses` unavailable:** install the terminal/curses support package supplied by your distribution.
- **`systemctl` unavailable:** service management, timer viewing and journal inspection require systemd; other modules can still work.
- **Arch update check says `checkupdates` is missing:** install `pacman-contrib`; update checks remain read-only.
- **Temperature unavailable:** not every kernel/driver exposes a readable thermal sensor.
- **Battery fields are missing:** support depends on the laptop firmware and Linux power-supply driver.
- **Terminal is too small:** increase the terminal size and restart TermiCore.

---

Made for Linux users who prefer one practical control panel over a pile of separate commands.
