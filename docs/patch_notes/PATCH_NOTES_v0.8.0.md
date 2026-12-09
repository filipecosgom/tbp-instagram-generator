# Patch Notes v0.8.0

## New
- Added Slide 2 generation with headline, summary, QR code and vertical watermark.
- Slide 2 background now uses the original imported image only, with blur and dark overlay.
- Added per-item fields for article URL, summary text, Slide 2 enable/disable and optional author credit.
- Added preview mode switch between Slide 1 and Slide 2.
- Export now produces `_slide1.png` and `_slide2.png` when Slide 2 is enabled.
- Added QR-code generation support.
- Extended autosave/project persistence and undo/redo snapshots with Slide 2 content.

## Validation
- Added validation for Slide 2 URL and summary content.
- Preflight now warns if Slide 2 is disabled and only Slide 1 will be exported.

## Tests
- Test suite updated and extended to 51 passing tests.
