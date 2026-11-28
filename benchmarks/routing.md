# Local and frontier routing benchmark

This benchmark runs the same synthetic text and vision tasks on a local model and on Claude, then scores both with the same automatic checks. Its pass rates and times decide which tasks a router can send to the Mac.

## Tasks

Each category generates its tasks from a fixed seed, so every run uses the same prompts.

| Category | Task | Automatic check |
| --- | --- | --- |
| `classify` | Label a support message as `billing`, `bug`, `feature` or `account` | Exact label |
| `extract` | Pull four order fields out of a sentence as JSON | Parsed JSON equals the expected object |
| `rewrite` | Shorten a sentence to 12 words and keep one keyword | Word count and keyword |
| `arithmetic` | Two-step word problem | Final number in the reply |
| `vision` | Name the color of a solid 64 × 64 PNG | Exact color word |

## Run it

```sh
PYTHONPATH=src python3.11 -m local_ai_toolbox.routing_bench
PYTHONPATH=src python3.11 -m local_ai_toolbox.routing_bench --backends local --local-model qwen38-main
PYTHONPATH=src python3.11 -m local_ai_toolbox.routing_bench --claude-model haiku --per-category 5
```

The default is 20 tasks per category on `qwen35-light` and Claude `sonnet`. Results go to a new folder in `.local/routing/`: `results.jsonl` holds every response, and `summary.md` and `summary.json` give the pass rate, median wall time and Claude cost per category.

The Claude path calls [Claude Code in print mode](https://code.claude.com/docs/en/cli-reference) with no tools, no MCP servers, no user or project settings, and a one-line system prompt. Its signed-in account pays for those calls. Local times include a model load for every task, because the CLI starts a new process per request.
