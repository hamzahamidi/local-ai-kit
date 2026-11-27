# Architecture

LocalAIKit combines a catalog of immutable model revisions, hardware profiles and existing inference engines. The 48 GiB Apple Silicon profile selects one MLX model, a version-pinned Python environment and storage reserves. The catalog also records candidate models for later evaluation. `ai-kit models` checks this machine's cache separately from catalog reference results.

The CLI and stdio MCP server both call the installed MLX VLM executable, using local files and offline library flags. A process lock permits one heavy job at a time. Hybrid agents use their own provider for reasoning. The model worker uses local inference.

## LocalAI evaluation

LocalAI documents a native Apple Silicon server, an MLX VLM backend, and backends for image generation, transcription, speech and music. Its server and backend processes offer a shared API across runtimes. LocalAI can import from Hugging Face or from its configured models directory. Its resolved Hugging Face artifacts have a separate cache layout, so cache reuse needs a practical check. [Installation options](https://localai.io/download/) · [Backend compatibility](https://localai.io/docs/models/compatibility-table/index.html) · [Model configuration](https://localai.io/docs/models/model-configuration/index.html)

The starter uses direct MLX. The LocalAI Metal adapter passed offline text and image requests against the same cached Qwen snapshot when called directly. The released LocalAI server binary failed macOS code signature verification, so the complete server path and loopback API remain unverified. Keep direct MLX as the supported execution path and reassess the server when a signed native artifact is available. [Comparison results](../benchmarks/localai-apple-silicon.md)
