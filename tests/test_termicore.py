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


class TermiCoreV4Tests(unittest.TestCase):
    def test_version(self):
        self.assertEqual(termicore.VERSION, "4.0.0")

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
        self.assertEqual(data["application_version"], "4.0.0")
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
