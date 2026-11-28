# Offline localization voiceover check

The M5 Pro reference Mac ran the [localization recipe](../docs/recipes/localization.md) with [pinned VoxCPM2 8-bit and MLX Audio 0.6.8](voxcpm2-apple-silicon.md). The [test manifest](../tests/fixtures/localization-voiceovers.json) supplied two dialogue lines and a synthetic voice description for each of five languages. A macOS process sandbox denied network connections during generation and the local Whisper check.

| Locale | Clips | Durations | Whisper word match |
| --- | ---: | --- | --- |
| English | 2 | 3.04 s, 3.20 s | 2 of 2 |
| French | 2 | 2.88 s, 1.92 s | 2 of 2 |
| Arabic | 2 | 2.56 s, 4.00 s | 2 of 2 |
| German | 2 | 2.88 s, 2.56 s | 2 of 2 |
| Spanish | 2 | 3.52 s, 2.08 s | 2 of 2 |

The generation command took 16.18 seconds. All ten indexed files decoded as 48 kHz, 16-bit mono PCM WAVs with audio signal and zero clipped samples. The bundle index recorded the pinned revision and one stable relative path per translation. Whisper received the locale and audio only. Matching ignored punctuation, capitalization and Arabic vowel marks.

An initial batch had one Arabic word mismatch in Whisper. It added a hamza to the first word of the instruction to follow the river. The fixture uses clearer wording for that line and the full batch passed with the same comparison. These short samples check intelligibility through transcription. They do not grade pronunciation, voice consistency, naturalness or long dialogue.
