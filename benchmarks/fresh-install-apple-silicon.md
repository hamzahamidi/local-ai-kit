# Fresh install from empty caches

On 28 November 2026 the Apple Silicon reference Mac started from a disposable archive of the workstation checkout. The model cache, Hugging Face state, Python package cache, runtime directory, and Whisper source cache started empty. The test reused the host's installed Python, uv, FFmpeg and macOS SDK.

The initial plan reported four missing runtimes and six missing model snapshots, with 31,444,420,511 bytes of pinned model data. Three Python environments were installed from the pinned versions: 67 packages for MLX, 60 for MFLUX and 30 for rembg. Whisper 1.9.5 was built from the pinned source archive with bundled GGML and Metal.

The first attempt exposed an installer bug. Hugging Face treated the Transformers offline flag as another offline setting for its explicitly requested download. The installer now clears both flags for that operation, while inference keeps the offline environment. The resumed restore reused only the four runtimes just built in the disposable checkout. Its model cache was still empty when it restarted. All six snapshots were fetched at the locked revisions and matched their SHA-256 manifests.

A macOS process sandbox denied networking for the second pass. An outbound socket probe failed with a permission error. The offline restore rechecked every model file against the lock. The smoke suite then exercised the fresh runtimes:

| Check | Result |
| --- | --- |
| Qwen 3.5 9B and Qwen3.8 27B | Both returned the expected text marker and recognized the red square |
| FLUX.2 Klein | Generated the yellow mug and edited its color to red |
| BiRefNet and game asset recipe | Both cutouts decoded as RGBA PNGs with fully transparent and fully opaque pixels |
| Localization and Whisper | Ten generated WAVs matched their input words after local transcription in all five languages, ignoring punctuation, capitalization, and Arabic vowel marks |
| Gameplay subtitle recipe | Parsed SRT and WebVTT had three matching timestamped cues |
| PDF review recipe | Produced page quotations and the expected playtest facts |

The disposable checkout and test caches were removed after verification. The reference install and its shared cache were preserved. This verifies empty caches on the reference Mac with its installed system prerequisites.
