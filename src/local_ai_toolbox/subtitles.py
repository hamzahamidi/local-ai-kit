import os
import re
import shutil
import subprocess
import threading
import wave
from pathlib import Path
from tempfile import TemporaryDirectory

from .service import ToolboxError, offline_environment, run_process
from .transcription import AUDIO_SUFFIXES, render_transcript, transcribe_media


VIDEO_SUFFIXES = {".avi", ".m4v", ".mkv", ".mov", ".mp4", ".webm"}
SILENCE_EVENT = re.compile(r"\bsilence_(start|end):\s+(\d+(?:\.\d+)?)")


def audible_regions(
    audio: Path, cancel_event: threading.Event | None = None,
) -> tuple[int, list[tuple[int, int]]]:
    with wave.open(str(audio), "rb") as wav:
        duration = round(wav.getnframes() * 1000 / wav.getframerate())
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise ToolboxError("FFmpeg is required to check the decoded audio for silent gaps")
    try:
        scan = run_process(
            [ffmpeg, "-nostdin", "-hide_banner", "-i", str(audio),
             "-af", "silencedetect=noise=-42dB:duration=0.5", "-f", "null", "-"],
            env=offline_environment(), capture_output=True, text=True, timeout=1800, cancel_event=cancel_event,
        )
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise ToolboxError("Could not check the decoded audio for silent gaps") from exc
    regions = []
    start = 0
    for kind, value in SILENCE_EVENT.findall(scan.stderr):
        offset = min(duration, round(float(value) * 1000))
        if kind == "start":
            if start is not None and offset > start:
                regions.append((start, offset))
            start = None
        else:
            start = offset
    if start is not None and start < duration:
        regions.append((start, duration))
    return duration, regions


def align_clear_gaps(transcript: dict, duration: int, regions: list[tuple[int, int]]) -> dict:
    segments = transcript["segments"]
    if len(regions) < 2 or len(segments) != len(regions):
        return transcript
    if any(
        start >= cue["end_ms"] or end <= cue["start_ms"]
        for cue, (start, end) in zip(segments, regions, strict=True)
    ):
        return transcript
    return {
        **transcript,
        "segments": [
            {
                **cue,
                "start_ms": max(0, start - 80),
                "end_ms": min(duration, end + 120),
            }
            for cue, (start, end) in zip(segments, regions, strict=True)
        ],
    }


def run_subtitles(
    model: dict, media: Path, output_dir: Path, language: str, cancel_event: threading.Event | None = None,
) -> tuple[Path, Path]:
    source = media.expanduser().resolve(strict=True)
    if not source.is_file() or source.suffix.lower() not in AUDIO_SUFFIXES | VIDEO_SUFFIXES:
        raise ToolboxError("Choose a supported local video or audio file")
    destination = output_dir.expanduser().absolute()
    if not destination.name or not destination.parent.is_dir():
        raise ToolboxError("Choose a new output directory whose parent already exists")
    if destination.exists() or destination.is_symlink():
        raise ToolboxError(f"Output directory already exists: {destination}")

    with TemporaryDirectory(prefix=".ai-kit-subtitles-", dir=destination.parent) as work:
        scratch = Path(work)
        transcript = transcribe_media(
            model, source, language, scratch, preserve_timeline=True, cancel_event=cancel_event,
        )
        if not transcript["segments"]:
            raise ToolboxError("No speech cues were returned. Check that the first audio track contains dialogue.")
        transcript = align_clear_gaps(transcript, *audible_regions(scratch / "audio.wav", cancel_event))
        srt = scratch / f"{source.stem}.srt"
        vtt = scratch / f"{source.stem}.vtt"
        for staged in (srt, vtt):
            staged.write_text(render_transcript(transcript, staged.suffix), encoding="utf-8")
        try:
            destination.mkdir()
        except FileExistsError as exc:
            raise ToolboxError(f"Output directory already exists: {destination}") from exc
        published = []
        try:
            for staged in (srt, vtt):
                final = destination / staged.name
                os.link(staged, final)
                published.append(final)
        except OSError:
            for final in published:
                final.unlink()
            if not any(destination.iterdir()):
                destination.rmdir()
            raise
    return destination / srt.name, destination / vtt.name
