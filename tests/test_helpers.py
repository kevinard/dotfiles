import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True

REPO = Path(__file__).resolve().parents[1]
BIN = REPO / "home/dot_local/bin"


def load(name):
    path = BIN / ("executable_" + name)
    loader = importlib.machinery.SourceFileLoader(name.replace("-", "_"), str(path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


class Batteries(unittest.TestCase):
    def setUp(self):
        self.battery = load("check-low-battery")

    def device(self, root, name, **values):
        path = root / name
        path.mkdir()
        for field, value in values.items():
            (path / field).write_text(str(value))

    def test_mixed_charge_and_energy_and_nonstandard_charger_name(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.device(root, "BAT0", type="Battery", status="Discharging", energy_full=40_000_000, energy_now=4_000_000)
            self.device(root, "CMB1", type="Battery", status="Discharging", charge_full=2_000_000,
                        charge_now=1_000_000, voltage_min_design=10_000_000)
            self.assertEqual(self.battery.battery_status(root), (23, True))
            self.device(root, "USB_C", type="USB", online=1)
            self.assertEqual(self.battery.battery_status(root), (23, False))

    def test_alerts_once_at_each_threshold_then_resets_on_charge(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {"XDG_STATE_HOME": temp}), \
                patch.object(self.battery, "subprocess") as commands, \
                patch.object(self.battery, "battery_status", side_effect=[(14, True), (13, True), (4, True), (30, False), (12, True)]):
            for _ in range(5):
                self.battery.main()
            self.assertEqual(commands.run.call_count, 3)


class Brightness(unittest.TestCase):
    def test_identical_models_remain_distinct(self):
        brightness = load("brightness-control")
        output = "Display 1\n Model: Identical\nDisplay 2\n Model: Identical\nInvalid display\n"
        self.assertEqual(brightness.displays(output), ["1", "2"])

    def test_connector_changes_invalidate_fingerprint(self):
        brightness = load("brightness-control")
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            connector = root / "card1-DP-1"
            connector.mkdir()
            status = connector / "status"
            status.write_text("connected")
            before = brightness.topology(root)
            status.write_text("disconnected")
            self.assertNotEqual(before, brightness.topology(root))


class FileActions(unittest.TestCase):
    def test_symlink_names_with_spaces(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "a directory"
            source.mkdir()
            subprocess.run(["python3", str(BIN / "executable_make-symlink"), str(source)], check=True)
            link = source.with_name("a directory (symlink)")
            self.assertEqual(link.resolve(), source)
            # Repeating the action must fail instead of overwriting something.
            result = subprocess.run(["python3", str(BIN / "executable_make-symlink"), str(source)], capture_output=True)
            self.assertNotEqual(result.returncode, 0)


class ProjectLauncher(unittest.TestCase):
    """The Canopa launcher extension, driven through its stdin/stdout protocol."""

    def search(self, root, query):
        config = root / "chezmoi.json"
        config.write_text(json.dumps({"data": {"projectPaths": [str(root / "projects")]}}))
        rendered = subprocess.run(["chezmoi", "--config", str(config), "--source", str(REPO / "home"),
                                   "execute-template", "--file", str(BIN / "executable_launcher-projects.tmpl")],
                                  text=True, capture_output=True, check=True).stdout
        request = json.dumps({"protocol_version": 1, "query": query, "limit": 20})
        response = subprocess.run([sys.executable, "-I", "-c", rendered], input=request,
                                  text=True, capture_output=True, check=True).stdout
        return json.loads(response)["results"]

    def test_project_path_is_one_literal_launch_argument(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            project = root / "projects/project with spaces; echo unwanted"
            project.mkdir(parents=True)
            [result] = self.search(root, "with spaces")
            self.assertEqual(result["actions"][0]["action"],
                             {"type": "launch", "argv": ["footclient", "--working-directory", str(project), "--", "nvim"]})

    def test_prefix_matches_rank_first(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name in ("my-canopa-fork", "canopa", ".canopa-hidden"):
                (root / "projects" / name).mkdir(parents=True)
            self.assertEqual([result["label"] for result in self.search(root, "Canopa")],
                             ["canopa", "my-canopa-fork"])


class FootUrlOpener(unittest.TestCase):
    def setUp(self):
        self.opener = load("foot-open-url")

    def test_file_line_and_column_fragments_open_in_nvim(self):
        self.assertEqual(
            self.opener.command_for("file://myhost/tmp/hello%20world.rs#42:7",
                                    use_client=True, hostname="myhost"),
            ["footclient", "--no-wait", "--", "nvim", "+call cursor(split('42:7',':'))", "--", "/tmp/hello world.rs"],
        )
        self.assertEqual(
            self.opener.command_for("file:///tmp/main.rs#19", use_client=False),
            ["foot", "--", "nvim", "+19", "--", "/tmp/main.rs"],
        )

    def test_plain_path_line_matches_from_regex_mode(self):
        self.assertEqual(
            self.opener.command_for("src/main.rs:42:7", use_client=True, cwd="/repo"),
            ["footclient", "--no-wait", "--", "nvim", "+call cursor(split('42:7',':'))", "--", "/repo/src/main.rs"],
        )
        self.assertEqual(
            self.opener.command_for("/etc/hosts:3", use_client=False),
            ["foot", "--", "nvim", "+3", "--", "/etc/hosts"],
        )

    def test_plain_text_and_non_file_fallbacks(self):
        self.assertEqual(
            self.opener.command_for("file:///tmp/Makefile", use_client=True, text_check=lambda _: True),
            ["footclient", "--no-wait", "--", "nvim", "--", "/tmp/Makefile"],
        )
        self.assertEqual(
            self.opener.command_for("file:///tmp/image.png", use_client=True, text_check=lambda _: False),
            ["xdg-open", "file:///tmp/image.png"],
        )
        self.assertEqual(
            self.opener.command_for("file://other-host/tmp/main.rs#5", use_client=True, hostname="myhost"),
            ["xdg-open", "file://other-host/tmp/main.rs#5"],
        )
        self.assertEqual(
            self.opener.command_for("https://example.com/docs", use_client=True),
            ["xdg-open", "https://example.com/docs"],
        )


class FootThemeSync(unittest.TestCase):
    def setUp(self):
        self.sync = load("foot-theme-sync")

    def test_parses_read_one_and_setting_changed_payloads(self):
        self.assertEqual(self.sync.parse_read_one('{"type":"v","data":[{"type":"u","data":1}]}'), 1)
        self.assertEqual(self.sync.parse_read_one('{"type":"v","data":[{"type":"v","data":{"type":"u","data":2}}]}'), 2)
        self.assertIsNone(self.sync.parse_read_one("not json"))

        changed = json.dumps({
            "type": "signal",
            "interface": "org.freedesktop.portal.Settings",
            "member": "SettingChanged",
            "payload": {"type": "ssv", "data": ["org.freedesktop.appearance", "color-scheme", {"type": "u", "data": 2}]},
        })
        self.assertEqual(self.sync.parse_setting_changed(changed), 2)

        unrelated = json.dumps({
            "type": "signal",
            "interface": "org.freedesktop.portal.Settings",
            "member": "SettingChanged",
            "payload": {"type": "ssv", "data": ["org.freedesktop.appearance", "accent-color", {"type": "u", "data": 1}]},
        })
        self.assertIsNone(self.sync.parse_setting_changed(unrelated))

    def test_maps_schemes_and_signals_only_matching_foot_processes(self):
        import signal as sig

        self.assertEqual(self.sync.signal_for_scheme(1, initial=True), sig.SIGUSR1)
        self.assertEqual(self.sync.signal_for_scheme(2, initial=True), sig.SIGUSR2)
        self.assertIsNone(self.sync.signal_for_scheme(0, initial=True))
        self.assertEqual(self.sync.signal_for_scheme(0, initial=False), sig.SIGUSR2)

        with tempfile.TemporaryDirectory() as temp:
            proc = Path(temp)
            (proc / "101").mkdir()
            (proc / "101/comm").write_text("foot\n")
            (proc / "102").mkdir()
            (proc / "102/comm").write_text("footclient\n")
            (proc / "103").mkdir()
            (proc / "103/comm").write_text("kitty\n")
            (proc / "self").mkdir()

            sent = []
            self.assertTrue(self.sync.apply_scheme(
                2,
                killer=lambda pid, signum: sent.append((pid, signum)),
                pid_finder=lambda: self.sync.foot_pids(proc_root=proc),
            ))
            self.assertEqual(sent, [(101, sig.SIGUSR2)])


class DetectHardware(unittest.TestCase):
    def setUp(self):
        path = REPO / "scripts/detect-hardware"
        loader = importlib.machinery.SourceFileLoader("detect_hardware", str(path))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        self.detect_hardware = module

    def test_detects_thinkpad_t460_only(self):
        with tempfile.TemporaryDirectory() as temp:
            sys_root = Path(temp) / "sys"
            dmi = sys_root / "class/dmi/id"
            dmi.mkdir(parents=True)
            (sys_root / "class/power_supply").mkdir(parents=True)
            (sys_root / "class/drm").mkdir(parents=True)
            cpuinfo = Path(temp) / "cpuinfo"
            cpuinfo.write_text("vendor_id\t: GenuineIntel\n")

            (dmi / "sys_vendor").write_text("LENOVO\n")
            (dmi / "product_name").write_text("20FNCTO1WW\n")
            (dmi / "product_version").write_text("ThinkPad T460\n")
            self.assertEqual(self.detect_hardware.detect(sys_root, cpuinfo)["machineProfile"], "t460")

            (dmi / "product_version").write_text("ThinkPad T460s\n")
            self.assertEqual(self.detect_hardware.detect(sys_root, cpuinfo)["machineProfile"], "none")


class T3CodeSettings(unittest.TestCase):
    T3_DIR = REPO / "home/private_dot_t3/private_userdata"

    def run_modify(self, name, stdin):
        result = subprocess.run(
            [sys.executable, str(self.T3_DIR / name)],
            input=stdin, text=True, capture_output=True, check=True,
        )
        return result.stdout

    def test_settings_creates_merges_providers_and_preserves_noop_format(self):
        created = json.loads(self.run_modify("modify_settings.json", ""))
        self.assertEqual(created["defaultModelSelection"]["instanceId"], "claudeAgent")
        self.assertEqual(created["providerInstances"]["antigravity"]["enabled"], True)

        existing = {
            "providerDisplayNamesMigrated": True,
            "idleCompaction": "never",
            "providerInstances": {
                "antigravity": {"driver": "antigravity", "enabled": False, "customField": "keep"},
                "localOllama": {"driver": "ollama", "enabled": True},
            },
        }
        merged = json.loads(self.run_modify("modify_settings.json", json.dumps(existing)))
        self.assertTrue(merged["providerDisplayNamesMigrated"])
        self.assertEqual(merged["idleCompaction"], "onReturn")
        self.assertEqual(merged["providerInstances"]["antigravity"]["enabled"], True)
        self.assertEqual(merged["providerInstances"]["antigravity"]["customField"], "keep")
        self.assertEqual(merged["providerInstances"]["localOllama"], {"driver": "ollama", "enabled": True})

        # Unchanged managed values preserve exact input formatting (no diff churn).
        custom_formatted = json.dumps(merged, separators=(",", ":"))
        self.assertEqual(self.run_modify("modify_settings.json", custom_formatted), custom_formatted)

    def test_client_settings_preserves_machine_local_keys_and_replaces_tagged_unions(self):
        created = json.loads(self.run_modify("modify_client-settings.json", ""))
        self.assertEqual(created["diffLayout"], "stacked")
        self.assertNotIn("voiceMicrophones", created)

        existing = {
            "onboardingCompletedAt": "2026-11-16T20:15:51.958Z",
            "voiceMicrophones": [{"kind": "device", "deviceId": "hw-123"}],
            "browserDefaultViewport": {"_tag": "custom", "width": 800, "height": 600},
            "notificationMode": "all",
        }
        merged = json.loads(self.run_modify("modify_client-settings.json", json.dumps(existing)))
        self.assertEqual(merged["onboardingCompletedAt"], "2026-11-16T20:15:51.958Z")
        self.assertEqual(merged["voiceMicrophones"], [{"kind": "device", "deviceId": "hw-123"}])
        self.assertEqual(merged["browserDefaultViewport"], {"_tag": "fill"})
        self.assertEqual(merged["notificationMode"], "off")

        custom_formatted = json.dumps(merged, indent=4)
        self.assertEqual(self.run_modify("modify_client-settings.json", custom_formatted), custom_formatted)


if __name__ == "__main__":
    unittest.main()
