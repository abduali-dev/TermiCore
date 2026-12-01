#!/usr/bin/env python3
"""TermiCore — a lightweight Linux terminal control center."""

from __future__ import annotations

import argparse
import curses
import os
import platform
import re
import shutil
import signal
import socket
import subprocess
import sys
import textwrap
import time
from pathlib import Path
from typing import Iterable, Optional, Sequence

APP_NAME = "TermiCore"
VERSION = "1.0.0"
MIN_PYTHON = (3, 9)


def have(command: str) -> bool:
    return shutil.which(command) is not None


def read_text(path: str, default: str = "Unavailable") -> str:
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace")
    except (OSError, UnicodeError):
        return default


def run_capture(command: Sequence[str], timeout: int = 12) -> str:
    """Run a read-only command and return its combined output."""
    if not command or not have(command[0]):
        return f"Required command not found: {command[0] if command else '(empty)'}"
    try:
        result = subprocess.run(
            list(command),
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=timeout,
            check=False,
            env={**os.environ, "LC_ALL": "C"},
        )
        output = result.stdout.strip()
        if not output:
            output = "(No output)"
        if result.returncode != 0:
            output += f"\n\n[Exit code: {result.returncode}]"
        return output
    except subprocess.TimeoutExpired:
        return f"Command timed out after {timeout} seconds."
    except OSError as exc:
        return f"Could not run command: {exc}"


def privileged(command: Sequence[str]) -> list[str]:
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        return list(command)
    if not have("sudo"):
        raise RuntimeError("sudo is not installed. Run this action as root or install sudo.")
    return ["sudo", *command]


def os_release() -> dict[str, str]:
    result: dict[str, str] = {}
    for line in read_text("/etc/os-release", "").splitlines():
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        result[key] = value.strip().strip('"')
    return result


def memory_info() -> tuple[str, str]:
    values: dict[str, int] = {}
    for line in read_text("/proc/meminfo", "").splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[1].isdigit():
            values[parts[0].rstrip(":")] = int(parts[1]) * 1024
    total = values.get("MemTotal", 0)
    available = values.get("MemAvailable", 0)
    used = max(total - available, 0)
    if not total:
        return "Unavailable", "Unavailable"
    return f"{used / 1024**3:.1f} GiB", f"{total / 1024**3:.1f} GiB"


def uptime_text() -> str:
    try:
        seconds = int(float(read_text("/proc/uptime", "0").split()[0]))
        days, remainder = divmod(seconds, 86400)
        hours, remainder = divmod(remainder, 3600)
        minutes = remainder // 60
        parts = []
        if days:
            parts.append(f"{days}d")
        if hours or days:
            parts.append(f"{hours}h")
        parts.append(f"{minutes}m")
        return " ".join(parts)
    except (ValueError, IndexError):
        return "Unavailable"


def cpu_model() -> str:
    cpuinfo = read_text("/proc/cpuinfo", "")
    # Prefer descriptive fields; on x86 the first "processor" field is only an index.
    for wanted in ("model name", "hardware", "processor"):
        for line in cpuinfo.splitlines():
            if line.lower().startswith(wanted) and ":" in line:
                value = line.split(":", 1)[1].strip()
                if value and not value.isdigit():
                    return value
    return platform.processor() or "Unknown CPU"


def disk_summary(path: str = "/") -> str:
    try:
        usage = shutil.disk_usage(path)
        used = usage.used / 1024**3
        total = usage.total / 1024**3
        free = usage.free / 1024**3
        percent = (usage.used / usage.total * 100) if usage.total else 0
        return f"{used:.1f} GiB used / {total:.1f} GiB total ({free:.1f} GiB free, {percent:.0f}% used)"
    except OSError:
        return "Unavailable"


def package_manager() -> tuple[Optional[str], Optional[str]]:
    choices = [
        ("pacman", "pacman"),
        ("apt-get", "apt"),
        ("dnf", "dnf"),
        ("zypper", "zypper"),
        ("apk", "apk"),
    ]
    for executable, name in choices:
        if have(executable):
            return name, executable
    return None, None


