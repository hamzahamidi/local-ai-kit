import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from local_ai_toolbox import cli


class RegistryTests(unittest.TestCase):
    def test_manifest_has_unique_pinned_models_and_exact_size(self):
        registry = cli.load_registry()
        models = registry["models"]
        model_ids = [model["id"] for model in models]

        self.assertEqual(len(model_ids), len(set(model_ids)))
        self.assertEqual(
            set(model_ids),
            {
                "qwen35-light",
                "qwen38-main",
                "flux2-klein-4b",
                "whisper-large-v3-turbo-q5",
                "voxcpm2-8bit",
                "birefnet-general-onnx",
            },
        )
        self.assertEqual(sum(model["size_bytes"] for model in models), 31444420511)

        for model in models:
            self.assertEqual(len(model["revision"]), 40)
            self.assertTrue(model["files"])
        statuses = {model["id"]: model["status"] for model in models}
        verified = {model_id for model_id, status in statuses.items() if status == "verified_operational"}
        self.assertEqual(verified, {
            "qwen35-light", "qwen38-main", "flux2-klein-4b", "whisper-large-v3-turbo-q5",
            "voxcpm2-8bit", "birefnet-general-onnx",
        })
        self.assertTrue(all(status == "not_installed" for model_id, status in statuses.items() if model_id not in verified))

    def test_loader_rejects_duplicate_ids(self):
        invalid_registry = {
            "schema_version": 1,
            "models": [
                {
                    "id": "duplicate",
                    "repository": "example/model",
                    "revision": "a" * 40,
                    "size_bytes": 1,
                    "files": ["weights.safetensors"],
                    "status": "not_installed",
                },
                {
                    "id": "duplicate",
                    "repository": "example/model",
                    "revision": "b" * 40,
                    "size_bytes": 1,
                    "files": ["weights.safetensors"],
                    "status": "not_installed",
                },
            ],
        }

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "models.json"
            path.write_text(json.dumps(invalid_registry), encoding="utf-8")
            with patch.object(cli, "REGISTRY", path):
                with self.assertRaisesRegex(RuntimeError, "duplicate model ID"):
                    cli.load_registry()

    def test_loader_rejects_paths_that_escape_the_model_directory(self):
        invalid_registry = {
            "schema_version": 1,
            "models": [
                {
                    "id": "unsafe-path",
                    "repository": "example/model",
                    "revision": "a" * 40,
                    "size_bytes": 1,
                    "files": ["../outside.safetensors"],
                    "status": "not_installed",
                }
            ],
        }

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "models.json"
            path.write_text(json.dumps(invalid_registry), encoding="utf-8")
            with patch.object(cli, "REGISTRY", path):
                with self.assertRaisesRegex(RuntimeError, "unsafe file path"):
                    cli.load_registry()


if __name__ == "__main__":
    unittest.main()
