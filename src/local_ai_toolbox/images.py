from __future__ import annotations

import os
import subprocess
import tempfile
import threading
from pathlib import Path

from .service import (
    ROOT,
    ToolboxError,
    offline_environment,
    resolve_input_image,
    resolve_model_snapshot,
    resource_lock,
    run_process,
)


MFLUX_BIN = ROOT / ".venvs" / "mflux" / "bin"
MODEL_ID = "flux2-klein-4b"
VALIDATE_PNG = """\
import sys
from PIL import Image

with Image.open(sys.argv[1]) as image:
    if image.format != "PNG" or image.size != tuple(map(int, sys.argv[2:])):
        raise SystemExit("Unexpected image format or dimensions")
    image.load()
"""


def image_command(
    snapshot: Path, prompt: str, width: int, height: int, seed: int, reference: Path | None,
) -> list[str]:
    entry_point = "mflux-generate-flux2-edit" if reference else "mflux-generate-flux2"
    command = [
        str(MFLUX_BIN / entry_point),
        "--model", str(snapshot), "--base-model", "flux2-klein-4b",
        f"--prompt={prompt}", "--width", str(width), "--height", str(height),
        "--seed", str(seed), "--steps", "4", "--guidance", "1",
        "--output", "image.png", "--no-exif",
    ]
    if reference is not None:
        command.extend(("--image-paths", str(reference)))
    return command


def run_image(
    model: dict,
    prompt: str,
    output: str,
    width: int,
    height: int,
    seed: int,
    reference: str | None = None,
    cancel_event: threading.Event | None = None,
) -> Path:
    if not prompt.strip() or len(prompt) > 4000 or "\x00" in prompt:
        raise ToolboxError("Image prompt must contain 1 to 4,000 characters")
    if any(not 256 <= dimension <= 1024 or dimension % 16 for dimension in (width, height)):
        raise ToolboxError("Image width and height must be multiples of 16 from 256 to 1024")
    if not 0 <= seed <= 2**32 - 1:
        raise ToolboxError("Image seed must be between 0 and 4294967295")
    destination = Path(output).expanduser().absolute()
    if destination.suffix.lower() != ".png" or not destination.parent.is_dir():
        raise ToolboxError("Choose a PNG output path in an existing directory")
    if destination.exists() or destination.is_symlink():
        raise ToolboxError(f"Output already exists: {destination}")
    image = resolve_input_image(reference) if reference is not None else None
    snapshot = resolve_model_snapshot(model)
    command = image_command(snapshot, prompt, width, height, seed, image)
    if not Path(command[0]).is_file():
        raise ToolboxError("MFLUX is unavailable. Install the pinned image environment first.")

    env = offline_environment()
    env.pop("PYTHONPATH", None)
    with resource_lock(cancel_event=cancel_event), tempfile.TemporaryDirectory(prefix=".ai-kit-image-", dir=destination.parent) as work:
        try:
            run_process(command, cwd=work, env=env, timeout=600, cancel_event=cancel_event)
            staged = Path(work) / "image.png"
            run_process(
                [str(MFLUX_BIN / "python"), "-c", VALIDATE_PNG, str(staged), str(width), str(height)],
                cwd=work, env=env, timeout=30, cancel_event=cancel_event,
            )
            os.link(staged, destination)
        except subprocess.TimeoutExpired as exc:
            raise ToolboxError("Image operation timed out") from exc
        except subprocess.CalledProcessError as exc:
            raise ToolboxError(f"Image operation failed in {Path(exc.cmd[0]).name} (exit {exc.returncode})") from exc
        except FileExistsError as exc:
            raise ToolboxError(f"Output already exists: {destination}") from exc
    return destination
