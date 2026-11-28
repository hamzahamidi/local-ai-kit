import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from local_ai_toolbox import cli, lifecycle
from local_ai_toolbox.service import ToolboxError


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.catalog = {entry["id"]: entry for entry in cli.load_registry()["models"]}
        self.lock = lifecycle.snapshot_lock(self.catalog, ["qwen35-light", "qwen38-main"])

    def test_lock_records_exact_files_and_runtime_for_both_models(self):
        self.assertEqual(len(self.lock["models"]), 2)
        self.assertEqual([entry["id"] for entry in self.lock["runtimes"]], ["mlx"])
        for model in self.lock["models"]:
            item = self.catalog[model["id"]]
            self.assertEqual(item["revision"], model["revision"])
            self.assertEqual(set(item["files"]), model["sha256"].keys())
            self.assertFalse(any("/Users/" in value for value in model["sha256"]))

    def test_untrusted_lock_cannot_select_a_different_revision(self):
        edited = json.loads(json.dumps(self.lock))
        edited["models"][0]["revision"] = "a" * 40
        self.assertEqual(lifecycle.compare_pins(edited, self.lock)["models_changed"], ["qwen35-light"])
        with patch.object(lifecycle, "runtime_state") as check_runtime:
            with self.assertRaisesRegex(ToolboxError, "Lock differs"):
                lifecycle.restore_plan(self.catalog, edited)
            check_runtime.assert_not_called()

    def test_runtime_pin_change_is_reported_and_requires_the_matching_checkout(self):
        target = lifecycle.snapshot_lock(self.catalog, ["qwen35-light", "birefnet-general-onnx"])
        previous = json.loads(json.dumps(target))
        rembg = next(runtime for runtime in previous["runtimes"] if runtime["id"] == "rembg")
        rembg["requirements_sha256"] = "a" * 64

        plan = lifecycle.compare_pins(previous, target)
        self.assertEqual(plan["models_changed"], [])
        self.assertEqual(plan["runtimes_changed"], ["rembg"])
        self.assertEqual(plan["target_lock"], target)
        with patch.object(lifecycle, "runtime_state") as check_runtime:
            with self.assertRaisesRegex(ToolboxError, "matching checkout"):
                lifecycle.restore_plan(self.catalog, previous)
            check_runtime.assert_not_called()

    def test_offline_missing_model_fails_before_installation(self):
        plan = {
            "hardware": {"platform": "darwin", "architecture": "arm64", "memory_bytes": 48 * 1024**3},
            "model_bytes_reserved": 1, "runtimes": {"mlx": "missing"},
        }
        with (
            patch.object(lifecycle, "restore_plan", return_value=plan),
            patch.object(lifecycle, "resource_lock"),
            patch.object(lifecycle, "install_runtime") as install,
            patch.object(lifecycle, "download_model") as download,
            self.assertRaisesRegex(ToolboxError, "snapshots to be cached"),
        ):
            lifecycle.apply_lock(self.catalog, self.lock, offline=True)
        install.assert_not_called()
        download.assert_not_called()

    def test_existing_lock_is_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "export.lock.json"
            lifecycle.write_lock(path, self.lock)
            self.assertEqual(lifecycle.read_lock(path), self.lock)
            with self.assertRaisesRegex(ToolboxError, "already exists"):
                lifecycle.write_lock(path, {"different": True})
            self.assertEqual(lifecycle.read_lock(path), self.lock)

    def test_explicit_model_download_clears_both_offline_aliases_and_credentials(self):
        model = self.catalog["qwen35-light"]
        with (
            patch.dict("os.environ", {
                "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "HF_TOKEN": "test-secret",
            }),
            patch.object(lifecycle.subprocess, "run") as run,
        ):
            lifecycle.download_model(model)
        command = run.call_args.args[0]
        env = run.call_args.kwargs["env"]
        for key in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "HF_TOKEN"):
            self.assertNotIn(key, env)
        self.assertEqual(env["HF_HUB_DISABLE_IMPLICIT_TOKEN"], "1")
        self.assertEqual(command[command.index("--revision") + 1], model["revision"])
        self.assertEqual(command[-len(model["files"]):], model["files"])