def dashboard_lines() -> list[str]:
    release = os_release()
    used_mem, total_mem = memory_info()
    manager, _ = package_manager()
    return [
        f"Hostname       {socket.gethostname()}",
        f"Distribution   {release.get('PRETTY_NAME', platform.system())}",
        f"Kernel         {platform.release()}",
        f"Architecture   {platform.machine()}",
        f"CPU            {cpu_model()}",
        f"CPU cores      {os.cpu_count() or 'Unknown'}",
        f"Memory         {used_mem} / {total_mem}",
        f"Root storage   {disk_summary('/')}",
        f"Uptime         {uptime_text()}",
        f"Package tool   {manager or 'Not detected'}",
        f"Python         {platform.python_version()}",
        "",
        "TermiCore does not run as root by default. Administrative actions request sudo only when needed.",
    ]


def hardware_lines() -> list[str]:
    lines = [
        f"Operating system: {os_release().get('PRETTY_NAME', 'Unknown')}",
        f"Kernel:           {platform.release()}",
        f"Architecture:     {platform.machine()}",
        f"CPU:              {cpu_model()}",
        f"Logical CPUs:     {os.cpu_count() or 'Unknown'}",
        f"Memory:           {' / '.join(memory_info())}",
        f"Root filesystem:  {disk_summary('/')}",
        "",
        "Block devices:",
    ]
    if have("lsblk"):
        lines.extend(run_capture(["lsblk", "-o", "NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS,MODEL"]).splitlines())
    else:
        lines.append("lsblk is not installed.")
    lines += ["", "PCI devices (first 80 lines):"]
    if have("lspci"):
        lines.extend(run_capture(["lspci"], timeout=10).splitlines()[:80])
    else:
        lines.append("lspci is not installed; install pciutils to view PCI devices.")
    return lines


def process_lines() -> list[str]:
    if not have("ps"):
        return ["The ps command is not installed."]
    return run_capture(["ps", "-eo", "pid,comm,%cpu,%mem", "--sort=-%cpu"]).splitlines()


def storage_lines() -> list[str]:
    lines = ["BLOCK DEVICES", "------------"]
    if have("lsblk"):
        lines.extend(run_capture(["lsblk", "-o", "NAME,SIZE,TYPE,FSTYPE,LABEL,MOUNTPOINTS,MODEL"]).splitlines())
    else:
        lines.append("lsblk is not installed.")
    lines += ["", "FILESYSTEM USAGE", "----------------"]
    if have("df"):
        lines.extend(run_capture(["df", "-hT", "-x", "tmpfs", "-x", "devtmpfs"]).splitlines())
    else:
        lines.append("df is not installed.")
    return lines


def network_lines(mode: str) -> list[str]:
    if mode == "addresses":
        command = ["ip", "-brief", "address"]
        title = "NETWORK INTERFACES"
    elif mode == "routes":
        command = ["ip", "route"]
        title = "ROUTING TABLE"
    else:
        command = ["ss", "-tulpen"]
        title = "LISTENING PORTS AND SOCKETS"
    if not have(command[0]):
        return [f"{command[0]} is not installed."]
    return [title, "=" * len(title), *run_capture(command).splitlines()]


def service_list() -> list[str]:
    if not have("systemctl"):
        return ["systemctl is not available. This system may not use systemd."]
    return run_capture([
        "systemctl", "list-units", "--type=service", "--state=running", "--no-pager", "--plain"
    ], timeout=20).splitlines()


def log_lines(kernel: bool = False) -> list[str]:
    if kernel:
        if not have("dmesg"):
            return ["dmesg is not installed."]
        return run_capture(["dmesg", "--level=err,warn", "--ctime"], timeout=15).splitlines()[-160:]
    if not have("journalctl"):
        return ["journalctl is not available. This system may not use systemd-journald."]
    return run_capture(["journalctl", "-n", "120", "--no-pager", "-o", "short-iso"], timeout=20).splitlines()


