from __future__ import annotations

import fcntl
import os
import subprocess
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


ROOT = Path(__file__).resolve().parents[2]
MLX_PYTHON = ROOT / ".venvs" / "mlx" / "bin" / "python"
IMAGE_SUFFIXES = {".bmp", ".jpeg", ".jpg", ".png", ".webp"}


class ToolboxError(RuntimeError):
    pass


class ResourceBusy(ToolboxError):
    pass


class OperationCancelled(ToolboxError):
    pass


def hub_cache_root() -> Path:
    explicit_cache = os.environ.get("HF_HUB_CACHE")
    if explicit_cache:
        return Path(explicit_cache).expanduser().resolve()
    home = Path(os.environ.get("HF_HOME", Path.home() / ".cache" / "huggingface")).expanduser()
    return (home / "hub").resolve()


def resolve_model_snapshot(model: dict[str, object], cache_root: Path | None = None) -> Path:
    repository = model.get("repository")
    revision = model.get("revision")
    files = model.get("files")
    expected_size = model.get("size_bytes")
    if (
        not isinstance(repository, str)
        or repository.count("/") != 1
        or "\\" in repository
        or any(part in {"", ".", ".."} for part in repository.split("/"))
    ):
        raise ToolboxError("Model registry contains an invalid repository ID")
    if (
        not isinstance(revision, str)
        or len(revision) != 40
        or any(character not in "0123456789abcdef" for character in revision.lower())
    ):
        raise ToolboxError("Model registry contains an invalid revision")
    if not isinstance(files, list) or not all(isinstance(name, str) for name in files):
        raise ToolboxError("Model registry contains an invalid required file list")
    if type(expected_size) is not int or expected_size <= 0:
        raise ToolboxError("Model registry contains an invalid expected size")
    if any(not name or "\\" in name or Path(name).is_absolute() or ".." in Path(name).parts for name in files):
        raise ToolboxError("Model registry contains an unsafe model file path")
    if len(files) != len(set(files)):
        raise ToolboxError("Model registry contains duplicate model file paths")

    root = (cache_root or hub_cache_root()).resolve()
    repository_cache = root / f"models--{repository.replace('/', '--')}"
    snapshot = repository_cache / "snapshots" / revision
    try:
        resolved_repository = repository_cache.resolve(strict=True)
        resolved_snapshot = snapshot.resolve(strict=True)
    except OSError as exc:
        raise ToolboxError(f"Pinned model snapshot is unavailable: {repository}@{revision}") from exc
    if not resolved_snapshot.is_dir():
        raise ToolboxError(f"Pinned model snapshot is not a directory: {repository}@{revision}")
    try:
        resolved_snapshot.relative_to(resolved_repository)
    except ValueError as exc:
        raise ToolboxError("Model snapshot resolves outside its Hugging Face cache entry") from exc

    expected_names = set(files)
    actual_names = {
        path.relative_to(resolved_snapshot).as_posix()
        for path in resolved_snapshot.rglob("*")
        if path.is_file()
    }
    if actual_names != expected_names:
        missing = sorted(expected_names - actual_names)
        extra = sorted(actual_names - expected_names)
        raise ToolboxError(f"Model snapshot file set differs from the manifest. Missing: {missing}; extra: {extra}")

    total_size = 0
    for name in files:
        file_path = resolved_snapshot / name
        try:
            resolved_file = file_path.resolve(strict=True)
            resolved_file.relative_to(root)
        except (OSError, ValueError) as exc:
            raise ToolboxError(f"Model file is unavailable or escapes the Hugging Face cache: {name}") from exc
        if not resolved_file.is_file():
            raise ToolboxError(f"Model file is not a regular file: {name}")
        total_size += resolved_file.stat().st_size
    if total_size != expected_size:
        raise ToolboxError(f"Model snapshot size differs from the manifest: {total_size} bytes, expected {expected_size}")
    return resolved_snapshot


