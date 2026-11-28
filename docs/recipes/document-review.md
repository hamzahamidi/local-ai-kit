# Local PDF review recipe

Extract text by page with macOS PDFKit and summarize it with the [pinned Qwen3.8 27B model](../qwen-main.md). Install that snapshot and the pinned MLX environment first. The extractor uses Swift and the macOS SDK from the Xcode command line tools.

```sh
mkdir -p .local/reviews
./scripts/ai-kit run document-review --input notes.pdf \
  --output .local/reviews/notes-review.md
```

Use a local, unlocked PDF with extractable text on each page. The current limits are 32 MiB per file, 25 pages and 12,000 UTF-8 bytes of page data after serialization. Split larger documents before review. The recipe works from the PDF text layer, so scanned pages require OCR first. It does not interpret image-only charts or page layout.

Each Markdown finding includes a page number and a quotation. The recipe verifies that the quotation appears on that exact page, allowing for whitespace changes. Malformed responses and missing citations stop the run before a report is written. Review the paraphrases against the quotations for decisions that depend on them. The quotation check establishes provenance, while the meaning of the paraphrase needs review.

The input file stays in place and the output path must be new. [Offline verification](../../benchmarks/document-review-apple-silicon.md)
