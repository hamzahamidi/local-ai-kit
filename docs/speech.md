# Local speech generation

The speech command uses [MLX Audio 0.6.8](https://pypi.org/project/mlx-audio/0.6.8/) from the starter environment and the [pinned VoxCPM2 8-bit conversion](https://huggingface.co/mlx-community/VoxCPM2-8bit/tree/d52725898a0675703f7f9ddc5a4d1a3cdbb99032). The model takes text in the target language and can design a synthetic voice from an optional description. [VoxCPM2 model card](https://huggingface.co/openbmb/VoxCPM2)

## Install the model

Install the [starter profile](../README.md#quick-start) first. Its pinned MLX environment includes the speech runtime and Hugging Face CLI. The selected VoxCPM2 snapshot adds 3,226,617,581 bytes to the shared model cache.

```sh
PYTHONPATH=src python3.11 - <<'PY'
import os
import subprocess
from pathlib import Path

from local_ai_toolbox.cli import model_by_id
from local_ai_toolbox.service import resolve_model_snapshot

model = model_by_id("voxcpm2-8bit")
checksums = Path("profiles/voxcpm2-8bit.sha256").resolve()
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

## Speak

```sh
mkdir -p .local/speech
./scripts/ai-kit speak --seed 42 \
  --text 'La lanterne bleue est prête pour le marché du soir.' \
  --voice 'Une voix adulte et claire, en français, avec un débit naturel et modéré.' \
  --output .local/speech/lanterne.wav
```

Use `--text-file` to read up to 1,000 characters from a UTF-8 file. Provide a new WAV path inside an existing directory. The output is 48 kHz mono PCM. The command checks for finite samples and a valid, nonempty WAV before saving it. It uses the shared inference lock and keeps prompts and generated speech out of application logs by default.

English, French, Arabic, German and Spanish each have an offline reference sample. [Verification results](../benchmarks/voxcpm2-apple-silicon.md)
