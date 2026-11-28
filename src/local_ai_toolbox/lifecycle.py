from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from .service import ROOT, ToolboxError, hub_cache_root, offline_environment, resolve_model_snapshot, resource_lock
from .setup import PROFILE_FILE, existing_ancestor, hardware


MODEL_RUNTIME = {
    "qwen35-light": "mlx",
    "qwen38-main": "mlx",
    "flux2-klein-4b": "mflux",
    "whisper-large-v3-turbo-q5": "whisper",
    "voxcpm2-8bit": "mlx",
    "birefnet-general-onnx": "rembg",
}
PYTHON_LOCKS = {
    "mlx": "apple-silicon-mlx.txt",
    "mflux": "apple-silicon-mflux.txt",
    "rembg": "apple-silicon-rembg.txt",
}
PROFILE_ID = "apple-silicon-48gb"
MINIMUM_FREE_BYTES = 20_000_000_000
RUNTIME_RESERVE_BYTES = 12_000_000_000
REQUIRED_EXECUTABLES = {"mlx": ("hf",), "mflux": ("mflux-generate-flux2", "mflux-generate-flux2-edit")}


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def model_pin(model: dict) -> dict:
    if model["id"] == "qwen35-light":
        checksums = json.loads(PROFILE_FILE.read_text(encoding="utf-8"))["sha256"]
    else:
        lines = (ROOT / "profiles" / f"{model['id']}.sha256").read_text(encoding="utf-8").splitlines()
        checksums = {name: sha for sha, name in (line.split("  ", 1) for line in lines)}
    if set(checksums) != set(model["files"]):
        raise ToolboxError(f"Checksum manifest disagrees with catalog for {model['id']}")
    return {key: model[key] for key in ("id", "repository", "revision", "size_bytes")} | {"sha256": checksums}


def runtime_pin(runtime: str) -> dict:
    if runtime == "whisper":
        return {"id": runtime, "version": "1.9.5", "installer_sha256": digest(ROOT / "scripts" / "install-whisper")}
    lock = ROOT / "requirements" / PYTHON_LOCKS[runtime]
    return {"id": runtime, "python": "3.11", "requirements_sha256": digest(lock)}


def snapshot_lock(catalog: dict[str, dict], selected: list[str]) -> dict:
    if "qwen35-light" not in selected or len(selected) != len(set(selected)) or set(selected) - MODEL_RUNTIME.keys():
        raise ToolboxError("Choose unique supported models including the lightweight Qwen starter")
    runtime_ids = sorted({MODEL_RUNTIME[model_id] for model_id in selected})
    return {
        "version": 1,
        "profile": PROFILE_ID,
        "models": [model_pin(catalog[model_id]) for model_id in sorted(selected)],
        "runtimes": [runtime_pin(runtime) for runtime in runtime_ids],
    }


def read_lock(path: Path) -> dict:
    with path.expanduser().open("rb") as stream:
        raw = stream.read(1_048_577)
    if len(raw) > 1_048_576:
        raise ToolboxError("Workstation lock exceeds 1 MiB")
    data = json.loads(raw.decode("utf-8"))
    if (
        not isinstance(data, dict) or set(data) != {"version", "profile", "models", "runtimes"}
        or type(data["version"]) is not int or data["version"] != 1 or data["profile"] != PROFILE_ID
    ):
        raise ToolboxError("Unsupported workstation lock version or profile")
    for group in ("models", "runtimes"):
        entries = data[group]
        if (
            not isinstance(entries, list) or not entries
            or any(not isinstance(entry, dict) or not isinstance(entry.get("id"), str) for entry in entries)
            or len({entry["id"] for entry in entries}) != len(entries)
        ):
            raise ToolboxError(f"Invalid workstation lock {group}")
    return data


def write_lock(path: Path, lock: dict) -> None:
    destination = path.expanduser()
    with TemporaryDirectory(prefix=".ai-kit-lock-", dir=destination.parent) as work:
        staged = Path(work) / "workstation.json"
        staged.write_text(json.dumps(lock, sort_keys=True, indent=2) + "\n", encoding="utf-8")
        try:
            os.link(staged, destination)
        except FileExistsError as exc:
            raise ToolboxError(f"Output already exists: {destination}") from exc