def security_lines() -> list[str]:
    lines = ["BASIC SECURITY CHECK", "====================", ""]
    firewall_found = False
    if have("ufw"):
        firewall_found = True
        lines += ["UFW:", *run_capture(["ufw", "status", "verbose"]).splitlines(), ""]
    if have("firewall-cmd"):
        firewall_found = True
        lines += ["firewalld:", *run_capture(["firewall-cmd", "--state"]).splitlines(), ""]
    if have("nft"):
        firewall_found = True
        lines += ["nftables:", *run_capture(["nft", "list", "ruleset"], timeout=10).splitlines()[:50], ""]
    if not firewall_found:
        lines.append("No common firewall utility (ufw, firewalld, nft) was detected.")
    lines += ["", "Listening network sockets:"]
    if have("ss"):
        lines.extend(run_capture(["ss", "-tulpen"]).splitlines())
    else:
        lines.append("ss is not installed.")
    lines += ["", "SSH service status:"]
    if have("systemctl"):
        lines.extend(run_capture(["systemctl", "is-active", "ssh.service", "sshd.service"]).splitlines())
    else:
        lines.append("systemctl is not available.")
    lines += [
        "",
        "Note: this is a quick local overview, not a full security audit or vulnerability scan.",
    ]
    return lines


def maintenance_lines() -> list[str]:
    manager, executable = package_manager()
    return [
        f"Detected package manager: {manager or 'None'}",
        f"Executable: {executable or 'None'}",
        "",
        "Maintenance actions are intentionally limited to package metadata refresh, system upgrade, and package-cache cleanup.",
        "TermiCore does not automatically delete user files, edit partitions, change boot settings, or disable services.",
    ]


def wrap_lines(lines: Iterable[str], width: int) -> list[str]:
    result: list[str] = []
    for line in lines:
        if not line:
            result.append("")
            continue
        wrapped = textwrap.wrap(str(line), width=max(20, width), replace_whitespace=False, drop_whitespace=False)
        result.extend(wrapped or [""])
    return result


def safe_addstr(stdscr, y: int, x: int, value: str, attr: int = 0) -> None:
    height, width = stdscr.getmaxyx()
    if y < 0 or y >= height or x >= width:
        return
    try:
        stdscr.addnstr(y, x, value, max(0, width - x - 1), attr)
    except curses.error:
        pass


def draw_header(stdscr, title: str) -> None:
    height, width = stdscr.getmaxyx()
    stdscr.erase()
    if curses.has_colors():
        safe_addstr(stdscr, 0, 0, " " * max(1, width - 1), curses.color_pair(1))
        safe_addstr(stdscr, 0, 2, f"{APP_NAME}  v{VERSION}", curses.color_pair(1) | curses.A_BOLD)
        safe_addstr(stdscr, 0, max(2, width - len(title) - 4), title, curses.color_pair(1) | curses.A_BOLD)
    else:
        safe_addstr(stdscr, 0, 2, f"{APP_NAME}  v{VERSION}  |  {title}", curses.A_BOLD)
    if height > 2:
        safe_addstr(stdscr, 1, 2, "─" * max(0, width - 4), curses.A_DIM)


def show_text(stdscr, title: str, lines: Iterable[str]) -> None:
    content = wrap_lines(lines, max(20, stdscr.getmaxyx()[1] - 6))
    offset = 0
    while True:
        draw_header(stdscr, title)
        height, width = stdscr.getmaxyx()
        visible = max(1, height - 5)
        for index, line in enumerate(content[offset:offset + visible], start=2):
            safe_addstr(stdscr, index, 3, line)
        footer = "↑/↓ scroll  PgUp/PgDn page  Home/End jump  Q/Enter back"
        safe_addstr(stdscr, height - 2, 2, footer[:max(0, width - 4)], curses.A_DIM)
        if content:
            status = f"{min(offset + visible, len(content))}/{len(content)}"
            safe_addstr(stdscr, height - 1, max(2, width - len(status) - 3), status, curses.A_DIM)
        stdscr.refresh()
        key = stdscr.getch()
        if key in (ord("q"), ord("Q"), 10, 13, 27):
            return
        if key in (curses.KEY_DOWN, ord("j")):
            offset = min(max(0, len(content) - visible), offset + 1)
        elif key in (curses.KEY_UP, ord("k")):
            offset = max(0, offset - 1)
        elif key == curses.KEY_NPAGE:
            offset = min(max(0, len(content) - visible), offset + visible)
        elif key == curses.KEY_PPAGE:
            offset = max(0, offset - visible)
        elif key == curses.KEY_HOME:
            offset = 0
        elif key == curses.KEY_END:
            offset = max(0, len(content) - visible)


