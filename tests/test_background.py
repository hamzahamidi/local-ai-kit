import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from local_ai_toolbox import background, cli


class BackgroundRemovalTests(unittest.TestCase):
    def test_routes_to_the_exact_snapshot_and_local_runtime(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.png"
            destination = root / "result.png"
            interpreter = root / "rembg-python"
            interpreter.touch()

            def run(argv, *, cwd, env, **kwargs):
                self.assertEqual(argv, [
                    str(interpreter), "-m", "local_ai_toolbox.background",
                    str(root / "onnx" / "model.onnx"), str(source),
                ])
                self.assertEqual(env["HF_HUB_OFFLINE"], "1")
                (Path(cwd) / "cutout.png").write_bytes(b"worker output")

            with (
                patch.object(background, "REMBG_PYTHON", interpreter),
                patch.object(background, "resolve_input_image", return_value=source),
                patch.object(background, "resolve_model_snapshot", return_value=root),
                patch("local_ai_toolbox.service.resource_lock_path", return_value=root / "lock"),
                patch.object(background.subprocess, "run", side_effect=run),
            ):
                self.assertEqual(background.run_background_removal({}, str(source), str(destination)), destination)
            self.assertEqual(destination.read_bytes(), b"worker output")

    def test_existing_output_is_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "result.png"
            destination.write_bytes(b"keep")
            with (
                patch.object(background, "resolve_input_image", return_value=Path(directory) / "source.png"),
                patch.object(background.subprocess, "run") as run,
                self.assertRaisesRegex(background.ToolboxError, "already exists"),
            ):
                background.run_background_removal({}, "source.png", str(destination))
            run.assert_not_called()
            self.assertEqual(destination.read_bytes(), b"keep")

    def test_cutout_model_is_rejected_by_chat(self):
        with self.assertRaisesRegex(background.ToolboxError, "does not support chat"):
            cli.run_chat("hello", model_id=background.MODEL_ID)
