import importlib.util
import io
import json
import os
import tempfile
from contextlib import redirect_stdout
import unittest
from pathlib import Path
from unittest import mock

MODULE_PATH = Path(__file__).resolve().parents[1] / "termicore.py"
spec = importlib.util.spec_from_file_location("termicore", MODULE_PATH)
termicore = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(termicore)


class TermiCoreFinalTests(unittest.TestCase):
    def test_version(self):
        self.assertEqual(termicore.VERSION, "7.1.0")

    def test_final_release_metadata_declares_project_frozen(self):
        metadata = termicore.release_metadata()
        self.assertEqual(metadata["release_status"], "FINAL")
        self.assertEqual(metadata["project_status"], "FROZEN")
        self.assertIs(metadata["updates_planned"], False)
        self.assertEqual(metadata["minimum_python"], "3.9")

    def test_about_notice_states_final_freeze(self):
        rendered = "\n".join(termicore.about_lines())
        self.assertIn("7.1.0 FINAL", rendered)
        self.assertIn("FROZEN", rendered)
        self.assertIn("No further official updates are planned", rendered)

    def test_version_json_cli_emits_final_metadata(self):
        output = io.StringIO()
        with mock.patch.object(termicore.sys, "argv", ["termicore", "--version-json"]), \
             redirect_stdout(output):
            result = termicore.cli()
        payload = json.loads(output.getvalue())
        self.assertEqual(result, 0)
        self.assertEqual(payload["version"], "7.1.0")
        self.assertEqual(payload["project_status"], "FROZEN")
        self.assertFalse(payload["updates_planned"])

    def test_about_cli_prints_final_notice(self):
        output = io.StringIO()
        with mock.patch.object(termicore.sys, "argv", ["termicore", "--about"]), \
             redirect_stdout(output):
            result = termicore.cli()
        self.assertEqual(result, 0)
        self.assertIn("TermiCore 7.1.0 FINAL", output.getvalue())
        self.assertIn("FROZEN", output.getvalue())


    def test_doctor_data_is_structured_read_only_and_summarized(self):
        data = termicore.doctor_data()
        self.assertEqual(data["application"], "TermiCore")
        self.assertEqual(data["version"], "7.1.0")
        self.assertEqual(data["release"]["project_status"], "FROZEN")
        self.assertTrue(data["read_only"])
        self.assertIn(data["overall_status"], {"OK", "WARN", "FAIL"})
        self.assertEqual(sum(data["summary"].values()), len(data["checks"]))
        self.assertTrue(all({"name", "status", "detail"} <= set(item) for item in data["checks"]))

    def test_doctor_json_cli_flag_is_registered(self):
        with mock.patch.object(termicore.sys, "argv", ["termicore", "--doctor-json"]):
            args = termicore.parse_args()
        self.assertTrue(args.doctor_json)


    def test_doctor_json_cli_emits_parseable_json(self):
        output = io.StringIO()
        with mock.patch.object(termicore.sys, "argv", ["termicore", "--doctor-json"]), \
             redirect_stdout(output):
            result = termicore.cli()
        payload = json.loads(output.getvalue())
        self.assertEqual(result, 0)
        self.assertEqual(payload["version"], "7.1.0")
        self.assertEqual(payload["application"], "TermiCore")

    def test_doctor_lines_include_summary_and_read_only_notice(self):
        lines = termicore.doctor_lines()
        self.assertTrue(any(line.startswith("Overall status:") for line in lines))
        self.assertTrue(any("No system settings were changed" in line for line in lines))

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
        self.assertEqual(data["application_version"], "7.1.0")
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

    def test_ssh_check_reports_hardened_effective_settings(self):
        output = "permitrootlogin no\npasswordauthentication no\nmaxauthtries 4\n"
        with mock.patch.object(termicore, "have", return_value=True), \
             mock.patch.object(termicore, "run_capture", return_value=output):
            result = termicore.ssh_security_check()
        self.assertEqual(result["status"], "OK")
        self.assertIn("root login disabled", result["detail"])

    def test_ssh_check_warns_on_root_and_password_authentication(self):
        output = "permitrootlogin yes\npasswordauthentication yes\nmaxauthtries 8\n"
        with mock.patch.object(termicore, "have", return_value=True), \
             mock.patch.object(termicore, "run_capture", return_value=output):
            result = termicore.ssh_security_check()
        self.assertEqual(result["status"], "WARN")
        self.assertIn("PermitRootLogin=yes", result["detail"])
        self.assertIn("PasswordAuthentication=yes", result["detail"])

    def test_ssh_check_handles_missing_server(self):
        with mock.patch.object(termicore, "have", return_value=False):
            result = termicore.ssh_security_check()
        self.assertEqual(result["status"], "INFO")
        self.assertIn("not installed", result["detail"])

    def test_health_snapshot_includes_ssh_baseline(self):
        with mock.patch.object(termicore, "temperature_text", return_value="Unavailable"), \
             mock.patch.object(termicore, "battery_text", return_value="No battery detected"), \
             mock.patch.object(termicore, "service_manager", return_value=None), \
             mock.patch.object(termicore, "ssh_security_check", return_value={"status": "WARN", "detail": "password authentication enabled"}), \
             mock.patch.object(termicore, "firewall_health", return_value=("INFO", "not detected")):
            checks = termicore.health_snapshot_data()
        ssh = next(item for item in checks if item["name"] == "SSH server baseline")
        self.assertEqual(ssh["status"], "WARN")
        self.assertIn("password authentication", ssh["detail"])

    def test_support_bundle_redacts_common_identifiers_and_omits_logs(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "support.zip"
            report = {
                "application_version": "6.0.0",
                "system": {"hostname": "test-host", "address": "192.0.2.44", "contact": "person@example.test"},
            }
            with mock.patch.object(termicore, "report_data", return_value=report), \
                 mock.patch.object(termicore, "dashboard_lines", return_value=["Host test-host", "IP 192.0.2.44"]), \
                 mock.patch.object(termicore, "health_report_lines", return_value=["Health OK"]), \
                 mock.patch.object(termicore, "doctor_lines", return_value=["Doctor OK"]), \
                 mock.patch.object(termicore, "network_diagnostics_lines", return_value=["DNS 192.0.2.44"]), \
                 mock.patch.object(termicore.socket, "gethostname", return_value="test-host"), \
                 mock.patch.dict(termicore.os.environ, {"USER": "demo-user"}):
                saved = termicore.export_support_bundle(target)
            import zipfile
            with zipfile.ZipFile(saved) as archive:
                names = set(archive.namelist())
                combined = "\n".join(archive.read(name).decode("utf-8") for name in names)
            self.assertIn("README.txt", names)
            self.assertIn("system-report.json", names)
            self.assertNotIn("journal.log", names)
            self.assertNotIn("192.0.2.44", combined)
            self.assertNotIn("person@example.test", combined)
            self.assertIn("<IP_ADDRESS>", combined)
            self.assertIn("<EMAIL>", combined)


    def test_ports_cli_flag_is_registered(self):
        with mock.patch.object(termicore.sys, "argv", ["termicore", "--ports"]):
            args = termicore.parse_args()
        self.assertTrue(args.ports)

    def test_listener_parser_classifies_ipv4_bind_scopes(self):
        sample = (
            'tcp LISTEN 0 128 0.0.0.0:22 0.0.0.0:* users:(("sshd",pid=100,fd=3))\n'
            'tcp LISTEN 0 128 127.0.0.1:631 0.0.0.0:* users:(("cupsd",pid=200,fd=5))\n'
            'udp UNCONN 0 0 192.0.2.10:5353 0.0.0.0:*\n'
        )
        rows = termicore.parse_listener_rows(sample)
        self.assertEqual([row["scope"] for row in rows], ["WILDCARD", "LOOPBACK", "INTERFACE"])
        self.assertEqual(rows[0]["port"], "22")
        self.assertIn("sshd", rows[0]["process"])

    def test_listener_parser_handles_ipv6_and_skips_malformed_rows(self):
        sample = (
            'tcp LISTEN 0 128 [::]:443 [::]:* users:(("https",pid=5,fd=3))\n'
            'tcp LISTEN 0 128 [::1]:631 [::]:*\n'
            'not-a-socket\n'
        )
        rows = termicore.parse_listener_rows(sample)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["scope"], "WILDCARD")
        self.assertEqual(rows[1]["scope"], "LOOPBACK")
        self.assertEqual(rows[0]["port"], "443")

    def test_listener_parser_caps_results(self):
        sample = "".join(
            f"tcp LISTEN 0 10 127.0.0.1:{port} 0.0.0.0:*\n" for port in range(1000, 1020)
        )
        self.assertEqual(len(termicore.parse_listener_rows(sample, limit=4)), 4)

    def test_port_audit_explains_wildcard_is_not_public_reachability(self):
        output = 'tcp LISTEN 0 128 0.0.0.0:22 0.0.0.0:* users:(("sshd",pid=100,fd=3))'
        with mock.patch.object(termicore, "have", return_value=True), \
             mock.patch.object(termicore, "run_capture", return_value=output):
            lines = termicore.port_audit_lines()
        self.assertTrue(any("WILDCARD" in line for line in lines))
        self.assertTrue(any("not automatically Internet-accessible" in line for line in lines))
        self.assertTrue(any("No sockets" in line for line in lines))

    def test_port_audit_handles_missing_ss(self):
        with mock.patch.object(termicore, "have", return_value=False):
            lines = termicore.port_audit_lines()
        self.assertTrue(any("iproute2" in line for line in lines))

    def test_support_bundle_contains_redacted_listening_port_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "support.zip"
            with mock.patch.object(termicore, "report_data", return_value={"application_version": "6.2.0"}), \
                 mock.patch.object(termicore, "dashboard_lines", return_value=["Host demo-host"]), \
                 mock.patch.object(termicore, "health_report_lines", return_value=["Health OK"]), \
                 mock.patch.object(termicore, "doctor_lines", return_value=["Doctor OK"]), \
                 mock.patch.object(termicore, "network_diagnostics_lines", return_value=["DNS 192.0.2.7"]), \
                 mock.patch.object(termicore, "port_audit_lines", return_value=["Listener 192.0.2.7:22"]), \
                 mock.patch.object(termicore.socket, "gethostname", return_value="demo-host"), \
                 mock.patch.dict(termicore.os.environ, {"USER": "demo-user"}):
                saved = termicore.export_support_bundle(target)
            import zipfile
            with zipfile.ZipFile(saved) as archive:
                self.assertIn("listening-ports.txt", archive.namelist())
                content = archive.read("listening-ports.txt").decode("utf-8")
            self.assertNotIn("192.0.2.7", content)
            self.assertIn("<IP_ADDRESS>", content)

    def test_tls_host_validation_accepts_dns_ipv4_and_ipv6(self):
        self.assertEqual(termicore._normalize_tls_host("Example.COM"), ("example.com", None))
        self.assertEqual(termicore._normalize_tls_host("192.0.2.10"), ("192.0.2.10", None))
        self.assertEqual(termicore._normalize_tls_host("2001:db8::1"), ("2001:db8::1", None))

    def test_tls_host_validation_rejects_invalid_input(self):
        for value in ("", "bad host", "-bad.example", "a..b", "example.com\nss -lntup"):
            with self.subTest(value=value):
                host, error = termicore._normalize_tls_host(value)
                self.assertIsNone(host)
                self.assertTrue(error)

    def test_tls_check_rejects_invalid_port_without_network_access(self):
        with mock.patch.object(termicore.socket, "create_connection") as connect:
            lines = termicore.tls_check_lines("example.com", 70000)
        self.assertTrue(any("Invalid port" in line for line in lines))
        connect.assert_not_called()

    def test_tls_check_reports_certificate_verification_failure(self):
        error = termicore.ssl.SSLCertVerificationError(1, "certificate verify failed")
        error.verify_message = "hostname mismatch"
        with mock.patch.object(termicore, "_normalize_tls_host", return_value=("example.com", None)), \
             mock.patch.object(termicore.ssl, "create_default_context", side_effect=error):
            lines = termicore.tls_check_lines("example.com")
        self.assertTrue(any("certificate verification failed" in line for line in lines))
        self.assertTrue(any("hostname mismatch" in line for line in lines))

    def test_tls_check_rejects_out_of_range_timeout_without_network_access(self):
        with mock.patch.object(termicore.socket, "create_connection") as connect:
            lines = termicore.tls_check_lines("example.com", timeout=30)
        self.assertTrue(any("Timeout must be between" in line for line in lines))
        connect.assert_not_called()

    def test_tls_check_accepts_idna_hostname(self):
        host, error = termicore._normalize_tls_host("münich.example")
        self.assertIsNone(error)
        self.assertEqual(host, "xn--mnich-kva.example")

    def test_tls_cli_options_are_registered(self):
        with mock.patch.object(termicore.sys, "argv", ["termicore", "--tls-check", "example.com", "--tls-port", "8443"]):
            args = termicore.parse_args()
        self.assertEqual(args.tls_check, "example.com")
        self.assertEqual(args.tls_port, 8443)

    def test_tls_check_reports_dns_failure(self):
        with mock.patch.object(termicore.socket, "create_connection", side_effect=termicore.socket.gaierror("not found")):
            lines = termicore.tls_check_lines("missing.example")
        self.assertTrue(any("DNS resolution failed" in line for line in lines))

    def test_tls_check_reports_successful_verified_handshake(self):
        class FakeTLS:
            def __enter__(self):
                return self
            def __exit__(self, *_args):
                return False
            def getpeercert(self):
                return {
                    "subject": ((('commonName', 'example.com'),),),
                    "issuer": ((('commonName', 'Test CA'),),),
                    "subjectAltName": (("DNS", "example.com"),),
                    "notAfter": "Dec 31 23:59:59 2035 GMT",
                }
            def cipher(self):
                return ("TLS_AES_256_GCM_SHA384", "TLSv1.3", 256)
            def getpeername(self):
                return ("192.0.2.10", 443)
            def version(self):
                return "TLSv1.3"
        fake_tls = FakeTLS()
        fake_context = mock.Mock()
        fake_context.wrap_socket.return_value = fake_tls
        with mock.patch.object(termicore.ssl, "create_default_context", return_value=fake_context), \
             mock.patch.object(termicore.socket, "create_connection") as connect:
            connect.return_value.__enter__.return_value = object()
            lines = termicore.tls_check_lines("example.com")
        self.assertTrue(any("handshake and certificate validation succeeded" in line for line in lines))
        self.assertTrue(any("TLSv1.3" in line for line in lines))
        self.assertTrue(any("Test CA" in line for line in lines))
        fake_context.wrap_socket.assert_called_once()

    def test_baseline_data_is_minimized_and_has_check_groups(self):
        data = termicore.baseline_data()
        self.assertEqual(data["application"], "TermiCore")
        self.assertEqual(data["schema_version"], 1)
        self.assertTrue(data["read_only"])
        self.assertTrue({"distribution", "kernel", "architecture", "package_manager"} <= set(data["system"]))
        self.assertNotIn("hostname", data["system"])
        self.assertEqual(set(data["checks"]), {"health", "performance", "diagnostics"})

    def test_save_baseline_writes_valid_private_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "nested" / "baseline.json"
            saved = termicore.save_baseline(target)
            data = json.loads(saved.read_text(encoding="utf-8"))
            self.assertEqual(data["application"], "TermiCore")
            self.assertTrue(saved.exists())
            if os.name == "posix":
                self.assertEqual(saved.stat().st_mode & 0o777, 0o600)

    def test_load_baseline_rejects_wrong_application(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "invalid.json"
            target.write_text(json.dumps({"application": "Other", "schema_version": 1, "system": {}, "checks": {}}))
            with self.assertRaisesRegex(ValueError, "not a TermiCore baseline"):
                termicore.load_baseline(target)

    def test_load_baseline_rejects_unsupported_schema(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "old.json"
            target.write_text(json.dumps({"application": "TermiCore", "schema_version": 99, "system": {}, "checks": {}}))
            with self.assertRaisesRegex(ValueError, "Unsupported baseline schema"):
                termicore.load_baseline(target)

    def test_compare_baseline_detects_system_fact_changes(self):
        before = {
            "application": "TermiCore", "schema_version": 1, "generated_at": "before",
            "system": {"kernel": "6.1", "distribution": "Example Linux"},
            "checks": {"health": {}, "performance": {}, "diagnostics": {}},
        }
        after = {
            "application": "TermiCore", "schema_version": 1, "generated_at": "after",
            "system": {"kernel": "6.2", "distribution": "Example Linux"},
            "checks": {"health": {}, "performance": {}, "diagnostics": {}},
        }
        result = termicore.compare_baseline_data(before, after)
        self.assertTrue(result["changed"])
        self.assertEqual(result["system_change_count"], 1)
        self.assertEqual(result["system_changes"][0]["field"], "kernel")

    def test_compare_baseline_detects_health_status_changes(self):
        before = {
            "application": "TermiCore", "schema_version": 1, "generated_at": "before",
            "system": {}, "checks": {"health": {"Firewall": "OK"}, "performance": {}, "diagnostics": {}},
        }
        after = {
            "application": "TermiCore", "schema_version": 1, "generated_at": "after",
            "system": {}, "checks": {"health": {"Firewall": "WARN"}, "performance": {}, "diagnostics": {}},
        }
        result = termicore.compare_baseline_data(before, after)
        self.assertTrue(result["changed"])
        self.assertEqual(result["check_changes"][0]["before"], "OK")
        self.assertEqual(result["check_changes"][0]["after"], "WARN")

    def test_compare_baseline_reports_no_drift(self):
        baseline = {
            "application": "TermiCore", "schema_version": 1, "generated_at": "same",
            "system": {"kernel": "6.1"},
            "checks": {"health": {"Firewall": "OK"}, "performance": {}, "diagnostics": {}},
        }
        result = termicore.compare_baseline_data(baseline, baseline)
        self.assertFalse(result["changed"])
        self.assertTrue(any("No drift detected" in line for line in termicore.baseline_diff_lines(result)))

    def test_baseline_cli_options_are_registered(self):
        with mock.patch.object(termicore.sys, "argv", ["termicore", "--save-baseline"]):
            args = termicore.parse_args()
        self.assertEqual(args.save_baseline, "")
        with mock.patch.object(termicore.sys, "argv", ["termicore", "--compare-baseline", "base.json"]):
            args = termicore.parse_args()
        self.assertEqual(args.compare_baseline, "base.json")

    def test_save_baseline_cli_writes_requested_path(self):
        output = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "baseline.json"
            with mock.patch.object(termicore.sys, "argv", ["termicore", "--save-baseline", str(target)]), redirect_stdout(output):
                result = termicore.cli()
            self.assertEqual(result, 0)
            self.assertTrue(target.exists())
            self.assertIn("System baseline saved", output.getvalue())

    def test_compare_baseline_cli_returns_one_when_drift_exists(self):
        baseline = {
            "application": "TermiCore", "schema_version": 1, "generated_at": "before",
            "system": {"kernel": "different-kernel"},
            "checks": {"health": {}, "performance": {}, "diagnostics": {}},
        }
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "baseline.json"
            target.write_text(json.dumps(baseline), encoding="utf-8")
            output = io.StringIO()
            current = {
                "application": "TermiCore", "schema_version": 1, "generated_at": "after",
                "system": {"kernel": "current-kernel"},
                "checks": {"health": {}, "performance": {}, "diagnostics": {}},
            }
            with mock.patch.object(termicore.sys, "argv", ["termicore", "--compare-baseline", str(target)]), \
                 mock.patch.object(termicore, "baseline_data", return_value=current), redirect_stdout(output):
                result = termicore.cli()
            self.assertEqual(result, 1)
            self.assertIn("kernel", output.getvalue())

    def test_compare_baseline_cli_returns_two_for_invalid_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "bad.json"
            target.write_text("not json", encoding="utf-8")
            with mock.patch.object(termicore.sys, "argv", ["termicore", "--compare-baseline", str(target)]), \
                 mock.patch("sys.stderr", new_callable=io.StringIO) as stderr:
                result = termicore.cli()
            self.assertEqual(result, 2)
            self.assertIn("Baseline JSON is invalid", stderr.getvalue())

    def test_redactor_hides_home_mac_and_username(self):
        with mock.patch.object(termicore.Path, "home", return_value=Path("/home/demo-user")), \
             mock.patch.object(termicore.socket, "gethostname", return_value="demo-host"), \
             mock.patch.dict(termicore.os.environ, {"USER": "demo-user"}):
            result = termicore.redact_sensitive_text(
                "demo-host /home/demo-user demo-user 02:00:5e:10:00:00 203.0.113.7"
            )
        self.assertNotIn("demo-host", result)
        self.assertNotIn("/home/demo-user", result)
        self.assertNotIn("02:00:5e:10:00:00", result)
        self.assertNotIn("203.0.113.7", result)
        self.assertIn("<HOME>", result)
        self.assertIn("<MAC_ADDRESS>", result)



if __name__ == "__main__":
    unittest.main()
