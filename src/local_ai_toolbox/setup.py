from __future__ import annotations

import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

from .service import MLX_PYTHON, ROOT, ToolboxError, hub_cache_root, resolve_model_snapshot

PROFILE_FILE = ROOT / "profiles" / "apple-silicon-48gb.json"


def hardware() -> dict:
    system = platform.system().lower()
    memory = None
    try:
        pages = os.sysconf("SC_PHYS_PAGES")
        page_size = os.sysconf("SC_PAGE_SIZE")
        if pages > 0 and page_size > 0:
            memory = pages * page_size
    except (OSError, ValueError):
        pass
    return {"platform": system, "architecture": platform.machine(), "memory_bytes": memory}


def installation_plan(model: dict, profile: dict) -> dict:
    if model["revision"] != profile["revision"] or set(model["files"]) != set(profile["sha256"]):
        raise ToolboxError("Profile and pinned catalog entry disagree")
    machine = hardware()
    supported = (
        machine["platform"] == profile["platform"]
        and machine["architecture"] == profile["architecture"]
        and (machine["memory_bytes"] or 0) >= profile["min_memory_bytes"]
    )
    try:
        resolve_model_snapshot(model)
        model_bytes = 0
    except ToolboxError:
        model_bytes = model["size_bytes"]
    return {
        "hardware": machine,
        "profile": profile["id"],
        "supported": supported,
        "model": model["id"],
        "repository": model["repository"],
        "revision": model["revision"],
        "model_bytes_reserved": model_bytes,
        "runtime_bytes_reserved": profile["runtime_reserve_bytes"],
        "minimum_free_bytes": profile["min_free_after_install_bytes"],
        "runtime_requirements": profile["runtime_requirements"],
    }


def existing_ancestor(path: Path) -> Path:
    while not path.exists():
        path = path.parent
    return path


def verify_model(model: dict, profile: dict) -> Path:
    snapshot = resolve_model_snapshot(model)
    for name, expected in profile["sha256"].items():
        with (snapshot / name).open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                raise ToolboxError(f"SHA-256 mismatch for {name}")
    return snapshot


def apply_profile(model: dict, profile: dict, plan: dict) -> None:
    if not plan["supported"]:
        raise ToolboxError("The starter profile requires Apple Silicon and at least 48 GiB of memory")
    uv = shutil.which("uv")
    python = shutil.which("python" + profile["python"])
    if not uv or not python:
        raise ToolboxError("Install uv and Python 3.11 and add both to PATH")
    cache = hub_cache_root()
    hub_volume = existing_ancestor(cache)
    minimum = plan["minimum_free_bytes"]
    model_bytes = plan["model_bytes_reserved"]
    runtime_bytes = plan["runtime_bytes_reserved"]
    if ROOT.stat().st_dev == hub_volume.stat().st_dev:
        if shutil.disk_usage(ROOT).free < minimum + model_bytes + runtime_bytes:
            raise ToolboxError("Insufficient free space for the runtime, model and disk reserve")
    elif (shutil.disk_usage(ROOT).free < minimum + runtime_bytes
          or shutil.disk_usage(hub_volume).free < minimum + model_bytes):
        raise ToolboxError("Insufficient free space on the checkout or model cache volume")

    if not model_bytes:
        verify_model(model, profile)
    env = {key: value for key, value in os.environ.items() if not key.startswith(("UV_", "PIP_"))}
    env["UV_CACHE_DIR"] = str(ROOT / ".cache" / "uv")
    env["UV_NO_CONFIG"] = "1"
    if not MLX_PYTHON.is_file():
        subprocess.run([uv, "venv", "--python", python, str(MLX_PYTHON.parents[1])], env=env, check=True)
    requirements = ROOT / profile["runtime_requirements"]
    installed = subprocess.check_output(
        [uv, "pip", "freeze", "--python", str(MLX_PYTHON)], text=True, env=env
    )
    if set(installed.splitlines()) != set(requirements.read_text(encoding="utf-8").splitlines()):
        subprocess.run(
            [uv, "pip", "sync", "--python", str(MLX_PYTHON),
             "--default-index", "https://pypi.org/simple", "--only-binary", ":all:", str(requirements)],
            env=env, check=True,
        )
    subprocess.run([uv, "pip", "check", "--python", str(MLX_PYTHON)], env=env, check=True)
    if model_bytes:
        for key in ("HF_TOKEN", "HUGGING_FACE_HUB_TOKEN", "HF_HUB_OFFLINE"):
            env.pop(key, None)
        env.update({
            "HF_ENDPOINT": "https://huggingface.co",
            "HF_HUB_DISABLE_IMPLICIT_TOKEN": "1",
            "HF_HUB_DISABLE_XET": "1",
            "HF_HUB_DISABLE_TELEMETRY": "1",
        })
        subprocess.run(
            [str(MLX_PYTHON.with_name("hf")), "download", "--revision", model["revision"],
             "--cache-dir", str(cache), "--max-workers", "2", model["repository"], *model["files"]],
            env=env, check=True,
        )
        verify_model(model, profile)
