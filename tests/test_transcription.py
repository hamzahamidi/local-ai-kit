import json
import unittest

from local_ai_toolbox.transcription import ToolboxError, parse_transcript, render_transcript


class TranscriptionTests(unittest.TestCase):
    def test_parses_timestamps_and_keeps_arabic_text(self):
        raw = json.dumps({
            "result": {"language": "ar"},
            "transcription": [{"offsets": {"from": 120, "to": 2100}, "text": " اختبار الصوت "}],
        })
        transcript = parse_transcript(raw, "ar")
        self.assertEqual(transcript, {
            "language": "ar",
            "segments": [{"start_ms": 120, "end_ms": 2100, "text": "اختبار الصوت"}],
        })
        self.assertIn("اختبار الصوت", render_transcript(transcript, ".json"))
        self.assertEqual(render_transcript(transcript, ".srt"), "1\n00:00:00,120 --> 00:00:02,100\nاختبار الصوت\n")
        self.assertEqual(render_transcript(transcript, ".vtt"), "WEBVTT\n\n00:00:00.120 --> 00:00:02.100\nاختبار الصوت\n")
        self.assertEqual(render_transcript(transcript, ".txt"), "اختبار الصوت\n")

    def test_rejects_invalid_timestamp_order_and_language_mismatch(self):
        raw = {"result": {"language": "en"}, "transcription": [
            {"offsets": {"from": 500, "to": 1000}, "text": "first"},
            {"offsets": {"from": 400, "to": 900}, "text": "second"},
        ]}
        with self.assertRaisesRegex(ToolboxError, "invalid transcript"):
            parse_transcript(json.dumps(raw), "auto")
        raw["transcription"].pop()
        with self.assertRaisesRegex(ToolboxError, "invalid transcript"):
            parse_transcript(json.dumps(raw), "fr")
        self.assertEqual(parse_transcript(json.dumps(raw), "auto")["language"], "en")

    def test_vtt_escapes_caption_markup(self):
        transcript = {"language": "en", "segments": [
            {"start_ms": 3600100, "end_ms": 3600200, "text": "<tag> & text"},
        ]}
        result = render_transcript(transcript, ".vtt")
        self.assertIn("01:00:00.100 --> 01:00:00.200", result)
        self.assertIn("&lt;tag&gt; &amp; text", result)
