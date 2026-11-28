# Local and frontier routing benchmark

This benchmark runs the same synthetic text and vision tasks on a local model and on Claude, then scores both with the same automatic checks. Its pass rates and times decide which tasks a router can send to the Mac.

## Tasks

Each category generates its tasks from a fixed seed, so every run uses the same prompts. Categories are grouped under the rows of the routing table.

| Table row | Category | Task | Automatic check |
| --- | --- | --- | --- |
| Bulk tagging or extraction | `classify` | Label a support message as `billing`, `bug`, `feature` or `account` | Exact label |
| | `extract` | Pull four order fields out of a sentence as JSON | Parsed JSON equals the expected object |
| Short question or small rewrite | `question` | Name a country's capital | Exact city |
| | `rewrite` | Shorten a sentence to 12 words and keep one keyword | Word count and keyword |
| Image question | `vision` | Name the color of a solid 64 × 64 PNG | Exact color word |
| PDF review | `document` | Find the page and exact sentence for a fact in a three-page report | Right page, and the quote is part of that sentence |
| Code, planning, multi-step reasoning | `code` | Write a small Python function | Three test cases pass in a sandbox with no network and no writes outside a scratch folder |
| | `arithmetic` | Two-step word problem | Final number in the reply |

## Run it

```sh
PYTHONPATH=src python3.11 -m local_ai_toolbox.routing_bench
PYTHONPATH=src python3.11 -m local_ai_toolbox.routing_bench --backends local --local-model qwen38-main
PYTHONPATH=src python3.11 -m local_ai_toolbox.routing_bench --claude-model haiku --per-category 5
```

The default is 20 tasks per category on `qwen35-light` and Claude `sonnet`. Results go to a new folder in `.local/routing/`: `results.jsonl` holds every response, and `summary.md` and `summary.json` give the pass rate, median wall time and Claude cost per category. `routing-table.md` pools the categories into the table rows, adds the media rows from their benchmark files, and marks a row **Local** when the local pass rate is at least 90% and no more than 5 points below Claude.

The Claude path calls [Claude Code in print mode](https://code.claude.com/docs/en/cli-reference) with no tools, no MCP servers, no user or project settings, and a one-line system prompt. Its signed-in account pays for those calls. Local times include a model load for every task, because the CLI starts a new process per request.
