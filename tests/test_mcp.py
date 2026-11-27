import io
import json
import threading
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from local_ai_toolbox import mcp


class McpTests(unittest.TestCase):
    def test_initialize_and_tools_list_use_stdio_mcp_shapes(self):
        active = {}
        output = io.StringIO()
        with redirect_stdout(output):
            mcp._handle_message(
                {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26"}},
                active,
            )
            mcp._handle_message({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, active)

        initialize, listing = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertEqual(initialize["result"]["protocolVersion"], "2025-03-26")
        self.assertEqual(initialize["result"]["serverInfo"]["name"], "local-ai-toolbox")
        self.assertEqual(listing["result"]["tools"][0]["name"], "local_chat")
        self.assertFalse(listing["result"]["tools"][0]["inputSchema"]["additionalProperties"])

    def test_tool_call_routes_to_local_chat(self):
        cancel_event = threading.Event()
        arguments = {"prompt": "hello", "model": "qwen35-light", "max_tokens": 12}
        with patch.object(mcp, "run_chat", return_value="local answer") as run_chat:
            result = mcp._call_tool(arguments, cancel_event)

        run_chat.assert_called_once_with(
            prompt="hello",
            model_id="qwen35-light",
            max_tokens=12,
            image_paths=[],
            thinking=False,
        )
        self.assertEqual(result["content"][0]["text"], "local answer")
        self.assertFalse(result["isError"])

    def test_tool_call_rejects_unknown_arguments_and_boolean_token_counts(self):
        cancel_event = threading.Event()
        unknown = mcp._call_tool({"prompt": "hello", "fallback": "cloud"}, cancel_event)
        boolean_count = mcp._call_tool({"prompt": "hello", "max_tokens": True}, cancel_event)

        self.assertTrue(unknown["isError"])
        self.assertIn("Unsupported tool arguments", unknown["content"][0]["text"])
        self.assertTrue(boolean_count["isError"])
        self.assertIn("must be an integer", boolean_count["content"][0]["text"])

    def test_cancel_notification_sets_the_matching_request_event(self):
        cancel_event = threading.Event()
        active = {7: (threading.current_thread(), cancel_event)}
        mcp._handle_message(
            {"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": 7}},
            active,
        )
        self.assertTrue(cancel_event.is_set())


if __name__ == "__main__":
    unittest.main()
