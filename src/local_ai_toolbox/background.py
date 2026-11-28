from __future__ import annotations

import os
import subprocess
import sys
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


MODEL_ID = "birefnet-general-onnx"
REMBG_PYTHON = ROOT / ".venvs" / "rembg" / "bin" / "python"


def background_output_path(output: str) -> Path:
    destination = Path(output).expanduser().absolute()
    if destination.suffix.lower() != ".png" or not destination.parent.is_dir():
        raise ToolboxError("Choose a PNG output path in an existing directory")
    if destination.exists() or destination.is_symlink():
        raise ToolboxError(f"Output already exists: {destination}")
    return destination


def background_checkpoint(model: dict) -> Path:
    if not REMBG_PYTHON.is_file():
        raise ToolboxError("The pinned rembg environment is unavailable")
    return resolve_model_snapshot(model) / "onnx" / "model.onnx"


def run_background_removal(
    model: dict,
    source: str,
    output: str,
    *,
    working_directory: Path | None = None,
    require_transparent_background: bool = False,
    cancel_event: threading.Event | None = None,
) -> Path:
    image = resolve_input_image(source, working_directory)
    destination = background_output_path(output)
    checkpoint = background_checkpoint(model)
    command = [str(REMBG_PYTHON), "-m", "local_ai_toolbox.background", str(checkpoint), str(image)]
    if require_transparent_background:
        command.append("--require-transparent-background")
    env = offline_environment()
    env["PYTHONPATH"] = str(ROOT / "src")
    with resource_lock(cancel_event=cancel_event), tempfile.TemporaryDirectory(prefix=".ai-kit-cutout-", dir=destination.parent) as work:
        try:
            run_process(
                command,
                cwd=work, env=env, timeout=600, cancel_event=cancel_event,
            )
            os.link(Path(work) / "cutout.png", destination)
        except subprocess.TimeoutExpired as exc:
            raise ToolboxError("Background removal timed out") from exc
        except subprocess.CalledProcessError as exc:
            raise ToolboxError(f"BiRefNet background removal failed (exit {exc.returncode})") from exc
        except FileExistsError as exc:
            raise ToolboxError(f"Output already exists: {destination}") from exc
    return destination


def write_cutout(checkpoint: Path, source: Path, require_transparent_background: bool = False) -> None:
    import numpy as np
    import onnxruntime as ort
    from PIL import Image, ImageChops, ImageOps
    from rembg import remove
    from rembg.sessions.birefnet_general import BiRefNetSessionGeneral

    class PinnedBiRefNet(BiRefNetSessionGeneral):
        @classmethod
        def download_models(cls, *args, **kwargs):
            return checkpoint

        def normalize(self, img, mean, std, size):
            # The pinned export expects bilinear resizing and a fixed 1/255 rescale.
            resized = img.convert("RGB").resize(size, Image.Resampling.BILINEAR)
            pixels = np.asarray(resized, dtype=np.float32) / 255
            pixels = (pixels - np.asarray(mean, dtype=np.float32)) / np.asarray(std, dtype=np.float32)
            return {self.inner_session.get_inputs()[0].name: np.ascontiguousarray(pixels.transpose(2, 0, 1)[None])}

    with Image.open(source) as original:
        if original.width * original.height > 16_777_216:
            raise ToolboxError("Input exceeds the 16 megapixel limit")
        image = ImageOps.exif_transpose(original).convert("RGBA")
    settings = ort.SessionOptions()
    settings.intra_op_num_threads = 4
    settings.inter_op_num_threads = 1
    session = PinnedBiRefNet("birefnet-general", settings, providers=["CPUExecutionProvider"])
    cutout = remove(image.convert("RGB"), session=session, decontaminate=True).convert("RGBA")
    if cutout.size != image.size:
        raise ToolboxError("Background removal returned unexpected image dimensions")
    alpha = cutout.getchannel("A")
    input_alpha = image.getchannel("A")
    if input_alpha.getextrema() != (255, 255):
        alpha = ImageChops.multiply(alpha, input_alpha)
        cutout.putalpha(alpha)
    low, high = alpha.getextrema()
    if low == high:
        raise ToolboxError("Background removal returned no usable alpha separation")
    if require_transparent_background and (low != 0 or high < 250):
        raise ToolboxError("Game asset requires fully transparent background pixels and a nearly opaque foreground")
    cutout.info.clear()
    cutout.save("cutout.png", format="PNG")
    with Image.open("cutout.png") as validated:
        if validated.format != "PNG" or validated.mode != "RGBA" or validated.size != image.size:
            raise ToolboxError("Background removal returned an invalid PNG")
        validated.load()


if __name__ == "__main__":
    try:
        write_cutout(
            Path(sys.argv[1]), Path(sys.argv[2]),
            require_transparent_background=sys.argv[3:] == ["--require-transparent-background"],
        )
    except (ToolboxError, OSError) as exc:
        raise SystemExit(str(exc)) from exc
