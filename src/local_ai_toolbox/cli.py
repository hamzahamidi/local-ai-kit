from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import threading
from pathlib import Path, PurePosixPath
from typing import Any

from .background import MODEL_ID as BACKGROUND_MODEL_ID, run_background_removal
from .document_review import MODEL_ID as DOCUMENT_MODEL_ID, run_document_review
from .images import MODEL_ID as IMAGE_MODEL_ID, run_image
from .lifecycle import apply_lock, compare_pins, export_installed, read_lock, restore_plan, snapshot_lock, write_lock
from .localization import run_localization
from .recipes import run_game_asset
from .service import ToolboxError, resource_lock, resolve_model_snapshot, run_local_chat
from .setup import PROFILE_FILE, apply_profile, hardware, installation_plan, verify_model
from .speech import MODEL_ID as SPEECH_MODEL_ID, run_speech
from .subtitles import run_subtitles
from .transcription import LANGUAGES, MODEL_ID as WHISPER_MODEL_ID, WHISPER_CLI, run_transcription


ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT / "config" / "models.json"
VALID_STATUSES = {
    "not_installed",
    "installed_unverified",
    "verified_operational",
    "blocked_compatibility",
    "blocked_licensing",
    "blocked_storage_or_memory",
    "requires_manual_configuration",
    "deferred",
    "experimental",
}


def load_registry() -> dict[str, Any]:
    try:
        with REGISTRY.open(encoding="utf-8") as stream:
            data = json.load(stream)
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Cannot read model registry at {REGISTRY}: {exc}") from exc
    if data.get("schema_version") != 1 or not isinstance(data.get("models"), list):
        raise RuntimeError(f"Unsupported model registry format at {REGISTRY}")
    model_ids: set[str] = set()
    for model in data["models"]:
        if not isinstance(model, dict):
            raise RuntimeError("Every model registry entry must be an object")
        model_id = model.get("id")
        if not isinstance(model_id, str) or not model_id or model_id in model_ids:
            raise RuntimeError(f"Invalid or duplicate model ID: {model_id!r}")
        model_ids.add(model_id)
        if not isinstance(model.get("repository"), str) or not model["repository"]:
            raise RuntimeError(f"Model {model_id} has no repository")
        revision = model.get("revision")
        if (
            not isinstance(revision, str)
            or len(revision) != 40
            or any(character not in "0123456789abcdef" for character in revision.lower())
        ):
            raise RuntimeError(f"Model {model_id} has no pinned revision")
        if not isinstance(model.get("size_bytes"), int) or model["size_bytes"] <= 0:
            raise RuntimeError(f"Model {model_id} has an invalid size")
        files = model.get("files")
        if not isinstance(files, list) or not files:
            raise RuntimeError(f"Model {model_id} has no required file list")
        if any(
            not isinstance(file_name, str)
            or not file_name
            or "\\" in file_name
            or PurePosixPath(file_name).is_absolute()
            or ".." in PurePosixPath(file_name).parts
            for file_name in files
        ):
            raise RuntimeError(f"Model {model_id} has an unsafe file path")
        if len(files) != len(set(files)):
            raise RuntimeError(f"Model {model_id} has duplicate file paths")
        if model.get("status") not in VALID_STATUSES:
            raise RuntimeError(f"Model {model_id} has an unsupported status")
    return data


def runtime_status() -> dict[str, Any]:
    managed_envs = {name: ROOT / ".venvs" / name for name in ("mlx", "mflux", "rembg")}

    def find_tool(name: str, env: str | None = None) -> str | None:
        path = shutil.which(name)
        if path:
            return path
        if env is not None:
            candidate = managed_envs[env] / "bin" / name
            if candidate.is_file():
                return str(candidate)
        return None

    tools = {
        "huggingface_cli": find_tool("hf", "mlx"),
        "uv": find_tool("uv"),
        "whisper_cpp": str(WHISPER_CLI) if WHISPER_CLI.is_file() else None,
        "rembg": find_tool("rembg", "rembg"),
        "mflux_flux2": find_tool("mflux-generate-flux2", "mflux"),
        "mflux_flux2_edit": find_tool("mflux-generate-flux2-edit", "mflux"),
        "mlx_audio_tts": find_tool("mlx_audio.tts.generate", "mlx"),
        "ffmpeg": shutil.which("ffmpeg"),
        "claude_code": shutil.which("claude"),
        "codex": shutil.which("codex"),
    }
    environments = {
        name: str(path / "bin" / "python") if (path / "bin" / "python").is_file() else None
        for name, path in managed_envs.items()
    }
    return {"hardware": hardware(), "tools": tools, "managed_environments": environments}


