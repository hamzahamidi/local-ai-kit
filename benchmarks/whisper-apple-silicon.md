# Whisper transcription smoke tests

Measured on 28 November 2026 on the M5 Pro reference Mac with 48 GiB unified memory. The [whisper.cpp v1.9.5 source build](https://github.com/ggml-org/whisper.cpp/releases/tag/v1.9.5) used bundled GGML and Metal. The single 574,041,195 byte [Whisper Large V3 Turbo Q5 checkpoint](https://huggingface.co/ggerganov/whisper.cpp/blob/5359861c739e955e79d9a303bcbc70fb988958b1/ggml-large-v3-turbo-q5_0.bin) matched its published SHA-256.

The five fixtures use [known text](../tests/fixtures/transcription-phrases.tsv) and built-in macOS voices at 155 words per minute. Two phrases were joined with 3.5 seconds of silence. FFmpeg 8.0 prepared 16 kHz mono PCM. Each language ran in a separate CLI process with networking denied. An attempted socket connection returned a permission error. Result validation checked language, nonempty text, and ordered cues within the audio duration plus 100 ms.

| Language | Audio duration | Cue ranges in seconds | CLI wall time | Text check |
| --- | ---: | --- | ---: | --- |
| English | 7.68 s | 0.00 to 1.50, 5.34 to 7.68 | 7.09 s | Matches fixture text |
| French | 8.16 s | 0.00 to 1.66, 5.36 to 8.04 | 0.71 s | Matches fixture text |
| Arabic | 10.79 s | 0.00 to 10.78 | 0.75 s | Both phrases recognized in one cue. One word differs. |
| German | 8.48 s | 0.00 to 2.34, 5.96 to 8.38 | 0.78 s | “Cache” transcribed as “Cash” |
| Spanish | 8.46 s | 0.00 to 1.96, 5.60 to 8.22 | 0.86 s | “caché” transcribed without the accent |

In the English, French, German and Spanish WAV runs, the second cue starts within 65 ms of the second clip boundary. A second Arabic run used two independent sentences and a five second pause. Both sentences matched the spoken words, but the second cue began at 3.50 s, about 5 seconds before the second clip, and covered the silence. This verifies timestamped Arabic output while exposing a subtitle alignment limitation.

The German sample also produced SRT and the Spanish sample produced WebVTT. English MP3 input passed audio conversion and automatic English detection. Its second cue started at 5.20 s. The first run includes any initial startup and cache costs. These are single observations on synthetic speech. They do not establish accuracy on human speech, noisy recordings, or long audio.
