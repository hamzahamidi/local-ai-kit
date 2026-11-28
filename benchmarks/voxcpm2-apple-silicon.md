# Multilingual VoxCPM2 speech smoke tests

Measured on 28 November 2026 on an M5 Pro with 48 GiB of unified memory. The [pinned VoxCPM2 8-bit snapshot](https://huggingface.co/mlx-community/VoxCPM2-8bit/tree/d52725898a0675703f7f9ddc5a4d1a3cdbb99032) matched all nine upstream file digests and totaled 3,226,617,581 bytes. The runs used MLX Audio 0.6.8, MLX 0.32.5, and seed 42 with the five [reference phrases and synthetic voice descriptions](../tests/fixtures/speech-phrases.tsv).

| Language | WAV duration | Generation wall time | Peak level |
| --- | ---: | ---: | ---: |
| English | 3.04 s | 9.34 s | −14.3 dBFS |
| French | 2.88 s | 4.79 s | −9.0 dBFS |
| Arabic | 2.56 s | 3.92 s | −6.1 dBFS |
| German | 2.88 s | 4.05 s | −3.6 dBFS |
| Spanish | 3.52 s | 4.67 s | −5.7 dBFS |

Each separate run produced a decodable 48 kHz, 16-bit mono PCM WAV with zero clipped samples. A macOS sandbox denied network access during synthesis and the independent [Whisper transcription check](whisper-apple-silicon.md). Whisper was given the expected language but not the expected text. All transcripts matched their input words when ignoring capitalization, punctuation and Arabic vowel marks.

These results cover one short phrase and one voice description per language. They establish that the pinned local path produces the expected words on these examples. Naturalness, accent, prosody, voice consistency and long text remain unmeasured. [Setup and commands](../docs/speech.md)
