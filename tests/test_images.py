import tempfile
import unittest
from pathlib import Path
from subprocess import CalledProcessError
from unittest.mock import patch

from local_ai_toolbox import cli, images


class ImageTests(unittest.TestCase):
    def test_generation_and_edit_use_separate_pinned_entry_points(self):
        snapshot = Path("/cache/flux")
        reference = Path("/inputs/source.png")
        generation = images.image_command(snapshot, "-- literal text", 512, 512, 42, None)
        edit = images.image_command(snapshot, "change the color", 512, 512, 42, reference)

        self.assertEqual(Path(generation[0]).name, "mflux-generate-flux2")
        self.assertEqual(Path(edit[0]).name, "mflux-generate-flux2-edit")
        self.assertNotIn("--image-paths", generation)
        self.assertEqual(edit[-2:], ["--image-paths", str(reference)])
        self.assertIn("--prompt=-- literal text", generation)
        self.assertEqual(generation[generation.index("--model") + 1], str(snapshot))
        self.assertEqual(generation[generation.index("--steps") + 1], "4")
        self.assertNotIn("--quantize", generation)

    def test_existing_output_is_rejected_before_starting_runtime(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "image.png"
            destination.write_bytes(b"keep")
            with patch.object(images.subprocess, "run") as run:
                with self.assertRaisesRegex(images.ToolboxError, "already exists"):
                    images.run_image({}, "change color", str(destination), 512, 512, 42)
            run.assert_not_called()
            self.assertEqual(destination.read_bytes(), b"keep")

    def test_image_model_is_rejected_by_chat(self):
        with self.assertRaisesRegex(images.ToolboxError, "does not support chat"):
            cli.run_chat("hello", model_id=images.MODEL_ID)

    def test_invalid_staged_png_is_not_published(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            destination = root / "output.png"
            (root / "mflux-generate-flux2").touch()

            def run(command, *, cwd, env, **kwargs):
                self.assertEqual(env["HF_HUB_OFFLINE"], "1")
                if Path(command[0]).name == "mflux-generate-flux2":
                    (Path(cwd) / "image.png").write_bytes(b"invalid PNG")
                else:
                    raise CalledProcessError(1, command)

            with (
                patch.object(images, "MFLUX_BIN", root),
                patch.object(images, "resolve_model_snapshot", return_value=root),
                patch("local_ai_toolbox.service.resource_lock_path", return_value=root / "lock"),
                patch.object(images.subprocess, "run", side_effect=run),
            ):
                with self.assertRaisesRegex(images.ToolboxError, "Image operation failed"):
                    images.run_image({}, "A mug", str(destination), 512, 512, 42)

            self.assertFalse(destination.exists())
            self.assertFalse(list(root.glob(".ai-kit-image-*")))
