# Architecture

LocalAIKit combines a catalog of immutable model revisions, hardware profiles and existing inference engines. The 48 GiB Apple Silicon profile selects one MLX model, a version-pinned Python environment and storage reserves. The catalog also records candidate models for later evaluation. `ai-kit models` checks this machine's cache separately from catalog reference results.

The CLI and stdio MCP server both call the installed MLX VLM executable, using local files and offline library flags. A process lock permits one heavy job at a time. Hybrid agents use their own provider for reasoning. The model worker uses local inference.

## LocalAI evaluation

LocalAI documents a native Apple Silicon server, an MLX VLM backend, and backends for image generation, transcription, speech and music. Its server and backend processes offer a shared API across runtimes. LocalAI can import from Hugging Face or from its configured models directory. Its resolved Hugging Face artifacts have a separate cache layout, so cache reuse needs a practical check. [Installation options](https://localai.io/download/) · [Backend compatibility](https://localai.io/docs/models/compatibility-table/index.html) · [Model configuration](https://localai.io/docs/models/model-configuration/index.html)

The starter keeps the verified direct MLX path. LocalAI compatibility with the exact pinned Qwen snapshot, reuse of the existing cache, and offline backend startup remain unverified. Before extending the execution layer, compare a pinned LocalAI binary and pinned backend against direct MLX using the same cached snapshot. Check text and image results, storage duplication, startup and peak memory, loopback binding, and missing model behavior with external networking unavailable. Record the results before deciding whether to use LocalAI for the next backend.