def choose(stdscr, title: str, options: Sequence[str]) -> Optional[int]:
    selected = 0
    while True:
        draw_header(stdscr, title)
        height, width = stdscr.getmaxyx()
        safe_addstr(stdscr, 2, 3, "Select an action:", curses.A_BOLD)
        max_items = max(1, height - 7)
        start = max(0, min(selected - max_items + 1, selected))
        for index, item in enumerate(options[start:start + max_items], start=start):
            attr = curses.A_REVERSE | curses.A_BOLD if index == selected else 0
            safe_addstr(stdscr, 4 + index - start, 4, f"{index + 1:>2}. {item}", attr)
        safe_addstr(stdscr, height - 2, 2, "↑/↓ move  Enter select  Q/Esc back  |  Number keys choose", curses.A_DIM)
        stdscr.refresh()
        key = stdscr.getch()
        if key in (ord("q"), ord("Q"), 27):
            return None
        if key in (curses.KEY_UP, ord("k")):
            selected = (selected - 1) % len(options)
        elif key in (curses.KEY_DOWN, ord("j")):
            selected = (selected + 1) % len(options)
        elif key in (10, 13, curses.KEY_ENTER):
            return selected
        elif ord("1") <= key <= ord("9"):
            index = key - ord("1")
            if index < len(options):
                return index


def prompt(stdscr, label: str) -> str:
    height, width = stdscr.getmaxyx()
    draw_header(stdscr, "Input")
    safe_addstr(stdscr, 3, 3, label, curses.A_BOLD)
    safe_addstr(stdscr, 5, 3, "> ")
    stdscr.refresh()
    curses.echo()
    try:
        curses.curs_set(1)
    except curses.error:
        pass
    try:
        raw = stdscr.getstr(5, 5, max(1, width - 8))
        return raw.decode("utf-8", errors="replace").strip()
    finally:
        curses.noecho()
        try:
            curses.curs_set(0)
        except curses.error:
            pass


def confirm(stdscr, message: str) -> bool:
    answer = prompt(stdscr, f"{message} Type YES to continue:")
    return answer == "YES"


def run_interactive(stdscr, command: Sequence[str], title: str) -> None:
    """Temporarily leave curses so sudo/package tools can use the real terminal."""
    try:
        curses.def_prog_mode()
        curses.endwin()
        print(f"\n--- {title} ---")
        print("Command:", " ".join(command), "\n")
        try:
            result = subprocess.run(list(command), check=False)
            print(f"\nProcess exit code: {result.returncode}")
        except OSError as exc:
            print(f"\nCould not run command: {exc}")
        input("\nPress Enter to return to TermiCore...")
    finally:
        curses.reset_prog_mode()
        stdscr.refresh()


def show_command(stdscr, title: str, command: Sequence[str], timeout: int = 15) -> None:
    show_text(stdscr, title, run_capture(command, timeout=timeout).splitlines())


def validate_name(value: str) -> bool:
    return bool(value) and len(value) <= 128 and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9+_.:@/-]*", value) is not None


def do_processes(stdscr) -> None:
    action = choose(stdscr, "Processes", ["Show processes (sorted by CPU)", "Terminate a process by PID"])
    if action == 0:
        show_text(stdscr, "Processes", process_lines())
    elif action == 1:
        raw = prompt(stdscr, "Enter the PID to send SIGTERM:")
        if not raw.isdigit():
            show_text(stdscr, "Invalid PID", ["PID must be a positive integer."])
            return
        pid = int(raw)
        if pid <= 1 or pid == os.getpid():
            show_text(stdscr, "Blocked", ["For safety, PID 1 and TermiCore's own process cannot be terminated here."])
            return
        if confirm(stdscr, f"Send SIGTERM to PID {pid}?"):
            try:
                os.kill(pid, signal.SIGTERM)
                show_text(stdscr, "Process signal", [f"SIGTERM was sent to PID {pid}.", "The process may take time to exit or may ignore this signal."])
            except ProcessLookupError:
                show_text(stdscr, "Process not found", [f"PID {pid} does not exist."])
            except PermissionError:
                show_text(stdscr, "Permission denied", ["You do not have permission to signal this process."])
            except OSError as exc:
                show_text(stdscr, "Error", [str(exc)])


