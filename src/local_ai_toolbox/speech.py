from __future__ import annotations

import json
import os
import subprocess
import tempfile
import threading
import wave
from pathlib import Path

from .service import (
    MLX_PYTHON, ToolboxError, offline_environment, resolve_model_snapshot, resource_lock, run_process,
)


MODEL_ID = "voxcpm2-8bit"
GENERATE_WAV = """\
import json
import sys
from pathlib import Path

import mlx.core as mx
from mlx_audio.audio_io import write
from mlx_audio.tts.utils import load_model

request = json.load(sys.stdin)
if request["seed"] is not None:
    mx.random.seed(request["seed"])
model = load_model(Path(sys.argv[1]))
chunks = [result.audio for result in model.generate(text=request["text"], instruct=request["voice"])]
if not chunks:
    raise SystemExit("VoxCPM2 generated no audio")
audio = chunks[0] if len(chunks) == 1 else mx.concatenate(chunks)
audio = audio.astype(mx.float32)
if not mx.isfinite(audio).all().item():
    raise SystemExit("VoxCPM2 returned invalid audio samples")
write("speech.wav", audio, model.sample_rate, format="wav")
"""


def validate_wav(path: Path) -> None:
    try:
        with wave.open(str(path), "rb") as wav:
            if (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) != (48000, 1, 2):
                raise ToolboxError("Expected a 48 kHz mono PCM WAV")
            frames = wav.getnframes()
            samples = wav.readframes(frames)
            if frames == 0 or len(samples) != frames * 2 or not any(samples):
                raise ToolboxError("Speech WAV is silent, empty, or truncated")
    except (wave.Error, EOFError) as exc:
        raise ToolboxError("Speech output is not a valid WAV") from exc


def validate_speech_request(text: str, voice: str | None, seed: int | None) -> None:
    if not isinstance(text, str) or not text.strip() or len(text) > 1000 or "\x00" in text:
        raise ToolboxError("Speech text must contain 1 to 1,000 characters")
    if voice is not None and (
        not isinstance(voice, str) or not voice.strip() or len(voice) > 300
        or any(char in voice for char in "\x00()")
    ):
        raise ToolboxError("Choose a voice description from 1 to 300 characters without parentheses")
    if seed is not None and (type(seed) is not int or not 0 <= seed <= 2**32 - 1):
        raise ToolboxError("Speech seed must be between 0 and 4294967295")


def speech_checkpoint(model: dict) -> Path:
    if not MLX_PYTHON.is_file():
        raise ToolboxError("The pinned MLX Audio environment is unavailable")
    return resolve_model_snapshot(model)


def run_speech(
    model: dict, text: str, output: str, voice: str | None, seed: int | None,
    cancel_event: threading.Event | None = None,
) -> Path:
    validate_speech_request(text, voice, seed)
    destination = Path(output).expanduser().absolute()
    if destination.suffix.lower() != ".wav" or not destination.parent.is_dir():
        raise ToolboxError("Choose a WAV output path in an existing directory")
    if destination.exists() or destination.is_symlink():
        raise ToolboxError(f"Output already exists: {destination}")
    snapshot = speech_checkpoint(model)
    request = json.dumps({"text": text, "voice": voice, "seed": seed}, ensure_ascii=False)
    env = offline_environment()
    env.pop("PYTHONPATH", None)
    with resource_lock(cancel_event=cancel_event), tempfile.TemporaryDirectory(prefix=".ai-kit-speech-", dir=destination.parent) as work:
        try:
            run_process(
                [str(MLX_PYTHON), "-c", GENERATE_WAV, str(snapshot)],
                cwd=work, input=request, encoding="utf-8", env=env, timeout=600, cancel_event=cancel_event,
            )
            staged = Path(work) / "speech.wav"
            validate_wav(staged)
            os.link(staged, destination)
        except subprocess.TimeoutExpired as exc:
            raise ToolboxError("Speech generation timed out") from exc
        except subprocess.CalledProcessError as exc:
            raise ToolboxError(f"MLX Audio speech generation failed (exit {exc.returncode})") from exc
        except FileExistsError as exc:
            raise ToolboxError(f"Output already exists: {destination}") from exc
    return destination
