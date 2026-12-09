# Handoff — TBP Instagram Generator

Written 2026-11-12 at the end of a Claude desktop-app session. Continue in the VS Code extension (or CLI) from this repo folder.

## 1. What the app does
Local Windows desktop app (Python, PySide6, Pillow, qrcode). Builds carousels, 1080x1350 px:
- **Slide 1** cover: photo, category, headline (white + orange highlighted words), CTA `Read about it here -> theblackplanet.org`, right-edge handle `@THEBLACKPLANET_ZINE`, optional left photographer watermark. Elements are draggable in the preview.
- **Slide 2**: blurred version of the Slide 1 photo + headline, justified summary, QR code (article URL), photographer credit.
- **Slides 3-10**: photo gallery (1-2 photos per slide, suggested montage by orientation, per-photo scale/offset, white border, gap).
- Projects `.tbp.json` (schema v8), presets, autosave, undo/redo, preflight dialog, background export of numbered PNG sets (`<category>_<seed>_<NNN>_slideN.png`, sRGB).
Orange highlight words are chosen by the user in the "highlights" field (`;`-separated phrases).

## 2. Where things are (on the user's PC, `F:\Coding\tbp-instagram-image-generator\`)
- `tbp-instagram-generator/` — **the new clean repo (work here).**
- `theblackplanet_instagram_app/` — original v0.11.3 project incl. `.venv`, `output/` (94 sample PNGs), `saved_projects/`. **Untouched.**
- `theblackplanet_instagram_app/theblackplanet_instagram_app/` — stale nested duplicate (v0.11.2). Ignore.
- `Old versions/*.zip`, `theblackplanet_instagram_app_v0.11.3.zip` — archives. Untouched.
- `docs/design/news_behemoth_template.json` — JSON description of the reference Slide 1 layout (coordinates, fonts, palette).

## 3. Decisions made with the owner
| Topic | Decision |
|---|---|
| Visual defaults | Current output is right; JSON template is only descriptive (it differs slightly: orange #FF5A0A vs code (255,106,0), category 38 vs 48 px, etc.). Do not "fix" to the JSON. |
| Right-edge handle | One shared setting (Slide 1) on all slides. Slide 2 handle controls were removed. |
| Placeholder export | Blocked (errors in preflight). |
| Repo layout | Clean repo, `src/` layout, pyproject, ruff, CI. |
| Language | English for docs. |
| Next priority | **Performance**. |
| Licence | Personal, non-profit, educational. Options: MIT (simple, allows commercial reuse) or PolyForm Noncommercial 1.0.0 (restricts commercial use, not OSI). **Owner has not chosen yet** — ask, then add `LICENSE`. Bundled fonts keep their own licences. |
| Git | **Do not `git init`/commit until the owner says so.** (They asked to be answered first; confirm.) |

## 4. Done in this session (v0.12.0, see CHANGELOG)
Fixed: clipped descenders (`_render_char_sequence` adds font descent); emoji tofu on Slide 2 credit (`Photo: name`); validator vs highlighter mismatch (whole-word matching); EXIF orientation in `montage.image_orientation`; atomic export (render all, then write; gapless numbering; `next_available_slide_set` simplified); placeholder export blocked (`validate_export_placeholders`, used in `MainWindow._preflight_rows`); shared right-edge handle (`ArtworkRenderer.draw_watermark`, reused by Slide2/Montage renderers; `watermark_*` fields removed from `Slide2Config` and its panel); shared cached `FontResolver` (`get_font_resolver`); rotating log; `src/` restructure and import rename `app.` -> `tbp_generator.`.

## 5. Verification status — read this
- A stand-in runner (pytest could not be installed in the sandbox) ran the non-GUI tests: **72 passed, 0 failed**, on Pillow 12.3 (project pins 11.x, pyproject now allows <13).
- **Not run:** the Qt GUI tests (`tests/test_gui_smoke.py`), tests needing pytest `monkeypatch`, the app itself. The GUI edits (`slide2_settings_panel.py` group removed, `main_window.py` preflight + fonts path) are **unverified**. First action: `pytest` on Windows and launch the app.
- Old projects containing removed Slide 2 `watermark_*` keys should load (loaders ignore unknown fields) — not tested.

## 6. Known caveats in the repo
- `pytest.ini` kept (could not delete in the sandbox); fold into pyproject later and delete it.
- `tests/__init__.py` was added only for the stand-in runner; harmless, may be removed.
- 4 `__pycache__` dirs were copied in (git-ignored).
- `MainWindow._export_indices` hardcodes `slide2_enabled=True`, ignoring `item.slide2_enabled`.
- `README` says the project is run from the launch directory (`output/`, `saved_projects/` are relative to cwd, via `project_root() = Path.cwd()`).
- Fonts licence check pending: Poppins, Noto Sans, Big Shoulders Display, Glacial Indifference, Serithai.

## 7. Backlog
### 7.1 Performance (next) — measure first
1. Add `scripts/benchmark.py` timing slide 1 / slide 2 / montage / full export on a real photo; record baseline here.
2. Preview workers (`core/workers.py` `PreviewWorker.run`) build a **new renderer per run**, discarding source/blur/overlay caches. Use one long-lived renderer behind a lock, or a single render thread.
3. Headline fit (`text_engine.build_headline_layout`) loops 118->70 px linearly, reloading the font each size (49 loads). Binary search + per-size font cache. Fonts (FreeType faces) may not be thread-safe: cache per thread.
4. `Slide2Renderer.render` reloads the source and blurs twice (Slide 1 blur then Slide 2 blur); cache the background.
5. `MontageRenderer` reloads/resizes photos on every render; cache by (path, mtime, size, scale).
6. Check how often `main_window` triggers re-renders; add a debounce on sliders and a low-res preview while dragging.
7. PNG save: `compress_level=6` — measure 1-3.
### 7.2 Quality / design
- Per-character drawing ignores kerning (visible on condensed headline).
- CTA arrow is aliased lines; template wants a thin `⟶` glyph.
- `GlacialIndifference` (rounded sans for CTA text) is bundled but never auto-selected.
- Right handle position is shared but default sizes differ from JSON (kept on purpose).
### 7.3 Code health
- Split `gui/main_window.py` (~2,100 lines, ~100 methods) into controllers.
- Duplicate JSON->config code in `settings_store.py` and `project_store.py`; no type validation on load.
- `settings_store` writes are non-atomic (project_store's are atomic).
- Refresh `docs/ARCHITECTURE.md` as things change; stale `TEST_REPORT.md` was not carried over.
### 7.4 Repo
- Choose licence; `git init`; first commit; push to GitHub; confirm CI (`.github/workflows/ci.yml`, Ubuntu, `QT_QPA_PLATFORM=offscreen`) passes.

## 8. Findings reference (original bug report)
Descender clipping (6 px at Poppins 39), missing emoji glyph in all 18 bundled fonts, highlight validator mismatch, EXIF orientation, export partial sets, placeholder exports, per-run renderer/font reload, kerning, inconsistent handle placement (slide1 top40/right40/32px; slide2 56/26/36; gallery 22/22/30), template/code colour differences. Evidence images: `theblackplanet_instagram_app/output/news_behemoth_001_slide1.png` and `_slide2.png`.

## 9. Owner context
Chief editor of a newsroom (The Black Planet), concert photographer; wants best practices, tidy GitHub-ready docs, and to be asked questions when unsure. Portuguese UI strings; English docs.
