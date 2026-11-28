# Local transcription

The transcription command uses [whisper.cpp v1.9.5](https://github.com/ggml-org/whisper.cpp/releases/tag/v1.9.5) and one [Whisper Large V3 Turbo Q5 checkpoint](https://huggingface.co/ggerganov/whisper.cpp/blob/5359861c739e955e79d9a303bcbc70fb988958b1/ggml-large-v3-turbo-q5_0.bin). FFmpeg decodes the local audio to 16 kHz mono PCM. The bundled GGML build uses Metal on Apple Silicon and shares the inference lock with Qwen and FLUX.

## Install on Apple Silicon

Use an authenticated GitHub CLI, Xcode command line tools, FFmpeg, and the Hugging Face CLI from the [starter profile](../README.md#quick-start). Build the exact source commit with its own GGML. The historical Homebrew bottle uses different shared library versions, and installing the current formula selects a newer Whisper version.

```sh
mkdir -p .local/whisper/source .venvs/whisper/bin
gh api repos/ggml-org/whisper.cpp/tarball/d1be6fde11ac6e0407606b4e42fe72d34add8037 > .local/whisper/whisper-v1.9.5.tar.gz
printf '%s  %s\n' be49b097b23e24283c1070e6df34337134757e9be05a6525e3c526d943051adb .local/whisper/whisper-v1.9.5.tar.gz | shasum -a 256 -c -
tar -xzf .local/whisper/whisper-v1.9.5.tar.gz -C .local/whisper/source --strip-components 1

UV_CACHE_DIR=.cache/uv uv venv --python python3.11 .local/whisper/build-tools
UV_CACHE_DIR=.cache/uv uv pip install --python .local/whisper/build-tools/bin/python --default-index https://pypi.org/simple --only-binary :all: cmake==4.2.3
.local/whisper/build-tools/bin/cmake -S .local/whisper/source -B .local/whisper/build \
  -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF -DWHISPER_USE_SYSTEM_GGML=OFF \
  -DWHISPER_BUILD_TESTS=OFF -DWHISPER_BUILD_SERVER=OFF -DWHISPER_BUILD_EXAMPLES=ON \
  -DWHISPER_BUILD_IS_DEV=OFF -DGGML_METAL=ON -DGGML_METAL_EMBED_LIBRARY=ON
.local/whisper/build-tools/bin/cmake --build .local/whisper/build --target whisper-cli --parallel 6
install -m 755 .local/whisper/build/bin/whisper-cli .venvs/whisper/bin/whisper-cli

checkpoint="$(env -u HF_TOKEN -u HUGGING_FACE_HUB_TOKEN -u HF_HUB_OFFLINE \
  HF_ENDPOINT=https://huggingface.co HF_HUB_DISABLE_IMPLICIT_TOKEN=1 HF_HUB_DISABLE_XET=1 \
  .venvs/mlx/bin/hf download --quiet --revision 5359861c739e955e79d9a303bcbc70fb988958b1 \
  ggerganov/whisper.cpp ggml-large-v3-turbo-q5_0.bin)"
checksums="$PWD/profiles/whisper-large-v3-turbo-q5.sha256"
(cd "$(dirname "$checkpoint")" && shasum -a 256 -c "$checksums")
```

## Transcribe

```sh
mkdir -p .local/transcripts
./scripts/ai-kit transcribe --input recording.m4a --language fr --output .local/transcripts/recording.srt
```

Use `en`, `fr`, `ar`, `de`, `es`, or omit the language to detect it. The output extension selects JSON with millisecond offsets, SRT, WebVTT, or plain text. Choose a new output path in an existing directory. The CLI returns native segment boundaries. Cues can include silence, particularly in the Arabic samples. Inspect subtitle alignment when timing matters. [Verification results](../benchmarks/whisper-apple-silicon.md)