def do_storage(stdscr) -> None:
    action = choose(stdscr, "Storage", ["Block devices and partitions", "Filesystem usage"])
    if action == 0:
        show_text(stdscr, "Block devices", storage_lines()[:80])
    elif action == 1:
        if have("df"):
            show_command(stdscr, "Filesystem usage", ["df", "-hT", "-x", "tmpfs", "-x", "devtmpfs"])
        else:
            show_text(stdscr, "Filesystem usage", ["df is not installed."])


def do_network(stdscr) -> None:
    options = ["Interface addresses", "Routing table", "Listening ports and sockets", "Ping a host"]
    action = choose(stdscr, "Network", options)
    if action == 0:
        show_text(stdscr, "Interfaces", network_lines("addresses"))
    elif action == 1:
        show_text(stdscr, "Routes", network_lines("routes"))
    elif action == 2:
        show_text(stdscr, "Sockets", network_lines("sockets"))
    elif action == 3:
        host = prompt(stdscr, "Enter a hostname or IP address:")
        if not host or len(host) > 253 or re.fullmatch(r"[A-Za-z0-9.:-]+", host) is None:
            show_text(stdscr, "Invalid host", ["Enter a valid hostname or IPv4/IPv6-like address using letters, digits, dots, or hyphens."])
        elif have("ping"):
            show_command(stdscr, f"Ping {host}", ["ping", "-c", "4", "-W", "2", host], timeout=15)
        else:
            show_text(stdscr, "Ping", ["ping is not installed."])


def do_services(stdscr) -> None:
    if not have("systemctl"):
        show_text(stdscr, "Services", ["systemctl is not available on this system."])
        return
    options = ["Show running services", "Show service status", "Start a service", "Stop a service", "Restart a service", "Enable a service at boot", "Disable a service at boot"]
    action = choose(stdscr, "Services", options)
    if action is None:
        return
    if action == 0:
        show_text(stdscr, "Running services", service_list())
        return
    service = prompt(stdscr, "Enter service unit name (example: ssh.service):")
    if not validate_name(service):
        show_text(stdscr, "Invalid service name", ["Use a valid unit name containing letters, digits, dot, underscore, @, colon, slash, plus, or hyphen."])
        return
    if action == 1:
        show_command(stdscr, f"Status: {service}", ["systemctl", "status", service, "--no-pager"], timeout=15)
        return
    operations = {
        2: ("start", "Start"),
        3: ("stop", "Stop"),
        4: ("restart", "Restart"),
        5: ("enable", "Enable"),
        6: ("disable", "Disable"),
    }
    operation, label = operations[action]
    if not confirm(stdscr, f"{label} {service}?"):
        return
    try:
        command = privileged(["systemctl", operation, service])
        run_interactive(stdscr, command, f"systemctl {operation} {service}")
    except RuntimeError as exc:
        show_text(stdscr, "Cannot perform action", [str(exc)])


def package_search_command(manager: str, query: str) -> list[str]:
    if manager == "apt":
        return ["apt-cache", "search", query]
    if manager == "pacman":
        return ["pacman", "-Ss", query]
    if manager == "dnf":
        return ["dnf", "search", query]
    if manager == "zypper":
        return ["zypper", "search", query]
    return ["apk", "search", query]


def package_action_command(manager: str, operation: str, package: Optional[str] = None) -> list[str]:
    if manager == "apt":
        args = ["apt-get", "install" if operation == "install" else "remove"]
        if operation == "install":
            args.append("-y")
        else:
            args.append("-y")
        return [*args, package] if package else args
    if manager == "pacman":
        return ["pacman", "-S", "--needed", "--noconfirm", package] if operation == "install" else ["pacman", "-R", "--noconfirm", package]
    if manager == "dnf":
        return ["dnf", operation, "-y", package]
    if manager == "zypper":
        return ["zypper", "--non-interactive", "install" if operation == "install" else "remove", package]
    return ["apk", "add" if operation == "install" else "del", package]