def model_by_id(model_id: str) -> dict[str, Any]:
    for model in load_registry()["models"]:
        if model["id"] == model_id:
            return model
    raise ToolboxError(f"Unknown model ID: {model_id}")


def run_chat(
    prompt: str,
    model_id: str = "qwen35-light",
    max_tokens: int = 512,
    image_paths: list[str] | None = None,
    thinking: bool = False,
    cancel_event: threading.Event | None = None,
) -> str:
    model = model_by_id(model_id)
    if "chat" not in model.get("capabilities", []):
        raise ToolboxError(f"Model does not support chat: {model_id}")
    return run_local_chat(
        model=model,
        prompt=prompt,
        max_tokens=max_tokens,
        image_paths=image_paths,
        thinking=thinking,
        cancel_event=cancel_event,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ai-kit", description="Use and inspect the local AI workstation.")
    subparsers = parser.add_subparsers(dest="command", required=True)
    for name, help_text in (
        ("doctor", "Report available toolbox command line tools."),
        ("models", "Show pinned model registry entries and their state."),
    ):
        command = subparsers.add_parser(name, help=help_text, description=help_text)
        command.add_argument("--json", action="store_true", help="Print machine readable JSON.")

    ask = subparsers.add_parser("ask", help="Run a local text or image question.")
    ask.add_argument("--model", default="qwen35-light", help="Installed model ID from the registry.")
    ask.add_argument("--prompt", required=True, help="Prompt text sent to the local model.")
    ask.add_argument("--image", action="append", default=[], help="Image file inside the current working directory. Repeat up to four times.")
    ask.add_argument("--max-tokens", type=int, default=512, help="Maximum generated tokens, from 1 to 1024.")
    ask.add_argument("--thinking", action="store_true", help="Enable the model's reasoning mode.")
    for name, description in (
        ("image-generate", "Generate a PNG from text using the pinned FLUX.2 Klein model."),
        ("image-edit", "Edit one reference image using the pinned FLUX.2 Klein model."),
    ):
        command = subparsers.add_parser(name, help=description)
        command.add_argument("--prompt", required=True)
        command.add_argument("--output", required=True, help="New PNG path in an existing directory.")
        command.add_argument("--width", type=int, default=512)
        command.add_argument("--height", type=int, default=512)
        command.add_argument("--seed", type=int, default=42)
        if name == "image-edit":
            command.add_argument("--reference", required=True, help="Local image inside the current working directory.")
    transcribe = subparsers.add_parser("transcribe", help="Transcribe a local audio file with segment timestamps.")
    transcribe.add_argument("--input", required=True)
    transcribe.add_argument("--output", required=True, help="New JSON, SRT, VTT or TXT path in an existing directory.")
    transcribe.add_argument("--language", choices=LANGUAGES, default="auto")
    speech = subparsers.add_parser("speak", help="Generate a local 48 kHz WAV from text.")
    speech_input = speech.add_mutually_exclusive_group(required=True)
    speech_input.add_argument("--text")
    speech_input.add_argument("--text-file", type=Path, help="UTF-8 text file.")
    speech.add_argument("--voice", help="Optional description of a synthetic voice.")
    speech.add_argument("--seed", type=int)
    speech.add_argument("--output", required=True, help="New WAV path in an existing directory.")
    background = subparsers.add_parser("remove-background", help="Save a local image as a transparent PNG.")
    background.add_argument("--input", required=True, help="Image inside the current working directory.")
    background.add_argument("--output", required=True, help="New PNG path in an existing directory.")
    recipe = subparsers.add_parser("run", help="Run a local production recipe.")
    recipes = recipe.add_subparsers(dest="recipe", required=True)
    game_asset = recipes.add_parser("game-asset", help="Generate an isolated game asset as a transparent PNG.")
    game_asset.add_argument("--prompt", required=True)
    game_asset.add_argument("--output", required=True, help="New PNG path in an existing directory.")
    game_asset.add_argument("--width", type=int, default=512)
    game_asset.add_argument("--height", type=int, default=512)
    game_asset.add_argument("--seed", type=int, default=42)
    localization = recipes.add_parser("localization", help="Generate localized WAV voiceovers from a JSON manifest.")
    localization.add_argument("--input", required=True, type=Path, help="UTF-8 multilingual JSON manifest.")
    localization.add_argument("--output-dir", required=True, type=Path, help="New directory for the voiceover bundle.")
    subtitles = recipes.add_parser("subtitles", help="Create SRT and WebVTT from one local video or audio file.")
    subtitles.add_argument("--input", required=True, type=Path, help="Local gameplay capture or audio file.")
    subtitles.add_argument("--output-dir", required=True, type=Path, help="New directory for both subtitle files.")
    subtitles.add_argument("--language", choices=LANGUAGES, default="auto")
    document = recipes.add_parser("document-review", help="Summarize a local PDF with page citations.")
    document.add_argument("--input", required=True, type=Path, help="A local PDF with extractable text.")
    document.add_argument("--output", required=True, type=Path, help="New Markdown report path.")
    export = subparsers.add_parser("export", help="Write a lock for verified local runtimes and model files.")
    export.add_argument("--output", required=True, type=Path)
    for name in ("restore", "rollback"):
        action = subparsers.add_parser(name, help=f"Plan or {name} a pinned workstation in this checkout.")
        action.add_argument("--input", required=True, type=Path)
        action.add_argument("--yes", action="store_true", help="Apply the plan. Without this flag, print it.")
        action.add_argument("--offline", action="store_true", help="Use only cached artifacts.")
    for name, flag in (("update", "--check"), ("upgrade", "--plan")):
        action = subparsers.add_parser(name, help="Compare an exported lock with this checkout's pins.")
        action.add_argument(flag, required=True, action="store_true")
        action.add_argument("--input", required=True, type=Path)
        if name == "upgrade":
            action.add_argument("--output", type=Path, help="New lock path for the proposed pins.")
    for name, help_text in (
        ("recommend", "Check whether this Mac fits the starter profile."),
        ("plan", "Show the pinned starter installation plan."),
        ("apply", "Install the pinned starter profile."),
        ("verify", "Check model hashes and run a local text smoke test."),
    ):
        command = subparsers.add_parser(name, help=help_text)
        if name == "apply":
            command.add_argument("--yes", action="store_true", help="Approve the runtime and model installation.")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        if args.command in {"export", "restore", "rollback", "update", "upgrade"}:
            catalog = {model["id"]: model for model in load_registry()["models"]}
            if args.command == "export":
                export_installed(catalog, args.output)
                print(args.output.expanduser().absolute())
                return 0
            lock = read_lock(args.input)
            if args.command in {"restore", "rollback"}:
                if args.yes:
                    apply_lock(catalog, lock, args.offline)
                    print("Pinned workstation verified.")
                else:
                    print(json.dumps(restore_plan(catalog, lock), indent=2))
                return 0
            target = snapshot_lock(catalog, [model["id"] for model in lock["models"]])
            print(json.dumps(compare_pins(lock, target), indent=2))
            if args.command == "upgrade" and args.output:
                write_lock(args.output, target)
            return 0
        if args.command == "run" and args.recipe == "document-review":
            print(run_document_review(model_by_id(DOCUMENT_MODEL_ID), args.input, args.output))
            return 0
        if args.command == "run" and args.recipe == "game-asset":
            print(run_game_asset(
                model_by_id(IMAGE_MODEL_ID), model_by_id(BACKGROUND_MODEL_ID),
                args.prompt, args.output, args.width, args.height, args.seed,
            ))
            return 0
        if args.command == "run" and args.recipe == "localization":
            print(run_localization(model_by_id(SPEECH_MODEL_ID), args.input, args.output_dir))
            return 0
        if args.command == "run" and args.recipe == "subtitles":
            for subtitle in run_subtitles(
                model_by_id(WHISPER_MODEL_ID), args.input, args.output_dir, args.language,
            ):
                print(subtitle)
            return 0
        if args.command == "remove-background":
            print(run_background_removal(model_by_id(BACKGROUND_MODEL_ID), args.input, args.output))
            return 0
        if args.command == "speak":
            if args.text_file is None:
                spoken = args.text
            else:
                with args.text_file.expanduser().open(encoding="utf-8") as stream:
                    spoken = stream.read(1001)
            print(run_speech(model_by_id(SPEECH_MODEL_ID), spoken, args.output, args.voice, args.seed))
            return 0
        if args.command == "transcribe":
            print(run_transcription(model_by_id(WHISPER_MODEL_ID), args.input, args.output, args.language))
            return 0
        if args.command in {"image-generate", "image-edit"}:
            result = run_image(
                model_by_id(IMAGE_MODEL_ID), args.prompt, args.output,
                args.width, args.height, args.seed, getattr(args, "reference", None),
            )
            print(result)
            return 0
        if args.command in {"recommend", "plan", "apply", "verify"}:
            profile = json.loads(PROFILE_FILE.read_text(encoding="utf-8"))
            model = model_by_id(profile["model"])
            plan = installation_plan(model, profile)
            if args.command == "recommend":
                print(profile["id"] if plan["supported"] else "No supported starter profile for this machine")
            elif args.command == "plan":
                print(json.dumps(plan, indent=2))
            elif args.command == "apply":
                if not args.yes:
                    raise ToolboxError("Review the plan and pass --yes to approve installation")
                with resource_lock():
                    apply_profile(model, profile, installation_plan(model, profile))
                print("Starter runtime and model files are installed. Run ai-kit verify to check inference.")
            else:
                verify_model(model, profile)
                response = run_chat(
                    "Answer with only TOOLBOX_OK. Do not explain.",
                    model_id=model["id"],
                    max_tokens=64,
                )
                if response.strip() != "TOOLBOX_OK":
                    raise ToolboxError("Local inference returned an unexpected smoke test response")
                print("Model SHA-256 checks and local text inference passed.")
            return 0
        if args.command == "models":
            result: Any = load_registry()
            for model in result["models"]:
                model["reference_status"] = model.pop("status")
                try:
                    resolve_model_snapshot(model)
                except ToolboxError:
                    model["status"] = "snapshot_unavailable"
                else:
                    model["status"] = "snapshot_present"
        elif args.command == "doctor":
            result = runtime_status()
        else:
            print(
                run_chat(
                    prompt=args.prompt,
                    model_id=args.model,
                    max_tokens=args.max_tokens,
                    image_paths=args.image,
                    thinking=args.thinking,
                )
            )
            return 0
    except subprocess.CalledProcessError as exc:
        print(f"ai-kit: {exc.cmd[0]} exited with status {exc.returncode}", file=sys.stderr)
        return 2
    except (RuntimeError, OSError, ValueError) as exc:
        print(f"ai-kit: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0

    if args.command == "models":
        for model in result["models"]:
            size_gib = model["size_bytes"] / (1024**3)
            print(f"{model['id']}: {model['status']} ({size_gib:.3f} GiB)")
        return 0

    for name, value in result["hardware"].items():
        print(f"{name}: {value if value is not None else 'unknown'}")
    for name, path in result["tools"].items():
        print(f"{name}: {path or 'unavailable'}")
    for name, path in result["managed_environments"].items():
        print(f"{name}_environment: {path or 'unavailable'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
