"""Regression tests for the Portable integration. No system changes or real reboots."""

from pathlib import Path
import shutil
import tempfile
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from app import wsl_installer as wi

ROOT = Path(__file__).resolve().parents[1]


class TestPortable(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.work = Path(td.name)
        self.setup = wi.WslAutoInstaller(str(self.work), str(self.work / "runs"))

    def test_portable_assets_present(self):
        core_assets = [
            "PhenoBSA.exe", "Launch_PhenoBSA_Debug.bat", "app/static/guide.js", "app/static/guide.css",
            "app/upstream_fast.sh", "app/data/cloned_genes_kb.json.gz",
            "scripts/wsl_setup/setup_bioenv.sh", "scripts/wsl_setup/post_reboot_setup_wsl.ps1",
        ]
        # Lite edition intentionally omits the bundled runtime/ folder; Portable edition includes it.
        if (ROOT / "runtime").is_dir():
            core_assets.extend(("runtime/python.exe", "runtime/python312.dll"))
        for rel in core_assets:
            self.assertGreater((ROOT / rel).stat().st_size, 0)
        self.assertEqual(len(list((ROOT / "vendor/MutMap-master/example").glob("*.fastq.gz"))), 4)
        self.assertEqual(len(list((ROOT / "sample_data").glob("*.vcf.gz"))), 3)

    def test_active_setup_does_not_start_twice_or_hang(self):
        self.setup._running = True
        self.setup._state["state"] = "running"
        statuses = []
        with patch.object(self.setup, "_worker") as work:
            second = threading.Thread(target=lambda: statuses.append(self.setup.start()), daemon=True)
            second.start()
            second.join(2)
            self.assertFalse(second.is_alive())
            self.assertEqual(statuses[0]["state"], "running")
            work.assert_not_called()

    def test_virtualization_status(self):
        for hv, flag, vendor, fw, expected in [
            ("True", "False", "GenuineIntel", "UEFI", True),
            ("False", "False", "AuthenticAMD", "Legacy", False),
            ("False", "True", "GenuineIntel", "UEFI", True),
            ("", "", "Unknown", "", None),
        ]:
            reply = SimpleNamespace(stdout=f"HV={hv}|VFE={flag}|MFR={vendor}|FW={fw}")
            with patch.object(wi, "sys", SimpleNamespace(platform="win32")), \
                    patch.object(wi.subprocess, "run", return_value=reply):
                result = wi.probe_bios_virtualization()
                self.assertIs(result["enabled"], expected)
                if vendor == "AuthenticAMD":
                    self.assertIn("SVM", result["bios_option_hint"])
                    self.assertIs(result["is_uefi"], False)

    def test_firmware_off_pauses_before_installation(self):
        with patch.object(wi, "sys", SimpleNamespace(platform="win32")), \
                patch.object(wi, "detect_upstream_env", return_value={"can_run_wsl":False}), \
                patch.object(wi, "probe_bios_virtualization", return_value={"enabled":False}), \
                patch.object(wi, "choose_best_wsl_drive") as choose, \
                patch.object(wi, "reboot_to_uefi_bios") as reboot:
            self.setup._worker("mutmap")
            self.assertEqual(self.setup.get_status()["state"], "bios_required")
            choose.assert_not_called()
            reboot.assert_not_called()

    def test_fastp_repair_and_recheck(self):
        shutil.copytree(ROOT/"scripts/wsl_setup", self.work/"scripts/wsl_setup")
        initial = dict(wsl_distros=["Example"], can_run_wsl=True, wsl_ready=True,
                       tools={"minibwa": True, "fastp": False})
        for final_fastp in (False,True):
            final = {**initial, "tools": {**initial["tools"], "fastp": final_fastp}}
            with patch.object(wi, "sys", SimpleNamespace(platform="win32")), \
                    patch.object(wi, "detect_upstream_env", side_effect=[initial, final]), \
                    patch.object(wi, "probe_bios_virtualization", return_value={"enabled": True}), \
                    patch.object(wi, "probe_windows_wsl_features", return_value={}), \
                    patch.object(wi, "choose_best_wsl_drive", return_value=("F:",400)), \
                    patch.object(wi, "find_cached_file", return_value="/tmp/example with spaces.sh"), \
                    patch.object(self.setup, "_run_stream", return_value=0) as runner:
                self.setup._worker("mutmap")
                runner.assert_called_once()
                self.assertIn(b"setup_bioenv.sh",runner.call_args.kwargs["input_bytes"])
                st = self.setup.get_status()
                self.assertEqual(st["state"], "done" if final_fastp else "error")
                if not final_fastp:
                    self.assertIn("fastp", st["error"])

    def test_reboot_requires_local_confirmation_and_active_prompt(self):
        from app import main
        from fastapi import HTTPException, Request
        origin = "http://127.0.0.1:18765"

        def request(site, confirmed):
            headers=[(b"host", b"127.0.0.1:18765"), (b"origin", site.encode())]
            if confirmed:
                headers.append((b"x-phenobsa-confirm", b"uefi-restart"))
            return Request({"type":"http","scheme":"http","path":"/api/upstream/setup/reboot-bios",
                            "headers": headers,"method":"POST","query_string":b""})
        with patch.object(main, "reboot_to_uefi_bios", return_value={"ok":True}) as action, \
                patch.object(main.wsl_installer, "get_status", return_value={"state":"idle"}) as status:
            for site, confirmed, expected in [("https://other.invalid",True,403),
                                               (origin,False,403),(origin,True,409)]:
                with self.assertRaises(HTTPException) as caught:
                    main.api_upstream_setup_reboot_bios(request(site,confirmed))
                self.assertEqual(caught.exception.status_code,expected)
            action.assert_not_called()
            status.return_value={"state":"bios_required"}
            self.assertTrue(main.api_upstream_setup_reboot_bios(request(origin,True))["ok"])
            action.assert_called_once_with(delay_seconds=5)


if __name__ == "__main__":
    unittest.main()
