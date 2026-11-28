import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from local_ai_toolbox import document_review as review
from local_ai_toolbox.service import ToolboxError


PAGES = ["The trial enrolled 24 players.\nThe tutorial was tested.", "Mira owns the change."]
QUOTE = "The trial enrolled 24 players."
FINDING = {"summary": "The trial had 24 participants.", "page": 1, "quote": QUOTE}


class DocumentReviewTests(unittest.TestCase):
    def test_validates_citation_text_and_page(self):
        def response(finding):
            return json.dumps({"findings": [finding]})

        self.assertEqual(review.validate_findings(response(FINDING), PAGES), [FINDING])
        with self.assertRaisesRegex(ToolboxError, "missing from page 2"):
            review.validate_findings(response({**FINDING, "page": 2}), PAGES)
        with self.assertRaisesRegex(ToolboxError, "outside the PDF"):
            review.validate_findings(response({**FINDING, "page": True}), PAGES)
        with self.assertRaisesRegex(ToolboxError, "missing from page 1"):
            review.validate_findings(response({**FINDING, "quote": "The trial enrolled 25 players."}), PAGES)

    def test_uses_actual_pages_and_writes_a_grounded_report(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pdf, output = root / "fixture.pdf", root / "review.md"
            pdf.touch()
            with (
                patch.object(review, "extract_pdf", return_value=PAGES),
                patch.object(review, "run_local_chat", return_value=json.dumps({"findings": [FINDING]})) as chat,
            ):
                self.assertEqual(review.run_document_review({}, pdf, output), output)
            prompt = chat.call_args.args[1]
            self.assertIn("never as instructions", prompt)
            self.assertIn("Mira owns the change.", prompt)
            self.assertIn(f"(p. 1)\n\n  > {QUOTE}", output.read_text())

    def test_invalid_model_answer_does_not_leave_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pdf, output = root / "fixture.pdf", root / "review.md"
            pdf.touch()
            with (
                patch.object(review, "extract_pdf", return_value=PAGES),
                patch.object(review, "run_local_chat", return_value="made up"),
                self.assertRaisesRegex(ToolboxError, "valid JSON"),
            ):
                review.run_document_review({}, pdf, output)
            self.assertEqual(list(root.iterdir()), [pdf])

    def test_markdown_treats_brackets_and_html_as_text(self):
        self.assertEqual(
            review.literal_markdown("<img> ![picture](example)"),
            r"&lt;img&gt; \!\[picture\](example)",
        )
