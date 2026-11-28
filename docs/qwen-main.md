# Main Qwen model

The optional main model is the [pinned Qwen3.8 27B 4-bit snapshot](https://huggingface.co/mlx-community/Qwen3.8-27B-4bit/tree/b935172e4bb5dcd0543774a34748fb92422e3027). It uses the starter's [MLX VLM 0.8.1](https://pypi.org/project/mlx-vlm/0.8.1/) and MLX 0.32.5 environment. The snapshot needs 16,074,310,928 bytes in the shared Hugging Face cache. Run one heavy model at a time on the 48 GiB reference Mac.

## Install the pinned snapshot

Install the [starter profile](../README.md#quick-start) first. It contains the runtime and Hugging Face CLI.

```sh
PYTHONPATH=src python3.11 - <<'PY'
import os
import subprocess
from pathlib import Path

from local_ai_toolbox.cli import model_by_id
from local_ai_toolbox.service import resolve_model_snapshot

model = model_by_id("qwen38-main")
checksums = Path("profiles/qwen38-main.sha256").resolve()
env = {key: value for key, value in os.environ.items()
       if key not in {"HF_TOKEN", "HUGGING_FACE_HUB_TOKEN", "HF_HUB_OFFLINE"}}
env.update(HF_ENDPOINT="https://huggingface.co", HF_HUB_DISABLE_IMPLICIT_TOKEN="1",
           HF_HUB_DISABLE_XET="1", HF_HUB_DISABLE_TELEMETRY="1")
subprocess.run([
    ".venvs/mlx/bin/hf", "download", "--revision", model["revision"],
    "--max-workers", "4", model["repository"], *model["files"],
], env=env, check=True)
subprocess.run(["shasum", "-a", "256", "-c", str(checksums)],
               cwd=resolve_model_snapshot(model), check=True)
PY
```

## Run directly with MLX

```sh
./scripts/ai-kit ask --model qwen38-main --prompt 'Explain what a dependency lockfile does.'
./scripts/ai-kit ask --model qwen38-main --image tests/fixtures/red-square.png \
  --prompt 'Answer only with the color of the square.'
```

The lightweight model remains the default. The main model uses the same shared inference lock and offline environment flags.

## Reproduce the 16K benchmark

The workload adds synthetic records to nearly fill the context and asks the model to retrieve an early marker. It reports prompt and generation rates separately, along with MLX peak allocation and the process maximum resident size. These are distinct counters and should not be added.

```sh
PYTHONPATH=src HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
  /usr/bin/sandbox-exec -p '(version 1) (allow default) (deny network*)' \
  .venvs/mlx/bin/python benchmarks/qwen38_context.py --context 16384
```

Check system memory pressure and swap before increasing the input context. The benchmark builds an actual token budget including room for output. The CLI's KV size flag alone does not enforce a token limit for models with a custom cache.

The [reference benchmark](../benchmarks/qwen38-apple-silicon.md) covers 16K and 32K. Use 16K for ordinary work and run the 32K benchmark explicitly with `--context 32768`.
