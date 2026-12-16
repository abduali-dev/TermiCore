#!/usr/bin/env python3
"""TermiCore — a lightweight Linux terminal control center."""

from __future__ import annotations

import argparse
import curses
import datetime as dt
import html
import ipaddress
import json
import os
import platform
import re
import shutil
import signal
import socket
import ssl
import subprocess
import sys
import textwrap
import time
import tempfile
import zipfile
from pathlib import Path
from typing import Iterable, Optional, Sequence

APP_NAME = "TermiCore"
VERSION = "7.1.0"
RELEASE_STATUS = "FINAL"
PROJECT_STATUS = "FROZEN"
MIN_PYTHON = (3, 9)


def release_metadata() -> dict[str, object]:
    """Return stable release metadata for humans and automation."""
    return {
        "application": APP_NAME,
        "version": VERSION,
        "release_status": RELEASE_STATUS,
        "project_status": PROJECT_STATUS,
        "updates_planned": False,
        "minimum_python": f"{MIN_PYTHON[0]}.{MIN_PYTHON[1]}",
        "dependencies": "Python standard library only",
        "message": "No further official TermiCore releases are planned.",
    }


def about_lines() -> list[str]:
    """Return the final release notice shown by --about and the TUI."""
    return [
        f"{APP_NAME} {VERSION} {RELEASE_STATUS}",
        f"Project status: {PROJECT_STATUS}",
        "No further official updates are planned.",
        f"Minimum Python: {MIN_PYTHON[0]}.{MIN_PYTHON[1]}+",
        "Dependencies: Python standard library only.",
        "The project remains usable as released; distributions and forks may maintain their own copies.",
        "",
        "GitHub: https://github.com/abduali-dev/TermiCore",
    ]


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
    # Prefer Portage on Gentoo (and Gentoo derivatives) even if a
    # compatibility package manager is also installed.
    release = os_release()
    distro_family = " ".join((release.get("ID", ""), release.get("ID_LIKE", ""))).lower().split()
    if "gentoo" in distro_family and have("emerge"):
        return "emerge", "emerge"
    choices = [
        ("pacman", "pacman"),
        ("apt-get", "apt"),
        ("dnf", "dnf"),
        ("zypper", "zypper"),
        ("apk", "apk"),
        ("emerge", "emerge"),
    ]
    for executable, name in choices:
        if have(executable):
            return name, executable
    return None, None


