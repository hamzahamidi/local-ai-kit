# Qwen3.8 27B on Apple Silicon

Measured on 28 November 2026 on an Apple M5 Pro with 48 GiB of unified memory. All 15 files in the [pinned 4-bit snapshot](https://huggingface.co/mlx-community/Qwen3.8-27B-4bit/tree/b935172e4bb5dcd0543774a34748fb92422e3027) matched their upstream digests and totaled 16,074,310,928 bytes. The runtime was direct MLX, using MLX VLM 0.8.1 and MLX 0.32.5. A macOS sandbox denied network access.

| Separate offline smoke check | Result | Wall time |
| --- | --- | ---: |
| Text | Returned the requested marker `QWEN_MAIN_OK` | 8.63 s |
| Vision | Identified the synthetic square as red | 7.56 s |

## Context measurement

The [benchmark](qwen38_context.py) uses a synthetic near-full input and asks the model for an early marker followed by a sequence of numbers. It uses a prefill chunk of 2,048 tokens, a 64 token output cap and no thinking mode. The benchmark verifies the input token count and the exact marker. It does not score the remainder of the generated text. Each run starts a new process and loads the model. The system file cache may already contain model data.

| Measurement | 16K | 32K |
| --- | ---: | ---: |
| Actual prompt and generated tokens | 16,313 and 64 | 32,693 and 64 |
| Model load | 3.09 s | 2.67 s |
| Time to first token after submission, excluding load | 36.06 s | 74.92 s |
| Total inference after submission, excluding load | 39.89 s | 78.97 s |
| Prompt processing | 468.08 tokens/s | 441.50 tokens/s |
| Output generation | 16.74 tokens/s | 15.83 tokens/s |
| MLX peak allocation | 18.69 GiB | 19.85 GiB |
| Process maximum resident size | 9.32 GiB | 12.00 GiB |
| Lowest sampled system free memory | 33% | 31% |
| New system swap writes | 0 pages | 0 pages |
| Early marker retrieved | Yes | Yes |

The 32K run began after 16K passed. Its guard would stop the benchmark if sampled system free memory dropped below 25% or the system wrote more than 256 MiB of swap. Neither condition occurred. System counters were sampled every two seconds.

MLX allocation and process resident size are separate counters. System memory and swap counters include other workloads. Swap already in use was about 21.34 GiB at the start of the 16K run. The reported zero refers to new writes during each benchmark. Keep 16K for ordinary use because time to first token roughly doubled at 32K. The 32K result covers one synthetic text workload.
