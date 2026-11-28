import io
import json
import os
import subprocess
import sys
import tempfile
import textwrap
import threading
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from local_ai_toolbox import mcp
from local_ai_toolbox.service import OperationCancelled


SRC = Path(__file__).resolve().parents[1] / "src"
SLOW_SERVER = textwrap.dedent('''
    import sys
    from pathlib import Path
    from local_ai_toolbox import cli, mcp, service

    work = Path(sys.argv[1])
    child = [sys.executable, "-c",
             "import os, sys, time; open(sys.argv[1], 'w').write(str(os.getpid())); time.sleep(60)",
             str(work / "child.pid")]
    cli.model_by_id = lambda model_id: {"id": model_id, "status": "installed_unverified", "capabilities": ["chat"]}
    service.MLX_PYTHON = Path(sys.executable)
    service.resolve_model_snapshot = lambda model: work
    service.generation_command = lambda *args: child
    service.resource_lock_path = lambda: work / "inference.lock"
    raise SystemExit(mcp.main())
''')


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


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
            cancel_event=cancel_event,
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


    def test_tool_call_rejects_models_outside_the_advertised_schema(self):
        with patch.object(mcp, "run_chat") as run_chat:
            result = mcp._call_tool({"prompt": "hello", "model": "qwen38-main"}, threading.Event())

        run_chat.assert_not_called()
        self.assertTrue(result["isError"])
        self.assertIn("qwen35-light", result["content"][0]["text"])

    def test_cancelled_request_sends_no_response(self):
        output = io.StringIO()
        params = {"name": "local_chat", "arguments": {"prompt": "hello"}}
        with patch.object(mcp, "run_chat", side_effect=OperationCancelled("cancelled")), redirect_stdout(output):
            mcp._request_worker(9, params, threading.Event())

        self.assertEqual(output.getvalue(), "")

    def _start_slow_server(self, work: Path) -> subprocess.Popen:
        env = {**os.environ, "PYTHONPATH": str(SRC)}
        server = subprocess.Popen(
            [sys.executable, "-c", SLOW_SERVER, str(work)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=env, text=True,
        )
        call = {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                "params": {"name": "local_chat", "arguments": {"prompt": "hello"}}}
        server.stdin.write(json.dumps(call) + "\n")
        server.stdin.flush()
        pid_file = work / "child.pid"
        deadline = time.monotonic() + 10
        while not pid_file.exists() or not pid_file.read_text():
            if time.monotonic() > deadline:
                server.kill()
                self.fail("The generation child did not start")
            time.sleep(0.05)
        return server

    def test_cancel_notification_over_stdio_stops_generation_without_a_response(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            server = self._start_slow_server(work)
            child = int((work / "child.pid").read_text())
            cancel = {"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": 3}}
            server.stdin.write(json.dumps(cancel) + "\n")
            server.stdin.flush()
            deadline = time.monotonic() + 8
            while _alive(child) and time.monotonic() < deadline:
                time.sleep(0.05)
            child_stopped = not _alive(child)
            stdout, _ = server.communicate(timeout=15)

        self.assertTrue(child_stopped)
        self.assertEqual(stdout, "")

    def test_closing_stdin_stops_generation_before_the_server_exits(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            server = self._start_slow_server(work)
            child = int((work / "child.pid").read_text())
            server.stdin.close()
            server.wait(timeout=15)
            server.stdout.close()
            child_alive = _alive(child)

        self.assertFalse(child_alive)


if __name__ == "__main__":
    unittest.main()
