# Agent integration

The MCP server gives a coding agent the same local tools as the CLI. Each media tool writes its result inside the server's working directory and returns only the file path, so the agent's context holds a short instruction and a path instead of the work itself.

| Tool | Result |
| --- | --- |
| `generate_image`, `edit_image` | PNG from FLUX.2 Klein |
| `remove_background`, `make_game_asset` | Transparent PNG from BiRefNet |
| `speak` | 48 kHz WAV from VoxCPM2 |
| `localize_voiceovers` | One WAV per line and locale, plus `voiceovers.json` |
| `transcribe` | JSON, SRT, VTT or TXT from whisper.cpp |
| `make_subtitles` | Matching SRT and WebVTT |
| `review_document` | Markdown PDF review with checked page quotes |
| `local_chat` | Text answer from Qwen 3.5 9B, with optional images |

Input and output paths must be inside the working directory, and outputs must be new files whose folder exists. The CLI and MCP share one resource lock, so heavy jobs run one at a time. Cancelling a call, or closing the server, stops its local process and sends no result.

Run `./scripts/ai-kit verify` from the checkout before registering a client. Check that the name `local-ai-kit` is available in each client. Substitute the absolute path to this checkout in these optional user configuration commands.

```sh
claude mcp add --transport stdio --scope user local-ai-kit -- /absolute/path/to/local-ai-kit/scripts/ai-kit-mcp
codex mcp add local-ai-kit -- /absolute/path/to/local-ai-kit/scripts/ai-kit-mcp
```

Check discovery with `claude mcp list` and `codex mcp list`. Ask the client to invoke `local_chat` with a synthetic prompt and confirm the tool ran. To remove the registrations, use `claude mcp remove --scope user local-ai-kit` and `codex mcp remove local-ai-kit`.

Local inference runs on the Mac. In a hybrid session, the coding agent can still send tool arguments and results to its configured provider. Use the CLI for local standalone execution.

[Claude Code MCP documentation](https://code.claude.com/docs/en/mcp) · [Codex MCP documentation](https://developers.openai.com/codex/mcp)
