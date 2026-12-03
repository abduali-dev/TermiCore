import importlib.util
import unittest
from pathlib import Path
MODULE_PATH = Path(__file__).resolve().parents[1] / "termicore.py"
spec = importlib.util.spec_from_file_location("termicore", MODULE_PATH)
termicore = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(termicore)
class TermiCoreV2Tests(unittest.TestCase):
    def test_version(self):
        self.assertEqual(termicore.VERSION, "2.0.0")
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
    def test_report_metadata(self):
        data = termicore.report_data()
        self.assertEqual(data["application_version"], "2.0.0")
        self.assertTrue(any("not uploaded" in note for note in data["notes"]))
if __name__ == "__main__":
    unittest.main()