def do_packages(stdscr) -> None:
    manager, _ = package_manager()
    if not manager:
        show_text(stdscr, "Packages", ["No supported package manager was detected.", "Supported: apt, pacman, dnf, zypper, apk."])
        return
    options = ["Search packages", "Refresh package metadata", "Upgrade installed packages", "Install a package", "Remove a package"]
    action = choose(stdscr, f"Packages ({manager})", options)
    if action is None:
        return
    if action == 0:
        query = prompt(stdscr, "Search term:")
        if not query or len(query) > 128 or any(ord(char) < 32 for char in query):
            show_text(stdscr, "Invalid search", ["Enter a search term of 1–128 characters without control characters."])
            return
        command = package_search_command(manager, query)
        show_command(stdscr, f"Package search: {query}", command, timeout=25)
        return
    if action in (3, 4):
        package = prompt(stdscr, "Package name:")
        if not validate_name(package):
            show_text(stdscr, "Invalid package name", ["Enter a valid package name."])
            return
        label = "Install" if action == 3 else "Remove"
        if not confirm(stdscr, f"{label} package {package} using {manager}?"):
            return
        operation = "install" if action == 3 else "remove"
        try:
            command = privileged(package_action_command(manager, operation, package))
            run_interactive(stdscr, command, f"{label} {package}")
        except RuntimeError as exc:
            show_text(stdscr, "Cannot perform action", [str(exc)])
        return
    if action == 1:
        labels = {
            "apt": ["apt-get", "update"],
            # Arch does not support partial upgrades; refresh metadata together with a full upgrade.
        "pacman": ["pacman", "-Syu", "--noconfirm"],
            "dnf": ["dnf", "makecache"],
            "zypper": ["zypper", "refresh"],
            "apk": ["apk", "update"],
        }
        label = "Refresh package metadata" if manager != "pacman" else "Refresh metadata and fully upgrade (Arch Linux)"
        command = labels[manager]
    else:
        labels = {
            "apt": ["apt-get", "upgrade", "-y"],
            "pacman": ["pacman", "-Syu", "--noconfirm"],
            "dnf": ["dnf", "upgrade", "-y"],
            "zypper": ["zypper", "--non-interactive", "update"],
            "apk": ["apk", "upgrade"],
        }
        label = "Upgrade installed packages"
        command = labels[manager]
    if not confirm(stdscr, f"{label} on this system?"):
        return
    try:
        run_interactive(stdscr, privileged(command), label)
    except RuntimeError as exc:
        show_text(stdscr, "Cannot perform action", [str(exc)])


def do_logs(stdscr) -> None:
    action = choose(stdscr, "System logs", ["Recent journal entries", "Kernel warnings and errors"])
    if action == 0:
        show_text(stdscr, "System journal", log_lines(False))
    elif action == 1:
        show_text(stdscr, "Kernel warnings/errors", log_lines(True))


def do_security(stdscr) -> None:
    action = choose(stdscr, "Security overview", ["Basic security overview", "Listening ports"])
    if action == 0:
        show_text(stdscr, "Security overview", security_lines())
    elif action == 1:
        show_text(stdscr, "Listening ports", network_lines("sockets"))


def do_maintenance(stdscr) -> None:
    manager, _ = package_manager()
    action = choose(stdscr, "Maintenance", ["Show maintenance information", "Clean package cache"])
    if action is None:
        return
    if action == 0:
        show_text(stdscr, "Maintenance", maintenance_lines())
        return
    if not manager:
        show_text(stdscr, "Cache cleanup", ["No supported package manager was detected."])
        return
    commands = {
        "apt": ["apt-get", "clean"],
        "pacman": ["pacman", "-Sc", "--noconfirm"],
        "dnf": ["dnf", "clean", "packages"],
        "zypper": ["zypper", "clean", "--all"],
        "apk": ["apk", "cache", "clean"],
    }
    warning = "This removes cached package files only; it does not remove installed applications. Continue?"
    if not confirm(stdscr, warning):
        return
    try:
        run_interactive(stdscr, privileged(commands[manager]), "Clean package cache")
    except RuntimeError as exc:
        show_text(stdscr, "Cannot perform action", [str(exc)])


