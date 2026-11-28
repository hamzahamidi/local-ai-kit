# Pinned model manifest

Qwen 3.5 9B passed local text and synthetic image smoke tests. FLUX.2 Klein 4B passed separate offline image generation and editing checks. Whisper Large V3 Turbo Q5 produced timestamped offline transcripts in five languages. VoxCPM2 8 bit produced offline speech in the same five languages. BiRefNet General passed an offline transparent PNG check. The main Qwen model remains a candidate. Revisions and file sizes were read from the Hugging Face model metadata on 27 November 2026. Sizes use decimal bytes.

## Language and vision, lightweight

* Stable ID: qwen35-light
* Upstream model: [Qwen/Qwen3.5-9B](https://huggingface.co/Qwen/Qwen3.5-9B)
* Downloaded conversion: [mlx-community/Qwen3.5-9B-4bit at revision 8b2b98c00a6b4d291155e4890773ca8f769aee53](https://huggingface.co/mlx-community/Qwen3.5-9B-4bit/tree/8b2b98c00a6b4d291155e4890773ca8f769aee53)
* Runtime: MLX VLM 0.8.1 with MLX 0.32.5
* License: Apache 2.0
* Quantization: MLX 4 bit
* Total snapshot: 5,977,073,303 bytes, 5.977 GB, 5.567 GiB
* Required files: .gitattributes, README.md, chat_template.jinja, config.json, model-00001-of-00002.safetensors, model-00002-of-00002.safetensors, model.safetensors.index.json, preprocessor_config.json, processor_config.json, tokenizer.json, tokenizer_config.json, video_preprocessor_config.json, vocab.json

## Language and vision, main

* Stable ID: qwen38-main
* Upstream model: [Qwen/Qwen3.8-27B](https://huggingface.co/Qwen/Qwen3.8-27B)
* Downloaded conversion: [mlx-community/Qwen3.8-27B-4bit at revision b935172e4bb5dcd0543774a34748fb92422e3027](https://huggingface.co/mlx-community/Qwen3.8-27B-4bit/tree/b935172e4bb5dcd0543774a34748fb92422e3027)
* Runtime: MLX VLM 0.8.1 with MLX 0.32.5
* License: Apache 2.0
* Quantization: MLX 4 bit
* Total snapshot: 16,074,310,928 bytes, 16.074 GB, 14.970 GiB
* Required files: .gitattributes, README.md, chat_template.jinja, config.json, generation_config.json, model-00001-of-00003.safetensors, model-00002-of-00003.safetensors, model-00003-of-00003.safetensors, model.safetensors.index.json, preprocessor_config.json, processor_config.json, tokenizer.json, tokenizer_config.json, video_preprocessor_config.json, vocab.json

The conversion cards identify the corresponding Qwen upstream models. The 9B model is used first. The 27B model is downloaded only after the first inference slice passes and the approved P0 sequence reaches the main model.

## Image generation and editing

* Stable ID: flux2-klein-4b
* Upstream model: [Black Forest Labs FLUX.2 Klein 4B](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B)
* Downloaded conversion: [Runpod FLUX.2 Klein 4B MFLUX 4 bit at revision 7ee1b3aa8178a1240050490072196a57da2bf2a9](https://huggingface.co/Runpod/FLUX.2-klein-4B-mflux-4bit/tree/7ee1b3aa8178a1240050490072196a57da2bf2a9)
* Runtime: MFLUX 0.24.0 with MLX 0.32.5
* License: Apache 2.0
* Quantization: MFLUX 4 bit, derived from the Black Forest Labs checkpoint
* Total snapshot: 4,619,704,367 bytes, 4.620 GB, 4.302 GiB
* Required files: .gitattributes, README.md, config.json, text_encoder/0.safetensors, text_encoder/1.safetensors, text_encoder/model.safetensors.index.json, tokenizer/chat_template.jinja, tokenizer/tokenizer.json, tokenizer/tokenizer_config.json, transformer/0.safetensors, transformer/1.safetensors, transformer/model.safetensors.index.json, vae/0.safetensors, vae/model.safetensors.index.json

The conversion card calls for MFLUX 0.16.0 or later. MFLUX 0.24.0 satisfies that stated minimum. The upstream BFL checkpoint is not downloaded in this plan.

## Speech recognition

* Stable ID: whisper-large-v3-turbo-q5
* Model repository: [ggerganov/whisper.cpp at revision 5359861c739e955e79d9a303bcbc70fb988958b1](https://huggingface.co/ggerganov/whisper.cpp/tree/5359861c739e955e79d9a303bcbc70fb988958b1)
* Runtime: whisper.cpp 1.9.5 built with bundled GGML and Metal. [Build instructions](transcription.md)
* License: MIT for the engine and converted model repository
* Quantization: Q5_0
* Required file: ggml-large-v3-turbo-q5_0.bin
* File size: 574,041,195 bytes, 0.574 GB, 0.535 GiB

Only this checkpoint is selected. Other checkpoints and optional Core ML encoder archives in the repository are not downloaded.

## Multilingual speech

* Stable ID: voxcpm2-8bit
* Upstream model: [OpenBMB VoxCPM2](https://huggingface.co/openbmb/VoxCPM2)
* Downloaded conversion: [mlx-community/VoxCPM2-8bit at revision d52725898a0675703f7f9ddc5a4d1a3cdbb99032](https://huggingface.co/mlx-community/VoxCPM2-8bit/tree/d52725898a0675703f7f9ddc5a4d1a3cdbb99032)
* Runtime: MLX Audio 0.6.8 with MLX 0.32.5
* License: Apache 2.0
* Quantization: 8 bit MLX
* Total snapshot: 3,226,617,581 bytes, 3.227 GB, 3.005 GiB
* Required files: .gitattributes, README.md, config.json, model.safetensors, special_tokens_map.json, test_en.wav, test_id.wav, tokenizer.json, tokenizer_config.json

The upstream card lists English, French, Arabic, German, and Spanish among 30 supported languages. The MLX conversion passed one offline sample in each of the five required languages. [Speech benchmark](../benchmarks/voxcpm2-apple-silicon.md)

## Background removal

* Stable ID: birefnet-general-onnx
* Upstream model: [ZhengPeng7/BiRefNet](https://huggingface.co/ZhengPeng7/BiRefNet)
* Downloaded conversion: [onnx-community/BiRefNet-ONNX at revision 534d3c82d3bb8b2f0867db6dfbc3a525b8e42f67](https://huggingface.co/onnx-community/BiRefNet-ONNX/tree/534d3c82d3bb8b2f0867db6dfbc3a525b8e42f67)
* Runtime: rembg 2.0.88 with an explicit local BiRefNet model selection
* License: MIT
* Selected file: onnx/model.onnx, 972,666,916 bytes
* Required side files: .gitattributes, README.md, config.json, preprocessor_config.json
* Selected snapshot size: 972,673,137 bytes, 0.973 GB, 0.906 GiB

The explicit rembg adapter passed its offline check using the selected file. The pipeline uses the export's bilinear resizing and fixed scaling, then applies rembg's edge color cleanup. [Background removal results](../benchmarks/birefnet-apple-silicon.md)

## P0 total

The six selected model snapshots total 31,444,420,511 bytes, 31.444 GB, or 29.283 GiB. This exact total includes the listed snapshot side files and the one selected Whisper checkpoint. This is the total for all catalog entries. The starter profile selects only Qwen 3.5 9B.
