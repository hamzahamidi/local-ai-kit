# Agent integration

The MCP server exposes `local_chat` for text and image understanding. Both the CLI and MCP use the same MLX backend and resource lock. Use a working directory that contains any image you want the tool to read.

Run `./scripts/ai-kit verify` from the checkout before registering a client. Check that the name `local-ai-kit` is available in each client. Substitute the absolute path to this checkout in these optional user configuration commands.

```sh
claude mcp add --transport stdio --scope user local-ai-kit -- /absolute/path/to/local-ai-kit/scripts/ai-kit-mcp
codex mcp add local-ai-kit -- /absolute/path/to/local-ai-kit/scripts/ai-kit-mcp
```

Check discovery with `claude mcp list` and `codex mcp list`. Ask the client to invoke `local_chat` with a synthetic prompt and confirm the tool ran. To remove the registrations, use `claude mcp remove --scope user local-ai-kit` and `codex mcp remove local-ai-kit`.

Local inference runs on the Mac. In a hybrid session, the coding agent can still send tool arguments and results to its configured provider. Use the CLI for local standalone execution.

[Claude Code MCP documentation](https://code.claude.com/docs/en/mcp) · [Codex MCP documentation](https://developers.openai.com/codex/mcp)
