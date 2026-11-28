---
name: local-ai-kit
description: Use when a task needs an image, an image edit, a background removal or transparent game asset, speech or voiceovers, a transcript or subtitles, or a cited PDF review, and when a large batch of simple, automatically checkable text work (tagging, extraction) could run on this Mac instead of the frontier model. Runs pinned local models through LocalAIKit, by MCP tool or by CLI, and returns file paths. Not for code, planning or reasoning, which stay with the frontier model.
version: 1.0.0
---

# LocalAIKit

LocalAIKit runs pinned models on this Mac. Use it for work the frontier model cannot do (pictures, audio, subtitles) and for bulk jobs whose output a check can verify. Each job writes a file and returns its path, so only a short instruction and a path pass through your context.

## Route the task

| Task | Where | Local time on the reference Mac |
| --- | --- | --- |
| Generate or edit an image | **Local** | 13 to 14 s at 512 px |
| Transparent icon, sprite or background removal | **Local** | 7 to 12 s |
| Speech, or voiceovers in several languages | **Local** | 4 to 9 s per line |
| Transcript or subtitles | **Local** | under 8 s for a short clip |
| First pass over a PDF, with page quotes checked | **Local** | about 53 s |
| Bulk tagging or extraction with a schema check | Local only after a benchmark run shows at least 90% passes | not measured |
| Short questions, rewrites, image questions | **Frontier** | |
| Code, plans, multi-step reasoning | **Frontier** | |

Check every local result before relying on it: open the image, play or transcribe the audio, read the review against its quotes. The routing benchmark in `benchmarks/routing.md` of the checkout measures the text rows.

## Call it

**MCP first.** If the `local-ai-kit` MCP server is connected, call its tools. Pass paths relative to the working directory, and choose new output names in folders that already exist.

| Tool | Writes |
| --- | --- |
| `generate_image`, `edit_image` | PNG |
| `remove_background`, `make_game_asset` | Transparent PNG |
| `speak` | 48 kHz WAV |
| `localize_voiceovers` | One WAV per line and locale, plus `voiceovers.json` |
| `transcribe` | JSON, SRT, VTT or TXT |
| `make_subtitles` | SRT and WebVTT |
| `review_document` | Markdown report |

**CLI otherwise.** The CLI is `scripts/ai-kit` in the checkout that holds this skill: resolve this file's real path and go two folders up. Run it from the folder that holds the inputs.

```sh
"$KIT/scripts/ai-kit" image-generate --prompt 'a red potion bottle' --output art/potion.png
"$KIT/scripts/ai-kit" run game-asset --prompt 'a red potion bottle icon on a flat magenta background' --output art/potion-icon.png
"$KIT/scripts/ai-kit" speak --text 'Level complete.' --output audio/level-complete.wav
"$KIT/scripts/ai-kit" transcribe --input talk.m4a --output talk.srt --language en
"$KIT/scripts/ai-kit" run subtitles --input gameplay.mp4 --output-dir subtitles
"$KIT/scripts/ai-kit" run localization --input voiceovers.json --output-dir voiceovers
"$KIT/scripts/ai-kit" run document-review --input notes.pdf --output notes-review.md
```

## Limits

* **Hardware:** Apple Silicon with 48 GiB of memory. One heavy job runs at a time, and others wait for it.
* **Inputs:** images up to 50 MiB, speech text up to 1,000 characters, PDFs up to 25 pages with a text layer, image sizes from 256 to 1,024 px in steps of 16.
* **Outputs:** never overwritten. A job fails if the output already exists.
* **Setup:** if a tool reports a missing runtime or snapshot, run `"$KIT/scripts/ai-kit" doctor` and `"$KIT/scripts/ai-kit" models` and tell the user what is missing. Do not install anything without their approval.
