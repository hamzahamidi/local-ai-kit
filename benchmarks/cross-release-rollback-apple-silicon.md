# Cross-release upgrade and rollback check

On 28 November 2026 the M5 Pro reference Mac used two disposable checkouts of the same LocalAIKit code with different runtime pins. The baseline pinned [rembg 2.0.87](https://pypi.org/project/rembg/2.0.87/). The candidate pinned [rembg 2.0.88](https://pypi.org/project/rembg/2.0.88/). The six model revisions and the other three runtime locks were identical. Rollback between published LocalAIKit releases remains unverified.

Only the older rembg wheel was fetched, and its SHA-256 was checked against PyPI metadata. A macOS process sandbox then denied networking for the entire upgrade and rollback sequence.

The baseline restored all four runtimes and verified all six snapshots, then exported its installed lock. The candidate's update check and upgrade plan both reported one runtime change and zero model changes. Restore installed the candidate pins and confirmed rembg 2.0.88. Both versions ran the same pinned BiRefNet model against the same local image. Applying the baseline lock in the candidate checkout failed as expected because the pins differed.

Rollback reapplied the saved lock in the baseline checkout, where the earlier environments were still available. It verified all four runtimes and recomputed the six model snapshots' file hashes. The two cutouts were byte-identical 512 × 512 RGBA PNGs with alpha values spanning 0 to 255. Their SHA-256 was `2fd66ac52fdc7824b64e9425949a2e60a1366489d49c3a7ffdd360b37210e3f1`.

With networking still denied, both Qwen models returned the expected text marker and identified the red image fixture. Separate FLUX.2 generation and editing produced the expected yellow and red mug colors. The mug and game asset cutouts passed alpha checks. Whisper matched all ten localization clips against the fixture in English, French, Arabic, German, and Spanish. The gameplay SRT and WebVTT each contained three cues with matching start times and durations. The PDF recipe checked quotations against the cited pages, and the smoke check confirmed the expected facts in the summary.
