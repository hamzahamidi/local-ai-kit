from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import threading
from html import escape
from pathlib import Path

from .service import (
    ROOT, ToolboxError, offline_environment, resolve_model_snapshot, resource_lock, run_process,
)


MODEL_ID = "whisper-large-v3-turbo-q5"
WHISPER_CLI = ROOT / ".venvs" / "whisper" / "bin" / "whisper-cli"
LANGUAGES = ("auto", "en", "fr", "ar", "de", "es")
AUDIO_SUFFIXES = {".aac", ".aif", ".aiff", ".flac", ".m4a", ".mp3", ".ogg", ".opus", ".wav"}


def parse_transcript(raw: str, language: str) -> dict:
    try:
        data = json.loads(raw)
        detected = data["result"]["language"]
        entries = data["transcription"]
        if not isinstance(detected, str) or not isinstance(entries, list):
            raise ValueError
        if language != "auto" and detected != language:
            raise ValueError
        segments = []
        previous_start = -1
        for entry in entries:
            start, end = entry["offsets"]["from"], entry["offsets"]["to"]
            text = entry["text"].strip()
            if type(start) is not int or type(end) is not int or not 0 <= start < end or start < previous_start:
                raise ValueError
            previous_start = start
            if text:
                segments.append({"start_ms": start, "end_ms": end, "text": text})
        return {"language": detected, "segments": segments}
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise ToolboxError("whisper.cpp returned invalid transcript data or timestamps") from exc


def timestamp(milliseconds: int, separator: str) -> str:
    seconds, milliseconds = divmod(milliseconds, 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}{separator}{milliseconds:03d}"


def render_transcript(transcript: dict, suffix: str) -> str:
    segments = transcript["segments"]
    if suffix == ".json":
        return json.dumps(transcript, ensure_ascii=False, indent=2) + "\n"
    if suffix == ".txt":
        return "".join(f"{segment['text']}\n" for segment in segments)
    srt = suffix == ".srt"
    separator = "," if srt else "."
    cues = []
    for index, segment in enumerate(segments, start=1):
        start = timestamp(segment["start_ms"], separator)
        end = timestamp(segment["end_ms"], separator)
        text = escape(" ".join(segment["text"].splitlines()), quote=False)
        cue = f"{start} --> {end}\n{text}\n"
        cues.append(f"{index}\n{cue}" if srt else cue)
    return ("" if srt else "WEBVTT\n\n") + "\n".join(cues)


def transcribe_media(
    model: dict, source: Path, language: str, root: Path, *, preserve_timeline: bool = False,
    cancel_event: threading.Event | None = None,
) -> dict:
    if not WHISPER_CLI.is_file():
        raise ToolboxError("The pinned whisper.cpp runtime is unavailable")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise ToolboxError("FFmpeg is required to prepare transcription audio")

    name, = model["files"]
    checkpoint = resolve_model_snapshot(model) / name
    env = offline_environment()
    wav = root / "audio.wav"
    json_path = root / "whisper.json"
    timeline = ["-copyts", "-start_at_zero"] if preserve_timeline else []
    sync = ["-af", "aresample=async=1:first_pts=0"] if preserve_timeline else []
    try:
        run_process(
            [ffmpeg, "-nostdin", "-v", "error", "-protocol_whitelist", "file", *timeline,
             "-i", str(source), "-map", "0:a:0", "-vn", *sync, "-ac", "1", "-ar", "16000",
             "-c:a", "pcm_s16le", str(wav)],
            env=env, timeout=1800, cancel_event=cancel_event,
        )
        with resource_lock(cancel_event=cancel_event):
            run_process(
                [str(WHISPER_CLI), "--model", str(checkpoint), "--file", str(wav),
                 "--language", language, "--output-json", "--output-file", str(json_path.with_suffix(""))],
                env=env, timeout=3600, cancel_event=cancel_event,
            )
        return parse_transcript(json_path.read_text(encoding="utf-8"), language)
    except subprocess.TimeoutExpired as exc:
        raise ToolboxError("Transcription timed out") from exc
    except subprocess.CalledProcessError as exc:
        raise ToolboxError(f"Transcription failed in {Path(exc.cmd[0]).name} (exit {exc.returncode})") from exc


def run_transcription(
    model: dict, audio: str, output: str, language: str, cancel_event: threading.Event | None = None,
) -> Path:
    source = Path(audio).expanduser().resolve(strict=True)
    if source.suffix.lower() not in AUDIO_SUFFIXES or not source.is_file():
        raise ToolboxError("Choose a local AAC, AIFF, FLAC, M4A, MP3, Ogg, Opus or WAV audio file")
    destination = Path(output).expanduser().absolute()
    suffix = destination.suffix.lower()
    if suffix not in {".json", ".srt", ".vtt", ".txt"} or not destination.parent.is_dir():
        raise ToolboxError("Choose a JSON, SRT, VTT or TXT output path in an existing directory")
    if destination.exists() or destination.is_symlink():
        raise ToolboxError(f"Output already exists: {destination}")
    with tempfile.TemporaryDirectory(prefix=".ai-kit-transcribe-", dir=destination.parent) as work:
        root = Path(work)
        transcript = transcribe_media(model, source, language, root, cancel_event=cancel_event)
        staged = root / "output"
        staged.write_text(render_transcript(transcript, suffix), encoding="utf-8")
        try:
            os.link(staged, destination)
        except FileExistsError as exc:
            raise ToolboxError(f"Output already exists: {destination}") from exc
    return destination
