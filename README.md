# LocalAIKit

LocalAIKit recreates a pinned local AI workstation from a hardware profile. The starter profile targets Apple Silicon Macs with at least 48 GiB of unified memory. It runs text and image understanding through MLX, plus image, speech, transcription, subtitle and PDF review workflows, with a CLI and a local stdio MCP server.

## Quick start

Install [Python 3.11](https://www.python.org/downloads/) and [uv](https://docs.astral.sh/uv/getting-started/installation/), then run these commands from the checkout.

```sh
./bootstrap.sh
./scripts/ai-kit recommend
./scripts/ai-kit plan
./scripts/ai-kit apply --yes
./scripts/ai-kit verify
./scripts/ai-kit ask --prompt 'Summarize the purpose of a dependency lockfile in one sentence.'
```

The plan prints the selected revision and a storage estimate. Applying it installs the pinned Python packages into `.venvs/mlx` and downloads the selected files from Hugging Face. A fresh model cache needs about 5.98 GB for the model. The plan reserves another 4 GB for packages and caches, and the installer checks for at least 20 GB of estimated remaining space. `verify` checks the model files against the recorded SHA-256 values and runs a real local inference request.

The starter runs from the checkout. Model files use the Hugging Face cache, including an explicit `HF_HUB_CACHE` or `HF_HOME` if set. Keep private configuration, inputs and outputs in ignored `.local/` or outside the checkout.

To install all six snapshots and four runtimes from a published tag, follow [the release install instructions](docs/maintenance.md#install-from-a-release).

## Scope

| Area | Status |
| --- | --- |
| Text and image understanding | Reference smoke tests pass with Qwen 3.5 9B on an M5 Pro with 48 GiB |
| Main language and vision model | Qwen3.8 27B passed offline text, vision, and a nearly full 16K context check. See [setup and commands](docs/qwen-main.md). |
| Agent tools | The stdio MCP server exposes `local_chat` and nine media tools that return file paths. Claude Code called `speak` through it. The shared [`local-ai-kit` skill](skills/local-ai-kit/SKILL.md) tells Claude Code and Codex which work to route here. See [agent integration](docs/integrations.md). |
| Image generation and editing | Separate offline smoke tests pass with FLUX.2 Klein 4B. See [setup and commands](docs/images.md). |
| Transcription | Five language samples produced timestamped offline output. See [commands and subtitle timing limits](docs/transcription.md). |
| Speech generation | Five offline WAV samples matched their prompts in the local transcription check. See [setup and commands](docs/speech.md). |
| Background removal | Offline transparent PNG verified with BiRefNet and rembg. See [setup and commands](docs/background-removal.md). |
| Game asset recipe | FLUX.2 and BiRefNet produced a transparent inventory icon offline. See [recipe and commands](docs/recipes/game-asset.md). |
| Localization recipe | Multilingual JSON produced ten offline voiceover clips across five languages. See [manifest and commands](docs/recipes/localization.md). |
| Subtitles recipe | One offline gameplay transcription produced matching SRT and WebVTT cues. See [recipe and commands](docs/recipes/subtitles.md). |
| Document review recipe | A local PDF produced a Qwen summary with independently verified page quotations. See [recipe and commands](docs/recipes/document-review.md). |
| Workstation lifecycle | Export verified pins, plan changes, and restore or roll back in a separate checkout. See [maintenance](docs/maintenance.md). |
| Other hardware profiles | Awaiting independent results. See [compatibility](docs/compatibility.md). |

On macOS, run `./scripts/verify-offline` to check the cached text and vision workflows with networking denied to the test process.

The [roadmap](docs/roadmap.md) tracks the LocalAI comparison and media capabilities. The [agent integration guide](docs/integrations.md) has the optional registration commands. The [model catalog](docs/models.md), [license matrix](docs/licenses.md), [architecture](docs/architecture.md), and [reference smoke tests](benchmarks/apple-silicon-48gb.md) describe the evidence and remaining gaps.

See [Contributing](CONTRIBUTING.md) for model and profile submissions and [Security](SECURITY.md) to report a vulnerability privately. The project code is licensed under [Apache 2.0](LICENSE). Model and dependency licenses are separate.
