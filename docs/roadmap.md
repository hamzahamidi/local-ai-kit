# Roadmap

## Apple Silicon starter

The 48 GiB profile has reproducible runtime pins, a verified Qwen model, a CLI and a shared MCP backend. The reference machine has run text and vision with network access denied to the test process. Claude Code and Codex have each called the MCP tool using temporary client configuration. [Reference results](../benchmarks/apple-silicon-48gb.md)

## LocalAI backend comparison

Compare LocalAI against the installed MLX path before adding a new execution backend. Reuse the Qwen snapshot and the same synthetic prompts. The comparison requires approximately 687 MB of runtime downloads and a separate scratch directory for extracted files. No extra model is needed.

| Artifact | Pin | Download bytes |
| --- | --- | ---: |
| [LocalAI native Apple Silicon server](https://github.com/mudler/LocalAI/releases/tag/v5.0.1) | v5.0.1, binary SHA-256 `959f9e66c0b04cfd43a7c81a6d051997e148705ac723eb85ebd3149b56d59fb0` | 200,978,885 |
| [Native Metal MLX VLM backend](https://quay.io/repository/go-skynet/local-ai-backends) | OCI manifest `sha256:6083ec96248c4b85e72035623556a59ae5f3dbb52198aa24381e544d31b9771e` | 486,283,344 compressed layer bytes |

The [v5.0.1 backend catalog](https://github.com/mudler/LocalAI/blob/v5.0.1/backend/index.yaml) references a mutable tag. Use the resolved digest above. The release and registry manifest were inspected on 27 November 2026. Extracted size is unmeasured.

The [released MLX VLM adapter](https://github.com/mudler/LocalAI/blob/v5.0.1/backend/python/mlx-vlm/backend.py#L58) passes the requested model directly to MLX VLM. The comparison will check that LocalAI can pass the existing local snapshot path through that field.

1. Verify the server binary checksum and signature and inspect the backend package before executing it.
2. Run with scratch data directories and a loopback listener. Point the backend at the existing pinned snapshot and record any additional storage required.
3. Run the text marker and red square tests, then test missing model behavior and offline startup.
4. Compare cold latency and memory use with direct MLX. Record compatibility, storage and process lifecycle evidence before deciding which future capabilities should use LocalAI.

## Media starter

After the comparison, add one capability at a time. Validate image generation and editing separately, then transcription, multilingual speech and background removal. Evaluate the main language model on the same Mac with a measured memory budget. The [model catalog](models.md) lists candidate artifacts and their revision pins.

## Production workflows

Add composable recipes for game assets, localization, subtitles and document work after their individual operations are verified. Collect hardware and benchmark reports before promoting additional profiles. Add export, restore, upgrades and rollback after the installed state and compatibility contract are stable.
