# FLUX.2 Klein image smoke tests

Measured on 28 November 2026 on the M5 Pro reference Mac with 48 GiB unified memory. Both commands used Python 3.11.12, MFLUX 0.24.0, MLX 0.32.5, four denoising steps, and the [pinned Runpod FLUX.2 Klein 4B snapshot](https://huggingface.co/Runpod/FLUX.2-klein-4B-mflux-4bit/tree/7ee1b3aa8178a1240050490072196a57da2bf2a9). All 14 model files, totaling 4,619,704,367 bytes, matched their upstream content digests. The [image environment](../requirements/apple-silicon-mflux.txt) contains 60 pinned packages.

| Separate CLI run | Seed | Wall time | Peak MLX memory | Result |
| --- | ---: | ---: | ---: | --- |
| Text to image | 42 | 13.02 s | 3.28 GB | A yellow ceramic mug on a blue tabletop and background |
| Reference image edit | 43 | 14.14 s | 3.39 GB | The mug is red. The handle, camera angle and blue setting remain recognizable. |

A macOS process sandbox denied networking for both runs. The CLI decoded each 512 × 512 PNG before saving it. Visual review confirmed the requested subject and edit, and SHA-256 confirmed that the input PNG was unchanged. The blue tones differ slightly after the edit. These are single observations and the MLX counters do not represent total system memory. [Setup and commands](../docs/images.md)
