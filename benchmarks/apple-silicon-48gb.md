# Reference smoke tests

| Field | Observed value |
| --- | --- |
| Machine | Apple M5 Pro, 48 GiB unified memory |
| OS and runtime | macOS 26.7.3, Python 3.11.12, MLX 0.32.5, MLX VLM 0.8.1 |
| Model | [Qwen 3.5 9B, MLX 4 bit](https://huggingface.co/mlx-community/Qwen3.5-9B-4bit/tree/8b2b98c00a6b4d291155e4890773ca8f769aee53) |
| Text marker through direct backend | 3.26 seconds wall time |
| Text marker through CLI | 5.94 seconds wall time |
| Synthetic red square | MCP returned `red` |
| Codex MCP | Temporary client configuration invoked the tool |
| Claude Code MCP | Temporary client configuration invoked the tool and returned the local marker |
| Process offline test | Network socket connects were denied. Cached text and synthetic image inference passed. |
| Fresh starter environment | A disposable checkout installed 67 pinned packages, verified all 13 model file hashes against the existing cache, and completed a local text request |

These are observations from the reference machine. An empty model cache install, warm latency, token rate, peak memory, and independent reproduction are pending.
