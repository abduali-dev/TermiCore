# TermiCore

**TermiCore 2.0.0 — a lightweight Linux terminal control center.**

A keyboard-driven TUI for system monitoring, administration and diagnostics. Written in Python and based only on the standard library: no `pip install` and no external Python packages.

## What's new in 2.0.0

- **Live monitor:** CPU and memory meters, load average, network throughput, temperature (when exposed by the driver), battery status and uptime; refreshes once per second.
- **JSON system reports:** export a local report from the menu or with `--export-report`.
- **Read-only update check:** check package updates without installing anything; Arch uses `checkupdates` from `pacman-contrib` when available.
- **DNS lookup:** resolve a hostname from the Network menu.
- **Security overview:** includes failed systemd services when systemd is available.
- **Safer package operations:** package managers keep their own transaction confirmation prompts; Arch no longer treats a metadata refresh as an automatic full upgrade, and TermiCore never runs a partial `pacman -Sy`.

## Features

- System overview: distribution, kernel, CPU, memory, storage, uptime and package manager.
- Hardware: CPU, memory, block devices, partitions and optional PCI device listing.
- Processes: process list and confirmed `SIGTERM` by PID.
- Storage: block devices, filesystems, mount points and disk usage.
- Network: interfaces, routes, listening sockets, ping and DNS lookup.
- Services: list, inspect, start, stop, restart, enable and disable systemd units.
- Packages: search, check updates, install, remove and upgrade.
- Logs: recent journal entries and kernel warnings/errors.
- Security overview: firewall tools, listening sockets, SSH status and failed systemd services.
- Maintenance: package cache cleanup.
- Diagnostics and local JSON report export.

### Supported package managers

APT (Debian/Ubuntu/Linux Mint), pacman (Arch and derivatives), DNF (Fedora), Zypper (openSUSE) and APK (Alpine). Availability depends on commands installed on the host.

## Requirements

- Linux
- Python 3.9 or newer
- Interactive terminal with `curses` support
- `sudo` for administrative actions when not running as root

Optional utilities enrich the output: `ip`, `ss`, `lsblk`, `ps`, `lspci`, `ping`, `journalctl`, `systemctl` and `checkupdates`.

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

For Fish, add the path with:

```fish
fish_add_path ~/.local/bin
```

Run it with `termicore`. Uninstall the command (local reports are kept) with `./uninstall.sh`.

## Command-line options

```bash
termicore --version
termicore --info
termicore --doctor
termicore --check-updates
termicore --export-report
termicore --export-report ./termicore-report.json
```

The report is saved by default to `~/.local/share/termicore/reports/`. It contains local machine details, including hostname; review it before sharing. TermiCore does not upload reports.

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

- Normal monitoring and read-only screens do not need root privileges.
- TermiCore does not run the whole application as root.
- Administrative commands request `sudo` only when needed.
- System changes require typing `YES`; package managers also show their normal transaction confirmation.
- Process termination sends `SIGTERM`; PID 1 and TermiCore's own PID are blocked.
- The app does not format disks, edit partitions, change bootloaders, delete personal files or change firewall rules.
- The security overview is not a complete audit or vulnerability scanner.
- JSON reports stay on the local machine unless the user chooses to share them.

**Important:** System upgrades can change system behavior. Read the package manager's transaction summary and keep backups of important data.

## Project structure

```text
TermiCore/
├── termicore.py
├── install.sh
├── uninstall.sh
├── README.md
├── CHANGELOG.md
└── tests/test_termicore.py
```

## Development checks

```bash
python3 -m py_compile termicore.py
python3 -m unittest discover -s tests -v
python3 termicore.py --version
python3 termicore.py --doctor
python3 termicore.py --info
python3 termicore.py --check-updates
```

## Troubleshooting

- **`curses` unavailable:** install the terminal/curses support package supplied by your distribution.
- **`systemctl` unavailable:** service management and journal inspection require systemd; other modules can still work.
- **Arch update check says `checkupdates` is missing:** install `pacman-contrib`; update checks remain read-only.
- **Temperature unavailable:** not every kernel/driver exposes a readable thermal sensor.
- **Interface too small:** increase the terminal size and restart TermiCore.

---

Made for Linux users who prefer one practical control panel over a pile of separate commands.