def dashboard_lines() -> list[str]:
    release = os_release()
    used_mem, total_mem = memory_info()
    manager, _ = package_manager()
    load = read_text("/proc/loadavg", "Unavailable").split()
    load_text = ", ".join(load[:3]) if len(load) >= 3 else "Unavailable"
    return [
        f"Hostname       {socket.gethostname()}",
        f"Distribution   {release.get('PRETTY_NAME', platform.system())}",
        f"Kernel         {platform.release()}",
        f"Architecture   {platform.machine()}",
        f"CPU            {cpu_model()}",
        f"CPU cores      {os.cpu_count() or 'Unknown'}",
        f"Load average   {load_text}",
        f"Memory         {used_mem} / {total_mem} ({memory_percent():.0f}% used)",
        f"Root storage   {disk_summary('/')}",
        f"Temperature    {temperature_text()}",
        f"Battery        {battery_text()}",
        f"Uptime         {uptime_text()}",
        f"Package tool   {manager or 'Not detected'}",
        f"Python         {platform.python_version()}",
        "",
        "TermiCore runs without root. Privileged actions request elevation only when needed.",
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


def parse_process_rows(output: str, query: str = "", limit: int = 80) -> list[str]:
    """Parse procps `ps` output into safe, bounded display rows."""
    rows: list[str] = []
    needle = query.casefold().strip()
    for line in output.splitlines():
        parts = line.split(None, 7)
        if len(parts) < 8 or not parts[0].isdigit():
            continue
        pid, ppid, user, state, cpu, mem, rss, command = parts
        searchable = " ".join((pid, ppid, user, state, command)).casefold()
        if needle and needle not in searchable:
            continue
        try:
            rss_mib = int(rss) / 1024.0
        except ValueError:
            rss_mib = 0.0
        rows.append(
            f"{pid:>7} {ppid:>7} {user[:12]:<12} {state[:5]:<5} "
            f"{cpu:>6} {mem:>6} {rss_mib:>8.1f} {command[:48]}"
        )
        if len(rows) >= max(1, min(limit, 500)):
            break
    return rows


def process_lines(sort_by: str = "cpu", query: str = "") -> list[str]:
    if not have("ps"):
        return ["The ps command is not installed."]
    sort_flag = "-%mem" if sort_by == "mem" else "-%cpu"
    command = ["ps", "-eo", "pid,ppid,user,stat,%cpu,%mem,rss,comm", f"--sort={sort_flag}"]
    output = run_capture(command, timeout=12)
    header = "    PID    PPID USER         STATE  %CPU   %MEM   RSS MiB COMMAND"
    rows = parse_process_rows(output, query=query)
    return [header, *rows] if rows else [header, "No matching processes were found."]


def process_detail_lines(pid: int) -> list[str]:
    if not have("ps"):
        return ["The ps command is not installed."]
    if not valid_signal_target(pid):
        return ["Invalid or protected PID."]
    return run_capture([
        "ps", "-p", str(pid), "-o", "pid,ppid,user,group,stat,%cpu,%mem,etime,lstart,args"
    ], timeout=10).splitlines()


def valid_signal_target(pid: int) -> bool:
    # Reject PID 1, this process, non-positive values and implausibly large IDs.
    return 1 < pid <= 2_147_483_647 and pid != os.getpid()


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
    manager = service_manager()
    if manager == "systemd":
        return run_capture([
            "systemctl", "list-units", "--type=service", "--state=running", "--no-pager", "--plain"
        ], timeout=20).splitlines()
    if manager == "openrc":
        return run_capture(["rc-status", "--servicelist"], timeout=20).splitlines()
    return ["Neither an active systemd nor a usable OpenRC service manager was detected."]


def service_manager() -> Optional[str]:
    """Detect the active service manager rather than installed utilities only."""
    if Path("/run/systemd/system").exists() and have("systemctl"):
        return "systemd"
    if all(have(command) for command in ("rc-status", "rc-service", "rc-update")):
        return "openrc"
    if have("systemctl"):
        return "systemd"
    return None


def log_lines(kernel: bool = False) -> list[str]:
    if kernel:
        if not have("dmesg"):
            return ["dmesg is not installed."]
        return run_capture(["dmesg", "--level=err,warn", "--ctime"], timeout=15).splitlines()[-160:]
    if not have("journalctl"):
        return ["journalctl is not available. This system may not use systemd-journald."]
    return run_capture(["journalctl", "-n", "120", "--no-pager", "-o", "short-iso"], timeout=20).splitlines()


def ssh_security_check() -> dict[str, str]:
    """Inspect effective OpenSSH server settings without changing configuration."""
    if not have("sshd"):
        return {"status": "INFO", "detail": "OpenSSH server (sshd) is not installed"}

    output = run_capture(["sshd", "-T"], timeout=10)
    if output.startswith(("Required command not found:", "Command timed out")):
        return {"status": "INFO", "detail": output}
    if "[Exit code:" in output:
        return {"status": "INFO", "detail": "Could not read effective sshd configuration; check sshd -T manually"}

    settings: dict[str, str] = {}
    for line in output.splitlines():
        parts = line.strip().split(None, 1)
        if len(parts) == 2:
            settings[parts[0].lower()] = parts[1].strip().lower()
    if not settings:
        return {"status": "INFO", "detail": "No effective SSH settings were returned by sshd -T"}

    findings: list[str] = []
    risky = False
    root_login = settings.get("permitrootlogin")
    if root_login == "no":
        findings.append("root login disabled")
    elif root_login:
        findings.append(f"PermitRootLogin={root_login}")
        risky = True

    password_auth = settings.get("passwordauthentication")
    if password_auth == "no":
        findings.append("password authentication disabled")
    elif password_auth:
        findings.append(f"PasswordAuthentication={password_auth}")
        risky = True

    max_auth = settings.get("maxauthtries")
    if max_auth and max_auth.isdigit():
        tries = int(max_auth)
        if tries > 6:
            findings.append(f"MaxAuthTries={tries} (high)")
            risky = True
        elif tries > 4:
            findings.append(f"MaxAuthTries={tries}")

    if not findings:
        findings.append("No common risky SSH setting was identified")
    return {"status": "WARN" if risky else "OK", "detail": "; ".join(findings)}


def ssh_security_lines() -> list[str]:
    result = ssh_security_check()
    lines = ["OPENSSH SERVER CONFIGURATION", "============================", "",
             f"Status: {result['status']}", result["detail"], ""]
    if result["status"] == "INFO":
        lines.append("Install OpenSSH server or inspect sshd configuration manually if this host should accept SSH connections.")
    else:
        lines.append("Read-only inspection of effective settings. No SSH configuration was changed.")
    lines.append("This is a small baseline check, not a complete SSH security audit.")
    return lines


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
    manager = service_manager()
    if manager == "systemd":
        lines.extend(run_capture(["systemctl", "is-active", "ssh.service", "sshd.service"]).splitlines())
    elif manager == "openrc":
        for service in ("sshd", "ssh"):
            if (Path("/etc/init.d") / service).exists():
                lines.extend(run_capture(["rc-service", service, "status"]).splitlines())
        if not any(Path("/etc/init.d").joinpath(service).exists() for service in ("sshd", "ssh")):
            lines.append("No ssh / sshd OpenRC init script was found.")
    else:
        lines.append("No supported service manager was detected.")
    manager = service_manager()
    if manager == "systemd":
        lines += ["", "Failed systemd services:"]
        lines.extend(run_capture(["systemctl", "--failed", "--no-pager", "--plain"], timeout=15).splitlines())
    elif manager == "openrc":
        lines += ["", "Crashed OpenRC services:"]
        lines.extend(run_capture(["rc-status", "--crashed"], timeout=15).splitlines())
    else:
        lines += ["", "Service failure summary:", "No supported service manager was detected."]
    ssh_check = ssh_security_check()
    lines += ["", "OpenSSH effective configuration:", f"{ssh_check['status']}: {ssh_check['detail']}"]
    lines += ["", "Note: this is a quick local overview, not a full security audit or vulnerability scan."]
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



def memory_percent() -> float:
    values: dict[str, int] = {}
    for line in read_text("/proc/meminfo", "").splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[1].isdigit():
            values[parts[0].rstrip(":")] = int(parts[1])
    total = values.get("MemTotal", 0)
    available = values.get("MemAvailable", 0)
    if total <= 0:
        return 0.0
    return max(0.0, min(100.0, (total - available) / total * 100.0))


def cpu_counters() -> Optional[tuple[int, int]]:
    """Return total and idle CPU ticks from /proc/stat."""
    first = read_text("/proc/stat", "").splitlines()[:1]
    if not first or not first[0].startswith("cpu "):
        return None
    try:
        values = [int(item) for item in first[0].split()[1:]]
        if len(values) < 4:
            return None
        total = sum(values[:8])
        idle = values[3] + (values[4] if len(values) > 4 else 0)
        return total, idle
    except ValueError:
        return None


def cpu_usage(previous: Optional[tuple[int, int]], current: Optional[tuple[int, int]]) -> Optional[float]:
    if previous is None or current is None:
        return None
    total_delta = current[0] - previous[0]
    idle_delta = current[1] - previous[1]
    if total_delta <= 0:
        return 0.0
    return max(0.0, min(100.0, (1.0 - idle_delta / total_delta) * 100.0))



def swap_info() -> tuple[str, str, float]:
    """Return used/total swap and percent used from /proc/meminfo."""
    values: dict[str, int] = {}
    for line in read_text("/proc/meminfo", "").splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[1].isdigit():
            values[parts[0].rstrip(":")] = int(parts[1]) * 1024
    total = values.get("SwapTotal", 0)
    free = values.get("SwapFree", 0)
    if total <= 0:
        return "0 B", "0 B", 0.0
    used = max(0, total - free)
    percent = used / total * 100.0
    return f"{used / 1024**3:.2f} GiB", f"{total / 1024**3:.2f} GiB", percent


def performance_snapshot_data() -> list[dict[str, str]]:
    """Create cautious, read-only performance observations."""
    rows: list[dict[str, str]] = []
    cores = max(1, os.cpu_count() or 1)
    try:
        load = os.getloadavg()
        load_text = ", ".join(f"{value:.2f}" for value in load)
        per_core = load[0] / cores
        load_status = "WARN" if per_core >= 1.5 else "INFO" if per_core >= 1.0 else "OK"
        rows.append({"name": "Load average", "status": load_status,
                     "detail": f"{load_text} across {cores} logical CPU(s); 1-minute load/core {per_core:.2f}"})
    except (AttributeError, OSError):
        rows.append({"name": "Load average", "status": "INFO", "detail": "Not available on this platform"})

    mem = memory_percent()
    rows.append({"name": "Memory pressure", "status": "WARN" if mem >= 92 else "INFO" if mem >= 82 else "OK",
                 "detail": f"{mem:.1f}% used"})

    swap_used, swap_total, swap_pct = swap_info()
    rows.append({"name": "Swap", "status": "WARN" if swap_pct >= 95 else "INFO" if swap_pct >= 80 else "OK",
                 "detail": f"{swap_used} used / {swap_total} total ({swap_pct:.1f}% used)"})

    disk = shutil.disk_usage("/")
    disk_pct = (disk.used / disk.total * 100.0) if disk.total else 0.0
    rows.append({"name": "Root disk space", "status": "WARN" if disk_pct >= 95 else "INFO" if disk_pct >= 85 else "OK",
                 "detail": f"{disk_pct:.1f}% used; {disk.free / 1024**3:.1f} GiB free"})

    temp = temperature_text()
    match = re.search(r"(\d+(?:\.\d+)?)\s*°?C", temp)
    if match:
        value = float(match.group(1))
        rows.append({"name": "Temperature", "status": "WARN" if value >= 90 else "INFO" if value >= 80 else "OK",
                     "detail": f"{value:.0f} °C (highest readable sensor)"})
    else:
        rows.append({"name": "Temperature", "status": "INFO", "detail": temp})

    rows.append({"name": "CPU count", "status": "OK", "detail": f"{cores} logical CPU(s) detected"})
    return rows


def performance_lines() -> list[str]:
    observations = performance_snapshot_data()
    lines = ["PERFORMANCE SNAPSHOT", "=" * 20, "", "Status  Metric                  Observation", "------  ----------------------  ----------------------------------------"]
    for item in observations:
        lines.append(f"{item['status']:<6}  {item['name']:<22}  {item['detail']}")
    warnings = [item for item in observations if item["status"] == "WARN"]
    notes = [item for item in observations if item["status"] == "INFO"]
    lines += ["", f"Checks needing attention: {len(warnings)}", f"Informational / unavailable checks: {len(notes)}", ""]
    if warnings:
        lines.append("Suggested next steps:")
        for item in warnings:
            if item["name"] == "Memory pressure":
                lines.append("- Inspect the process list sorted by memory; close only applications you recognize.")
            elif item["name"] == "Swap":
                lines.append("- Check memory-heavy processes and whether the system is actively swapping.")
            elif item["name"] == "Root disk space":
                lines.append("- Review large files and package caches manually before removing anything.")
            elif item["name"] == "Temperature":
                lines.append("- Check cooling, airflow and CPU load; temperature readings depend on available sensors.")
            elif item["name"] == "Load average":
                lines.append("- Inspect CPU-heavy processes and check whether the workload is expected.")
    else:
        lines.append("No high-priority performance warning was detected by these basic checks.")
    lines += ["", "This is a lightweight heuristic snapshot, not a benchmark or diagnosis. No settings were changed."]
    return lines


def battery_detail_lines() -> list[str]:
    """Read extended battery properties from sysfs without changing power settings."""
    batteries = []
    for path in sorted(Path("/sys/class/power_supply").glob("*")):
        try:
            kind = (path / "type").read_text(encoding="ascii").strip().lower()
        except OSError:
            continue
        if kind != "battery":
            continue
        batteries.append(path)
    if not batteries:
        return ["No battery was detected.", "Desktop systems normally do not expose battery telemetry."]

    lines: list[str] = []
    labels = {
        "manufacturer": "Manufacturer", "model_name": "Model", "technology": "Technology",
        "status": "Status", "capacity": "Charge", "cycle_count": "Cycle count",
        "voltage_now": "Voltage", "current_now": "Current", "power_now": "Power",
        "energy_now": "Energy now", "energy_full": "Full energy", "energy_full_design": "Design energy",
        "charge_now": "Charge now", "charge_full": "Full charge", "charge_full_design": "Design charge",
        "temp": "Temperature",
    }
    for index, battery in enumerate(batteries, start=1):
        if index > 1:
            lines.append("")
        lines += [f"BATTERY {battery.name}", "-" * (8 + len(battery.name))]
        for filename, label in labels.items():
            value = read_text(str(battery / filename), "").strip()
            if not value:
                continue
            if filename in {"voltage_now", "current_now", "power_now", "energy_now", "energy_full", "energy_full_design", "charge_now", "charge_full", "charge_full_design", "temp"}:
                try:
                    number = int(value)
                    if filename.startswith("voltage"):
                        value = f"{number / 1_000_000:.2f} V"
                    elif filename.startswith("current"):
                        value = f"{number / 1_000_000:.2f} A"
                    elif filename.startswith("power"):
                        value = f"{number / 1_000_000:.2f} W"
                    elif filename.startswith("energy"):
                        value = f"{number / 1_000_000:.2f} Wh"
                    elif filename.startswith("charge"):
                        value = f"{number / 1_000_000:.2f} Ah"
                    elif filename == "temp":
                        value = f"{number / 10:.1f} °C"
                except ValueError:
                    pass
            lines.append(f"{label:<18} {value}")
        try:
            full_path = battery / "energy_full"
            design_path = battery / "energy_full_design"
            if full_path.exists() and design_path.exists():
                full = int(full_path.read_text().strip())
                design = int(design_path.read_text().strip())
                if design > 0:
                    lines.append(f"Estimated capacity  {min(100.0, full / design * 100.0):.1f}% of design capacity")
        except (OSError, ValueError):
            pass
    lines += ["", "Values depend on kernel and hardware support; missing fields are omitted."]
    return lines


def installed_packages_command(manager: str) -> Optional[list[str]]:
    """Return a read-only installed-package inventory command."""
    commands = {
        "apt": ["dpkg-query", "-W", "-f=${binary:Package}\\t${Version}\\n"],
        "pacman": ["pacman", "-Q"],
        "dnf": ["rpm", "-qa", "--qf", "%{NAME}\\t%{VERSION}-%{RELEASE}\\n"],
        "zypper": ["rpm", "-qa", "--qf", "%{NAME}\\t%{VERSION}-%{RELEASE}\\n"],
        "apk": ["apk", "info", "-v"],
    }
    command = commands.get(manager)
    if not command or not have(command[0]):
        return None
    return command


def installed_packages_lines(query: str = "", limit: int = 250) -> list[str]:
    manager, _ = package_manager()
    if not manager:
        return ["No supported package manager was detected."]
    if manager == "emerge":
        return gentoo_installed_packages_lines(query=query, limit=limit)
    command = installed_packages_command(manager)
    if command is None:
        return [f"Installed package listing is unavailable for {manager} on this system."]
    output = run_capture(command, timeout=45)
    if output.startswith("Required command not found:") or output.startswith("Command timed out"):
        return [output]
    needle = query.casefold().strip()
    entries = [line.rstrip() for line in output.splitlines() if line.strip() and not line.startswith("[Exit code:")]
    if needle:
        entries = [line for line in entries if needle in line.casefold()]
    count = len(entries)
    cap = max(1, min(limit, 2000))
    shown = entries[:cap]
    title = f"Installed packages ({manager}) — {count} match(es)"
    if needle:
        title += f" for {query!r}"
    return [title, "=" * min(len(title), 72), "", *shown,
            "", f"Showing {len(shown)} of {count} matching package(s).", "Inventory is read-only; no packages were changed."]


def gentoo_installed_packages_lines(
    query: str = "", limit: int = 250, database: Path = Path("/var/db/pkg")
) -> list[str]:
    """Read Gentoo's installed package database without optional tools."""
    needle = query.casefold().strip()
    try:
        if not database.is_dir():
            return [
                "Gentoo Portage VDB was not found at /var/db/pkg.",
                "This view requires Gentoo Linux with Portage installed.",
            ]
        entries: list[str] = []
        for category in sorted(database.iterdir(), key=lambda item: item.name.casefold()):
            if not category.is_dir() or category.name.startswith("."):
                continue
            for package in sorted(category.iterdir(), key=lambda item: item.name.casefold()):
                if package.is_dir():
                    entry = f"{category.name}/{package.name}"
                    if not needle or needle in entry.casefold():
                        entries.append(entry)
    except OSError as exc:
        return [f"Could not read the Portage VDB: {exc}"]

    cap = max(1, min(limit, 2000))
    shown = entries[:cap]
    title = f"Installed packages (Portage) — {len(entries)} match(es)"
    if needle:
        title += f" for {query!r}"
    return [
        title, "=" * min(len(title), 72), "", *shown, "",
        f"Showing {len(shown)} of {len(entries)} matching package(s).",
        "Inventory is read-only; Portage's VDB was not modified.",
    ]


def all_service_units_lines() -> list[str]:
    manager = service_manager()
    if manager == "systemd":
        return ["ALL SERVICE UNITS", "=================", *run_capture(
            ["systemctl", "list-unit-files", "--type=service", "--no-pager"], timeout=25
        ).splitlines()]
    if manager == "openrc":
        return ["OPENRC SERVICES AND RUNLEVELS", "=============================", *run_capture(
            ["rc-update", "show", "-v"], timeout=25
        ).splitlines()]
    return ["No supported service manager was detected."]


def timer_lines() -> list[str]:
    manager = service_manager()
    if manager == "openrc":
        return [
            "OpenRC does not provide systemd timer units.",
            "Scheduled jobs are commonly managed by cron or another scheduler.",
        ]
    if manager != "systemd":
        return ["systemd is not available on this system."]
    return ["SYSTEMD TIMERS", "==============", *run_capture(
        ["systemctl", "list-timers", "--all", "--no-pager", "--plain"], timeout=25
    ).splitlines()]

def temperature_text() -> str:
    """Read a plausible CPU/system temperature from Linux thermal sysfs when exposed."""
    candidates: list[float] = []
    thermal = list(Path("/sys/class/thermal").glob("thermal_zone*/temp"))
    hwmon = list(Path("/sys/class/hwmon").glob("hwmon*/temp*_input"))
    for path in thermal + hwmon:
        try:
            value = float(path.read_text(encoding="ascii").strip())
            celsius = value / 1000.0 if value > 1000 else value
            if 0 < celsius < 120:
                candidates.append(celsius)
        except (OSError, ValueError):
            continue
    return f"{max(candidates):.0f} °C" if candidates else "Not exposed by hardware/driver"


def battery_text() -> str:
    for path in Path("/sys/class/power_supply").glob("*"):
        try:
            kind = (path / "type").read_text(encoding="ascii").strip()
            if kind.lower() != "battery":
                continue
            capacity = (path / "capacity").read_text(encoding="ascii").strip()
            status_path = path / "status"
            status = status_path.read_text(encoding="ascii").strip() if status_path.exists() else "Unknown"
            if capacity.isdigit():
                return f"{capacity}% ({status})"
        except OSError:
            continue
    return "No battery detected"


def firewall_health() -> tuple[str, str]:
    """Return a conservative local firewall status without changing rules."""
    observations: list[str] = []
    active: list[str] = []
    if have("ufw"):
        output = run_capture(["ufw", "status"], timeout=8)
        if "Status: active" in output:
            active.append("UFW is active")
        elif "Status: inactive" in output:
            observations.append("UFW is inactive")
    if have("firewall-cmd"):
        output = run_capture(["firewall-cmd", "--state"], timeout=8).strip()
        if output == "running":
            active.append("firewalld is running")
        elif output and "not running" in output.lower():
            observations.append("firewalld is not running")
    if have("nft"):
        output = run_capture(["nft", "list", "ruleset"], timeout=8)
        if re.search(r"\btype\s+filter\s+hook\s+(?:input|forward)\b", output):
            active.append("nftables input/forward filter hooks are configured")
    if active:
        return "OK", "; ".join(active)
    if observations:
        return "WARN", "; ".join(observations) + "; no active firewall was confirmed"
    return "INFO", "Firewall state could not be confirmed with available tools"


def health_snapshot_data() -> list[dict[str, str]]:
    """Create a quick local health snapshot; this is not a security audit."""
    checks: list[dict[str, str]] = []

    disk = shutil.disk_usage("/")
    disk_pct = (disk.used / disk.total * 100.0) if disk.total else 0.0
    disk_status = "WARN" if disk_pct >= 90 else "INFO" if disk_pct >= 80 else "OK"
    checks.append({"name": "Root filesystem", "status": disk_status,
                   "detail": f"{disk_pct:.1f}% used; {disk.free / 1024**3:.1f} GiB free"})

    mem_pct = memory_percent()
    mem_status = "WARN" if mem_pct >= 90 else "INFO" if mem_pct >= 80 else "OK"
    checks.append({"name": "Memory", "status": mem_status, "detail": f"{mem_pct:.1f}% used"})

    temp = temperature_text()
    temp_match = re.search(r"(\d+(?:\.\d+)?)\s*°?C", temp)
    if temp_match:
        celsius = float(temp_match.group(1))
        temp_status = "WARN" if celsius >= 90 else "INFO" if celsius >= 80 else "OK"
        temp_detail = f"{celsius:.0f} °C (highest readable sensor)"
    else:
        temp_status, temp_detail = "INFO", temp
    checks.append({"name": "Temperature", "status": temp_status, "detail": temp_detail})

    battery = battery_text()
    battery_match = re.match(r"(\d+)%", battery)
    if battery_match:
        charge = int(battery_match.group(1))
        battery_status = "WARN" if charge <= 10 else "INFO" if charge <= 20 else "OK"
    else:
        battery_status = "INFO"
    checks.append({"name": "Battery", "status": battery_status, "detail": battery})

    manager = service_manager()
    if manager == "systemd":
        failed = run_capture(["systemctl", "--failed", "--no-legend", "--plain"], timeout=15)
        if any(marker in failed for marker in ("System has not been booted", "Failed to connect to bus", "not been booted with systemd")):
            checks.append({"name": "Service manager", "status": "INFO", "detail": "systemd is installed but its manager is not reachable"})
        else:
            failed_rows = [] if failed == "(No output)" or not failed else [line for line in failed.splitlines() if line.strip() and not line.startswith("Required command") and not line.startswith("[Exit code:")]
            count = len(failed_rows)
            checks.append({"name": "Failed systemd units", "status": "WARN" if count else "OK",
                           "detail": f"{count} failed unit(s)"})
    elif manager == "openrc":
        crashed = run_capture(["rc-status", "--crashed"], timeout=15)
        failed_rows = [line for line in crashed.splitlines() if re.search(r"\[\s*crashed\s*\]", line, re.IGNORECASE)]
        count = len(failed_rows)
        checks.append({"name": "Crashed OpenRC services", "status": "WARN" if count else "OK",
                       "detail": f"{count} crashed service line(s)"})
    else:
        checks.append({"name": "Service manager", "status": "INFO", "detail": "systemd and OpenRC were not detected"})

    ssh_check = ssh_security_check()
    checks.append({"name": "SSH server baseline", "status": ssh_check["status"], "detail": ssh_check["detail"]})

    firewall_status, firewall_detail = firewall_health()
    checks.append({"name": "Firewall", "status": firewall_status, "detail": firewall_detail})
    return checks


def health_report_lines() -> list[str]:
    checks = health_snapshot_data()
    lines = ["SYSTEM HEALTH SNAPSHOT", "=" * 22, "", "Status  Check                  Details", "------  ---------------------  --------------------------------"]
    for item in checks:
        lines.append(f"{item['status']:<6}  {item['name']:<21}  {item['detail']}")
    lines += ["", "This is a quick local health overview, not a complete security audit.",
              "INFO means a metric is unavailable or is informational; inspect WARN items manually."]
    return lines


def parse_listener_rows(output: str, limit: int = 250) -> list[dict[str, str]]:
    """Parse `ss -H -lntup` output into bounded, display-safe listener records.

    The `scope` field describes only the local bind address. A wildcard bind
    does not prove that a socket is reachable from the public Internet.
    """
    rows: list[dict[str, str]] = []
    cap = max(1, min(limit, 1000))
    for raw_line in output.splitlines():
        fields = raw_line.split(None, 6)
        if len(fields) < 5:
            continue
        protocol, state, _recv_q, _send_q, local = fields[:5]
        if protocol.lower() not in {"tcp", "tcp4", "tcp6", "udp", "udp4", "udp6"}:
            continue
        if ":" not in local:
            continue
        address, port = local.rsplit(":", 1)
        address = address.strip()
        normalized = address[1:-1] if address.startswith("[") and address.endswith("]") else address
        normalized = normalized.split("%", 1)[0].lower()
        if normalized in {"", "*", "0.0.0.0", "::", "0:0:0:0:0:0:0:0"}:
            scope = "WILDCARD"
        elif normalized == "::1" or normalized.startswith("127."):
            scope = "LOOPBACK"
        else:
            scope = "INTERFACE"
        rows.append({
            "protocol": protocol.upper(),
            "state": state.upper(),
            "address": address,
            "port": port,
            "scope": scope,
            "process": fields[6] if len(fields) > 6 else "process details unavailable",
        })
        if len(rows) >= cap:
            break
    return rows


def _normalize_tls_host(host: str) -> tuple[Optional[str], Optional[str]]:
    """Return a safe ASCII hostname/IP for TLS and an error, if invalid."""
    value = host.strip()
    if value.startswith("[") and value.endswith("]"):
        value = value[1:-1]
    if not value or len(value) > 253 or any(ch in value for ch in "\r\n\x00"):
        return None, "Enter one valid hostname or IP address."
    try:
        address = ipaddress.ip_address(value)
        if getattr(address, "scope_id", None):
            return None, "Scoped IPv6 addresses are not supported for certificate checks."
        return str(address), None
    except ValueError:
        pass

    try:
        ascii_host = value.rstrip(".").encode("idna").decode("ascii").lower()
    except UnicodeError:
        return None, "Hostname could not be converted to IDNA ASCII."
    if not ascii_host or len(ascii_host) > 253:
        return None, "Enter a valid DNS hostname."
    labels = ascii_host.split(".")
    label_pattern = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
    if any(not label_pattern.fullmatch(label) for label in labels):
        return None, "Enter a valid DNS hostname (letters, digits and hyphens)."
    return ascii_host, None


def _certificate_name(entries: object) -> str:
    """Extract a certificate common name from ssl.getpeercert() tuples."""
    if not isinstance(entries, (tuple, list)):
        return "Unavailable"
    for rdn in entries:
        if not isinstance(rdn, (tuple, list)):
            continue
        for pair in rdn:
            if isinstance(pair, (tuple, list)) and len(pair) == 2 and pair[0] == "commonName":
                return str(pair[1])
    return "Unavailable"


def tls_check_lines(host: str, port: int = 443, timeout: float = 6.0) -> list[str]:
    """Check one user-specified TLS endpoint with system CA and hostname verification."""
    normalized_host, error = _normalize_tls_host(host)
    if error or normalized_host is None:
        return ["TLS CERTIFICATE CHECK", "=====================", "", f"Invalid target: {error or 'unknown error'}"]
    if isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535:
        return ["TLS CERTIFICATE CHECK", "=====================", "", "Invalid port. Choose a TCP port from 1 to 65535."]
    if not isinstance(timeout, (int, float)) or not 1 <= timeout <= 20:
        return ["TLS CERTIFICATE CHECK", "=====================", "", "Timeout must be between 1 and 20 seconds."]

    lines = [
        "TLS CERTIFICATE CHECK",
        "=====================",
        "",
        f"Target: {normalized_host}:{port}",
        "Mode: one TCP/TLS connection; no port scan or configuration changes",
        "Certificate verification: system trust store + hostname verification",
        "",
    ]
    try:
        context = ssl.create_default_context()
        with socket.create_connection((normalized_host, port), timeout=float(timeout)) as raw_socket:
            with context.wrap_socket(raw_socket, server_hostname=normalized_host) as tls_socket:
                certificate = tls_socket.getpeercert()
                cipher = tls_socket.cipher()
                peer = tls_socket.getpeername()
                version = tls_socket.version() or "Unavailable"

        subject = _certificate_name(certificate.get("subject", ()))
        issuer = _certificate_name(certificate.get("issuer", ()))
        sans = [value for kind, value in certificate.get("subjectAltName", ()) if kind in {"DNS", "IP Address"}]
        not_after = certificate.get("notAfter")
        if not_after:
            expiry_epoch = ssl.cert_time_to_seconds(not_after)
            expiry = dt.datetime.fromtimestamp(expiry_epoch, tz=dt.timezone.utc)
            days_left = int((expiry - dt.datetime.now(dt.timezone.utc)).total_seconds() // 86400)
            expiry_text = expiry.strftime("%Y-%m-%d %H:%M UTC")
            if days_left < 0:
                cert_status = "WARN"
                expiry_detail = f"EXPIRED ({abs(days_left)} days ago)"
            elif days_left <= 30:
                cert_status = "WARN"
                expiry_detail = f"expires in {days_left} days"
            else:
                cert_status = "OK"
                expiry_detail = f"valid for {days_left} more days"
        else:
            cert_status = "INFO"
            expiry_text = "Unavailable"
            expiry_detail = "expiration date unavailable"

        lines += [
            f"Status: {cert_status} — TLS handshake and certificate validation succeeded",
            f"Peer address: {peer[0]}:{peer[1]}",
            f"TLS protocol: {version}",
            f"Cipher: {cipher[0] if cipher else 'Unavailable'}",
            f"Certificate subject: {subject}",
            f"Certificate issuer: {issuer}",
            f"Subject alternative names: {', '.join(sans[:12]) if sans else 'Not exposed'}",
            f"Expires: {expiry_text} ({expiry_detail})",
            "",
            "A successful result means the certificate chain and requested hostname passed this system's TLS validation.",
            "This checks only the specified endpoint and does not assess the entire host or application.",
        ]
        return lines
    except ssl.SSLCertVerificationError as exc:
        lines += ["Status: FAIL — certificate verification failed", f"Reason: {exc.verify_message or str(exc)}"]
    except socket.gaierror as exc:
        lines += ["Status: FAIL — DNS resolution failed", f"Reason: {exc}"]
    except (socket.timeout, TimeoutError):
        lines += ["Status: FAIL — connection timed out", f"Timeout: {timeout:g} seconds"]
    except ssl.SSLError as exc:
        lines += ["Status: FAIL — TLS negotiation failed", f"Reason: {exc}"]
    except OSError as exc:
        lines += ["Status: FAIL — connection failed", f"Reason: {exc}"]
    except (KeyError, TypeError, ValueError) as exc:
        lines += ["Status: INFO — connection completed but certificate details could not be parsed", f"Reason: {exc}"]
    return lines


def port_audit_lines() -> list[str]:
    """Summarize local TCP/UDP listener bind scopes without probing the network."""
    lines = [
        "LISTENING PORT AUDIT",
        "====================",
        "",
        "This reads local TCP/UDP sockets only; it does not scan remote hosts.",
    ]
    if not have("ss"):
        return [*lines, "", "The `ss` command is unavailable. Install iproute2 to inspect listening sockets."]
    output = run_capture(["ss", "-H", "-lntup"], timeout=12)
    if output.startswith(("Required command not found:", "Command timed out", "Could not run command:")):
        return [*lines, "", output]
    rows = parse_listener_rows(output)
    if not rows:
        if "[Exit code:" in output:
            return [*lines, "", "Could not read listening sockets. Try `ss -lntup` manually.", output]
        return [*lines, "", "No TCP/UDP listening sockets were reported."]

    wildcard = sum(row["scope"] == "WILDCARD" for row in rows)
    loopback = sum(row["scope"] == "LOOPBACK" for row in rows)
    interface = sum(row["scope"] == "INTERFACE" for row in rows)
    lines += [
        "",
        f"Listeners: {len(rows)} total | {wildcard} wildcard | {interface} interface-bound | {loopback} loopback",
        "",
        f"{'PROTO':<6} {'STATE':<9} {'LOCAL ENDPOINT':<34} {'BIND SCOPE':<11} PROCESS",
        "------ --------- ---------------------------------- ----------- -------",
    ]
    for row in rows:
        endpoint = f"{row['address']}:{row['port']}"
        process = row["process"]
        lines.append(
            f"{row['protocol']:<6} {row['state']:<9} {endpoint[:34]:<34} "
            f"{row['scope']:<11} {process[:72]}"
        )
    lines += [
        "",
        "WILDCARD means bound to all local interfaces, not automatically Internet-accessible.",
        "Actual reachability depends on host firewall, router/NAT, network namespace and upstream policy.",
        "Some process names/PIDs may be hidden when the current user lacks permission.",
        "No sockets, firewall rules or network settings were changed.",
    ]
    return lines


def network_diagnostics_lines() -> list[str]:
    lines = ["NETWORK DIAGNOSTICS", "=" * 19, "", "INTERFACES"]
    if have("ip"):
        lines.extend(run_capture(["ip", "-brief", "address"], timeout=10).splitlines())
        lines += ["", "DEFAULT ROUTE"]
        routes = run_capture(["ip", "route", "show", "default"], timeout=10)
        lines.extend(routes.splitlines())
    else:
        lines.append("iproute2 (`ip`) is not installed.")
    lines += ["", "DNS RESOLVERS"]
    resolvers = []
    for line in read_text("/etc/resolv.conf", "").splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[0] == "nameserver":
            resolvers.append(parts[1])
    lines.extend(resolvers or ["No nameserver entries found in /etc/resolv.conf."])
    if have("nmcli"):
        lines += ["", "NETWORKMANAGER"]
        lines.extend(run_capture(["nmcli", "-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "device"], timeout=10).splitlines())
    lines += ["", "No network settings were changed."]
    return lines


def network_totals() -> tuple[int, int]:
    received = sent = 0
    for line in read_text("/proc/net/dev", "").splitlines()[2:]:
        if ":" not in line:
            continue
        interface, data = line.split(":", 1)
        if interface.strip() == "lo":
            continue
        fields = data.split()
        if len(fields) >= 9:
            try:
                received += int(fields[0])
                sent += int(fields[8])
            except ValueError:
                pass
    return received, sent


def format_rate(value: float) -> str:
    units = ("B/s", "KiB/s", "MiB/s", "GiB/s")
    amount = max(0.0, value)
    unit = units[0]
    for unit in units:
        if amount < 1024 or unit == units[-1]:
            break
        amount /= 1024
    return f"{amount:.1f} {unit}"


def draw_meter(stdscr, y: int, label: str, percent: Optional[float], width: int) -> None:
    if percent is None:
        safe_addstr(stdscr, y, 3, f"{label:<10} unavailable")
        return
    value = max(0.0, min(100.0, percent))
    bar_width = max(5, min(36, width - 25))
    filled = int(round(bar_width * value / 100.0))
    bar = "[" + "#" * filled + "-" * (bar_width - filled) + "]"
    safe_addstr(stdscr, y, 3, f"{label:<10} {bar} {value:5.1f}%")


def live_monitor(stdscr) -> None:
    """Refresh CPU, memory, network, temperature and battery once per second."""
    previous_cpu = cpu_counters()
    previous_net = network_totals()
    previous_time = time.monotonic()
    try:
        stdscr.timeout(1000)
        while True:
            current_cpu = cpu_counters()
            current_net = network_totals()
            now = time.monotonic()
            elapsed = max(0.001, now - previous_time)
            cpu = cpu_usage(previous_cpu, current_cpu)
            rx_rate = max(0, current_net[0] - previous_net[0]) / elapsed
            tx_rate = max(0, current_net[1] - previous_net[1]) / elapsed
            previous_cpu, previous_net, previous_time = current_cpu, current_net, now

            draw_header(stdscr, "Live system monitor")
            height, width = stdscr.getmaxyx()
            if height < 13 or width < 48:
                safe_addstr(stdscr, 3, 3, "Terminal is too small. Resize to at least 48x13.")
            else:
                load = read_text("/proc/loadavg", "Unavailable").split()
                load_text = ", ".join(load[:3]) if len(load) >= 3 else "Unavailable"
                draw_meter(stdscr, 3, "CPU", cpu, width)
                draw_meter(stdscr, 5, "Memory", memory_percent(), width)
                safe_addstr(stdscr, 7, 3, f"Load average     {load_text}")
                safe_addstr(stdscr, 8, 3, f"Network RX       {format_rate(rx_rate)}")
                safe_addstr(stdscr, 9, 3, f"Network TX       {format_rate(tx_rate)}")
                safe_addstr(stdscr, 10, 3, f"Temperature      {temperature_text()}")
                safe_addstr(stdscr, 11, 3, f"Battery          {battery_text()}")
                safe_addstr(stdscr, 12, 3, f"Uptime           {uptime_text()}")
                safe_addstr(stdscr, 14, 3, f"Updated          {dt.datetime.now().astimezone().strftime('%Y-%m-%d %H:%M:%S %Z')}")
            safe_addstr(stdscr, height - 2, 2, "Q / Esc: back  |  Updates every second", curses.A_DIM)
            stdscr.refresh()
            key = stdscr.getch()
            if key in (ord("q"), ord("Q"), 27):
                return
    finally:
        stdscr.timeout(-1)


def package_update_check_command(manager: str) -> Optional[list[str]]:
    commands = {
        "apt": ["apt", "list", "--upgradable"],
        "pacman": ["checkupdates"],
        "dnf": ["dnf", "check-update"],
        "zypper": ["zypper", "list-updates"],
        "apk": ["apk", "version", "-l", "<"],
        # Preview only: does not sync repositories or merge any package.
        "emerge": ["emerge", "--pretend", "--update", "--deep", "--newuse", "@world"],
    }
    if manager == "pacman" and not have("checkupdates"):
        return None
    return commands.get(manager)


def package_upgrade_command(manager: str) -> Optional[list[str]]:
    commands = {
        "apt": ["apt-get", "upgrade"],
        "pacman": ["pacman", "-Syu"],
        "dnf": ["dnf", "upgrade"],
        "zypper": ["zypper", "update"],
        "apk": ["apk", "upgrade"],
        "emerge": ["emerge", "--ask", "--update", "--deep", "--newuse", "@world"],
    }
    return commands.get(manager)


def update_check_lines() -> list[str]:
    manager, _ = package_manager()
    if not manager:
        return ["No supported package manager was detected."]
    command = package_update_check_command(manager)
    if command is None:
        return [
            "Read-only update check is not available because checkupdates was not found.",
            "On Arch Linux, install pacman-contrib to provide checkupdates.",
            "No package database was changed and no upgrade was started.",
        ]
    output = run_capture(command, timeout=180 if manager == "emerge" else 40)
    lines = [f"Package manager: {manager}", f"Command: {' '.join(command)}", "", *output.splitlines(), ""]
    if manager == "emerge":
        lines += [
            "Read-only Portage preview: no packages were merged and repositories were not synced.",
            "Sync the Portage repository tree separately when fresh ebuild metadata is needed.",
        ]
    else:
        lines.append("This check does not install or upgrade packages.")
    return lines


def package_sync_command(manager: str) -> Optional[list[str]]:
    """Return an explicit repository sync command where supported."""
    if manager == "emerge":
        # emaint is Portage's dedicated repository-maintenance interface.
        return ["emaint", "sync", "--auto"]
    return None


def redact_sensitive_text(value: str) -> str:
    """Redact common personal identifiers before a support bundle is shared."""
    result = value
    home = str(Path.home())
    hostname = socket.gethostname()
    username = os.environ.get("USER") or os.environ.get("LOGNAME") or ""
    if home and home != "/":
        result = result.replace(home, "<HOME>")
    if hostname:
        result = re.sub(re.escape(hostname), "<HOSTNAME>", result, flags=re.IGNORECASE)
    if username and len(username) >= 2:
        result = re.sub(rf"(?<![A-Za-z0-9_.-]){re.escape(username)}(?![A-Za-z0-9_.-])", "<USER>", result)
    result = re.sub(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", "<IP_ADDRESS>", result)
    result = re.sub(r"\b(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}\b", "<MAC_ADDRESS>", result)
    result = re.sub(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b", "<EMAIL>", result)
    return result


def redact_report_value(value: object) -> object:
    """Recursively redact strings in a JSON-compatible report structure."""
    if isinstance(value, str):
        return redact_sensitive_text(value)
    if isinstance(value, list):
        return [redact_report_value(item) for item in value]
    if isinstance(value, dict):
        return {str(key): redact_report_value(item) for key, item in value.items()}
    return value


def export_support_bundle(destination: Optional[Path] = None) -> Path:
    """Create a local, privacy-redacted support ZIP; no personal files or journals are collected."""
    if destination is None:
        report_dir = Path.home() / ".local" / "share" / "termicore" / "reports"
        stamp = dt.datetime.now().astimezone().strftime("%Y%m%d-%H%M%S")
        destination = report_dir / f"termicore-support-{stamp}.zip"
    destination = destination.expanduser()
    destination.parent.mkdir(parents=True, exist_ok=True)

    data = redact_report_value(report_data())
    overview = "\n".join(redact_sensitive_text(line) for line in dashboard_lines())
    health = "\n".join(redact_sensitive_text(line) for line in health_report_lines())
    diagnostics = "\n".join(redact_sensitive_text(line) for line in doctor_lines())
    network = "\n".join(redact_sensitive_text(line) for line in network_diagnostics_lines())
    ports = "\n".join(redact_sensitive_text(line) for line in port_audit_lines())
    readme = (
        f"TermiCore {VERSION} support bundle\n"
        "Generated locally. No files were uploaded.\n\n"
        "Common hostname, username, home-directory, IPv4, MAC-address and email patterns were redacted.\n"
        "This bundle intentionally excludes journal logs, shell history, environment variables, browser data,\n"
        "documents, credentials, private keys and personal files. Review every file before sharing.\n"
        "Redaction is best-effort and cannot guarantee removal of every identifier.\n"
    )
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("README.txt", readme)
        archive.writestr("system-report.json", json.dumps(data, indent=2, ensure_ascii=False) + "\n")
        archive.writestr("system-overview.txt", overview + "\n")
        archive.writestr("health.txt", health + "\n")
        archive.writestr("diagnostics.txt", diagnostics + "\n")
        archive.writestr("network-summary.txt", network + "\n")
        archive.writestr("listening-ports.txt", ports + "\n")
    try:
        destination.chmod(0o600)
    except OSError:
        pass
    return destination


def report_data() -> dict[str, object]:
    release = os_release()
    manager, executable = package_manager()
    used_mem, total_mem = memory_info()
    return {
        "application": APP_NAME,
        "application_version": VERSION,
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "system": {
            "hostname": socket.gethostname(),
            "distribution": release.get("PRETTY_NAME", platform.system()),
            "kernel": platform.release(),
            "architecture": platform.machine(),
            "cpu": cpu_model(),
            "logical_cpus": os.cpu_count(),
            "memory_used": used_mem,
            "memory_total": total_mem,
            "memory_percent": round(memory_percent(), 1),
            "root_filesystem": disk_summary("/"),
            "uptime": uptime_text(),
            "load_average": read_text("/proc/loadavg", "Unavailable").split()[:3],
            "temperature": temperature_text(),
            "battery": battery_text(),
            "package_manager": manager,
            "package_manager_executable": executable,
            "python": platform.python_version(),
        },
        "health_checks": health_snapshot_data(),
        "performance_checks": performance_snapshot_data(),
        "notes": [
            "This report is saved locally and is not uploaded by TermiCore.",
            "Review the hostname and system details before sharing the file publicly.",
            "Health checks are a quick local overview, not a security audit.",
        ],
    }


def export_report() -> Path:
    report_dir = Path.home() / ".local" / "share" / "termicore" / "reports"
    report_dir.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now().astimezone().strftime("%Y%m%d-%H%M%S")
    destination = report_dir / f"termicore-report-{stamp}.json"
    destination.write_text(json.dumps(report_data(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return destination



def export_html_report(destination: Optional[Path] = None) -> Path:
    """Write a self-contained HTML report; no remote assets or data uploads."""
    if destination is None:
        report_dir = Path.home() / ".local" / "share" / "termicore" / "reports"
        stamp = dt.datetime.now().astimezone().strftime("%Y%m%d-%H%M%S")
        destination = report_dir / f"termicore-report-{stamp}.html"
    destination = destination.expanduser()
    destination.parent.mkdir(parents=True, exist_ok=True)
    data = report_data()
    system = data.get("system", {})
    health = data.get("health_checks", [])
    performance = data.get("performance_checks", [])

    def esc(value: object) -> str:
        return html.escape(str(value), quote=True)

    system_rows = "".join(
        f"<tr><th>{esc(key.replace('_', ' ').title())}</th><td>{esc(value)}</td></tr>"
        for key, value in system.items()
    )
    health_rows = "".join(
        f"<tr><td>{esc(item.get('name', ''))}</td><td class=\"status {esc(item.get('status', 'INFO').lower())}\">{esc(item.get('status', 'INFO'))}</td><td>{esc(item.get('detail', ''))}</td></tr>"
        for item in health
    )
    performance_rows = "".join(
        f"<tr><td>{esc(item.get('name', ''))}</td><td class=\"status {esc(item.get('status', 'INFO').lower())}\">{esc(item.get('status', 'INFO'))}</td><td>{esc(item.get('detail', ''))}</td></tr>"
        for item in performance
    )
    generated = esc(data.get("generated_at", ""))
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>TermiCore {esc(VERSION)} — System report</title>
<style>
:root{{color-scheme:dark;--bg:#0b0d10;--panel:#14181e;--line:#28313c;--text:#e8edf2;--muted:#9aa7b5;--accent:#53c5d5;--ok:#55c58b;--warn:#f0b35a;--info:#88a6c7}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--text);font:15px/1.55 system-ui,-apple-system,sans-serif}}
main{{max-width:1050px;margin:40px auto;padding:0 20px}}header{{border-bottom:1px solid var(--line);padding-bottom:22px;margin-bottom:26px}}
h1{{font-size:30px;margin:0 0 5px}}h2{{font-size:19px;margin:0 0 14px}}.muted{{color:var(--muted)}}
section{{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:20px;margin:18px 0;overflow-x:auto}}
table{{width:100%;border-collapse:collapse;text-align:left}}td,th{{padding:10px 12px;border-bottom:1px solid var(--line);vertical-align:top}}th{{width:28%;color:var(--muted);font-weight:600}}tr:last-child td,tr:last-child th{{border-bottom:0}}
.status{{font-weight:700}}.ok{{color:var(--ok)}}.warn{{color:var(--warn)}}.info{{color:var(--info)}}footer{{margin:26px 0;color:var(--muted);font-size:13px}}
@media(max-width:650px){{main{{margin:20px auto;padding:0 12px}}section{{padding:14px}}td,th{{padding:8px}}}}
</style></head><body><main>
<header><h1>TermiCore <span class="muted">v{esc(VERSION)}</span></h1><div class="muted">Local Linux system report · Generated {generated}</div></header>
<section><h2>System overview</h2><table>{system_rows}</table></section>
<section><h2>System health</h2><table><thead><tr><th>Check</th><th>Status</th><th>Details</th></tr></thead><tbody>{health_rows}</tbody></table></section>
<section><h2>Performance snapshot</h2><table><thead><tr><th>Metric</th><th>Status</th><th>Observation</th></tr></thead><tbody>{performance_rows}</tbody></table></section>
<footer>This report was generated locally by TermiCore. It was not uploaded automatically. Review hostname and system details before sharing. Health and performance checks are basic observations, not a security audit or benchmark.</footer>
</main></body></html>"""
    destination.write_text(page, encoding="utf-8")
    return destination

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
    options = [
        "Top processes by CPU",
        "Top processes by memory",
        "Find process by name / user / PID",
        "Inspect process by PID",
        "Send SIGTERM to PID",
        "Force terminate with SIGKILL",
    ]
    action = choose(stdscr, "Process manager", options)
    if action is None:
        return
    if action == 0:
        show_text(stdscr, "Top processes by CPU", process_lines("cpu"))
        return
    if action == 1:
        show_text(stdscr, "Top processes by memory", process_lines("mem"))
        return
    if action == 2:
        query = prompt(stdscr, "Filter by process name, user, or PID:")
        if not query or len(query) > 128 or any(ord(char) < 32 for char in query):
            show_text(stdscr, "Process search", ["Enter a search term of 1–128 characters."])
            return
        show_text(stdscr, f"Process search: {query}", process_lines("cpu", query))
        return

    raw = prompt(stdscr, "Enter PID:")
    if not raw.isdigit() or not valid_signal_target(int(raw)):
        show_text(stdscr, "Invalid PID", ["Enter a positive PID other than PID 1 or TermiCore itself."])
        return
    pid = int(raw)
    if action == 3:
        show_text(stdscr, f"Process details: {pid}", process_detail_lines(pid))
        return

    sig = signal.SIGTERM if action == 4 else signal.SIGKILL
    label = "SIGTERM" if sig == signal.SIGTERM else "SIGKILL"
    warning = f"Send {label} to PID {pid}?"
    if sig == signal.SIGKILL:
        warning += " This forcefully stops the process and cannot be undone."
    if not confirm(stdscr, warning):
        return
    try:
        os.kill(pid, sig)
        show_text(stdscr, "Process signal", [f"{label} was sent to PID {pid}.",
                    "The process may exit immediately or may not be owned by your user."])
    except ProcessLookupError:
        show_text(stdscr, "Process not found", [f"PID {pid} no longer exists."])
    except PermissionError:
        show_text(stdscr, "Permission denied", ["You cannot signal this process as the current user."])
    except OSError as exc:
        show_text(stdscr, "Process signal error", [str(exc)])



def do_power(stdscr) -> None:
    action = choose(stdscr, "Power and battery", ["Battery details", "Power status summary"])
    if action == 0:
        show_text(stdscr, "Battery details", battery_detail_lines())
    elif action == 1:
        show_text(stdscr, "Power status", [f"Battery: {battery_text()}", f"Uptime: {uptime_text()}", "", "TermiCore does not change power profiles or suspend settings."])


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
    options = ["Network diagnostics summary", "Interface addresses", "Routing table", "Listening ports and sockets", "Ping a host", "DNS lookup", "Check TLS certificate for a host"]
    action = choose(stdscr, "Network", options)
    if action == 0:
        show_text(stdscr, "Network diagnostics", network_diagnostics_lines())
    elif action == 1:
        show_text(stdscr, "Interfaces", network_lines("addresses"))
    elif action == 2:
        show_text(stdscr, "Routes", network_lines("routes"))
    elif action == 3:
        show_text(stdscr, "Sockets", network_lines("sockets"))
    elif action == 4:
        host = prompt(stdscr, "Enter a hostname or IP address:")
        if not host or len(host) > 253 or re.fullmatch(r"[A-Za-z0-9.:%_-]+", host) is None:
            show_text(stdscr, "Invalid host", ["Enter a valid hostname or IP address."])
        elif have("ping"):
            show_command(stdscr, f"Ping {host}", ["ping", "-c", "4", "-W", "2", host], timeout=15)
        else:
            show_text(stdscr, "Ping", ["ping is not installed."])
    elif action == 5:
        host = prompt(stdscr, "Hostname to resolve:")
        if not host or len(host) > 253 or re.fullmatch(r"[A-Za-z0-9.-]+", host) is None:
            show_text(stdscr, "Invalid hostname", ["Enter a valid DNS hostname."])
            return
        try:
            records = sorted({item[4][0] for item in socket.getaddrinfo(host, None)})
            show_text(stdscr, f"DNS lookup: {host}", [f"Resolved addresses ({len(records)}):", *records])
        except socket.gaierror as exc:
            show_text(stdscr, f"DNS lookup: {host}", [f"Resolution failed: {exc}"])
    elif action == 6:
        host = prompt(stdscr, "Hostname or IP for TLS check (default port 443):")
        if host:
            show_text(stdscr, f"TLS check: {host}", tls_check_lines(host))


def do_services(stdscr) -> None:
    manager = service_manager()
    if not manager:
        show_text(stdscr, "Services", ["Neither systemd nor OpenRC was detected on this system."])
        return
    if manager == "systemd":
        options = ["Show running services", "Show all service units", "Show systemd timers", "Show service status", "Start a service", "Stop a service", "Restart a service", "Enable a service at boot", "Disable a service at boot"]
    else:
        options = ["Show service status", "Show available services and runlevels", "Show crashed services", "Inspect service", "Start a service", "Stop a service", "Restart a service", "Enable in default runlevel", "Disable from default runlevel"]
    action = choose(stdscr, f"Services ({manager})", options)
    if action is None:
        return
    if manager == "systemd" and action == 0:
        show_text(stdscr, "Running services", service_list())
        return
    if action == 1:
        show_text(stdscr, "All service units", all_service_units_lines())
        return
    if action == 0 and manager == "openrc":
        show_text(stdscr, "OpenRC service status", service_list())
        return
    if action == 2:
        if manager == "systemd":
            show_text(stdscr, "Systemd timers", timer_lines())
        else:
            show_command(stdscr, "Crashed OpenRC services", ["rc-status", "--crashed"])
        return
    service = prompt(stdscr, "Enter service unit name (example: ssh.service):" if manager == "systemd" else "Enter OpenRC service name (example: sshd):")
    valid = validate_name(service) if manager == "systemd" else bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.+-]{0,127}", service))
    if not valid:
        show_text(stdscr, "Invalid service name", ["Use a valid unit name containing letters, digits, dot, underscore, @, colon, slash, plus, or hyphen."])
        return
    if action == 3:
        command = ["systemctl", "status", service, "--no-pager"] if manager == "systemd" else ["rc-service", service, "status"]
        show_command(stdscr, f"Status: {service}", command, timeout=15)
        return
    if manager == "systemd":
        operations = {
            4: (["systemctl", "start", service], "Start"),
            5: (["systemctl", "stop", service], "Stop"),
            6: (["systemctl", "restart", service], "Restart"),
            7: (["systemctl", "enable", service], "Enable"),
            8: (["systemctl", "disable", service], "Disable"),
        }
    else:
        operations = {
            4: (["rc-service", service, "start"], "Start"),
            5: (["rc-service", service, "stop"], "Stop"),
            6: (["rc-service", service, "restart"], "Restart"),
            7: (["rc-update", "add", service, "default"], "Enable in default runlevel"),
            8: (["rc-update", "del", service, "default"], "Disable from default runlevel"),
        }
    command, label = operations[action]
    if not confirm(stdscr, f"{label} {service}?"):
        return
    try:
        run_interactive(stdscr, privileged(command), f"{manager}: {label.lower()} {service}")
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
    if manager == "emerge":
        return ["emerge", "--search", query]
    return ["apk", "search", query]


def package_action_command(manager: str, operation: str, package: Optional[str] = None) -> list[str]:
    if manager == "apt":
        args = ["apt-get", "install" if operation == "install" else "remove"]
        return [*args, package] if package else args
    if manager == "pacman":
        return ["pacman", "-S", "--needed", package] if operation == "install" else ["pacman", "-R", package]
    if manager == "dnf":
        return ["dnf", operation, package] if package else ["dnf", operation]
    if manager == "zypper":
        return ["zypper", "install" if operation == "install" else "remove", package]
    if manager == "emerge":
        if operation == "install":
            return ["emerge", "--ask", package]
        # --depclean is dependency-aware; raw --unmerge can remove
        # dependencies required by other installed packages.
        return ["emerge", "--depclean", "--ask", package]
    return ["apk", "add" if operation == "install" else "del", package]


def do_packages(stdscr) -> None:
    manager, _ = package_manager()
    if not manager:
        show_text(stdscr, "Packages", ["No supported package manager was detected.", "Supported: apt, pacman, dnf, zypper, apk, emerge (Gentoo Portage)."])
        return
    options = ["Search packages", "List installed packages", "Check for available updates (read-only)", "Upgrade installed packages", "Install a package", "Remove a package"]
    if manager == "emerge":
        options += ["Sync Portage repositories", "Preview unused dependencies (read-only)", "Clean unused dependencies"]
    action = choose(stdscr, f"Packages ({manager})", options)
    if action is None:
        return
    if action == 0:
        query = prompt(stdscr, "Search term:")
        if not query or len(query) > 128 or any(ord(char) < 32 for char in query):
            show_text(stdscr, "Invalid search", ["Enter a search term of 1–128 characters without control characters."])
            return
        show_command(stdscr, f"Package search: {query}", package_search_command(manager, query), timeout=90 if manager == "emerge" else 30)
        return
    if action == 1:
        query = prompt(stdscr, "Optional filter (leave blank to list all):")
        if len(query) > 128 or any(ord(char) < 32 for char in query):
            show_text(stdscr, "Installed packages", ["The filter must be 128 characters or fewer."])
            return
        show_text(stdscr, "Installed packages", installed_packages_lines(query))
        return
    if action == 2:
        show_text(stdscr, "Available package updates", update_check_lines())
        return
    if manager == "emerge" and action == 6:
        command = package_sync_command(manager)
        if command and confirm(stdscr, "Sync Gentoo Portage repositories now? This contacts configured repository servers and updates local ebuild metadata."):
            try:
                run_interactive(stdscr, privileged(command), "Sync Portage repositories")
            except RuntimeError as exc:
                show_text(stdscr, "Cannot sync repositories", [str(exc)])
        return
    if manager == "emerge" and action == 7:
        show_command(stdscr, "Portage unused-dependency preview", ["emerge", "--pretend", "--depclean"], timeout=180)
        return
    if manager == "emerge" and action == 8:
        if confirm(stdscr, "Run Portage depclean? Carefully review the removal plan. It can remove packages no longer required by the selected package set."):
            try:
                run_interactive(stdscr, privileged(["emerge", "--ask", "--depclean"]), "Clean unused dependencies")
            except RuntimeError as exc:
                show_text(stdscr, "Cannot clean dependencies", [str(exc)])
        return
    if action in (4, 5):
        package = prompt(stdscr, "Package name:")
        if not validate_name(package):
            show_text(stdscr, "Invalid package name", ["Enter a valid package name."])
            return
        label = "Install" if action == 4 else "Remove"
        warning = f"{label} package {package} using {manager}?"
        if manager == "emerge" and action == 5:
            warning = f"Ask Portage to dependency-check removal of {package}? Portage will show the plan before its final confirmation."
        if not confirm(stdscr, warning):
            return
        operation = "install" if action == 4 else "remove"
        try:
            run_interactive(stdscr, privileged(package_action_command(manager, operation, package)), f"{label} {package}")
        except RuntimeError as exc:
            show_text(stdscr, "Cannot perform action", [str(exc)])
        return
    command = package_upgrade_command(manager)
    if command is None:
        show_text(stdscr, "Packages", [f"Unsupported package manager: {manager}"])
        return
    label = "Full system upgrade"
    warning = f"{label} using {manager}? The package manager will show its own transaction summary and confirmation prompt."
    if manager == "pacman":
        warning += " Arch Linux requires a full system upgrade; TermiCore will not run a partial pacman database refresh."
    elif manager == "emerge":
        warning += " Portage repositories are not synced automatically; sync them separately first when needed. Review the complete rebuild and USE-flag plan."
    if not confirm(stdscr, warning):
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
    if manager == "emerge":
        show_text(stdscr, "Portage maintenance", [
            "Gentoo uses Portage-specific cache and distfile tools.",
            "TermiCore does not automatically delete distfiles or package archives.",
            "Review eclean-dist / eclean-pkg and their preview options before removing cached files.",
        ])
        return
    commands = {
        "apt": ["apt-get", "clean"],
        "pacman": ["pacman", "-Sc"],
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


def doctor_data() -> dict[str, object]:
    """Return structured, read-only environment diagnostics for people and tools."""
    manager, executable = package_manager()
    python_ok = sys.version_info >= MIN_PYTHON
    interactive = sys.stdin.isatty() and sys.stdout.isatty()
    service = service_manager()
    inventory_available = bool(
        (manager == "emerge" and Path("/var/db/pkg").is_dir())
        or installed_packages_command(manager or "")
    )

    checks = [
        {"name": "TermiCore", "status": "OK", "detail": VERSION},
        {"name": "Python version", "status": "OK" if python_ok else "FAIL",
         "detail": f"{platform.python_version()} (requires {MIN_PYTHON[0]}.{MIN_PYTHON[1]}+)"},
        {"name": "Terminal", "status": "OK" if interactive else "INFO",
         "detail": "interactive" if interactive else "not interactive; TUI launch requires a terminal"},
        {"name": "Package manager", "status": "OK" if manager else "INFO",
         "detail": f"{manager} ({executable})" if manager else "not detected"},
        {"name": "Service manager", "status": "OK" if service else "INFO",
         "detail": service or "systemd / OpenRC not found"},
        {"name": "iproute2", "status": "OK" if have("ip") else "INFO",
         "detail": "available" if have("ip") else "not found"},
        {"name": "Socket tools", "status": "OK" if have("ss") else "INFO",
         "detail": "available" if have("ss") else "not found"},
        {"name": "Disk tools", "status": "OK" if have("lsblk") else "INFO",
         "detail": "available" if have("lsblk") else "not found"},
        {"name": "Process tools", "status": "OK" if have("ps") else "INFO",
         "detail": "available" if have("ps") else "not found"},
        {"name": "sudo", "status": "OK" if have("sudo") else "INFO",
         "detail": "available" if have("sudo") else "not found"},
        {"name": "CPU telemetry", "status": "OK" if cpu_counters() else "INFO",
         "detail": "available" if cpu_counters() else "not exposed"},
        {"name": "Memory telemetry", "status": "OK",
         "detail": f"{memory_percent():.1f}% used"},
        {"name": "Temperature", "status": "OK" if temperature_text() != "Unavailable" else "INFO",
         "detail": temperature_text()},
        {"name": "Battery", "status": "OK" if battery_text() != "No battery detected" else "INFO",
         "detail": battery_text()},
        {"name": "Installed-package inventory", "status": "OK" if inventory_available else "INFO",
         "detail": "available" if inventory_available else "not available"},
        {"name": "HTML report", "status": "OK", "detail": "available (standard library)"},
    ]
    counts = {status: sum(1 for item in checks if item["status"] == status)
              for status in ("OK", "WARN", "FAIL", "INFO")}
    overall = "FAIL" if counts["FAIL"] else ("WARN" if counts["WARN"] else "OK")
    return {
        "application": APP_NAME,
        "version": VERSION,
        "release": release_metadata(),
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "overall_status": overall,
        "summary": counts,
        "checks": checks,
        "read_only": True,
        "note": "Diagnostics are local observations, not a complete security audit.",
    }


def doctor_lines() -> list[str]:
    data = doctor_data()
    checks = data["checks"]
    lines = [f"{item['name']:<25} {item['detail']} [{item['status']}]" for item in checks]
    summary = data["summary"]
    lines += ["", f"Overall status: {data['overall_status']}",
              f"Checks: {summary['OK']} OK, {summary['WARN']} WARN, "
              f"{summary['FAIL']} FAIL, {summary['INFO']} INFO",
              "No system settings were changed."]
    return lines



BASELINE_SCHEMA_VERSION = 1
BASELINE_SYSTEM_FIELDS = (
    "distribution", "kernel", "architecture", "cpu", "logical_cpus",
    "package_manager", "service_manager", "python",
)


def _baseline_status_map(items: object) -> dict[str, str]:
    """Reduce check rows to stable name/status pairs for drift comparison."""
    result: dict[str, str] = {}
    if not isinstance(items, list):
        return result
    for item in items:
        if not isinstance(item, dict):
            continue
        name = item.get("name")
        status = item.get("status")
        if isinstance(name, str) and name and isinstance(status, str):
            normalized = status.upper()
            if normalized in {"OK", "WARN", "FAIL", "INFO"}:
                result[name] = normalized
    return result


def baseline_data() -> dict[str, object]:
    """Build a privacy-minimized local baseline for later drift comparison.

    No hostname, username, home directory, IP/MAC address, process command line,
    log content, credentials, or personal files are included.
    """
    release = os_release()
    manager, _executable = package_manager()
    system = {
        "distribution": release.get("PRETTY_NAME", platform.system()),
        "kernel": platform.release(),
        "architecture": platform.machine(),
        "cpu": cpu_model(),
        "logical_cpus": os.cpu_count() or 0,
        "package_manager": manager or "Not detected",
        "service_manager": service_manager() or "Not detected",
        "python": platform.python_version(),
    }
    diagnostics = doctor_data()
    return {
        "application": APP_NAME,
        "schema_version": BASELINE_SCHEMA_VERSION,
        "application_version": VERSION,
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "system": system,
        "checks": {
            "health": _baseline_status_map(health_snapshot_data()),
            "performance": _baseline_status_map(performance_snapshot_data()),
            "diagnostics": _baseline_status_map(diagnostics.get("checks", [])),
        },
        "read_only": True,
        "notes": [
            "Local baseline for comparing system configuration and check states.",
            "No hostname, username, IP/MAC addresses, logs, credentials or personal files are collected.",
            "This is a change-detection aid, not a complete security audit.",
        ],
    }


def _validate_baseline(data: object) -> dict[str, object]:
    if not isinstance(data, dict):
        raise ValueError("Baseline must contain a JSON object.")
    if data.get("application") != APP_NAME:
        raise ValueError("This file is not a TermiCore baseline.")
    if data.get("schema_version") != BASELINE_SCHEMA_VERSION:
        raise ValueError("Unsupported baseline schema version.")
    if not isinstance(data.get("system"), dict) or not isinstance(data.get("checks"), dict):
        raise ValueError("Baseline is missing required system/check data.")
    for group in ("health", "performance", "diagnostics"):
        if not isinstance(data["checks"].get(group, {}), dict):
            raise ValueError(f"Baseline check group '{group}' is invalid.")
    return data


def save_baseline(destination: Optional[Path] = None) -> Path:
    """Write a private, atomic baseline JSON file (mode 0600 where supported)."""
    if destination is None:
        baseline_dir = Path.home() / ".local" / "share" / "termicore" / "baselines"
        stamp = dt.datetime.now().astimezone().strftime("%Y%m%d-%H%M%S")
        destination = baseline_dir / f"termicore-baseline-{stamp}.json"
    destination = destination.expanduser()
    destination.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(baseline_data(), indent=2, ensure_ascii=False) + "\n"
    temporary_path: Optional[Path] = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=str(destination.parent),
            prefix=f".{destination.name}.", suffix=".tmp", delete=False,
        ) as handle:
            temporary_path = Path(handle.name)
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        try:
            temporary_path.chmod(0o600)
        except OSError:
            pass
        os.replace(temporary_path, destination)
        temporary_path = None
        try:
            destination.chmod(0o600)
        except OSError:
            pass
    finally:
        if temporary_path is not None:
            try:
                temporary_path.unlink()
            except OSError:
                pass
    return destination


def load_baseline(path: Path) -> dict[str, object]:
    try:
        data = json.loads(path.expanduser().read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Baseline JSON is invalid: {exc.msg}.") from exc
    return _validate_baseline(data)


def compare_baseline_data(
    baseline: dict[str, object], current: Optional[dict[str, object]] = None,
) -> dict[str, object]:
    """Compare stable system facts and health status labels, not noisy metrics."""
    baseline = _validate_baseline(baseline)
    current_data = _validate_baseline(current if current is not None else baseline_data())
    old_system = baseline["system"]
    new_system = current_data["system"]
    system_changes: list[dict[str, str]] = []
    for field in BASELINE_SYSTEM_FIELDS:
        before = str(old_system.get(field, "Not recorded"))
        after = str(new_system.get(field, "Not recorded"))
        if before != after:
            system_changes.append({"field": field, "before": before, "after": after})

    check_changes: list[dict[str, str]] = []
    old_checks = baseline["checks"]
    new_checks = current_data["checks"]
    for group in ("health", "performance", "diagnostics"):
        before_map = old_checks.get(group, {})
        after_map = new_checks.get(group, {})
        for name in sorted(set(before_map) | set(after_map)):
            before = before_map.get(name)
            after = after_map.get(name)
            if before != after:
                check_changes.append({
                    "group": group,
                    "name": str(name),
                    "before": str(before) if before is not None else "NEW",
                    "after": str(after) if after is not None else "REMOVED",
                })

    return {
        "baseline_generated_at": str(baseline.get("generated_at", "Unknown")),
        "current_generated_at": str(current_data.get("generated_at", "Unknown")),
        "system_changes": system_changes,
        "check_changes": check_changes,
        "system_change_count": len(system_changes),
        "check_change_count": len(check_changes),
        "changed": bool(system_changes or check_changes),
        "read_only": True,
    }


def baseline_diff_lines(result: dict[str, object]) -> list[str]:
    system_changes = result["system_changes"]
    check_changes = result["check_changes"]
    lines = [
        "SYSTEM BASELINE COMPARISON",
        "==========================",
        f"Baseline: {result['baseline_generated_at']}",
        f"Current:  {result['current_generated_at']}",
        "",
    ]
    if not system_changes and not check_changes:
        lines.append("No drift detected in recorded system facts or check statuses.")
    else:
        if system_changes:
            lines.append("SYSTEM FACT CHANGES")
            for item in system_changes:
                lines.append(f"- {item['field']}: {item['before']} -> {item['after']}")
        if check_changes:
            lines += ["", "CHECK STATUS CHANGES"]
            for item in check_changes:
                lines.append(f"- [{item['group']}] {item['name']}: {item['before']} -> {item['after']}")
    lines += [
        "",
        f"Summary: {result['system_change_count']} system fact change(s), "
        f"{result['check_change_count']} check status change(s).",
        "No system settings were changed.",
        "This comparison is a change-detection aid, not a complete security audit.",
    ]
    return lines


def latest_baseline_path() -> Optional[Path]:
    directory = Path.home() / ".local" / "share" / "termicore" / "baselines"
    try:
        candidates = list(directory.glob("termicore-baseline-*.json"))
    except OSError:
        return None
    return max(candidates, key=lambda item: item.stat().st_mtime) if candidates else None


def do_compare_baseline(stdscr) -> None:
    latest = latest_baseline_path()
    default_hint = str(latest) if latest else "No saved baseline found"
    entered = prompt(stdscr, f"Baseline JSON path (blank = latest; {default_hint}):")
    path = Path(entered).expanduser() if entered else latest
    if path is None:
        show_text(stdscr, "Compare baseline", ["No saved baseline exists yet.", "Use Save system baseline first."])
        return
    try:
        baseline = load_baseline(path)
        result = compare_baseline_data(baseline)
        show_text(stdscr, "System baseline comparison", baseline_diff_lines(result))
    except (OSError, ValueError) as exc:
        show_text(stdscr, "Cannot compare baseline", [str(exc)])

def main_menu(stdscr) -> None:
    options = [
        "System health snapshot",
        "Performance advisor",
        "Live system monitor",
        "System overview",
        "Hardware information",
        "Process manager",
        "Storage and disks",
        "Network tools",
        "Listening port audit",
        "Services and init manager",
        "Packages and installed applications",
        "System logs",
        "Security overview",
        "Power and battery details",
        "Maintenance",
        "Export system report (JSON)",
        "Export system report (HTML)",
        "Export privacy-redacted support bundle",
        "SSH server baseline",
        "Save system baseline",
        "Compare system baseline",
        "Diagnostics",
        "About / Help",
        "Exit",
    ]
    handlers = [
        lambda: show_text(stdscr, "System health", health_report_lines()),
        lambda: show_text(stdscr, "Performance advisor", performance_lines()),
        lambda: live_monitor(stdscr),
        lambda: show_text(stdscr, "System overview", dashboard_lines()),
        lambda: show_text(stdscr, "Hardware", hardware_lines()),
        lambda: do_processes(stdscr),
        lambda: do_storage(stdscr),
        lambda: do_network(stdscr),
        lambda: show_text(stdscr, "Listening port audit", port_audit_lines()),
        lambda: do_services(stdscr),
        lambda: do_packages(stdscr),
        lambda: do_logs(stdscr),
        lambda: do_security(stdscr),
        lambda: do_power(stdscr),
        lambda: do_maintenance(stdscr),
        lambda: show_text(stdscr, "System report exported", [str(export_report()), "", "The JSON report is saved locally and is not uploaded automatically.", "Review it before sharing because it contains host and system details."]),
        lambda: show_text(stdscr, "HTML report exported", [str(export_html_report()), "", "The self-contained HTML report is saved locally.", "No remote fonts, scripts or network requests are used."]),
        lambda: show_text(stdscr, "Support bundle exported", [str(export_support_bundle()), "", "Privacy-redacted local diagnostics ZIP created.", "No journal logs, credentials, shell history or personal files were collected.", "Review the ZIP manually before sharing; redaction cannot guarantee removal of every identifier."]),
        lambda: show_text(stdscr, "SSH server baseline", ssh_security_lines()),
        lambda: show_text(stdscr, "System baseline saved", [str(save_baseline()), "", "Baseline saved locally with owner-only permissions where supported.", "It contains system facts and check statuses, not hostnames, IP addresses or logs."]),
        lambda: do_compare_baseline(stdscr),
        lambda: show_text(stdscr, "Diagnostics", doctor_lines()),
        lambda: show_text(stdscr, "About / Help", [
            f"{APP_NAME} v{VERSION} {RELEASE_STATUS}",
            "A lightweight Linux terminal control center.",
            "PROJECT STATUS: FROZEN — no further official updates are planned.",
            "",
            "V7.1 FINAL: project freeze, machine-readable release metadata and final maintenance policy.",
            "V7.0: adds local system baselines and drift comparison for configuration and health status changes.",
            "V6.3: added structured --doctor-json diagnostics and a safer atomic installer.",
            "V6.2: added verified TLS certificate and hostname checks for one chosen endpoint.",
            "V6.1: added a read-only local listening-port audit and support-bundle summary.",
            "",
            "Navigation: Arrow keys or J/K, Enter to select, Q to go back.",
            "Administrative actions require typing YES before running.",
            "Package managers keep their own transaction confirmation prompts.",
            "",
            "Supported package managers: apt, pacman, dnf, zypper, apk, emerge (Gentoo Portage).",
            "Requires Python 3.9+ and a terminal with curses support.",
            "Reports remain local unless you share them yourself.",
            "",
            "Project: https://github.com/abduali-dev/TermiCore",
        ]),
    ]
    while True:
        selected = choose(stdscr, "Linux Control Center", options)
        if selected is None or selected == len(options) - 1:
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
    parser = argparse.ArgumentParser(prog="termicore", description="A lightweight Linux terminal control center.")
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {VERSION} {RELEASE_STATUS}")
    parser.add_argument("--version-json", action="store_true", help="print machine-readable release metadata as JSON and exit")
    parser.add_argument("--about", action="store_true", help="print project information and final maintenance status")
    parser.add_argument("--doctor", action="store_true", help="print environment diagnostics and exit")
    parser.add_argument("--doctor-json", action="store_true", help="print structured machine-readable diagnostics as JSON and exit")
    parser.add_argument("--info", action="store_true", help="print a system overview and exit")
    parser.add_argument("--health", action="store_true", help="print a read-only system health snapshot and exit")
    parser.add_argument("--processes", action="store_true", help="print top processes by CPU and exit")
    parser.add_argument("--network-info", action="store_true", help="print network diagnostics and exit")
    parser.add_argument("--ports", action="store_true", help="audit local TCP/UDP listener bind scopes without scanning remote hosts")
    parser.add_argument("--tls-check", metavar="HOST", help="verify the TLS certificate and hostname for one host")
    parser.add_argument("--tls-port", type=int, default=443, metavar="PORT", help="TCP port for --tls-check (default: 443)")
    parser.add_argument("--performance", action="store_true", help="print read-only performance observations and exit")
    parser.add_argument("--installed-packages", nargs="?", const="", metavar="QUERY", help="list installed packages; optionally filter by QUERY")
    parser.add_argument("--check-updates", action="store_true", help="check available package updates without installing them")
    parser.add_argument("--export-report", nargs="?", const="", metavar="PATH", help="export a local JSON system report (optional output path)")
    parser.add_argument("--export-html", nargs="?", const="", metavar="PATH", help="export a self-contained local HTML report (optional output path)")
    parser.add_argument("--security", action="store_true", help="print read-only security overview including SSH baseline")
    parser.add_argument("--ssh-check", action="store_true", help="inspect effective OpenSSH server settings without changing them")
    parser.add_argument("--export-bundle", nargs="?", const="", metavar="PATH", help="export a privacy-redacted local support ZIP (optional output path)")
    parser.add_argument("--save-baseline", nargs="?", const="", metavar="PATH", help="save a local, privacy-minimized system baseline (optional output path)")
    parser.add_argument("--compare-baseline", metavar="PATH", help="compare current system facts and check states with a saved baseline")
    return parser.parse_args()


def cli() -> int:
    args = parse_args()
    if sys.version_info < MIN_PYTHON:
        print(f"TermiCore requires Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]} or newer.", file=sys.stderr)
        return 2
    if args.version_json:
        print(json.dumps(release_metadata(), indent=2, ensure_ascii=False))
        return 0
    if args.about:
        print("\n".join(about_lines()))
        return 0
    if args.doctor_json:
        data = doctor_data()
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return 1 if data["overall_status"] == "FAIL" else 0
    if args.doctor:
        print("TermiCore diagnostics\n=====================")
        print("\n".join(doctor_lines()))
        return 0
    if args.info:
        print("TermiCore — System overview\n===========================")
        print("\n".join(dashboard_lines()))
        return 0
    if args.health:
        print("TermiCore — System health\n=========================")
        print("\n".join(health_report_lines()))
        return 0
    if args.processes:
        print("TermiCore — Top processes\n=========================")
        print("\n".join(process_lines("cpu")))
        return 0
    if args.network_info:
        print("TermiCore — Network diagnostics\n================================")
        print("\n".join(network_diagnostics_lines()))
        return 0
    if args.ports:
        print("TermiCore — Listening port audit\n================================")
        print("\n".join(port_audit_lines()))
        return 0
    if args.tls_check is not None:
        print("TermiCore — TLS certificate check\n==================================")
        lines = tls_check_lines(args.tls_check, args.tls_port)
        print("\n".join(lines))
        if any(line.startswith("Status: FAIL") for line in lines):
            return 1
        if any(line.startswith("Invalid target:") or line.startswith("Invalid port.") for line in lines):
            return 2
        return 0
    if args.performance:
        print("TermiCore — Performance snapshot\n==================================")
        print("\n".join(performance_lines()))
        return 0
    if args.installed_packages is not None:
        print("TermiCore — Installed packages (read-only)\n==========================================")
        print("\n".join(installed_packages_lines(args.installed_packages)))
        return 0
    if args.check_updates:
        print("TermiCore — Available package updates (read-only)\n================================================")
        print("\n".join(update_check_lines()))
        return 0
    if args.security:
        print("TermiCore — Security overview\n==============================")
        print("\n".join(security_lines()))
        return 0
    if args.ssh_check:
        print("TermiCore — OpenSSH baseline\n============================")
        print("\n".join(ssh_security_lines()))
        return 0
    if args.save_baseline is not None:
        try:
            destination = Path(args.save_baseline).expanduser() if args.save_baseline else None
            saved = save_baseline(destination)
            print(f"System baseline saved: {saved}")
            print("Baseline contains minimized system facts and check statuses; no hostname, IP/MAC addresses or logs are collected.")
            return 0
        except OSError as exc:
            print(f"Could not save system baseline: {exc}", file=sys.stderr)
            return 1
    if args.compare_baseline is not None:
        try:
            baseline = load_baseline(Path(args.compare_baseline).expanduser())
            result = compare_baseline_data(baseline)
            print("\n".join(baseline_diff_lines(result)))
            return 1 if result["changed"] else 0
        except (OSError, ValueError) as exc:
            print(f"Could not compare system baseline: {exc}", file=sys.stderr)
            return 2
    if args.export_bundle is not None:
        try:
            destination = Path(args.export_bundle).expanduser() if args.export_bundle else None
            saved = export_support_bundle(destination)
            print(f"Privacy-redacted support bundle saved: {saved}")
            print("Review the ZIP manually before sharing; redaction cannot guarantee removal of every identifier.")
            return 0
        except OSError as exc:
            print(f"Could not export support bundle: {exc}", file=sys.stderr)
            return 1
    if args.export_report is not None:
        try:
            if args.export_report:
                destination = Path(args.export_report).expanduser()
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_text(json.dumps(report_data(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            else:
                destination = export_report()
            print(f"System report saved: {destination}")
            print("Review the report before sharing; it contains local system details.")
            return 0
        except OSError as exc:
            print(f"Could not export report: {exc}", file=sys.stderr)
            return 1
    if args.export_html is not None:
        try:
            destination = Path(args.export_html).expanduser() if args.export_html else None
            saved = export_html_report(destination)
            print(f"HTML system report saved: {saved}")
            print("The report is self-contained and local; review it before sharing.")
            return 0
        except OSError as exc:
            print(f"Could not export HTML report: {exc}", file=sys.stderr)
            return 1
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
