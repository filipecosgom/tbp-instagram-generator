# Changelog

Earlier history: see `docs/patch_notes/`.

## 0.12.1

### Fixed
- Numeric slider fields now show their unit (`37 px`, `40%`); it was only a placeholder and never visible. Typing with or without the unit works.

### Changed
- Previews reuse one renderer per slide type for the whole session (behind a lock), keeping decoded photos and blurred backgrounds cached: a repeat Slide 1 preview drops from ~1 s to ~20 ms.
- Previews that a newer request has already replaced are skipped instead of rendered and thrown away.
- At most 4 full-resolution photos are kept in memory by the preview renderer (was 16).

### Added
- Window title shows the app version (`… — <project> — Version 0.12.1`).
- `scripts/benchmark.py`: times Slide 1, Slide 2, gallery, PNG save and a full export set.

### Tests
- Text-engine tests used a Linux-only font path; they now use a bundled font.
- Settings-panel reflow test no longer depends on the offscreen platform's font width.
- GUI preview tests wait up to 10 s (a first preview could take ~2 s while Slide 2 and gallery previews render) and drain the render pool between tests.

## 0.12.0

### Fixed
- Descenders (g, p, y) were clipped in rendered text, e.g. the footer URL.
- Slide 2 credit line printed a missing-glyph box (bundled fonts have no emoji); now `Photo: <name>`.
- Highlight validation now uses the same whole-word matcher as the renderer (`Venom` no longer "passes" for `VENOM'S` while not being highlighted).
- Montage planner ignored EXIF orientation, mis-classifying camera photos.
- Export renders every slide before writing, so a failure cannot leave a partial set; slide numbers have no gaps; filename reservation simplified.
- Export is blocked while Slide 2 headline/summary, article URL or photographer credit would render as placeholder text.

### Changed
- The right-edge `@THEBLACKPLANET_ZINE` handle uses one shared setting (Slide 1 "Watermark") on every slide. The Slide 2 handle controls were removed; old projects load fine (unknown fields are ignored).
- Font files are scanned once and shared by all renderers (previews were re-opening every font each time).
- Log file rotates (1 MB x 3).
- Licence: PolyForm Noncommercial 1.0.0 (declared in `pyproject.toml` and README).
- Repository restructured to a `src/` layout (`tbp_generator`), with `pyproject.toml`, ruff, CI.
