import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from local_ai_toolbox import recipes
from local_ai_toolbox.service import ToolboxError


class GameAssetRecipeTests(unittest.TestCase):
    def test_passes_generated_image_to_cutout_and_removes_scratch(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "asset.png"
            scratch_dirs = []

            def generate(model, prompt, output, width, height, seed, cancel_event=None):
                self.assertEqual((model, prompt, width, height, seed), ({"id": "gen"}, "Potion", 512, 512, 317))
                source = Path(output)
                source.write_bytes(b"generated")
                scratch_dirs.append(source.parent)
                return source

            def cutout(model, source, output, *, working_directory, require_transparent_background, cancel_event=None):
                self.assertEqual(model, {"id": "segment"})
                self.assertEqual(working_directory, Path(source).parent)
                self.assertTrue(require_transparent_background)
                self.assertEqual(Path(source).read_bytes(), b"generated")
                result = Path(output)
                result.write_bytes(b"transparent")
                return result

            with (
                patch.object(recipes, "background_checkpoint") as checkpoint,
                patch.object(recipes, "run_image", side_effect=generate),
                patch.object(recipes, "run_background_removal", side_effect=cutout),
            ):
                result = recipes.run_game_asset({"id": "gen"}, {"id": "segment"}, "Potion", str(destination), 512, 512, 317)
            checkpoint.assert_called_once_with({"id": "segment"})
            self.assertEqual(result.read_bytes(), b"transparent")
            self.assertFalse(scratch_dirs[0].exists())

    def test_failed_cutout_leaves_no_final_or_intermediate(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            destination = root / "asset.png"

            def generate(model, prompt, output, width, height, seed, cancel_event=None):
                source = Path(output)
                source.touch()
                return source

            with (
                patch.object(recipes, "background_checkpoint"),
                patch.object(recipes, "run_image", side_effect=generate),
                patch.object(recipes, "run_background_removal", side_effect=ToolboxError("no alpha")),
                self.assertRaisesRegex(ToolboxError, "no alpha"),
            ):
                recipes.run_game_asset({}, {}, "Potion", str(destination), 512, 512, 317)

            self.assertEqual(list(root.iterdir()), [])

    def test_missing_cutout_model_prevents_generation(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / "asset.png"
            with (
                patch.object(recipes, "background_checkpoint", side_effect=ToolboxError("snapshot missing")),
                patch.object(recipes, "run_image") as generate,
                self.assertRaisesRegex(ToolboxError, "snapshot missing"),
            ):
                recipes.run_game_asset({}, {}, "Potion", str(destination), 512, 512, 317)
            generate.assert_not_called()
