from __future__ import annotations

import argparse
import base64
import json
import os
import random
import re
import statistics
import struct
import subprocess
import sys
import tempfile
import time
import zlib
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from .service import ROOT, ToolboxError

CATEGORIES = ("classify", "extract", "question", "rewrite", "vision", "document", "code", "arithmetic")
TABLE_ROWS = (
    ("Bulk tagging or extraction", ("classify", "extract")),
    ("Short question or small rewrite", ("question", "rewrite")),
    ("Image question", ("vision",)),
    ("PDF review", ("document",)),
    ("Code, planning, multi-step reasoning", ("code", "arithmetic")),
)
MEDIA_ROWS = (
    ("Generate or edit an image", "13.0 to 14.1 s", "flux2-apple-silicon.md"),
    ("Transparent game icon or background removal", "6.6 to 11.5 s", "game-asset-apple-silicon.md"),
    ("Voiceovers, 10 lines in 5 languages", "16.2 s", "localization-apple-silicon.md"),
    ("Transcription and subtitles", "0.7 to 7.1 s", "whisper-apple-silicon.md"),
)
LOCAL_MIN_PASS_RATE = 90
LOCAL_MAX_GAP = 5
LABELS = ("billing", "bug", "feature", "account")
COLORS = {
    "red": (220, 30, 30),
    "green": (20, 160, 40),
    "blue": (30, 60, 220),
    "yellow": (240, 220, 20),
    "black": (0, 0, 0),
    "white": (255, 255, 255),
}
SYSTEM_PROMPT = "Follow the instruction exactly. Reply with the answer only."


@dataclass(frozen=True)
class Task:
    category: str
    task_id: str
    prompt: str
    expected: object
    image: bytes | None = field(default=None, repr=False)


def solid_png(width: int, height: int, rgb: tuple[int, int, int]) -> bytes:
    row = b"\x00" + bytes(rgb) * width
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(row * height)) + chunk(b"IEND", b"")
    )


def _classify(rng: random.Random, index: int) -> Task:
    templates = {
        "billing": ["I was charged twice for my {thing} this month.", "Why did my {thing} invoice go up?",
                    "Please refund the {thing} payment from Tuesday."],
        "bug": ["The {thing} page crashes when I press save.", "Since the update, {thing} shows a blank screen.",
                "Exporting {thing} gives an error code 500."],
        "feature": ["Could you add dark mode to the {thing} screen?", "It would help to export {thing} as CSV.",
                    "Please let me schedule {thing} reminders."],
        "account": ["I cannot log in to my {thing} account.", "How do I change the email on my {thing} profile?",
                    "Please delete my {thing} account and data."],
    }
    label = LABELS[index % len(LABELS)]
    text = rng.choice(templates[label]).format(thing=rng.choice(["booking", "team", "calendar", "report", "photo"]))
    prompt = (f"Classify this support message as one of: {', '.join(LABELS)}. "
              f"Answer with only the label.\nMessage: {text}")
    return Task("classify", f"classify-{index:02d}", prompt, label)


def _extract(rng: random.Random, index: int) -> Task:
    expected = {
        "order_id": rng.randint(1000, 9999),
        "name": rng.choice(["Alice Martin", "Omar Haddad", "Lena Vogel", "Diego Ruiz", "Mei Tan"]),
        "quantity": rng.randint(1, 12),
        "ship_date": f"2026-12-{rng.randint(1, 28):02d}",
    }
    phrasings = [
        "Order {order_id} for {name}: {quantity} items, shipping on {ship_date}.",
        "{name} placed order #{order_id} ({quantity} units). It ships {ship_date}.",
        "Ship date {ship_date}. Customer {name}. Quantity {quantity}. Reference {order_id}.",
    ]
    text = rng.choice(phrasings).format(**expected)
    prompt = ("Extract order_id (integer), name (string), quantity (integer) and ship_date (YYYY-MM-DD) "
              "from the text. Answer with only a JSON object with exactly those keys.\nText: " + text)
    return Task("extract", f"extract-{index:02d}", prompt, expected)


