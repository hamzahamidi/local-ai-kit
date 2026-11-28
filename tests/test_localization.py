import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from local_ai_toolbox import localization
from local_ai_toolbox.service import ToolboxError


MODEL = {"repository": "example/voice", "revision": "a" * 40}


class LocalizationTests(unittest.TestCase):
    def test_routes_each_translation_to_a_stable_file_and_writes_index(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = root / "input.json"
            manifest.write_text(json.dumps({
                "version": 1, "voices": {"ar": "صوت هادئ"},
                "lines": [{"id": "ready", "translations": {"ar": "أنا جاهز", "en": "Ready"}}],
            }), encoding="utf-8")
            jobs = []

            def speak(model, text, output, voice, seed, cancel_event=None):
                jobs.append((model, text, Path(output).relative_to(root).as_posix(), voice, seed))
                Path(output).write_bytes(b"wav")

            with (
                patch.object(localization, "speech_checkpoint") as ready,
                patch.object(localization, "run_speech", side_effect=speak),
            ):
                index = localization.run_localization(MODEL, manifest, root / "out")

            ready.assert_called_once_with(MODEL)
            self.assertEqual(jobs, [
                (MODEL, "Ready", "out/en/ready.wav", None, 42),
                (MODEL, "أنا جاهز", "out/ar/ready.wav", "صوت هادئ", 42),
            ])
            data = json.loads(index.read_text())
            self.assertEqual(data["revision"], MODEL["revision"])
            self.assertEqual([entry["path"] for entry in data["files"]], ["en/ready.wav", "ar/ready.wav"])
            self.assertNotIn("Ready", index.read_text())

    def test_invalid_ids_locales_and_duplicate_keys_fail_before_synthesis(self):
        invalid = (
            '{"version":1,"lines":[{"id":"../escape","translations":{"en":"a"}}]}',
            '{"version":1,"lines":[{"id":"a","translations":{"en":"a","en":"b"}}]}',
            '{"version":1,"lines":[{"id":"a","translations":{"en":"a"}},{"id":"b","translations":{"fr":"b"}}]}',
            '{"version":1,"lines":[{"id":"a","translations":{"en":123}}]}',
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = root / "input.json"
            for raw in invalid:
                with self.subTest(manifest=raw):
                    manifest.write_text(raw, encoding="utf-8")
                    with patch.object(localization, "speech_checkpoint") as ready:
                        with self.assertRaises(ToolboxError):
                            localization.run_localization(MODEL, manifest, root / "out")
                    ready.assert_not_called()
                    self.assertFalse((root / "out").exists())

    def test_preserves_completed_clip_when_later_clip_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = root / "input.json"
            manifest.write_text('{"version":1,"lines":[{"id":"a","translations":{"en":"one","fr":"deux"}}]}')
            out = root / "out"

            def speak(model, text, output, voice, seed, cancel_event=None):
                if text == "one":
                    Path(output).write_bytes(b"keep")
                else:
                    raise ToolboxError("backend error")

            with (
                patch.object(localization, "speech_checkpoint"),
                patch.object(localization, "run_speech", side_effect=speak),
                self.assertRaisesRegex(ToolboxError, r"Voiceover a \(fr\) failed"),
            ):
                localization.run_localization(MODEL, manifest, out)

            self.assertEqual((out / "en/a.wav").read_bytes(), b"keep")
            self.assertFalse((out / "voiceovers.json").exists())
            with self.assertRaisesRegex(ToolboxError, "already exists"):
                localization.run_localization(MODEL, manifest, out)
