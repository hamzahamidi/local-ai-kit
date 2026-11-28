import io
import json
import struct
import tempfile
import unittest
import zlib
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from local_ai_toolbox import routing_bench as bench
from local_ai_toolbox.service import ToolboxError


class RoutingBenchTests(unittest.TestCase):
    def test_tasks_are_deterministic_and_balanced(self):
        first = bench.build_tasks(list(bench.CATEGORIES), 20)
        second = bench.build_tasks(list(bench.CATEGORIES), 20)

        self.assertEqual([(t.task_id, t.prompt, t.expected) for t in first],
                         [(t.task_id, t.prompt, t.expected) for t in second])
        self.assertEqual(len(first), 100)
        labels = [t.expected for t in first if t.category == "classify"]
        self.assertEqual({labels.count(label) for label in bench.LABELS}, {5})

    def test_solid_png_has_the_requested_pixels(self):
        data = bench.solid_png(4, 3, (1, 2, 3))
        self.assertTrue(data.startswith(b"\x89PNG\r\n\x1a\n"))
        width, height = struct.unpack(">II", data[16:24])
        idat_length = struct.unpack(">I", data[33:37])[0]
        pixels = zlib.decompress(data[41:41 + idat_length])

        self.assertEqual((width, height), (4, 3))
        self.assertEqual(pixels, (b"\x00" + b"\x01\x02\x03" * 4) * 3)

    def test_checks_accept_correct_answers_and_reject_wrong_ones(self):
        tasks = {t.category: t for t in bench.build_tasks(list(bench.CATEGORIES), 1)}
        extract = tasks["extract"]

        self.assertTrue(bench.check(tasks["classify"], f" {tasks['classify'].expected.title()}.\n"))
        self.assertFalse(bench.check(tasks["classify"], "The label is billing"))
        self.assertTrue(bench.check(extract, "```json\n" + json.dumps(extract.expected) + "\n```"))
        self.assertFalse(bench.check(extract, json.dumps({**extract.expected, "quantity": "3"})))
        self.assertFalse(bench.check(extract, "not json"))
        keyword = tasks["rewrite"].expected["keyword"]
        self.assertTrue(bench.check(tasks["rewrite"], f"The {keyword} moved; plan your week."))
        self.assertFalse(bench.check(tasks["rewrite"], "Everything moved, plan your week."))
        self.assertFalse(bench.check(tasks["rewrite"], f"{keyword} " * 13))
        self.assertTrue(bench.check(tasks["arithmetic"], f"{tasks['arithmetic'].expected:,} euros"))
        self.assertTrue(bench.check(tasks["arithmetic"], f"7 × 11 = 77.\n\n{tasks['arithmetic'].expected}"))
        self.assertFalse(bench.check(tasks["arithmetic"], str(tasks["arithmetic"].expected + 1)))
        self.assertFalse(bench.check(tasks["arithmetic"], "I cannot tell"))
        self.assertTrue(bench.check(tasks["vision"], "Red"))

    def test_claude_stream_parsing_reads_the_final_result_and_usage(self):
        stream = "\n".join([
            json.dumps({"type": "system"}),
            json.dumps({"type": "result", "is_error": False, "result": "bug", "total_cost_usd": 0.001,
                        "usage": {"input_tokens": 3, "cache_creation_input_tokens": 1200,
                                  "cache_read_input_tokens": 10, "output_tokens": 2}}),
        ])
        text, usage = bench.parse_claude_stream(stream)

        self.assertEqual(text, "bug")
        self.assertEqual(usage, {"input_tokens": 1213, "output_tokens": 2, "cost_usd": 0.001})
        with self.assertRaisesRegex(ToolboxError, "Not logged in"):
            bench.parse_claude_stream(json.dumps({"type": "result", "is_error": True, "result": "Not logged in"}))
        with self.assertRaisesRegex(ToolboxError, "no result"):
            bench.parse_claude_stream("")

    def test_claude_message_carries_the_image_as_base64(self):
        task = bench.build_tasks(["vision"], 1)[0]
        content = json.loads(bench.claude_message(task))["message"]["content"]

        self.assertEqual([block["type"] for block in content], ["image", "text"])
        self.assertEqual(content[0]["source"]["media_type"], "image/png")

    def test_backend_failure_is_recorded_as_a_failed_result(self):
        task = bench.build_tasks(["classify"], 1)[0]
        failing = lambda *args: (_ for _ in ()).throw(ToolboxError("model missing"))
        with patch.dict(bench.BACKENDS, {"local": failing}):
            result = bench.run_task("local", "qwen35-light", task, Path("."))

        self.assertFalse(result.passed)
        self.assertEqual(result.error, "model missing")

    def test_main_writes_results_and_a_summary_per_backend(self):
        def answer(task, model, work):
            return str(task.expected) if task.category == "classify" else "wrong", {"cost_usd": 0.5}

        with tempfile.TemporaryDirectory() as directory, \
                patch.dict(bench.BACKENDS, {"local": answer, "claude": answer}):
            output = Path(directory) / "run"
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                bench.main(["--categories", "classify,arithmetic", "--per-category", "2",
                            "--output-dir", str(output)])
            lines = (output / "results.jsonl").read_text().splitlines()
            rows = json.loads((output / "summary.json").read_text())
            markdown = (output / "summary.md").read_text()

        self.assertEqual(len(lines), 8)
        classify_local = next(r for r in rows if r["category"] == "classify" and r["backend"] == "local")
        self.assertEqual((classify_local["passed"], classify_local["pass_rate"], classify_local["cost_usd"]),
                         (2, 100, 1.0))
        self.assertIn("| arithmetic | claude | sonnet | 0 of 2 | 0% |", markdown)


if __name__ == "__main__":
    unittest.main()
