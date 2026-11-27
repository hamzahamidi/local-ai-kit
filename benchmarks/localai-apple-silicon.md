# LocalAI comparison on Apple Silicon

Measured on 28 November 2026 on the reference M5 Pro with 48 GiB unified memory. Both paths used the [same cached Qwen 3.5 9B snapshot](https://huggingface.co/mlx-community/Qwen3.5-9B-4bit/tree/8b2b98c00a6b4d291155e4890773ca8f769aee53), the same synthetic prompts, and a 64 token output limit. A process sandbox denied network access.

## Native server

The 200,978,885 byte [LocalAI v5.0.1 arm64 release binary](https://github.com/mudler/LocalAI/releases/tag/v5.0.1) matched the published SHA-256 checksum. Both ordinary and strict macOS code signature verification returned `invalid signature (code or signature have been modified)`. The server was left unexecuted. HTTP startup, loopback binding, and end-to-end latency remain unverified. The checksum establishes which release artifact was tested. The cause of the signature failure is unconfirmed.

## Metal adapter

The OCI manifest and all blobs matched the [recorded digests](../docs/roadmap.md#localai-backend-comparison). The layer contained 1,400,379,134 bytes of file data. The probe called the packaged Python adapter's model load and prediction methods in-process using its bundled MLX 0.32.4 and MLX VLM 0.6.12. It passed the existing snapshot path directly and verified that the adapter rejected a missing path before loading the real model. No weights were downloaded or copied.

| One observation per workload | Direct MLX CLI | LocalAI Metal adapter |
| --- | ---: | ---: |
| Text marker `TOOLBOX_OK` | 7.08 s wall time, including startup and load | 4.39 s after load |
| Synthetic red square | 4.43 s wall time, including startup and load | 2.48 s after text, model still resident |
| Adapter startup and model load | Included in each CLI request | 4.83 s import, 3.83 s load |
| Peak resident memory reported by the OS | 3.88 GiB text and 5.36 GiB image | 2.41 GiB for the adapter process |

The CLI launches a new process for each request. The adapter retains its model across requests. Timing boundaries, package versions, sampling, and process layouts differ, so these observations do not rank the paths for speed or memory. Resident memory is not total system or GPU memory. The scratch directory used approximately 2 GiB with the downloaded and extracted artifacts present.

## Decision

Keep direct MLX for the starter and continue the media roadmap on the pinned runtimes. Revisit LocalAI when a signed native server artifact can complete the full loopback and offline acceptance checks.
