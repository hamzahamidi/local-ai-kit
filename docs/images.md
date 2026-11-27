# Local image generation and editing

The optional image environment uses [MFLUX 0.24.0](https://pypi.org/project/mflux/0.24.0/), MLX 0.32.5 and the [pinned Runpod FLUX.2 Klein 4B conversion](https://huggingface.co/Runpod/FLUX.2-klein-4B-mflux-4bit/tree/7ee1b3aa8178a1240050490072196a57da2bf2a9). It shares the Hugging Face cache with the starter and uses a separate Python environment.

## Install the pinned environment and model

From the checkout, install the [starter profile](../README.md#quick-start) to make its pinned Hugging Face CLI available. Run these commands on Apple Silicon after reviewing the model and disk requirements. The model snapshot is 4,619,704,367 bytes. The runtime and package cache require additional space.

```sh
UV_CACHE_DIR=.cache/uv uv venv --python python3.11 .venvs/mflux
UV_CACHE_DIR=.cache/uv uv pip sync --python .venvs/mflux/bin/python --default-index https://pypi.org/simple --only-binary :all: requirements/apple-silicon-mflux.txt
UV_CACHE_DIR=.cache/uv uv pip check --python .venvs/mflux/bin/python

PYTHONPATH=src HF_ENDPOINT=https://huggingface.co HF_HUB_DISABLE_XET=1 HF_HUB_DISABLE_IMPLICIT_TOKEN=1 python3.11 - <<'PY'
import os
import subprocess
from pathlib import Path

from local_ai_toolbox.cli import model_by_id
from local_ai_toolbox.service import resolve_model_snapshot

model = model_by_id("flux2-klein-4b")
checksums = Path("profiles/flux2-klein-4b.sha256").resolve()
env = {key: value for key, value in os.environ.items()
       if key not in {"HF_TOKEN", "HUGGING_FACE_HUB_TOKEN", "HF_HUB_OFFLINE"}}
subprocess.run([
    ".venvs/mlx/bin/hf", "download", "--revision", model["revision"],
    "--max-workers", "2", model["repository"], *model["files"],
], env=env, check=True)
subprocess.run(["shasum", "-a", "256", "-c", str(checksums)],
               cwd=resolve_model_snapshot(model), check=True)
PY
```

## Generate and edit

```sh
mkdir -p .local/media
./scripts/ai-kit image-generate --seed 42 \
  --prompt 'A yellow ceramic mug centered on a blue tabletop' \
  --output .local/media/mug.png

./scripts/ai-kit image-edit --seed 43 --reference .local/media/mug.png \
  --prompt 'Change the mug to red. Keep the blue tabletop and composition.' \
  --output .local/media/mug-red.png
```

The default output is 512 × 512. Set `--width` and `--height` to multiples of 16 from 256 to 1024. The edit command accepts one image from the current working directory. Output directories must exist. Each command validates the resulting PNG before saving it and rejects an existing output path. Both operations use the same resource lock as Qwen and load the pinned local snapshot.
