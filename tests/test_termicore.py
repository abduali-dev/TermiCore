import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

MODULE_PATH = Path(__file__).resolve().parents[1] / "termicore.py"
spec = importlib.util.spec_from_file_location("termicore", MODULE_PATH)
termicore = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(termicore)


class TermiCoreV5Tests(unittest.TestCase):
    def test_version(self):
        self.assertEqual(termicore.VERSION, "5.0.0")

    def test_cpu_usage(self):
        self.assertAlmostEqual(termicore.cpu_usage((100, 80), (200, 130)), 50.0)

    def test_cpu_usage_missing_sample(self):
        self.assertIsNone(termicore.cpu_usage(None, (100, 50)))

    def test_rate_format(self):
        self.assertEqual(termicore.format_rate(0), "0.0 B/s")
        self.assertEqual(termicore.format_rate(1024), "1.0 KiB/s")

    def test_package_transaction_is_interactive(self):
        command = termicore.package_action_command("pacman", "install", "python")
        self.assertEqual(command, ["pacman", "-S", "--needed", "python"])
        self.assertNotIn("--noconfirm", command)

    def test_arch_upgrade_is_full_and_interactive(self):
        command = termicore.package_upgrade_command("pacman")
        self.assertEqual(command, ["pacman", "-Syu"])
        self.assertNotIn("--noconfirm", command)
        self.assertNotIn("-Sy", command)

    def test_unknown_package_manager_returns_none(self):
        self.assertIsNone(termicore.package_upgrade_command("unknown"))

    def test_gentoo_prefers_emerge(self):
        with mock.patch.object(termicore, "os_release", return_value={"ID": "gentoo", "ID_LIKE": ""}), \
             mock.patch.object(termicore, "have", side_effect=lambda command: command == "emerge"):
            self.assertEqual(termicore.package_manager(), ("emerge", "emerge"))

    def test_gentoo_derivative_detected_from_id_like(self):
        with mock.patch.object(termicore, "os_release", return_value={"ID": "calculate", "ID_LIKE": "gentoo"}), \
             mock.patch.object(termicore, "have", side_effect=lambda command: command == "emerge"):
            self.assertEqual(termicore.package_manager(), ("emerge", "emerge"))

    def test_arch_prefers_pacman_when_emerge_is_also_installed(self):
        with mock.patch.object(termicore, "os_release", return_value={"ID": "arch", "ID_LIKE": "arch"}), \
             mock.patch.object(termicore, "have", side_effect=lambda command: command in {"pacman", "emerge"}):
            self.assertEqual(termicore.package_manager(), ("pacman", "pacman"))

    def test_gentoo_vdb_inventory_and_filter(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for entry in ("app-editors/vim-9.1", "app-shells/bash-5.2", "dev-lang/python-3.12"):
                (root / entry).mkdir(parents=True)
            lines = termicore.gentoo_installed_packages_lines("python", database=root)
        self.assertTrue(any("dev-lang/python-3.12" in line for line in lines))
        self.assertFalse(any("app-editors/vim" in line for line in lines))
        self.assertTrue(any("VDB was not modified" in line for line in lines))

    def test_gentoo_update_preview_is_read_only(self):
        command = termicore.package_update_check_command("emerge")
        self.assertEqual(command, ["emerge", "--pretend", "--update", "--deep", "--newuse", "@world"])
        self.assertNotIn("--sync", command)
        self.assertNotIn("--ask", command)

    def test_gentoo_update_check_explains_sync_is_separate(self):
        with mock.patch.object(termicore, "package_manager", return_value=("emerge", "emerge")), \
             mock.patch.object(termicore, "run_capture", return_value="[ebuild] app-editors/vim"):
            lines = termicore.update_check_lines()
        self.assertTrue(any("no packages were merged" in line for line in lines))
        self.assertTrue(any("not synced" in line for line in lines))

    def test_gentoo_upgrade_requires_portage_confirmation(self):
        command = termicore.package_upgrade_command("emerge")
        self.assertEqual(command, ["emerge", "--ask", "--update", "--deep", "--newuse", "@world"])

    def test_gentoo_remove_is_dependency_aware(self):
        command = termicore.package_action_command("emerge", "remove", "app-editors/vim")
        self.assertEqual(command, ["emerge", "--depclean", "--ask", "app-editors/vim"])
        self.assertNotIn("--unmerge", command)

    def test_gentoo_install_and_search_commands(self):
        self.assertEqual(termicore.package_action_command("emerge", "install", "app-editors/vim"),
                         ["emerge", "--ask", "app-editors/vim"])
        self.assertEqual(termicore.package_search_command("emerge", "vim"), ["emerge", "--search", "vim"])
        self.assertEqual(termicore.package_sync_command("emerge"), ["emaint", "sync", "--auto"])

    def test_openrc_service_manager_detection(self):
        with mock.patch.object(termicore.Path, "exists", return_value=False), \
             mock.patch.object(termicore, "have", side_effect=lambda command: command in {"systemctl", "rc-status", "rc-service", "rc-update"}):
            self.assertEqual(termicore.service_manager(), "openrc")

    def test_openrc_service_inventory_commands_are_read_only(self):
        with mock.patch.object(termicore, "service_manager", return_value="openrc"), \
             mock.patch.object(termicore, "run_capture", side_effect=["sshd [ started ]", "sshd | default"]):
            self.assertEqual(termicore.service_list(), ["sshd [ started ]"])
            self.assertTrue(any("sshd | default" in line for line in termicore.all_service_units_lines()))

    def test_openrc_timer_view_is_honest(self):
        with mock.patch.object(termicore, "service_manager", return_value="openrc"):
            lines = termicore.timer_lines()
        self.assertTrue(any("does not provide systemd timer" in line for line in lines))

    def test_openrc_health_counts_only_crashed_service_rows(self):
        with mock.patch.object(termicore, "service_manager", return_value="openrc"), \
             mock.patch.object(termicore, "run_capture", return_value="Runlevel: default\nCrashed services: none"), \
             mock.patch.object(termicore, "firewall_health", return_value=("INFO", "not detected")):
            checks = termicore.health_snapshot_data()
        service_check = next(item for item in checks if item["name"] == "Crashed OpenRC services")
        self.assertEqual(service_check["status"], "OK")

    def test_systemd_service_manager_detection(self):
        with mock.patch.object(termicore.Path, "exists", return_value=True), \
             mock.patch.object(termicore, "have", side_effect=lambda command: command == "systemctl"):
            self.assertEqual(termicore.service_manager(), "systemd")

    def test_installed_package_commands_are_read_only(self):
        with mock.patch.object(termicore, "have", return_value=True):
            self.assertEqual(termicore.installed_packages_command("pacman"), ["pacman", "-Q"])
            self.assertEqual(termicore.installed_packages_command("apt"), ["dpkg-query", "-W", r"-f=${binary:Package}\t${Version}\n"])
        self.assertIsNone(termicore.installed_packages_command("unknown"))

    def test_installed_package_filter(self):
        with mock.patch.object(termicore, "package_manager", return_value=("pacman", "pacman")), \
             mock.patch.object(termicore, "installed_packages_command", return_value=["pacman", "-Q"]), \
             mock.patch.object(termicore, "run_capture", return_value="python 3.12\nvim 9.1\npython-pip 24.0"):
            lines = termicore.installed_packages_lines("python")
        self.assertTrue(any("python 3.12" in line for line in lines))
        self.assertTrue(any("python-pip 24.0" in line for line in lines))
        self.assertFalse(any(line == "vim 9.1" for line in lines))

    def test_process_parser_and_filter(self):
        sample = (
            "  PID  PPID USER     STAT %CPU %MEM   RSS COMMAND\n"
            "  123     1 abdu     S     12.5  2.0 2048 python app.py\n"
            "  456   123 root     R      1.0  0.5 1024 sshd\n"
        )
        rows = termicore.parse_process_rows(sample, query="python")
        self.assertEqual(len(rows), 1)
        self.assertIn("123", rows[0])
        self.assertIn("2.0", rows[0])

    def test_process_parser_limits_results(self):
        sample = "".join(f"{i} 1 user S 0.1 0.2 1024 proc{i}\n" for i in range(10, 20))
        self.assertEqual(len(termicore.parse_process_rows(sample, limit=3)), 3)

    def test_protected_process_ids(self):
        self.assertFalse(termicore.valid_signal_target(1))
        self.assertFalse(termicore.valid_signal_target(os.getpid()))
        self.assertFalse(termicore.valid_signal_target(0))
        self.assertFalse(termicore.valid_signal_target(9_999_999_999))
        self.assertTrue(termicore.valid_signal_target(999999))

    def test_health_report_has_checks_and_disclaimer(self):
        lines = termicore.health_report_lines()
        self.assertTrue(any("Root filesystem" in line for line in lines))
        self.assertTrue(any("not a complete security audit" in line for line in lines))

    def test_performance_snapshot_is_read_only(self):
        lines = termicore.performance_lines()
        self.assertTrue(any("Memory pressure" in line for line in lines))
        self.assertTrue(any("No settings were changed" in line for line in lines))

    def test_swap_info_returns_valid_percentage(self):
        with mock.patch.object(termicore, "read_text", return_value="SwapTotal: 1000 kB\nSwapFree: 250 kB\n"):
            used, total, percent = termicore.swap_info()
        self.assertGreater(percent, 0)
        self.assertEqual(percent, 75.0)
        self.assertIn("GiB", used)
        self.assertIn("GiB", total)

    def test_battery_details_gracefully_handles_missing_battery(self):
        with mock.patch.object(termicore.Path, "glob", return_value=[]):
            lines = termicore.battery_detail_lines()
        self.assertTrue(any("No battery" in line for line in lines))

    def test_report_json_is_valid_and_includes_health_and_performance(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "report.json"
            target.write_text(json.dumps(termicore.report_data(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            data = json.loads(target.read_text(encoding="utf-8"))
        self.assertEqual(data["application_version"], "5.0.0")
        self.assertIn("health_checks", data)
        self.assertIn("performance_checks", data)
        self.assertTrue(any("not uploaded" in note for note in data["notes"]))

    def test_html_report_is_local_and_escaped(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "report.html"
            with mock.patch.object(termicore, "report_data", return_value={
                "generated_at": "today", "system": {"hostname": "<host>"},
                "health_checks": [{"name": "Disk", "status": "OK", "detail": "fine"}],
                "performance_checks": [],
            }):
                saved = termicore.export_html_report(target)
            page = saved.read_text(encoding="utf-8")
        self.assertIn("TermiCore", page)
        self.assertIn("&lt;host&gt;", page)
        self.assertNotIn("<host>", page)
        self.assertNotIn("https://", page)

    def test_network_diagnostics_is_read_only(self):
        lines = termicore.network_diagnostics_lines()
        self.assertTrue(any("DNS RESOLVERS" in line for line in lines))
        self.assertTrue(any("No network settings were changed" in line for line in lines))


if __name__ == "__main__":
    unittest.main()
