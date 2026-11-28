# Offline PDF review check

The Apple Silicon reference Mac ran the [document review recipe](../docs/recipes/document-review.md) on a two-page fictional game playtest memo. PDFKit extracted each text layer and [pinned Qwen3.8 27B 4-bit](qwen38-apple-silicon.md) summarized it. A macOS process sandbox denied network access. The PDF bytes were unchanged.

An independent local extraction verified that all five quotations matched their cited PDF pages after whitespace normalization. A review of the claims against the rendered pages confirmed the trial size, first-attempt completions, the reason for six failures, the brake control placement, the owner and the scheduled follow-up date.

The initial model run added two inferred purposes even though its quotations matched the PDF. The revised prompt excludes inferred purposes. Its review contained only supported facts on this sample. The revised run took 53.06 seconds, including the first population of the Swift module cache. This is a single text-layer fixture, and the quotation check alone cannot establish that any paraphrase follows from its source.