def _rewrite(rng: random.Random, index: int) -> Task:
    keyword = rng.choice(["deadline", "budget", "release", "meeting", "invoice"])
    sentence = (f"Following up on the discussion we had earlier this week, I wanted to let everyone know that "
                f"the {keyword} we talked about has moved, so please plan the rest of your week around it.")
    prompt = (f"Rewrite this sentence in at most 12 words. Keep the word \"{keyword}\". "
              f"Answer with only the rewritten sentence.\nSentence: {sentence}")
    return Task("rewrite", f"rewrite-{index:02d}", prompt, {"keyword": keyword, "max_words": 12})


def _arithmetic(rng: random.Random, index: int) -> Task:
    boxes, per_box, sold = rng.randint(3, 9), rng.randint(6, 24), rng.randint(5, 30)
    price = rng.randint(2, 9)
    left = boxes * per_box - sold
    prompt = (f"A shop receives {boxes} boxes of {per_box} cups and sells {sold} cups. "
              f"The remaining cups cost {price} euros each. What are the remaining cups worth in euros? "
              "Answer with only the number.")
    return Task("arithmetic", f"arithmetic-{index:02d}", prompt, left * price)


def _vision(rng: random.Random, index: int) -> Task:
    names = list(COLORS)
    color = names[index % len(names)]
    prompt = f"What color is this image? Answer with one word from: {', '.join(names)}."
    return Task("vision", f"vision-{index:02d}", prompt, color, solid_png(64, 64, COLORS[color]))


CAPITALS = {
    "France": "Paris", "Japan": "Tokyo", "Canada": "Ottawa", "Kenya": "Nairobi", "Peru": "Lima",
    "Norway": "Oslo", "Egypt": "Cairo", "Australia": "Canberra", "Portugal": "Lisbon", "Morocco": "Rabat",
    "Germany": "Berlin", "Chile": "Santiago", "Ireland": "Dublin", "Vietnam": "Hanoi", "Greece": "Athens",
    "Poland": "Warsaw", "Austria": "Vienna", "Cuba": "Havana", "Finland": "Helsinki", "Spain": "Madrid",
}


def _question(rng: random.Random, index: int) -> Task:
    country = list(CAPITALS)[index % len(CAPITALS)]
    prompt = f"What is the capital city of {country}? Answer with only the city name."
    return Task("question", f"question-{index:02d}", prompt, CAPITALS[country].lower())


