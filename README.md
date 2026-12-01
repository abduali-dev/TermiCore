# TermiCore

**A lightweight Linux terminal control center.**

TermiCore brings common system-administration tasks into one keyboard-driven terminal interface. It is written in Python and uses only the Python standard library, so there are no third-party Python packages to install.

## Features

- **System overview** — distribution, kernel, CPU, memory, storage, uptime, and package manager.
- **Hardware** — CPU details, memory, block devices, partitions, and PCI devices when `lspci` is available.
- **Processes** — inspect processes sorted by CPU usage and send `SIGTERM` to a selected PID.
- **Storage** — view block devices, filesystems, mount points, and disk usage.
- **Network** — inspect interfaces, routes, listening sockets, and ping a host.
- **Services** — list running systemd services, inspect status, and start, stop, restart, enable, or disable a unit.
- **Packages** — search, install, remove, refresh metadata, and upgrade packages.
- **Logs** — inspect recent journal entries and kernel warnings/errors.
- **Security overview** — check common firewall tools, listening sockets, and SSH service status.
- **Maintenance** — clean the package-manager cache.
- **Diagnostics** — check the runtime and availability of common system tools.

### Supported package managers

- APT (Debian, Ubuntu, Linux Mint and derivatives)
- pacman (Arch Linux and derivatives)
- DNF (Fedora and compatible distributions)
- Zypper (openSUSE)
- APK (Alpine Linux)

The available features depend on the commands installed on the host distribution. TermiCore reports missing utilities instead of silently skipping them. On Arch Linux, the package metadata refresh action runs a full `pacman -Syu` upgrade as well: Arch does not support partial upgrades.

## Requirements

- Linux
- Python 3.9 or newer
- An interactive terminal with `curses` support
- `sudo` for administrative actions when not running as root

No external Python dependencies are required.

## Run without installing

Clone the repository and launch the program:

```bash
git clone https://github.com/YOUR_USERNAME/TermiCore.git
cd TermiCore
python3 termicore.py
```

You can also run the quick system overview or diagnostics without opening the interface:

```bash
python3 termicore.py --info
python3 termicore.py --doctor
python3 termicore.py --version
```

## Install for your user

From the project directory:

```bash
chmod +x install.sh
./install.sh
```

The installer places the executable in `~/.local/bin/termicore`. If that directory is not in your `PATH`, add it with:

```bash
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc
source ~/.bashrc
```

Then launch it from any terminal:

```bash
termicore
```

To uninstall the user-level command:

```bash
./uninstall.sh
```

## Controls

| Key | Action |
|---|---|
| `↑` / `↓` or `J` / `K` | Move through menus and output |
| `Enter` | Select an item |
| `1`–`9` | Select a visible menu item by number |
| `PgUp` / `PgDn` | Scroll output by a page |
| `Home` / `End` | Jump to the beginning or end of output |
| `Q` / `Esc` | Go back or exit |

## Safety model

- The dashboard and inspection screens do not require root privileges.
- TermiCore does not run the entire application as root.
- `sudo` is requested only for administrative operations that need elevated privileges.
- Service changes, package changes, upgrades, and cache cleanup require the user to type `YES` before execution.
- Process termination sends `SIGTERM`; PID 1 and TermiCore's own PID are blocked.
- TermiCore does not format disks, edit partitions, modify bootloaders, delete personal files, or change firewall rules.
- Commands are started with argument lists rather than through a shell.

**Important:** The security screen is a quick local overview, not a full security audit. Review every administrative action before approving it. Package upgrades can change system behavior; keep backups of important data.

## Project structure

```text
TermiCore/
├── termicore.py
├── install.sh
├── uninstall.sh
├── README.md
└── .gitignore
```

## Troubleshooting

**`curses` is unavailable**

Install the Python curses/terminal support package supplied by your distribution. On some minimal Python builds, it is provided separately.

**`systemctl` is unavailable**

Service management and journal inspection require systemd. Other parts of TermiCore can still work on non-systemd distributions.

**A command is not found**

Install the corresponding system utility using your distribution's package manager. Common examples include `iproute2` (`ip`, `ss`), `util-linux` (`lsblk`), `procps` (`ps`), and `pciutils` (`lspci`).

**The interface does not fit the terminal**

Increase the terminal window size and start TermiCore again.

## Development checks

```bash
python3 -m py_compile termicore.py
python3 termicore.py --doctor
python3 termicore.py --info
```

---

Made for Linux users who prefer one practical control panel over a pile of separate commands.