def verify_snapshot(model: dict, pin: dict) -> None:
    location = resolve_model_snapshot(model)
    for name, expected in pin["sha256"].items():
        if digest(location / name) != expected:
            raise ToolboxError(f"SHA-256 mismatch: {model['id']}/{name}")


def runtime_state(runtime: str) -> str:
    location = ROOT / ".venvs" / runtime
    if location.is_symlink():
        return "different"
    if not location.exists():
        return "missing"
    if (location / ".ai-kit-installing").is_file():
        return "incomplete"
    if runtime == "whisper":
        executable = location / "bin" / "whisper-cli"
        if not executable.is_file():
            return "different"
        result = subprocess.run([str(executable), "--version"], text=True, capture_output=True, timeout=30)
        version = re.search(r"whisper\.cpp version: (\S+)", result.stdout + result.stderr)
        return "ready" if result.returncode == 0 and version and version[1] == "1.9.5" else "different"

    python = location / "bin" / "python"
    if not python.is_file() or any(not (location / "bin" / name).is_file()
                                   for name in REQUIRED_EXECUTABLES.get(runtime, ())):
        return "different"
    expected = (ROOT / "requirements" / PYTHON_LOCKS[runtime]).read_text(encoding="utf-8").splitlines()
    code = (
        "import json,re,sys; from importlib.metadata import distributions; "
        "print(json.dumps([list(sys.version_info[:2]), "
        "{re.sub(r'[-_.]+', '-', p.metadata['Name'].lower()): p.version for p in distributions()}]))"
    )
    env = offline_environment()
    env.pop("PYTHONPATH", None)
    result = subprocess.check_output([str(python), "-I", "-c", code], env=env, text=True, timeout=30)
    version, packages = json.loads(result)
    actual = {f"{name}=={value}" for name, value in packages.items()}
    return "ready" if version == [3, 11] and actual == set(expected) else "different"


def export_installed(catalog: dict[str, dict], output: Path) -> None:
    with resource_lock():
        selected = []
        for model_id in MODEL_RUNTIME:
            try:
                resolve_model_snapshot(catalog[model_id])
            except ToolboxError:
                continue
            selected.append(model_id)
        lock = snapshot_lock(catalog, selected)
        for pin in lock["runtimes"]:
            if runtime_state(pin["id"]) != "ready":
                raise ToolboxError(f"Cannot export: runtime {pin['id']} does not match its pinned installation")
        for pin in lock["models"]:
            verify_snapshot(catalog[pin["id"]], pin)
        write_lock(output, lock)


def restore_plan(catalog: dict[str, dict], lock: dict) -> dict:
    expected = snapshot_lock(catalog, [entry["id"] for entry in lock["models"]])
    difference = compare_pins(lock, expected)
    if difference["models_changed"] or difference["runtimes_changed"]:
        raise ToolboxError("Lock differs from this checkout's pins. Use the matching checkout or plan an upgrade.")
    models = {}
    missing_bytes = 0
    for pin in lock["models"]:
        model_id = pin["id"]
        try:
            resolve_model_snapshot(catalog[model_id])
        except ToolboxError:
            models[model_id] = "missing_or_incomplete"
            missing_bytes += pin["size_bytes"]
        else:
            models[model_id] = "cached"
    runtimes = {pin["id"]: runtime_state(pin["id"]) for pin in lock["runtimes"]}
    return {
        "profile": PROFILE_ID, "hardware": hardware(), "models": models, "runtimes": runtimes,
        "model_bytes_reserved": missing_bytes,
        "runtime_bytes_reserved": RUNTIME_RESERVE_BYTES if any(state != "ready" for state in runtimes.values()) else 0,
        "minimum_free_bytes": MINIMUM_FREE_BYTES,
    }


def check_storage(plan: dict) -> None:
    if not plan["model_bytes_reserved"] and not plan["runtime_bytes_reserved"]:
        return
    cache_volume = existing_ancestor(hub_cache_root())
    volumes = [(ROOT, plan["runtime_bytes_reserved"]), (cache_volume, plan["model_bytes_reserved"])]
    required = {}
    for path, size in volumes:
        device = path.stat().st_dev
        required[device] = (path, required.get(device, (path, 0))[1] + size)
    for path, reserve in required.values():
        if shutil.disk_usage(path).free < MINIMUM_FREE_BYTES + reserve:
            raise ToolboxError("Insufficient space for the restore and its free storage reserve")