def _document(rng: random.Random, index: int) -> Task:
    trial = rng.randint(12, 60)
    failed = rng.randint(2, trial // 3)
    owner = rng.choice(["Nadia", "Tomas", "Ines", "Kofi", "Yara"])
    day = rng.randint(2, 27)
    facts = [
        f"The playtest ran with {trial} participants over two evenings.",
        f"{failed} players failed the first jump because the brake control sat under the boost button.",
        f"{owner} owns the control layout fix and will report back on 2026-12-{day:02d}.",
    ]
    filler = [
        "Sessions were recorded with consent and stored on the studio drive.",
        "Most players described the music as calm and the menus as clear.",
        "The team will repeat the session after the next build.",
    ]
    order = [0, 1, 2]
    rng.shuffle(order)
    pages = [f"{filler[i]} {facts[order[i]]}" for i in range(3)]
    asked = index % 3
    questions = ("how many participants took part", "why players failed the first jump", "who owns the follow-up fix")
    page = order.index(asked) + 1
    prompt = (
        f"Pages of a playtest report, as JSON: {json.dumps(pages)}\n"
        f"Find the sentence that says {questions[asked]}. Answer with only a JSON object "
        '{"page": <1-based page number>, "quote": "<the exact sentence>"}.'
    )
    return Task("document", f"document-{index:02d}", prompt, {"page": page, "pages": pages,
                                                              "fact": facts[asked]})


CODE_SPECS = (
    ("sum_even", "returns the sum of the even integers in the list xs", "xs",
     [([1, 2, 3, 4], 6), ([], 0), ([-2, 5, 7], -2)]),
    ("count_vowels", "returns how many characters of the string s are vowels (a, e, i, o, u, any case)", "s",
     [("Hello", 2), ("", 0), ("AEIOUxyz", 5)]),
    ("dedupe", "returns the list xs without duplicates, keeping the first occurrence order", "xs",
     [([3, 1, 3, 2, 1], [3, 1, 2]), ([], []), (["a", "a"], ["a"])]),
    ("is_palindrome", "returns True when the string s reads the same backwards, ignoring case and spaces", "s",
     [("Never odd or even", True), ("abc", False), ("", True)]),
    ("second_largest", "returns the second largest distinct integer in xs, or None if there is none", "xs",
     [([4, 1, 4, 3], 3), ([7], None), ([2, 2], None)]),
)


def _code(rng: random.Random, index: int) -> Task:
    name, behaviour, argument, cases = CODE_SPECS[index % len(CODE_SPECS)]
    function = f"{name}_{index:02d}"
    prompt = (f"Write a Python function {function}({argument}) that {behaviour}. "
              "Answer with only the code, no explanation and no tests.")
    return Task("code", f"code-{index:02d}", prompt, {"function": function, "cases": cases})


GENERATORS: dict[str, Callable[[random.Random, int], Task]] = {
    "classify": _classify, "extract": _extract, "question": _question, "rewrite": _rewrite,
    "vision": _vision, "document": _document, "code": _code, "arithmetic": _arithmetic,
}
SANDBOX = "(version 1) (allow default) (deny network*) (deny file-write*) (allow file-write* (subpath \"{tmp}\"))"


def run_code_check(source: str, function: str, cases: list) -> bool:
    harness = (
        "import json, sys\nnamespace = {}\nexec(sys.stdin.read(), namespace)\n"
        f"cases = json.loads({json.dumps(json.dumps(cases))})\n"
        f"print(all(namespace[{function!r}](arg) == expected for arg, expected in cases))\n"
    )
    with tempfile.TemporaryDirectory(prefix="ai-kit-code-") as work:
        real = os.path.realpath(work)
        command = [sys.executable, "-I", "-c", harness]
        if Path("/usr/bin/sandbox-exec").is_file():
            command = ["/usr/bin/sandbox-exec", "-p", SANDBOX.format(tmp=real), *command]
        try:
            completed = subprocess.run(command, input=source, text=True, capture_output=True,
                                       cwd=real, timeout=5, env={"PATH": "/usr/bin:/bin", "TMPDIR": real})
        except subprocess.TimeoutExpired:
            return False
    return completed.returncode == 0 and completed.stdout.strip() == "True"


def build_tasks(categories: list[str], per_category: int, seed: int = 7) -> list[Task]:
    tasks = []
    for category in categories:
        rng = random.Random(f"{seed}-{category}")
        tasks.extend(GENERATORS[category](rng, index) for index in range(per_category))
    return tasks


def _clean(response: str) -> str:
    text = response.strip()
    fenced = re.fullmatch(r"```(?:[A-Za-z]+)?\s*\n?(.*?)\n?```", text, re.DOTALL)
    return (fenced.group(1) if fenced else text).strip()


def check(task: Task, response: str) -> bool:
    text = _clean(response)
    if task.category in {"classify", "vision"}:
        return text.lower().strip(" .\"'") == task.expected
    if task.category == "extract":
        try:
            return json.loads(text) == task.expected
        except json.JSONDecodeError:
            return False
    if task.category == "rewrite":
        words = text.split()
        return 0 < len(words) <= task.expected["max_words"] and task.expected["keyword"] in text.lower()
    if task.category == "arithmetic":
        numbers = re.findall(r"\d+", text.replace(",", ""))
        return bool(numbers) and int(numbers[-1]) == task.expected
    if task.category == "question":
        return text.lower().strip(" .\"'") == task.expected
    if task.category == "document":
        try:
            answer = json.loads(text)
        except json.JSONDecodeError:
            return False
        if not isinstance(answer, dict) or answer.get("page") != task.expected["page"]:
            return False
        quote = " ".join(str(answer.get("quote", "")).split())
        page = " ".join(task.expected["pages"][task.expected["page"] - 1].split())
        return len(quote) >= 15 and quote in page and quote in task.expected["fact"]
    if task.category == "code":
        return run_code_check(text, task.expected["function"], task.expected["cases"])
    raise ValueError(f"Unknown category: {task.category}")


@dataclass
class Result:
    backend: str
    model: str
    category: str
    task_id: str
    passed: bool
    wall_seconds: float
    response: str
    error: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    cost_usd: float | None = None


def run_local(task: Task, model: str, work: Path) -> tuple[str, dict]:
    from .cli import run_chat

    images = []
    if task.image is not None:
        image = work / f"{task.task_id}.png"
        image.write_bytes(task.image)
        images.append(image.name)
    previous = Path.cwd()
    os.chdir(work)
    try:
        return run_chat(task.prompt, model_id=model, max_tokens=256, image_paths=images), {}
    finally:
        os.chdir(previous)


def claude_message(task: Task) -> str:
    content: list[dict] = []
    if task.image is not None:
        content.append({"type": "image", "source": {
            "type": "base64", "media_type": "image/png", "data": base64.b64encode(task.image).decode()}})
    content.append({"type": "text", "text": task.prompt})
    return json.dumps({"type": "user", "message": {"role": "user", "content": content}})


def parse_claude_stream(stdout: str) -> tuple[str, dict]:
    results = [json.loads(line) for line in stdout.splitlines() if line.startswith("{")]
    final = next((item for item in reversed(results) if item.get("type") == "result"), None)
    if final is None:
        raise ToolboxError("Claude returned no result event")
    if final.get("is_error"):
        raise ToolboxError(f"Claude failed: {final.get('result')}")
    usage = final.get("usage", {})
    tokens_in = sum(usage.get(key, 0) for key in
                    ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
    return final.get("result", ""), {
        "input_tokens": tokens_in, "output_tokens": usage.get("output_tokens"),
        "cost_usd": final.get("total_cost_usd"),
    }


def run_claude(task: Task, model: str, work: Path) -> tuple[str, dict]:
    command = [
        "claude", "-p", "--setting-sources", "", "--strict-mcp-config", "--tools", "",
        "--no-session-persistence", "--model", model, "--system-prompt", SYSTEM_PROMPT,
        "--input-format", "stream-json", "--output-format", "stream-json", "--verbose",
    ]
    completed = subprocess.run(command, input=claude_message(task) + "\n", cwd=work, text=True,
                               capture_output=True, timeout=180)
    if completed.returncode != 0 and not completed.stdout:
        raise ToolboxError(f"claude exited {completed.returncode}: {completed.stderr.strip()[-300:]}")
    return parse_claude_stream(completed.stdout)


BACKENDS = {"local": run_local, "claude": run_claude}


def run_task(backend: str, model: str, task: Task, work: Path) -> Result:
    started = time.monotonic()
    try:
        response, usage = BACKENDS[backend](task, model, work)
        error = None
    except (ToolboxError, OSError, subprocess.SubprocessError, json.JSONDecodeError) as exc:
        response, usage, error = "", {}, str(exc)[-500:]
    elapsed = round(time.monotonic() - started, 2)
    passed = error is None and check(task, response)
    return Result(backend, model, task.category, task.task_id, passed, elapsed, response[:500], error, **usage)


def summarize(results: list[Result]) -> list[dict]:
    rows = []
    for key in sorted({(r.category, r.backend, r.model) for r in results}):
        group = [r for r in results if (r.category, r.backend, r.model) == key]
        costs = [r.cost_usd for r in group if r.cost_usd is not None]
        rows.append({
            "category": key[0], "backend": key[1], "model": key[2], "tasks": len(group),
            "passed": sum(r.passed for r in group),
            "pass_rate": round(100 * sum(r.passed for r in group) / len(group)),
            "median_seconds": round(statistics.median(r.wall_seconds for r in group), 2),
            "errors": sum(r.error is not None for r in group),
            "cost_usd": round(sum(costs), 4) if costs else None,
        })
    return rows


def _route(local: dict | None, frontier: dict | None) -> str:
    if local is None:
        return "Not measured"
    if local["pass_rate"] < LOCAL_MIN_PASS_RATE:
        return "Frontier"
    if frontier is not None and frontier["pass_rate"] - local["pass_rate"] > LOCAL_MAX_GAP:
        return "Frontier"
    return "Local"


def _pool(results: list[Result], backend: str, categories: tuple[str, ...]) -> dict | None:
    group = [r for r in results if r.backend == backend and r.category in categories]
    if not group:
        return None
    costs = [r.cost_usd for r in group if r.cost_usd is not None]
    return {
        "tasks": len(group), "passed": sum(r.passed for r in group),
        "pass_rate": round(100 * sum(r.passed for r in group) / len(group)),
        "median_seconds": round(statistics.median(r.wall_seconds for r in group), 2),
        "cost_per_task": round(sum(costs) / len(costs), 5) if costs else None,
    }


def render_routing_table(results: list[Result], output: Path | None = None) -> str:
    benchmarks = Path(os.path.relpath(ROOT / "benchmarks", output)) if output else Path("benchmarks")

    def rate(pool: dict | None) -> str:
        return "not run" if pool is None else f"{pool['pass_rate']}% ({pool['passed']} of {pool['tasks']})"

    def seconds(pool: dict | None) -> str:
        return "not run" if pool is None else f"{pool['median_seconds']} s"

    lines = [
        "# Routing table",
        "",
        f"Route **Local** when the local pass rate is at least {LOCAL_MIN_PASS_RATE}% and no more than "
        f"{LOCAL_MAX_GAP} points below Claude. Media rows have no frontier equivalent and come from the "
        "benchmark files named in the last column.",
        "",
        "| Task | Frontier can do it? | Local pass | Claude pass | Local median | Claude median "
        "| Claude cost per task | Route |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for label, source, benchmark in MEDIA_ROWS:
        lines.append(f"| {label} | No | measured in [{benchmark}]({(benchmarks / benchmark).as_posix()}) | n/a | {source} | n/a | n/a "
                     "| **Local, always** |")
    for label, categories in TABLE_ROWS:
        local, frontier = _pool(results, "local", categories), _pool(results, "claude", categories)
        if local is None and frontier is None:
            continue
        cost = "n/a" if frontier is None or frontier["cost_per_task"] is None else f"${frontier['cost_per_task']:.4f}"
        lines.append(f"| {label} ({', '.join(categories)}) | Yes | {rate(local)} | {rate(frontier)} "
                     f"| {seconds(local)} | {seconds(frontier)} | {cost} | **{_route(local, frontier)}** |")
    return "\n".join(lines) + "\n"


def render_summary(rows: list[dict]) -> str:
    lines = ["| Category | Backend | Model | Passed | Pass rate | Median time | Errors | Cost |",
             "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for row in rows:
        cost = "n/a" if row["cost_usd"] is None else f"${row['cost_usd']:.4f}"
        lines.append(f"| {row['category']} | {row['backend']} | {row['model']} | {row['passed']} of {row['tasks']} "
                     f"| {row['pass_rate']}% | {row['median_seconds']} s | {row['errors']} | {cost} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the same synthetic tasks on local and frontier models.")
    parser.add_argument("--backends", default="local,claude", help="Comma separated: local, claude.")
    parser.add_argument("--categories", default=",".join(CATEGORIES))
    parser.add_argument("--per-category", type=int, default=20)
    parser.add_argument("--local-model", default="qwen35-light")
    parser.add_argument("--claude-model", default="sonnet")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--output-dir", type=Path, help="New directory. Defaults to .local/routing/<timestamp>.")
    args = parser.parse_args(argv)

    backends = [name for name in args.backends.split(",") if name]
    categories = [name for name in args.categories.split(",") if name]
    if set(backends) - BACKENDS.keys() or set(categories) - set(CATEGORIES) or not 1 <= args.per_category <= 100:
        parser.error("Unknown backend or category, or --per-category outside 1 to 100")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output = (args.output_dir or ROOT / ".local" / "routing" / stamp).expanduser().absolute()
    output.mkdir(parents=True, exist_ok=False)
    models = {"local": args.local_model, "claude": args.claude_model}

    tasks = build_tasks(categories, args.per_category, args.seed)
    results = []
    with tempfile.TemporaryDirectory(prefix=".ai-kit-routing-", dir=output) as work, \
            (output / "results.jsonl").open("x", encoding="utf-8") as log:
        for number, task in enumerate(tasks, 1):
            for backend in backends:
                result = run_task(backend, models[backend], task, Path(work))
                results.append(result)
                log.write(json.dumps(asdict(result), ensure_ascii=False) + "\n")
                log.flush()
                state = "pass" if result.passed else "FAIL"
                print(f"[{number}/{len(tasks)}] {task.task_id} {backend}: {state} {result.wall_seconds} s",
                      file=sys.stderr)
    rows = summarize(results)
    (output / "summary.json").write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    summary = render_summary(rows)
    (output / "summary.md").write_text(summary, encoding="utf-8")
    table = render_routing_table(results, output)
    (output / "routing-table.md").write_text(table, encoding="utf-8")
    print(table)
    print(summary)
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
