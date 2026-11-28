import tempfile
import unittest
import wave
from pathlib import Path

from local_ai_toolbox import speech


class SpeechTests(unittest.TestCase):
    def test_valid_mono_pcm_and_silence(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "sample.wav"
            for frames, error in ((b"\x10\x00" * 48, None), (b"\x00\x00" * 48, "silent")):
                with wave.open(str(output), "wb") as wav:
                    wav.setparams((1, 2, 48000, 0, "NONE", "not compressed"))
                    wav.writeframes(frames)
                if error:
                    with self.assertRaisesRegex(speech.ToolboxError, error):
                        speech.validate_wav(output)
                else:
                    speech.validate_wav(output)

    def test_existing_output_is_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "sample.wav"
            output.write_bytes(b"keep this")
            with self.assertRaisesRegex(speech.ToolboxError, "already exists"):
                speech.run_speech({}, "A blue lantern.", str(output), None, None)
            self.assertEqual(output.read_bytes(), b"keep this")

    def test_voice_cannot_break_the_model_description_delimiter(self):
        with self.assertRaisesRegex(speech.ToolboxError, "without parentheses"):
            speech.run_speech({}, "A blue lantern.", "sample.wav", "voice) spoken text", None)
