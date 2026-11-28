# BiRefNet background removal smoke test

Measured on 28 November 2026 on an Apple M5 Pro with 48 GiB of unified memory. The [pinned BiRefNet export](https://huggingface.co/onnx-community/BiRefNet-ONNX/tree/534d3c82d3bb8b2f0867db6dfbc3a525b8e42f67) matched the upstream digests for all five selected files, a total of 972,673,137 bytes. The runner used Python 3.11.12, rembg 2.0.88 and ONNX Runtime 1.32.0 with the CPU provider. The macOS process sandbox denied network connections.

The input was the 512 × 512 yellow mug on a blue background from the [FLUX.2 smoke test](flux2-apple-silicon.md). The output decoded as a 512 × 512 RGBA PNG, and SHA-256 confirmed the source image was unchanged.

| Check | Observed result |
| --- | --- |
| Fully transparent pixels | 211,190 |
| Fully opaque pixels | 7,116 |
| Pixels with intermediate alpha | 43,838 |
| Mean alpha in each sampled corner and handle opening | 0 out of 255 |
| Mean alpha in a patch inside the mug | 254 out of 255 |
| Connected foreground regions at alpha of at least 128 | One |
| Edge review on light and dark backgrounds | Rim and handle retained, with no visible blue halo at output size |
| Repeat run with edge color cleanup | 6.60 s wall time and about 10.78 GiB maximum resident size |

The timing is a single repeat observation and does not establish cold start performance. The test covers one product image. Hair, translucent materials and busy backgrounds remain unverified. [Setup and commands](../docs/background-removal.md)
