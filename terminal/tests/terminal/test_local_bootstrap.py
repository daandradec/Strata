"""Strict bootstrap contract, protocol 2 (local fork): setup.py --bootstrap-check / --bootstrap-install.

No real hardware probes, downloads or installations: every hardware reader setup.py has is mocked, and the checkout and
its data folder are temporary directories (<base>/Strata/terminal is setup's ROOT, <base>/Strata-data the data folder).

Run: E:\\Strata\\terminal\\.venv\\Scripts\\python.exe -m unittest terminal/tests/terminal/test_local_bootstrap.py -v
(from E:\\Strata), or the file directly.
"""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

TERMINAL = Path(__file__).resolve().parents[2]
if str(TERMINAL) not in sys.path:
    sys.path.insert(0, str(TERMINAL))
import setup  # noqa: E402
import bootstrap_setup as bootstrap  # noqa: E402

GIB_BALANCED = bootstrap.MIN_RAM_GIB["Balanced"]


class BootstrapTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="strata-bootstrap-contract-")
        self.base = Path(self.temp.name).resolve()
        self.addCleanup(self.cleanup)
        self.checkout, self.data = self.base / "Strata", self.base / "Strata-data"
        self.root = self.checkout / "terminal"
        self.root.mkdir(parents=True)
        self.data.mkdir()
        (self.data / ".git").mkdir()
        (self.data / ".git/config").write_text("keep git")
        (self.data / "extension.ts").write_text("keep extension")
        self.gpu = dict(index=0, name="mock RTX", vram_gb=16.0, arch="120", driver="600.0")
        patches = {
            "ROOT": self.root, "WIN": True, "ram_gb": mock.Mock(return_value=64.0),
            "cpu_info": mock.Mock(return_value=("mock CPU", True, False)),
            "page_file_gb": mock.Mock(return_value=32), "gpus": mock.Mock(return_value=[self.gpu]),
            "amd_gpus": mock.Mock(return_value=[]),
        }
        patcher = mock.patch.multiple(setup, **patches)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(setattr, setup, "BOOTSTRAP_STRICT", False)
        self.addCleanup(setattr, setup, "BOOTSTRAP_DATA_DIR", None)
        machine = mock.patch.object(bootstrap.platform, "machine", return_value="AMD64")
        machine.start()
        self.addCleanup(machine.stop)
        env = mock.patch.dict(bootstrap.os.environ, {}, clear=False)
        env.start()
        self.addCleanup(env.stop)
        bootstrap.os.environ.pop("STRATA_SKIP_SHA256", None)

    def cleanup(self):
        if not self.base.name.startswith("strata-bootstrap-contract-"):
            raise RuntimeError("Unexpected temporary cleanup path")
        self.temp.cleanup()

    def snapshot(self):
        return {str(p.relative_to(self.base)): (p.read_bytes() if p.is_file() else None) for p in self.base.rglob("*")}

    def check(self, model=bootstrap.DEFAULT_MODEL, directory=None):
        return bootstrap.check(setup, str(directory or self.data), model)

    def main(self, *args):
        output = io.StringIO()
        with mock.patch.object(sys, "argv", ["setup.py", *args]), contextlib.redirect_stdout(output):
            code = setup.main()
        return code, output.getvalue()

    def main_stopped(self, *args):
        """main() that ends in fail() / ap.error(): (exit code, stdout)."""
        output = io.StringIO()
        with mock.patch.object(sys, "argv", ["setup.py", *args]), contextlib.redirect_stdout(output), \
                contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as stop:
            setup.main()
        return stop.exception.code, output.getvalue()

    def forbid_side_effects(self):
        stack = contextlib.ExitStack()
        for name in ("data_folder", "data_folder_for", "data_folder_in_place", "save_settings", "download",
                     "pip_install", "move_over_old_layout"):
            stack.enter_context(mock.patch.object(setup, name, side_effect=AssertionError(f"{name} forbidden")))
        return stack

    # ---- --bootstrap-check: read-only JSON

    def test_readonly_json_mode_never_calls_data_migration_or_install(self):
        before = self.snapshot()
        with self.forbid_side_effects():
            code, output = self.main("--bootstrap-check", "--data-dir", str(self.data))
        report = json.loads(output)
        self.assertEqual(code, 0, report)
        self.assertTrue(report["ok"], report)
        self.assertEqual((report["protocol"], report["family"], report["model"], report["context"], report["port"]),
                         (2, "qwen4-35b-a3b", "Balanced", 131072, 38181))
        self.assertEqual(report["backend"], "cuda")
        self.assertEqual(before, self.snapshot())

    def test_bootstrap_model_compact_is_reported(self):
        with self.forbid_side_effects():
            code, output = self.main("--bootstrap-check", "--bootstrap-model", "Compact", "--data-dir", str(self.data))
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(output)["model"], "Compact")

    def test_missing_target_is_not_created(self):
        target = self.base / "missing"
        self.assertFalse(self.check(directory=target)["ok"])
        self.assertFalse(target.exists())

    def test_relative_data_dir_is_refused(self):
        report = self.check(directory="Strata-data")
        self.assertFalse(report["ok"])
        self.assertIn("absolute", report["errors"][0])

    def test_another_parent_or_same_directory_is_refused(self):
        nested = self.root / "data"
        nested.mkdir()
        for directory in (self.checkout, self.base, self.root, nested):
            with self.subTest(directory=directory):
                self.assertFalse(self.check(directory=directory)["ok"])

    def test_ram_thresholds_per_model(self):
        self.assertTrue(self.check("Balanced")["ok"])                  # 64 GiB
        setup.ram_gb.return_value = 32
        code, output = self.main("--bootstrap-check", "--data-dir", str(self.data))
        self.assertEqual(code, 1)
        self.assertIn(f"{GIB_BALANCED} GiB of physical RAM", json.loads(output)["errors"][0])
        self.assertTrue(self.check("Compact")["ok"])                   # 32 GiB is enough for Compact
        setup.ram_gb.return_value = 16
        self.assertFalse(self.check("Compact")["ok"])

    def test_gpu_threshold_does_not_silently_reduce_context(self):
        self.assertTrue(self.check()["ok"])                            # 16 GiB
        self.gpu["vram_gb"] = 8
        report = self.check()
        self.assertFalse(report["ok"])
        self.assertEqual(report["context"], 131072)
        self.assertIn("12 GB-class", report["errors"][0])

    def test_old_driver_or_experimental_gpu_is_refused(self):
        for updates in (dict(driver="500.0"), dict(arch="60")):
            with self.subTest(updates=updates):
                setup.gpus.return_value = [{**self.gpu, **updates}]
                self.assertFalse(self.check()["ok"])

    def test_avx2_and_page_file_are_checked(self):
        setup.cpu_info.return_value = ("mock", False, False)
        self.assertFalse(self.check()["ok"])
        setup.cpu_info.return_value = ("mock", True, False)
        setup.page_file_gb.return_value = 1
        self.assertFalse(self.check()["ok"])

    def test_supported_discrete_amd_is_selected_when_no_nvidia(self):
        setup.gpus.return_value = []
        setup.amd_gpus.return_value = [dict(index=1, name="mock Radeon", arch="gfx1100", vram_gb=24)]
        report = self.check()
        self.assertTrue(report["ok"], report)
        self.assertEqual((report["backend"], report["gpu"]), ("hip", 1))

    def test_hardware_failure_is_reported_not_raised(self):
        setup.gpus.side_effect = RuntimeError("nvidia-smi crashed")
        report = self.check()
        self.assertFalse(report["ok"])
        self.assertIn("RuntimeError", report["errors"][0])

    def test_non_windows_never_probes_hardware(self):
        setup.WIN = False
        self.assertFalse(self.check()["ok"])
        setup.gpus.assert_not_called()
        setup.ram_gb.assert_not_called()

    def test_engine_verification_bypass_is_not_inherited_silently(self):
        bootstrap.os.environ["STRATA_SKIP_SHA256"] = "1"
        self.assertFalse(self.check()["ok"])
        setup.gpus.assert_not_called()

    def test_unknown_model_is_refused_by_check(self):
        self.assertFalse(self.check("Ultra")["ok"])

    # ---- argument rules

    def test_extra_flags_cannot_override_the_fixed_profile(self):
        for mode in ("--bootstrap-install", "--bootstrap-check"):
            for extra in (("--model", "Q2_0"), ("--yes",), ("--host", "0.0.0.0"), ("--inspect", "file.gguf"),
                          ("--family", "qwen"), ("--context", "65536"), ("--port", "8080")):
                with self.subTest(mode=mode, extra=extra), self.forbid_side_effects(), \
                        contextlib.redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit) as stop:
                    self.main(mode, "--data-dir", str(self.data), *extra)
                self.assertEqual(stop.exception.code, 2)
                self.assertIn("bootstrap modes accept only", err.getvalue())
        self.assertEqual(list(self.root.iterdir()), [])

    def test_invalid_bootstrap_model_is_rejected(self):
        for value in ("Ultra", "balanced", "Q2_0"):
            with self.subTest(value=value), contextlib.redirect_stderr(io.StringIO()) as err, \
                    self.assertRaises(SystemExit) as stop:
                self.main("--bootstrap-check", "--bootstrap-model", value, "--data-dir", str(self.data))
            self.assertEqual(stop.exception.code, 2)
            self.assertIn("invalid choice", err.getvalue())

    def test_bootstrap_model_needs_a_bootstrap_mode(self):
        with contextlib.redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit) as stop:
            self.main("--bootstrap-model", "Compact")
        self.assertEqual(stop.exception.code, 2)
        self.assertIn("--bootstrap-model", err.getvalue())

    def test_check_and_install_are_mutually_exclusive(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as stop:
            self.main("--bootstrap-check", "--bootstrap-install", "--data-dir", str(self.data))
        self.assertEqual(stop.exception.code, 2)

    # ---- --bootstrap-install

    def test_install_refuses_when_check_fails_before_any_write(self):
        setup.ram_gb.return_value = 8
        before = self.snapshot()
        with self.forbid_side_effects():
            code, out = self.main_stopped("--bootstrap-install", "--data-dir", str(self.data))
        self.assertEqual(code, 1)
        self.assertIn("physical RAM", out)
        self.assertEqual(before, self.snapshot())
        self.assertFalse(setup.BOOTSTRAP_STRICT)

    def test_install_mode_does_not_migrate_or_write_user_settings(self):
        # Stop at the first normal hardware probe after profile preparation, before any package/engine/model step.
        report = self.check("Compact")
        seen = {}

        def stop():
            seen["strict"], seen["data"] = setup.BOOTSTRAP_STRICT, setup.BOOTSTRAP_DATA_DIR
            raise RuntimeError("stop before installation")
        with mock.patch.object(bootstrap, "check", return_value=report) as check, self.forbid_side_effects(), \
                mock.patch.object(setup, "gpus", side_effect=stop):
            with self.assertRaisesRegex(RuntimeError, "stop before installation"):
                self.main("--bootstrap-install", "--bootstrap-model", "Compact", "--data-dir", str(self.data))
        self.assertEqual(check.call_args.args[2], "Compact")
        self.assertEqual(seen, {"strict": True, "data": self.data.resolve()})
        self.assertEqual((self.data / ".git/config").read_text(), "keep git")
        self.assertEqual(list(self.root.iterdir()), [])

    def test_apply_selects_only_the_fixed_profile(self):
        args = mock.Mock(data_dir=str(self.data))
        bootstrap.apply(setup, args, self.check("Compact"))
        self.assertEqual((args.family, args.model, args.context, args.port, args.host, args.browser),
                         ("qwen4-35b-a3b", "Compact", 131072, 38181, "127.0.0.1", False))
        self.assertEqual((args.yes, args.setup, args.no_start, args.vision, args.mtp, args.parallel),
                         (True, True, True, "no", "on", 1))
        self.assertEqual((args.backend, args.gpu, args.cuda), ("cuda", "0", "13"))
        self.assertEqual(Path(args.models_dir), self.data / "models")
        failed = self.check("Compact")
        failed.update(ok=False, errors=["x"])
        with self.assertRaises(ValueError):
            bootstrap.apply(setup, mock.Mock(data_dir=str(self.data)), failed)

    def test_private_or_executable_config_is_preserved(self):
        for model in bootstrap.MODELS:
            target = self.root / bootstrap.generated_names(model)[0]
            for key in bootstrap.PRIVATE_KEYS:
                with self.subTest(model=model, key=key):
                    original = json.dumps({key: "synthetic customization"}).encode()
                    target.write_bytes(original)
                    with self.forbid_side_effects():
                        code, out = self.main_stopped("--bootstrap-install", "--bootstrap-model", model,
                                                      "--data-dir", str(self.data))
                    self.assertEqual(code, 1)
                    self.assertIn(f"existing {target.name} has private/executable customizations", out)
                    self.assertEqual(target.read_bytes(), original)
                    self.assertFalse(setup.BOOTSTRAP_STRICT)
            target.unlink()

    def test_unreadable_config_is_preserved(self):
        target = self.root / bootstrap.generated_names("Balanced")[0]
        for original in (b"{not json", b"[1, 2]"):
            with self.subTest(original=original):
                target.write_bytes(original)
                with self.forbid_side_effects():
                    code, out = self.main_stopped("--bootstrap-install", "--data-dir", str(self.data))
                self.assertEqual(code, 1)
                self.assertRegex(out, "unreadable|private/executable")
                self.assertEqual(target.read_bytes(), original)

    # ---- generated files

    def test_generated_names_match_setup_tags(self):
        self.assertEqual(bootstrap.generated_names("Balanced"),
                         ("strata-qwen4-35b-a3b-balanced.json", "run-qwen4-35b-a3b-balanced.bat"))
        self.assertEqual(bootstrap.generated_names("Compact"),
                         ("strata-qwen4-35b-a3b-compact.json", "run-qwen4-35b-a3b-compact.bat"))

    def test_generated_bytes_are_journaled_before_atomic_replacement(self):
        state = self.data / ".install-state"
        state.mkdir()
        journal = state / "pending.json"
        journal.write_text(json.dumps(dict(protocol=2, fork_dir=str(self.checkout.resolve()),
                                           data_dir=str(self.data.resolve()), expected={})))
        target = self.root / bootstrap.generated_names("Balanced")[0]
        original = bootstrap.atomic
        order = []

        def checked(path, content):
            order.append(Path(path).name)
            if Path(path) == target:
                self.assertEqual(json.loads(journal.read_text())["expected"][target.name],
                                 hashlib.sha256(content).hexdigest())
            return original(path, content)
        with mock.patch.object(bootstrap, "atomic", side_effect=checked):
            bootstrap.write_generated(self.root, self.data, target, b'{"new":true}')
        self.assertEqual(order, ["pending.json", target.name])
        self.assertEqual(target.read_bytes(), b'{"new":true}')

    def test_journal_of_another_protocol_or_checkout_is_refused(self):
        state = self.data / ".install-state"
        state.mkdir()
        journal = state / "pending.json"
        target = self.root / bootstrap.generated_names("Balanced")[0]
        for record in (dict(protocol=1, fork_dir=str(self.checkout.resolve()), data_dir=str(self.data.resolve())),
                       dict(protocol=2, fork_dir=str(self.root.resolve()), data_dir=str(self.data.resolve()))):
            with self.subTest(record=record):
                journal.write_text(json.dumps({**record, "expected": {}}))
                with self.assertRaisesRegex(ValueError, "Unexpected bootstrap transaction"):
                    bootstrap.write_generated(self.root, self.data, target, b"{}")
                self.assertFalse(target.exists())

    def test_only_the_generated_files_in_root_are_written(self):
        for path in (self.root / "strata-iq3_xxs.json", self.checkout / bootstrap.generated_names("Balanced")[0]):
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "Unexpected generated"):
                bootstrap.write_generated(self.root, self.data, path, b"{}")
            self.assertFalse(path.exists())

    def test_strict_write_config_and_run_script_go_through_write_generated(self):
        setup.BOOTSTRAP_STRICT, setup.BOOTSTRAP_DATA_DIR = True, self.data.resolve()
        cfg_name, bat_name = bootstrap.generated_names("Balanced")
        with mock.patch.object(bootstrap, "write_generated", wraps=bootstrap.write_generated) as wrote:
            setup.write_config(self.root / cfg_name, {"port": 38181})
            script = setup.write_run_script("qwen4-35b-a3b-Balanced", self.root / cfg_name, 38181, False)
        self.assertEqual([Path(c.args[2]).name for c in wrote.call_args_list], [cfg_name, bat_name])
        self.assertEqual(script, self.root / bat_name)
        self.assertEqual(json.loads((self.root / cfg_name).read_text())["port"], 38181)
        self.assertTrue(script.read_bytes().startswith(b"@echo off\r\n"))
        self.assertNotIn(b"\r\r\n", script.read_bytes())

    def test_legacy_write_config_does_not_use_write_generated(self):
        with mock.patch.object(bootstrap, "write_generated", side_effect=AssertionError("strict only")):
            setup.write_config(self.root / "strata-iq3_xxs.json", {"port": 8080})
        self.assertEqual(json.loads((self.root / "strata-iq3_xxs.json").read_text())["port"], 8080)

    def open_journal(self):
        state = self.data / ".install-state"
        state.mkdir(exist_ok=True)
        (state / "pending.json").write_text(json.dumps(dict(protocol=2, fork_dir=str(self.checkout.resolve()),
                                                           data_dir=str(self.data.resolve()), expected={})))

    def test_malformed_journal_is_refused_as_unexpected_transaction(self):
        state = self.data / ".install-state"
        state.mkdir()
        target = self.root / bootstrap.generated_names("Balanced")[0]
        base = dict(protocol=2, fork_dir=str(self.checkout.resolve()), data_dir=str(self.data.resolve()))
        for text in ("{not json", "[]", json.dumps(base), json.dumps({**base, "expected": []})):
            with self.subTest(text=text):
                (state / "pending.json").write_text(text)
                with self.assertRaisesRegex(ValueError, "Unexpected bootstrap transaction"):
                    bootstrap.write_generated(self.root, self.data, target, b"{}")
                self.assertFalse(target.exists())

    def test_standalone_strict_install_keeps_a_bak_of_a_replaced_config(self):
        setup.BOOTSTRAP_STRICT, setup.BOOTSTRAP_DATA_DIR = True, self.data.resolve()
        target = self.root / bootstrap.generated_names("Balanced")[0]
        target.write_text('{"port":8081}')
        with contextlib.redirect_stdout(io.StringIO()):
            setup.write_setup_config(target, {"port": 38181})
        self.assertEqual(json.loads(target.with_name(target.name + ".bak").read_text())["port"], 8081)
        self.assertEqual(json.loads(target.read_text())["port"], 38181)

    def test_bootstrap_does_not_dirty_the_legacy_bak_file(self):
        setup.BOOTSTRAP_STRICT, setup.BOOTSTRAP_DATA_DIR = True, self.data.resolve()
        self.open_journal()                                # the companion keeps its own backups
        target = self.root / bootstrap.generated_names("Balanced")[0]
        target.write_text('{"port":8081}')
        backup = target.with_name(target.name + ".bak")
        backup.write_bytes(b"existing backup")
        with contextlib.redirect_stdout(io.StringIO()):
            setup.write_setup_config(target, {"port": 38181})
        self.assertEqual(backup.read_bytes(), b"existing backup")
        self.assertEqual(json.loads(target.read_text())["port"], 38181)
        backup.unlink()
        with contextlib.redirect_stdout(io.StringIO()):
            setup.write_setup_config(target, {"port": 38182})
        self.assertFalse(backup.exists())

    def test_legacy_write_setup_config_still_keeps_a_bak(self):
        target = self.root / "strata-iq3_xxs.json"
        target.write_text('{"port":8081}')
        with contextlib.redirect_stdout(io.StringIO()):
            setup.write_setup_config(target, {"port": 8082})
        self.assertEqual(json.loads(target.with_name(target.name + ".bak").read_text())["port"], 8081)

    # ---- consent

    def test_strict_risk_refuses_explicit_yes_but_legacy_mode_is_unchanged(self):
        setup.BOOTSTRAP_STRICT = True
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()), \
                self.assertRaises(SystemExit):
            setup.confirm_risk("warning", True, True, "unsafe")
        setup.BOOTSTRAP_STRICT = False
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            setup.confirm_risk("warning", True, True, "unsafe")

    def test_main_resets_strict_mode_for_a_normal_run(self):
        setup.BOOTSTRAP_STRICT, setup.BOOTSTRAP_DATA_DIR = True, self.data
        with mock.patch.object(setup.download_source, "save", return_value=self.base / "source.json"):
            code, _ = self.main("--set-source", "huggingface")
        self.assertEqual(code, 0)
        self.assertFalse(setup.BOOTSTRAP_STRICT)
        self.assertIsNone(setup.BOOTSTRAP_DATA_DIR)


if __name__ == "__main__":
    unittest.main()
