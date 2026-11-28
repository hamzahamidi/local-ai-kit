import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from local_ai_toolbox import subtitles
from local_ai_toolbox.service import ToolboxError


class SubtitleRecipeTests(unittest.TestCase):
    def test_renders_srt_and_vtt_from_one_timeline_preserving_transcript(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "race.mp4"
            source.touch()
            destination = root / "output"
            transcript = {"language": "en", "segments": [
                {"start_ms": 1400, "end_ms": 3500, "text": "Red marble leads."},
            ]}
            with (
                patch.object(subtitles, "transcribe_media", return_value=transcript) as transcribe,
                patch.object(subtitles, "audible_regions", return_value=(4000, [(1450, 3400)])),
            ):
                srt, vtt = subtitles.run_subtitles({}, source, destination, "en")
            transcribe.assert_called_once()
            model, path, language, scratch = transcribe.call_args.args
            self.assertEqual((model, path, language), ({}, source.resolve(), "en"))
            self.assertTrue(transcribe.call_args.kwargs["preserve_timeline"])
            self.assertFalse(scratch.exists())
            self.assertEqual(srt.name, "race.srt")
            self.assertEqual(vtt.name, "race.vtt")
            self.assertIn("00:00:01,400 --> 00:00:03,500", srt.read_text())
            self.assertIn("WEBVTT\n\n00:00:01.400 --> 00:00:03.500", vtt.read_text())

    def test_empty_transcript_produces_no_bundle(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "race.mp4"
            source.touch()
            destination = root / "output"
            with (
                patch.object(subtitles, "transcribe_media", return_value={"language": "en", "segments": []}),
                self.assertRaisesRegex(ToolboxError, "No speech cues"),
            ):
                subtitles.run_subtitles({}, source, destination, "en")
            self.assertEqual(list(root.iterdir()), [source])

    def test_existing_bundle_prevents_transcription(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "race.mp4"
            source.touch()
            destination = root / "output"
            destination.mkdir()
            prior = destination / "race.srt"
            prior.write_text("keep")
            with (
                patch.object(subtitles, "transcribe_media") as transcribe,
                self.assertRaisesRegex(ToolboxError, "already exists"),
            ):
                subtitles.run_subtitles({}, source, destination, "en")
            transcribe.assert_not_called()
            self.assertEqual(prior.read_text(), "keep")

    def test_clear_matching_gaps_adjust_times_without_changing_words(self):
        original = {"language": "en", "segments": [
            {"start_ms": 0, "end_ms": 4000, "text": "Tunnel"},
            {"start_ms": 4000, "end_ms": 8000, "text": "Finish"},
        ]}
        revised = subtitles.align_clear_gaps(original, 8000, [(1400, 3000), (6500, 7950)])
        self.assertEqual(revised["segments"], [
            {"start_ms": 1320, "end_ms": 3120, "text": "Tunnel"},
            {"start_ms": 6420, "end_ms": 8000, "text": "Finish"},
        ])
        self.assertIs(subtitles.align_clear_gaps(original, 8000, [(1400, 7950)]), original)
        self.assertIs(subtitles.align_clear_gaps(original, 8000, [(5000, 6000), (6500, 7950)]), original)
