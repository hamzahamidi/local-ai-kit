# Hardware compatibility

The supported reference profile is Apple Silicon with at least 48 GiB of unified memory. Measurements below come from one MacBook Pro with an M5 Pro and 48 GiB. A result on this machine is not independent replication.

| Capability | Reference evidence |
| --- | --- |
| Lightweight Qwen text and vision | [Offline checks and temporary MCP client calls](../benchmarks/apple-silicon-48gb.md) |
| Main Qwen text and vision | [16K and 32K context measurements](../benchmarks/qwen38-apple-silicon.md) |
| FLUX.2 generation and editing | [Separate image checks](../benchmarks/flux2-apple-silicon.md) |
| Transcription | [Timestamped output in five languages](../benchmarks/whisper-apple-silicon.md) |
| VoxCPM2 speech and batch localization | [Five languages](../benchmarks/voxcpm2-apple-silicon.md) and [ten voiceover clips](../benchmarks/localization-apple-silicon.md) |
| Background removal and game assets | [Product cutout](../benchmarks/birefnet-apple-silicon.md) and [inventory icon recipe](../benchmarks/game-asset-apple-silicon.md) |
| Subtitle and PDF recipes | [Gameplay subtitle check](../benchmarks/subtitles-apple-silicon.md) and [cited PDF review](../benchmarks/document-review-apple-silicon.md) |
| Restore with cached artifacts | [Clean runtime rebuild and offline smoke checks](../benchmarks/lifecycle-apple-silicon.md) |
| Fresh install with empty caches | [Four runtimes, six snapshots, and offline recipe checks](../benchmarks/fresh-install-apple-silicon.md) |
| Upgrade and rollback across runtime pins | [Two rembg versions with offline smoke checks](../benchmarks/cross-release-rollback-apple-silicon.md) |

Apple Silicon with 16, 32 or 128 GiB and Linux systems remain unmeasured profile candidates. To help establish a profile, use the [hardware report template](../.github/ISSUE_TEMPLATE/compatibility.md). Include the checkout revision, model and runtime pins, exact workload, output check, elapsed time, memory counter and whether the network was available. Keep synthetic fixtures and separate estimates from observations.