def install_runtime(runtime: str, offline: bool) -> None:
    if runtime == "whisper":
        subprocess.run(
            ["/bin/sh", str(ROOT / "scripts" / "install-whisper"), *(["--offline"] if offline else [])],
            cwd=ROOT, check=True,
        )
        return
    uv = shutil.which("uv")
    python = shutil.which("python3.11")
    if not uv or not python:
        raise ToolboxError("Restore requires uv and Python 3.11 on PATH")
    location = ROOT / ".venvs" / runtime
    marker = location / ".ai-kit-installing"
    if location.exists():
        if location.is_symlink() or marker.is_symlink() or not marker.is_file():
            raise ToolboxError(f"Restore cannot replace an existing {runtime} runtime")
    else:
        location.mkdir(parents=True)
        marker.touch(exist_ok=False)
    executable = location / "bin" / "python"
    env = {key: value for key, value in os.environ.items() if not key.startswith(("UV_", "PIP_"))}
    env.update(UV_CACHE_DIR=str(ROOT / ".cache" / "uv"), UV_NO_CONFIG="1")
    network = ["--offline"] if offline else []
    if not executable.is_file():
        subprocess.run([uv, "venv", *network, "--allow-existing", "--python", python, str(location)], env=env, check=True)
    subprocess.run(
        [uv, "pip", "sync", *network, "--python", str(executable), "--default-index",
         "https://pypi.org/simple", "--only-binary", ":all:", str(ROOT / "requirements" / PYTHON_LOCKS[runtime])],
        env=env, check=True,
    )
    subprocess.run([uv, "pip", "check", "--python", str(executable)], env=env, check=True)
    marker.unlink()


def download_model(model: dict) -> None:
    env = offline_environment()
    for key in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE"):
        env.pop(key, None)
    env.update(HF_ENDPOINT="https://huggingface.co", HF_HUB_DISABLE_IMPLICIT_TOKEN="1")
    hf = ROOT / ".venvs" / "mlx" / "bin" / "hf"
    subprocess.run(
        [str(hf), "download", "--revision", model["revision"], "--cache-dir", str(hub_cache_root()),
         "--max-workers", "4", model["repository"], *model["files"]],
        env=env, check=True,
    )


def apply_lock(catalog: dict[str, dict], lock: dict, offline: bool) -> None:
    with resource_lock():
        plan = restore_plan(catalog, lock)
        machine = plan["hardware"]
        if machine["platform"] != "darwin" or machine["architecture"] != "arm64" or (machine["memory_bytes"] or 0) < 48 * 1024**3:
            raise ToolboxError("Restore requires Apple Silicon with at least 48 GiB of unified memory")
        if "different" in plan["runtimes"].values():
            raise ToolboxError("An existing runtime has different pins. Restore in a separate checkout.")
        if offline and plan["model_bytes_reserved"]:
            raise ToolboxError("Offline restore requires all selected model snapshots to be cached")
        check_storage(plan)
        for pin in lock["models"]:
            model_id = pin["id"]
            if plan["models"][model_id] == "cached":
                verify_snapshot(catalog[model_id], pin)
        for runtime, state in plan["runtimes"].items():
            if state != "ready":
                install_runtime(runtime, offline)
            if runtime_state(runtime) != "ready":
                raise ToolboxError(f"Restored runtime {runtime} does not match its lock")
        for pin in lock["models"]:
            model_id = pin["id"]
            if plan["models"][model_id] != "cached":
                download_model(catalog[model_id])
                verify_snapshot(catalog[model_id], pin)


def compare_pins(previous: dict, target: dict) -> dict:
    def changes(group: str) -> list[str]:
        before = {entry["id"]: entry for entry in previous[group]}
        after = {entry["id"]: entry for entry in target[group]}
        return [entry for entry in sorted(before.keys() | after.keys()) if before.get(entry) != after.get(entry)]

    return {"models_changed": changes("models"), "runtimes_changed": changes("runtimes"), "target_lock": target}
