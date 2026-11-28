from __future__ import annotations

import threading
from pathlib import Path
from typing import Any, Callable

from .background import MODEL_ID as BACKGROUND_MODEL_ID, run_background_removal
from .cli import model_by_id
from .document_review import MODEL_ID as DOCUMENT_MODEL_ID, run_document_review
from .images import MODEL_ID as IMAGE_MODEL_ID, run_image
from .localization import run_localization
from .recipes import run_game_asset
from .service import ToolboxError
from .speech import MODEL_ID as SPEECH_MODEL_ID, run_speech
from .subtitles import run_subtitles
from .transcription import LANGUAGES, MODEL_ID as WHISPER_MODEL_ID, run_transcription

PATH_NOTE = "A path relative to, or inside, the MCP process working directory."
NEW_PATH_NOTE = "A new path inside the MCP process working directory. Its parent folder must exist."


def _string(description: str, max_length: int = 1024) -> dict:
    return {"type": "string", "minLength": 1, "maxLength": max_length, "description": description}


def _integer(minimum: int, maximum: int, default: int, description: str) -> dict:
    return {"type": "integer", "minimum": minimum, "maximum": maximum, "default": default,
            "description": description}


SIZE = _integer(256, 1024, 512, "Pixels, a multiple of 16.")
SEED = _integer(0, 2**32 - 1, 42, "Seed for a repeatable result.")
LANGUAGE = {"type": "string", "enum": list(LANGUAGES), "default": "auto"}


def workspace_path(raw: Any, field: str, root: Path | None = None) -> Path:
    if not isinstance(raw, str) or not raw.strip() or "\x00" in raw:
        raise ToolboxError(f"{field} must be a nonempty path")
    supplied = Path(raw).expanduser()
    if ".." in supplied.parts:
        raise ToolboxError(f"{field} cannot contain parent traversal")
    base = (root or Path.cwd()).resolve()
    candidate = supplied if supplied.is_absolute() else base / supplied
    parent = candidate.parent.resolve()
    try:
        parent.relative_to(base)
    except ValueError as exc:
        raise ToolboxError(f"{field} must be inside the MCP working directory") from exc
    return parent / candidate.name


def _validate(schema: dict, arguments: Any) -> dict:
    if not isinstance(arguments, dict):
        raise ToolboxError("Tool arguments must be a JSON object")
    properties = schema["properties"]
    unexpected = set(arguments) - set(properties)
    if unexpected:
        raise ToolboxError(f"Unsupported tool arguments: {sorted(unexpected)}")
    missing = [name for name in schema.get("required", []) if name not in arguments]
    if missing:
        raise ToolboxError(f"Missing tool arguments: {missing}")
    values = {}
    for name, rules in properties.items():
        if name not in arguments:
            if "default" in rules:
                values[name] = rules["default"]
            continue
        value = arguments[name]
        if rules["type"] == "integer":
            if type(value) is not int or not rules["minimum"] <= value <= rules["maximum"]:
                raise ToolboxError(f"{name} must be an integer from {rules['minimum']} to {rules['maximum']}")
        elif rules["type"] == "string":
            if not isinstance(value, str) or not rules.get("minLength", 0) <= len(value) <= rules.get("maxLength", 10**6):
                raise ToolboxError(f"{name} must be a string of the allowed length")
            if "enum" in rules and value not in rules["enum"]:
                raise ToolboxError(f"{name} must be one of: {', '.join(rules['enum'])}")
        values[name] = value
    return values


def _image(args: dict, cancel: threading.Event) -> list[Path]:
    reference = str(workspace_path(args["reference"], "reference")) if "reference" in args else None
    return [run_image(
        model_by_id(IMAGE_MODEL_ID), args["prompt"], str(workspace_path(args["output"], "output")),
        args["width"], args["height"], args["seed"], reference, cancel_event=cancel,
    )]


def _cutout(args: dict, cancel: threading.Event) -> list[Path]:
    return [run_background_removal(
        model_by_id(BACKGROUND_MODEL_ID), str(workspace_path(args["input"], "input")),
        str(workspace_path(args["output"], "output")), cancel_event=cancel,
    )]


def _game_asset(args: dict, cancel: threading.Event) -> list[Path]:
    return [run_game_asset(
        model_by_id(IMAGE_MODEL_ID), model_by_id(BACKGROUND_MODEL_ID), args["prompt"],
        str(workspace_path(args["output"], "output")), args["width"], args["height"], args["seed"],
        cancel_event=cancel,
    )]


def _speak(args: dict, cancel: threading.Event) -> list[Path]:
    return [run_speech(
        model_by_id(SPEECH_MODEL_ID), args["text"], str(workspace_path(args["output"], "output")),
        args.get("voice"), args.get("seed"), cancel,
    )]


def _transcribe(args: dict, cancel: threading.Event) -> list[Path]:
    return [run_transcription(
        model_by_id(WHISPER_MODEL_ID), str(workspace_path(args["input"], "input")),
        str(workspace_path(args["output"], "output")), args["language"], cancel,
    )]