def doctor_lines() -> list[str]:
    manager, executable = package_manager()
    checks = [
        ("Python version", platform.python_version() + (" (OK)" if sys.version_info >= MIN_PYTHON else " (TOO OLD)")),
        ("Terminal", "interactive" if sys.stdin.isatty() and sys.stdout.isatty() else "not interactive"),
        ("Package manager", f"{manager} ({executable})" if manager else "not detected"),
        ("systemctl", "available" if have("systemctl") else "not found"),
        ("ip", "available" if have("ip") else "not found"),
        ("ss", "available" if have("ss") else "not found"),
        ("lsblk", "available" if have("lsblk") else "not found"),
        ("sudo", "available" if have("sudo") else "not found"),
    ]
    return [f"{name:<18} {value}" for name, value in checks]


def main_menu(stdscr) -> None:
    options = [
        "System overview",
        "Hardware information",
        "Processes",
        "Storage and disks",
        "Network tools",
        "Services (systemd)",
        "Packages and updates",
        "System logs",
        "Security overview",
        "Maintenance",
        "Diagnostics",
        "About / Help",
        "Exit",
    ]
    handlers = [
        lambda: show_text(stdscr, "System overview", dashboard_lines()),
        lambda: show_text(stdscr, "Hardware", hardware_lines()),
        lambda: do_processes(stdscr),
        lambda: do_storage(stdscr),
        lambda: do_network(stdscr),
        lambda: do_services(stdscr),
        lambda: do_packages(stdscr),
        lambda: do_logs(stdscr),
        lambda: do_security(stdscr),
        lambda: do_maintenance(stdscr),
        lambda: show_text(stdscr, "Diagnostics", doctor_lines()),
        lambda: show_text(stdscr, "About / Help", [
            f"{APP_NAME} v{VERSION}",
            "A lightweight terminal control center for Linux.",
            "",
            "Navigation: Arrow keys or J/K, Enter to select, Q to go back.",
            "Most administrative actions ask for the exact word YES before running.",
            "The app does not need root privileges for its normal dashboard and read-only views.",
            "",
            "Supported package managers: apt, pacman, dnf, zypper, apk.",
            "Requires Python 3.9+ and a terminal with curses support.",
            "",
            "Project: TermiCore",
        ]),
    ]
    while True:
        selected = choose(stdscr, "Linux Control Center", options)
        if selected is None or selected == 12:
            return
        handlers[selected]()


def run_ui() -> None:
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise RuntimeError("TermiCore needs an interactive terminal. Run it directly in a terminal window.")
    try:
        curses.wrapper(_curses_entry)
    except KeyboardInterrupt:
        print("\nTermiCore closed.")


def _curses_entry(stdscr) -> None:
    curses.curs_set(0)
    stdscr.keypad(True)
    if curses.has_colors():
        curses.start_color()
        try:
            curses.use_default_colors()
            curses.init_pair(1, curses.COLOR_BLACK, curses.COLOR_CYAN)
        except curses.error:
            curses.init_pair(1, curses.COLOR_BLACK, curses.COLOR_WHITE)
    main_menu(stdscr)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="termicore",
        description="A lightweight Linux terminal control center.",
    )
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {VERSION}")
    parser.add_argument("--doctor", action="store_true", help="print environment diagnostics and exit")
    parser.add_argument("--info", action="store_true", help="print a system overview and exit")
    return parser.parse_args()


def cli() -> int:
    args = parse_args()
    if sys.version_info < MIN_PYTHON:
        print(f"TermiCore requires Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]} or newer.", file=sys.stderr)
        return 2
    if args.doctor:
        print("TermiCore diagnostics")
        print("=====================")
        print("\n".join(doctor_lines()))
        return 0
    if args.info:
        print("TermiCore — System overview")
        print("===========================")
        print("\n".join(dashboard_lines()))
        return 0
    try:
        run_ui()
        return 0
    except RuntimeError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except curses.error as exc:
        print(f"Terminal error: {exc}. Try a larger terminal window.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(cli())
