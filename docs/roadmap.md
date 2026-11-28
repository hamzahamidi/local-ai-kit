# Roadmap

## Apple Silicon starter

The 48 GiB profile has reproducible runtime pins, a verified Qwen model, a CLI and a shared MCP backend. The reference machine has run text and vision with network access denied to the test process. Claude Code and Codex have each called the MCP tool using temporary client configuration. [Reference results](../benchmarks/apple-silicon-48gb.md)

## LocalAI backend comparison

The Metal adapter passed text and vision with the existing Qwen snapshot and networking denied. macOS rejected the native server's code signature. The complete HTTP server comparison remains blocked. The starter keeps direct MLX. [Comparison results](../benchmarks/localai-apple-silicon.md)

| Artifact | Pin | Download bytes |
| --- | --- | ---: |
| [LocalAI native Apple Silicon server](https://github.com/mudler/LocalAI/releases/tag/v5.0.1) | v5.0.1, binary SHA-256 `959f9e66c0b04cfd43a7c81a6d051997e148705ac723eb85ebd3149b56d59fb0` | 200,978,885 |
| [Native Metal MLX VLM backend](https://quay.io/repository/go-skynet/local-ai-backends) | OCI manifest `sha256:6083ec96248c4b85e72035623556a59ae5f3dbb52198aa24381e544d31b9771e` | 486,283,344 compressed layer bytes |

The [v5.0.1 backend catalog](https://github.com/mudler/LocalAI/blob/v5.0.1/backend/index.yaml) references a mutable tag. The comparison used the resolved digest above. The extracted layer contained 1.40 GB of file data.

Revisit the server comparison when a signed native binary is available. Test loopback binding, cold HTTP latency, model path handling and offline startup before adopting it.

## Media starter

Image generation and image editing passed separate offline checks using the pinned FLUX.2 Klein snapshot. [Results](../benchmarks/flux2-apple-silicon.md)

Transcription produced timestamped offline output in English, French, Arabic, German, and Spanish. Arabic cues can span long pauses. [Results](../benchmarks/whisper-apple-silicon.md)

Speech generation passed five offline sample checks in English, French, Arabic, German, and Spanish. Local Whisper transcribed the intended words in every sample. [Results](../benchmarks/voxcpm2-apple-silicon.md)

Background removal passed an offline product cutout with transparent background and handle opening. [Results](../benchmarks/birefnet-apple-silicon.md)

The main Qwen3.8 27B model passed offline text and vision checks. It retrieved the expected marker at 16K and then at 32K with no additional swap writes. The ordinary profile remains at 16K. [Benchmark](../benchmarks/qwen38-apple-silicon.md)

## Production workflows

The first game asset recipe combines FLUX.2 generation and BiRefNet cutouts in one command. An offline inventory icon passed alpha and edge checks. [Recipe](recipes/game-asset.md) · [Results](../benchmarks/game-asset-apple-silicon.md)

The localization recipe generates voiceovers from supplied multilingual JSON. Ten offline clips passed format and transcript checks across five languages. [Recipe](recipes/localization.md) · [Results](../benchmarks/localization-apple-silicon.md)

The subtitles recipe publishes SRT and WebVTT from one local gameplay transcription. Both formats passed checks against a clip with known commentary timing. [Recipe](recipes/subtitles.md) · [Results](../benchmarks/subtitles-apple-silicon.md)

The document review recipe extracts local PDF text and cites exact page quotations in its Qwen summary. The offline fixture passed independent quotation and fact checks. [Recipe](recipes/document-review.md) · [Results](../benchmarks/document-review-apple-silicon.md)

## Workstation lifecycle

The starter exports verified model and runtime pins. Restore and rollback use a compatible checkout, and upgrade planning compares a saved lock with reviewed pins. [Maintenance](maintenance.md)

The reference Mac passed an [install from empty caches](../benchmarks/fresh-install-apple-silicon.md) and an [offline upgrade and rollback across two rembg pins](../benchmarks/cross-release-rollback-apple-silicon.md).

## Additional hardware

The compatibility matrix records the reference run for each capability. Additional Apple Silicon memory tiers and Linux profiles await results on those machines. Native LocalAI remains a separate candidate pending a correctly signed server artifact. [Compatibility and reporting](compatibility.md)