def _subtitles(args: dict, cancel: threading.Event) -> list[Path]:
    return list(run_subtitles(
        model_by_id(WHISPER_MODEL_ID), workspace_path(args["input"], "input"),
        workspace_path(args["output_dir"], "output_dir"), args["language"], cancel,
    ))


def _localize(args: dict, cancel: threading.Event) -> list[Path]:
    return [run_localization(
        model_by_id(SPEECH_MODEL_ID), workspace_path(args["manifest"], "manifest"),
        workspace_path(args["output_dir"], "output_dir"), cancel,
    )]


def _review(args: dict, cancel: threading.Event) -> list[Path]:
    return [run_document_review(
        model_by_id(DOCUMENT_MODEL_ID), workspace_path(args["input"], "input"),
        workspace_path(args["output"], "output"), cancel,
    )]


def _tool(name: str, title: str, description: str, properties: dict, required: list[str],
          handler: Callable[[dict, threading.Event], list[Path]]) -> tuple[dict, Callable]:
    schema = {"type": "object", "properties": properties, "required": required, "additionalProperties": False}
    return {"name": name, "title": title, "description": description, "inputSchema": schema}, handler


IMAGE_PROPERTIES = {
    "prompt": _string("What the image shows.", 4000),
    "output": _string(NEW_PATH_NOTE + " Ends in .png."),
    "width": SIZE, "height": SIZE, "seed": SEED,
}
MEDIA_TOOLS = dict((definition["name"], (definition, handler)) for definition, handler in (
    _tool("generate_image", "Generate an image locally",
          "Generates a PNG on this Mac with the pinned FLUX.2 Klein model, in about 13 seconds at 512 px. "
          "Returns the file path. Use it whenever a task needs a new picture.",
          IMAGE_PROPERTIES, ["prompt", "output"], _image),
    _tool("edit_image", "Edit an image locally",
          "Edits one reference image on this Mac with FLUX.2 Klein and writes a new PNG. Returns the file path.",
          {**IMAGE_PROPERTIES, "reference": _string(PATH_NOTE + " BMP, JPEG, PNG or WebP.")},
          ["prompt", "reference", "output"], _image),
    _tool("remove_background", "Remove an image background locally",
          "Writes a transparent PNG cutout with the pinned BiRefNet model. Returns the file path.",
          {"input": _string(PATH_NOTE + " BMP, JPEG, PNG or WebP."), "output": _string(NEW_PATH_NOTE + " Ends in .png.")},
          ["input", "output"], _cutout),
    _tool("make_game_asset", "Make a transparent game asset locally",
          "Generates an isolated object with FLUX.2 Klein and removes its background, for icons and sprites. "
          "Fails unless the result has fully transparent background pixels. Returns the PNG path.",
          IMAGE_PROPERTIES, ["prompt", "output"], _game_asset),
    _tool("speak", "Generate speech locally",
          "Writes a 48 kHz mono WAV with the pinned VoxCPM2 model. Returns the file path.",
          {"text": _string("Up to 1,000 characters.", 1000), "output": _string(NEW_PATH_NOTE + " Ends in .wav."),
           "voice": _string("Optional synthetic voice description, without parentheses.", 300),
           "seed": {k: v for k, v in SEED.items() if k != "default"}},
          ["text", "output"], _speak),
    _tool("transcribe", "Transcribe audio locally",
          "Transcribes an audio file with timestamps using whisper.cpp. Returns the path of the JSON, SRT, VTT "
          "or TXT file.",
          {"input": _string(PATH_NOTE + " AAC, AIFF, FLAC, M4A, MP3, Ogg, Opus or WAV."),
           "output": _string(NEW_PATH_NOTE + " Ends in .json, .srt, .vtt or .txt."), "language": LANGUAGE},
          ["input", "output"], _transcribe),
    _tool("make_subtitles", "Make subtitles locally",
          "Creates matching SRT and WebVTT files from the first audio track of a video or audio file. "
          "Returns both paths.",
          {"input": _string(PATH_NOTE), "output_dir": _string("A new folder inside the MCP working directory."),
           "language": LANGUAGE},
          ["input", "output_dir"], _subtitles),
    _tool("localize_voiceovers", "Generate localized voiceovers locally",
          "Generates one WAV per line and locale from a version 1 voiceover manifest, plus a voiceovers.json "
          "index. Returns the index path.",
          {"manifest": _string(PATH_NOTE + " UTF-8 JSON manifest."),
           "output_dir": _string("A new folder inside the MCP working directory.")},
          ["manifest", "output_dir"], _localize),
    _tool("review_document", "Review a PDF locally",
          "Summarizes a text-layer PDF of up to 25 pages with the local Qwen3.8 27B model. Every finding cites a "
          "page and a quote that is checked against that page. Returns the Markdown report path.",
          {"input": _string(PATH_NOTE + " A PDF with extractable text."), "output": _string(NEW_PATH_NOTE + " Ends in .md.")},
          ["input", "output"], _review),
))


def call_media_tool(name: str, arguments: Any, cancel_event: threading.Event) -> list[Path]:
    definition, handler = MEDIA_TOOLS[name]
    return handler(_validate(definition["inputSchema"], arguments), cancel_event)
