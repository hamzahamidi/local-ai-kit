# Game asset recipe smoke test

The M5 Pro reference Mac with 48 GiB of unified memory ran the [game asset recipe](../docs/recipes/game-asset.md) with the installed [FLUX.2 model](flux2-apple-silicon.md) and [BiRefNet model](birefnet-apple-silicon.md). A macOS process sandbox denied networking. An outbound socket probe returned a permission error before the recipe ran.

The prompt requested a centered mint green potion bottle icon with a golden stopper and an embossed star on a flat magenta background. Seed 317 and a 512 × 512 canvas produced a single transparent PNG in 11.47 seconds. The output passed these checks.

| Check | Observed result |
| --- | --- |
| Image format | Decodable 512 × 512 RGBA PNG |
| Fully transparent pixels | 174,340 |
| Pixels with alpha of at least 250 | 84,158 |
| Sampled corner patches | All fully transparent |
| Foreground at alpha of at least 128 | One connected component with clear margins on all sides |
| Visual review over light and dark backgrounds | Clean outline, legible details, and no visible magenta halo at output size |
| Rerun to an existing output | Refused before generation and retained the original SHA-256 |

This verifies one isolated icon. Other subjects and backgrounds still need visual review.
