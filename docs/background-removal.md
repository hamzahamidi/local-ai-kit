# Local background removal

The background removal command uses [rembg 2.0.88](https://pypi.org/project/rembg/2.0.88/) with the [pinned BiRefNet General ONNX export](https://huggingface.co/onnx-community/BiRefNet-ONNX/tree/534d3c82d3bb8b2f0867db6dfbc3a525b8e42f67). The adapter supplies the exact local file and follows the export's preprocessing settings. ONNX Runtime uses the CPU. rembg estimates foreground colors at soft edges to reduce spill from the old background.

## Install on Apple Silicon

Install the [starter profile](../README.md#quick-start) for its pinned Hugging Face CLI. The selected BiRefNet files add 972,673,137 bytes to the shared cache. The runtime uses a separate Python 3.11 environment.

```sh
UV_CACHE_DIR=.cache/uv uv venv --python python3.11 .venvs/rembg
UV_CACHE_DIR=.cache/uv uv pip sync --python .venvs/rembg/bin/python --default-index https://pypi.org/simple --only-binary :all: requirements/apple-silicon-rembg.txt
UV_CACHE_DIR=.cache/uv uv pip check --python .venvs/rembg/bin/python

PYTHONPATH=src python3.11 - <<'PY'
import os
import subprocess
from pathlib import Path

from local_ai_toolbox.cli import model_by_id
from local_ai_toolbox.service import resolve_model_snapshot

model = model_by_id("birefnet-general-onnx")
checksums = Path("profiles/birefnet-general-onnx.sha256").resolve()
env = {key: value for key, value in os.environ.items()
       if key not in {"HF_TOKEN", "HUGGING_FACE_HUB_TOKEN", "HF_HUB_OFFLINE"}}
env.update(HF_ENDPOINT="https://huggingface.co", HF_HUB_DISABLE_IMPLICIT_TOKEN="1",
           HF_HUB_DISABLE_XET="1", HF_HUB_DISABLE_TELEMETRY="1")
subprocess.run([
    ".venvs/mlx/bin/hf", "download", "--revision", model["revision"],
    "--max-workers", "2", model["repository"], *model["files"],
], env=env, check=True)
subprocess.run(["shasum", "-a", "256", "-c", str(checksums)],
               cwd=resolve_model_snapshot(model), check=True)
PY
```

## Remove a background

```sh
mkdir -p .local/cutouts
./scripts/ai-kit remove-background --input product.png --output .local/cutouts/product.png
```

The input must be a supported image in the current working directory and no larger than 16 megapixels. Use a new PNG path in an existing directory. The command preserves the oriented input dimensions, retains existing transparent pixels, and validates the resulting RGBA PNG before publishing it. It uses the shared inference lock. A missing model fails locally.

[Verification results](../benchmarks/birefnet-apple-silicon.md) cover the alpha channel and visible edges of a product cutout.
