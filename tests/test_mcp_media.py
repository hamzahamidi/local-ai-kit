import io
import json
import os
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from local_ai_toolbox import mcp, mcp_media
from local_ai_toolbox.service import OperationCancelled


class McpMediaTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name).resolve()
        self.previous = Path.cwd()
        os.chdir(self.root)

    def tearDown(self):
        os.chdir(self.previous)
        self.directory.cleanup()

    def call(self, name, arguments):
        output = io.StringIO()
        with redirect_stdout(output):
            mcp._request_worker(1, {"name": name, "arguments": arguments}, threading.Event())
        return [json.loads(line) for line in output.getvalue().splitlines()]

    def test_tools_list_advertises_every_tool_with_closed_schemas(self):
        output = io.StringIO()
        with redirect_stdout(output):
            mcp._handle_message({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, {})
        tools = json.loads(output.getvalue())["result"]["tools"]

        self.assertEqual([tool["name"] for tool in tools], [
            "local_chat", "generate_image", "edit_image", "remove_background", "make_game_asset", "speak",
            "transcribe", "make_subtitles", "localize_voiceovers", "review_document",
        ])
        self.assertTrue(all(tool["inputSchema"]["additionalProperties"] is False for tool in tools))

    def test_generate_image_applies_defaults_and_returns_the_path(self):
        produced = self.root / "mug.png"
        with patch.object(mcp_media, "run_image", return_value=produced) as run_image, \
                patch.object(mcp_media, "model_by_id", side_effect=lambda model_id: {"id": model_id}):
            [reply] = self.call("generate_image", {"prompt": "a mug", "output": "mug.png"})

        args, kwargs = run_image.call_args
        self.assertEqual(args[1:], ("a mug", str(produced), 512, 512, 42, None))
        self.assertIsInstance(kwargs["cancel_event"], threading.Event)
        self.assertEqual(reply["result"], {"content": [{"type": "text", "text": str(produced)}], "isError": False})

    def test_paths_outside_the_working_directory_are_refused(self):
        with patch.object(mcp_media, "run_image") as run_image:
            for output in ("../mug.png", "/tmp/mug.png", "missing/../../mug.png"):
                [reply] = self.call("generate_image", {"prompt": "a mug", "output": output})
                self.assertTrue(reply["result"]["isError"], output)
        run_image.assert_not_called()

    def test_invalid_arguments_are_reported_as_tool_errors(self):
        cases = [
            ({"prompt": "a mug", "output": "a.png", "width": 100}, "width must be an integer"),
            ({"prompt": "a mug", "output": "a.png", "style": "pixel"}, "Unsupported tool arguments"),
            ({"output": "a.png"}, "Missing tool arguments"),
            ({"prompt": "a mug", "output": "a.png", "seed": True}, "seed must be an integer"),
        ]
        for arguments, message in cases:
            [reply] = self.call("generate_image", arguments)
            self.assertTrue(reply["result"]["isError"])
            self.assertIn(message, reply["result"]["content"][0]["text"])

    def test_subtitles_return_both_paths(self):
        files = (self.root / "subs" / "clip.srt", self.root / "subs" / "clip.vtt")
        with patch.object(mcp_media, "run_subtitles", return_value=files) as run_subtitles, \
                patch.object(mcp_media, "model_by_id", return_value={}):
            [reply] = self.call("make_subtitles", {"input": "clip.mp4", "output_dir": "subs"})

        self.assertEqual(run_subtitles.call_args.args[3], "auto")
        self.assertEqual(reply["result"]["content"][0]["text"], "\n".join(map(str, files)))

    def test_cancelled_media_call_sends_no_response(self):
        with patch.object(mcp_media, "run_speech", side_effect=OperationCancelled("cancelled")), \
                patch.object(mcp_media, "model_by_id", return_value={}):
            replies = self.call("speak", {"text": "hello", "output": "hello.wav"})

        self.assertEqual(replies, [])


if __name__ == "__main__":
    unittest.main()
