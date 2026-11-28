from __future__ import annotations

import json
import re
import threading
from dataclasses import dataclass
from pathlib import Path

from .service import OperationCancelled, ToolboxError
from .speech import run_speech, speech_checkpoint, validate_speech_request


LOCALES = ("en", "fr", "ar", "de", "es")
LINE_ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}")
MAX_MANIFEST_SIZE = 1024 * 1024


@dataclass(frozen=True)
class Voiceover:
    line_id: str
    locale: str
    text: str
    voice: str | None

    @property
    def relative_path(self) -> Path:
        return Path(self.locale) / f"{self.line_id}.wav"


def unique_object(pairs: list[tuple[str, object]]) -> dict:
    data = {}
    for key, value in pairs:
        if key in data:
            raise ToolboxError(f"Duplicate JSON key: {key}")
        data[key] = value
    return data


def load_voiceovers(path: Path) -> tuple[int, list[Voiceover]]:
    with path.expanduser().open("rb") as stream:
        raw = stream.read(MAX_MANIFEST_SIZE + 1)
    if len(raw) > MAX_MANIFEST_SIZE:
        raise ToolboxError("Voiceover manifest exceeds 1 MiB")
    manifest = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object)
    if not isinstance(manifest, dict) or set(manifest) - {"version", "seed", "voices", "lines"}:
        raise ToolboxError("Voiceover manifest must contain only version, seed, voices and lines")
    if type(manifest.get("version")) is not int or manifest["version"] != 1:
        raise ToolboxError("Voiceover manifest version must be 1")
    seed = manifest.get("seed", 42)
    if type(seed) is not int or not 0 <= seed <= 2**32 - 1:
        raise ToolboxError("Voiceover seed must be between 0 and 4294967295")

    lines = manifest.get("lines")
    if not isinstance(lines, list) or not lines:
        raise ToolboxError("Voiceover manifest requires a nonempty lines array")
    voices = manifest.get("voices", {})
    if not isinstance(voices, dict) or not all(isinstance(voice, str) for voice in voices.values()):
        raise ToolboxError("Voiceover descriptions must be strings indexed by locale")

    used_ids = set()
    locales = None
    jobs = []
    for line in lines:
        if not isinstance(line, dict) or set(line) != {"id", "translations"}:
            raise ToolboxError("Each voiceover line requires an id and translations")
        line_id = line["id"]
        if not isinstance(line_id, str) or not LINE_ID.fullmatch(line_id) or line_id in used_ids:
            raise ToolboxError("Voiceover IDs must be unique and contain 1 to 64 lowercase letters, digits, underscores or hyphens")
        used_ids.add(line_id)
        translations = line["translations"]
        if not isinstance(translations, dict) or not translations or set(translations) - set(LOCALES):
            raise ToolboxError(f"Line {line_id} must provide translations keyed by supported locale")
        if locales is None:
            locales = set(translations)
        elif locales != set(translations):
            raise ToolboxError(f"Line {line_id} must use the same locales as the first line")
        for locale in LOCALES:
            if locale not in translations:
                continue
            text, voice = translations[locale], voices.get(locale)
            try:
                validate_speech_request(text, voice, seed)
            except ToolboxError as exc:
                raise ToolboxError(f"Line {line_id}, locale {locale}: {exc}") from exc
            jobs.append(Voiceover(line_id, locale, text, voice))
    if set(voices) - locales:
        raise ToolboxError("Voice descriptions must refer to locales present in the translations")
    return seed, jobs


def run_localization(
    model: dict, manifest: Path, output_dir: Path, cancel_event: threading.Event | None = None,
) -> Path:
    seed, jobs = load_voiceovers(manifest)
    destination = output_dir.expanduser().absolute()
    if not destination.name or not destination.parent.is_dir():
        raise ToolboxError("Choose a new output directory whose parent already exists")
    if destination.exists() or destination.is_symlink():
        raise ToolboxError(f"Output directory already exists: {destination}")
    speech_checkpoint(model)
    try:
        destination.mkdir()
    except FileExistsError as exc:
        raise ToolboxError(f"Output directory already exists: {destination}") from exc
    for locale in {job.locale for job in jobs}:
        (destination / locale).mkdir()

    for job in jobs:
        try:
            run_speech(model, job.text, str(destination / job.relative_path), job.voice, seed, cancel_event)
        except OperationCancelled:
            raise
        except (ToolboxError, OSError) as exc:
            raise ToolboxError(f"Voiceover {job.line_id} ({job.locale}) failed: {exc}") from exc
    summary = destination / "voiceovers.json"
    index = {
        "version": 1,
        "repository": model["repository"],
        "revision": model["revision"],
        "seed": seed,
        "files": [
            {"id": job.line_id, "locale": job.locale, "path": job.relative_path.as_posix()}
            for job in jobs
        ],
    }
    with summary.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(index, indent=2) + "\n")
    return summary