def resolve_input_image(raw_path: str, working_directory: Path | None = None) -> Path:
    if not isinstance(raw_path, str) or not raw_path.strip() or "\x00" in raw_path:
        raise ToolboxError("Image path must be a nonempty string")
    supplied = Path(raw_path).expanduser()
    if ".." in supplied.parts:
        raise ToolboxError("Image path cannot contain parent traversal")

    root = (working_directory or Path.cwd()).resolve()
    candidate = supplied if supplied.is_absolute() else root / supplied
    try:
        relative = candidate.relative_to(root)
    except ValueError as exc:
        raise ToolboxError("Image path must be inside the current working directory") from exc

    current = root
    for part in relative.parts:
        current = current / part
        try:
            if current.is_symlink():
                raise ToolboxError("Image path cannot cross a symbolic link")
        except OSError as exc:
            raise ToolboxError("Image path cannot be inspected") from exc

    try:
        image = candidate.resolve(strict=True)
    except OSError as exc:
        raise ToolboxError("Image file does not exist") from exc
    if not image.is_file():
        raise ToolboxError("Image path must identify a regular file")
    if image.suffix.lower() not in IMAGE_SUFFIXES:
        raise ToolboxError("Image type must be BMP, JPEG, PNG, or WebP")
    if image.stat().st_size > 50 * 1024 * 1024:
        raise ToolboxError("Image file exceeds the 50 MiB input limit")
    return image


def generation_command(
    model_path: Path,
    prompt: str,
    max_tokens: int,
    image_paths: list[Path] | None = None,
    thinking: bool = False,
) -> list[str]:
    if not isinstance(prompt, str) or not prompt.strip() or "\x00" in prompt:
        raise ToolboxError("Prompt must be a nonempty string")
    if len(prompt) > 40000:
        raise ToolboxError("Prompt exceeds the 40,000 character limit")
    if type(max_tokens) is not int or not 1 <= max_tokens <= 1024:
        raise ToolboxError("max_tokens must be between 1 and 1024")
    if image_paths is not None and (
        not isinstance(image_paths, list)
        or len(image_paths) > 4
        or any(not isinstance(path, Path) for path in image_paths)
    ):
        raise ToolboxError("At most four images can be sent in one request")
    if type(thinking) is not bool:
        raise ToolboxError("thinking must be a boolean")

    command = [
        str(MLX_PYTHON),
        "-m",
        "mlx_vlm.generate",
        "--model",
        str(model_path),
        "--max-tokens",
        str(max_tokens),
        "--max-kv-size",
        "16384",
        "--no-verbose",
        "--enable-thinking" if thinking else "--no-enable-thinking",
    ]
    if image_paths:
        command.extend(["--image", *(str(path) for path in image_paths)])
    command.append(f"--prompt={prompt}")
    return command


def resource_lock_path() -> Path:
    return Path(tempfile.gettempdir()) / f"local-ai-toolbox-{os.getuid()}-inference.lock"


@contextmanager
def resource_lock(
    timeout: float = 300.0,
    cancel_event: threading.Event | None = None,
    lock_path: Path | None = None,
) -> Iterator[None]:
    path = lock_path or resource_lock_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags, 0o600)
    deadline = time.monotonic() + timeout
    try:
        while True:
            if cancel_event is not None and cancel_event.is_set():
                raise OperationCancelled("Inference request was cancelled while waiting for the local resource")
            try:
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise ResourceBusy("Another local inference job holds the shared resource lock")
                time.sleep(0.1)
        yield
    finally:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_UN)
        finally:
            os.close(descriptor)


