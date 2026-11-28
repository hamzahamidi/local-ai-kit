import multiprocessing
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from local_ai_toolbox import service


def _try_lock(lock_path: str, queue: multiprocessing.Queue) -> None:
    try:
        with service.resource_lock(timeout=0.2, lock_path=Path(lock_path)):
            queue.put("acquired")
    except service.ResourceBusy:
        queue.put("busy")


class ServiceTests(unittest.TestCase):
    def test_generation_command_uses_local_snapshot_and_bounded_context(self):
        command = service.generation_command(
            Path("/cache/model"),
            "Summarize this image",
            48,
            [Path("/workspace/screenshot.png")],
        )

        self.assertIn("/cache/model", command)
        self.assertIn("16384", command)
        self.assertIn("--no-enable-thinking", command)
        self.assertIn("/workspace/screenshot.png", command)
        self.assertNotIn("--trust-remote-code", command)

    def test_generation_command_binds_prompts_that_look_like_options(self):
        command = service.generation_command(Path("/cache/model"), "--help", 8)

        self.assertEqual(command[-1], "--prompt=--help")
        self.assertNotIn("--help", command[:-1])

    def test_input_image_rejects_parent_traversal_and_symlinks(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            image = root / "image.png"
            image.write_bytes(b"fixture")
            link = root / "linked.png"
            link.symlink_to(image)

            self.assertEqual(service.resolve_input_image("image.png", root), image.resolve())
            with self.assertRaisesRegex(service.ToolboxError, "parent traversal"):
                service.resolve_input_image("../image.png", root)
            with self.assertRaisesRegex(service.ToolboxError, "symbolic link"):
                service.resolve_input_image("linked.png", root)

    def test_snapshot_allows_shared_cache_blobs_but_rejects_outside_symlinks(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "hub"
            repo = root / "models--owner--model"
            revision = "a" * 40
            snapshot = repo / "snapshots" / revision
            shared_blob = root / "blobs" / "shared"
            snapshot.mkdir(parents=True)
            shared_blob.parent.mkdir(parents=True)
            shared_blob.write_bytes(b"abc")
            (snapshot / "weights.safetensors").symlink_to(shared_blob)
            model = {
                "repository": "owner/model",
                "revision": revision,
                "files": ["weights.safetensors"],
                "size_bytes": 3,
            }

            self.assertEqual(service.resolve_model_snapshot(model, root), snapshot.resolve())

            outside = Path(directory) / "outside.safetensors"
            outside.write_bytes(b"xyz")
            (snapshot / "weights.safetensors").unlink()
            (snapshot / "weights.safetensors").symlink_to(outside)
            with self.assertRaisesRegex(service.ToolboxError, "escapes the Hugging Face cache"):
                service.resolve_model_snapshot(model, root)

    def test_child_environment_is_offline_and_has_no_cloud_keys(self):
        class FakeProcess:
            returncode = 0

            def communicate(self, timeout=None):
                return "local response", ""

        with tempfile.TemporaryDirectory() as directory:
            model_path = Path(directory) / "model"
            model_path.mkdir()
            captured = {}

            def fake_popen(command, **kwargs):
                captured["command"] = command
                captured["environment"] = kwargs["env"]
                return FakeProcess()

            model = {"id": "test", "status": "installed_unverified"}
            with (
                patch.object(service, "MLX_PYTHON", Path(directory) / "python"),
                patch.object(service, "resolve_model_snapshot", return_value=model_path),
                patch.object(service, "resource_lock_path", return_value=Path(directory) / "lock"),
                patch.object(service.subprocess, "Popen", side_effect=fake_popen),
                patch.dict(os.environ, {"OPENAI_API_KEY": "test-key", "HF_TOKEN": "test-token"}),
            ):
                (Path(directory) / "python").touch()
                output = service.run_local_chat(model, "Say hello", max_tokens=8)

            self.assertEqual(output, "local response")
            environment = captured["environment"]
            self.assertEqual(environment["HF_HUB_OFFLINE"], "1")
            self.assertEqual(environment["TRANSFORMERS_OFFLINE"], "1")
            self.assertNotIn("OPENAI_API_KEY", environment)
            self.assertNotIn("HF_TOKEN", environment)
            self.assertNotIn("--trust-remote-code", captured["command"])

    def test_cancellation_terminates_the_owned_generation_process(self):
        cancel_event = threading.Event()

        class FakeProcess:
            returncode = None

            def __init__(self):
                self.first_communicate = True
                self.terminated = False

            def communicate(self, timeout=None):
                if self.first_communicate:
                    self.first_communicate = False
                    cancel_event.set()
                    raise subprocess.TimeoutExpired("local inference", timeout)
                return "", ""

            def terminate(self):
                self.terminated = True
                self.returncode = -15

        with tempfile.TemporaryDirectory() as directory:
            model_path = Path(directory) / "model"
            model_path.mkdir()
            python_path = Path(directory) / "python"
            python_path.touch()
            process = FakeProcess()
            model = {"id": "test", "status": "installed_unverified"}
            with (
                patch.object(service, "MLX_PYTHON", python_path),
                patch.object(service, "resolve_model_snapshot", return_value=model_path),
                patch.object(service, "resource_lock_path", return_value=Path(directory) / "lock"),
                patch.object(service.subprocess, "Popen", return_value=process),
            ):
                with self.assertRaisesRegex(service.OperationCancelled, "cancelled"):
                    service.run_local_chat(model, "Say hello", max_tokens=8, cancel_event=cancel_event)

        self.assertTrue(process.terminated)

    def test_run_process_returns_output_and_raises_on_failure(self):
        done = service.run_process(["/bin/cat"], input="hello", capture_output=True, text=True, timeout=10)
        self.assertEqual(done.stdout, "hello")
        with self.assertRaises(subprocess.CalledProcessError):
            service.run_process(["/bin/sh", "-c", "exit 3"], timeout=10)

    def test_run_process_terminates_the_child_on_cancel_and_timeout(self):
        with tempfile.TemporaryDirectory() as directory:
            for kind in ("cancel", "timeout"):
                pid_file = Path(directory) / f"{kind}.pid"
                cancel_event = threading.Event()
                command = ["/bin/sh", "-c", f"echo $$ > {pid_file}; exec sleep 60"]
                if kind == "cancel":
                    threading.Timer(0.5, cancel_event.set).start()
                    expected = service.OperationCancelled
                else:
                    expected = subprocess.TimeoutExpired
                with self.assertRaises(expected):
                    service.run_process(command, timeout=0.5 if kind == "timeout" else 30, cancel_event=cancel_event)
                pid = int(pid_file.read_text())
                with self.assertRaises(ProcessLookupError):
                    os.kill(pid, 0)

    def test_run_process_keeps_child_output_off_our_stdout(self):
        code = "from local_ai_toolbox import service; service.run_process(['/bin/echo', 'chatter'], timeout=10)"
        env = {**os.environ, "PYTHONPATH": str(Path(service.__file__).resolve().parents[1])}
        done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env, timeout=30)

        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout, "")
        self.assertEqual(done.stderr, "chatter\n")

    def test_run_process_does_not_start_when_already_cancelled(self):
        cancel_event = threading.Event()
        cancel_event.set()
        with patch.object(service.subprocess, "Popen") as popen:
            with self.assertRaises(service.OperationCancelled):
                service.run_process(["/bin/true"], timeout=5, cancel_event=cancel_event)
        popen.assert_not_called()

    def test_uninstalled_model_fails_before_starting_a_backend(self):
        model = {"id": "qwen38-main", "status": "not_installed"}
        with patch.object(service.subprocess, "Popen") as popen:
            with self.assertRaisesRegex(service.ToolboxError, "Model is not installed"):
                service.run_local_chat(model, "hello")
        popen.assert_not_called()

    def test_resource_lock_serializes_processes(self):
        with tempfile.TemporaryDirectory() as directory:
            lock_path = Path(directory) / "resource.lock"
            context = multiprocessing.get_context("spawn")
            queue = context.Queue()
            with service.resource_lock(timeout=1, lock_path=lock_path):
                worker = context.Process(target=_try_lock, args=(str(lock_path), queue))
                worker.start()
                worker.join(timeout=5)
                self.assertFalse(worker.is_alive())
                self.assertEqual(queue.get(timeout=1), "busy")
            worker.close()
            queue.close()


if __name__ == "__main__":
    unittest.main()
