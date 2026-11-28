# Gameplay subtitles recipe

Create sidecar SRT and WebVTT files from one transcript. Install the [pinned whisper.cpp runtime and checkpoint](../transcription.md) first.

```sh
mkdir -p .local
./scripts/ai-kit run subtitles --input gameplay.mp4 --language en \
  --output-dir .local/gameplay-subtitles
```

Use a local MP4, MOV, M4V, MKV, WebM, AVI or supported audio file. The command uses the first audio track. If your capture has separate audio tracks, export the desired mix first. Omit the language for automatic detection or use `en`, `fr`, `ar`, `de`, or `es`.

The output directory must be new. The recipe keeps the original video timeline, including a delayed audio track, and generates matching cues with SRT and WebVTT timestamp syntax. When a clear silent gap pattern matches the Whisper cues one to one, it adjusts cue boundaries to the audible regions with a short lead and tail. Audio with music or unmatched gaps keeps the native cues. Review dialogue, timing, and reading speed before publishing. [Offline verification](../../benchmarks/subtitles-apple-silicon.md)