def _terminate_owned_process(process: subprocess.Popen[str]) -> tuple[str, str]:
    process.terminate()
    try:
        return process.communicate(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        return process.communicate()


def run_process(
    command: list[str],
    *,
    timeout: float,
    cancel_event: threading.Event | None = None,
    input: str | None = None,
    capture_output: bool = False,
    text: bool | None = None,
    encoding: str | None = None,
    cwd: str | Path | None = None,
    env: dict[str, str] | None = None,
    check: bool = True,
) -> subprocess.CompletedProcess:
    if cancel_event is not None and cancel_event.is_set():
        raise OperationCancelled("Request was cancelled before the local process started")
    # Stdout carries the MCP JSON-RPC stream and the CLI result path, so uncaptured child output goes to stderr.
    process = subprocess.Popen(
        command, cwd=cwd, env=env, stdin=subprocess.PIPE if input is not None else None,
        stdout=subprocess.PIPE if capture_output else 2,
        stderr=subprocess.PIPE if capture_output else None, text=text, encoding=encoding,
    )
    deadline = time.monotonic() + timeout
    pending_input = input
    try:
        while True:
            if cancel_event is not None and cancel_event.is_set():
                _terminate_owned_process(process)
                raise OperationCancelled("Request was cancelled")
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                _terminate_owned_process(process)
                raise subprocess.TimeoutExpired(command, timeout)
            try:
                stdout, stderr = process.communicate(input=pending_input, timeout=min(0.2, remaining))
                break
            except subprocess.TimeoutExpired:
                pending_input = None
    except BaseException:
        if process.poll() is None:
            process.kill()
            process.wait()
        raise
    if check and process.returncode != 0:
        raise subprocess.CalledProcessError(process.returncode, command, stdout, stderr)
    return subprocess.CompletedProcess(command, process.returncode, stdout, stderr)


def offline_environment() -> dict[str, str]:
    environment = os.environ.copy()
    for name in (
        "ANTHROPIC_API_KEY",
        "CLAUDE_CODE_OAUTH_TOKEN",
        "GEMINI_API_KEY",
        "GOOGLE_API_KEY",
        "HF_TOKEN",
        "HUGGING_FACE_HUB_TOKEN",
        "OPENAI_API_KEY",
    ):
        environment.pop(name, None)
    environment.update(
        {
            "HF_HUB_DISABLE_XET": "1",
            "HF_HUB_OFFLINE": "1",
            "HF_HUB_DISABLE_TELEMETRY": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "PYTHONNOUSERSITE": "1",
        }
    )
    return environment


def run_local_chat(
    model: dict[str, object],
    prompt: str,
    max_tokens: int = 512,
    image_paths: list[str] | None = None,
    thinking: bool = False,
    cancel_event: threading.Event | None = None,
    timeout: float = 600.0,
) -> str:
    if model.get("status") not in {"installed_unverified", "verified_operational"}:
        raise ToolboxError(f"Model is not installed: {model.get('id', 'unknown')}")
    snapshot = resolve_model_snapshot(model)
    resolved_images = [resolve_input_image(path) for path in (image_paths or [])]
    command = generation_command(snapshot, prompt, max_tokens, resolved_images, thinking)
    environment = offline_environment()

    if not MLX_PYTHON.is_file():
        raise ToolboxError(f"MLX environment is unavailable at {MLX_PYTHON}")
    with resource_lock(cancel_event=cancel_event):
        if cancel_event is not None and cancel_event.is_set():
            raise OperationCancelled("Inference request was cancelled before local generation started")
        try:
            process = subprocess.Popen(
                command,
                cwd=ROOT,
                env=environment,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
        except OSError as exc:
            raise ToolboxError(f"Could not start the local MLX runtime: {exc}") from exc

        deadline = time.monotonic() + timeout
        while True:
            if cancel_event is not None and cancel_event.is_set():
                _terminate_owned_process(process)
                raise OperationCancelled("Inference request was cancelled")
            if time.monotonic() >= deadline:
                stdout, stderr = _terminate_owned_process(process)
                detail = stderr.strip()[-2000:]
                raise ToolboxError(f"Local inference timed out after {timeout:.0f} seconds. {detail}")
            try:
                stdout, stderr = process.communicate(timeout=0.2)
                break
            except subprocess.TimeoutExpired:
                continue

    if process.returncode != 0:
        detail = stderr.strip()[-2000:]
        raise ToolboxError(f"Local inference failed with exit code {process.returncode}. {detail}")
    output = stdout.strip()
    if not output:
        detail = stderr.strip()[-2000:]
        raise ToolboxError(f"Local inference returned no text. {detail}")
    return output
