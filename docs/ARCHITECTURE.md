# Architecture

**Rendering** (`core/`): `ArtworkRenderer` (Slide 1), `Slide2Renderer`, `MontageRenderer` (Slides 3-10). Each takes a `RenderConfig`
(shared visual settings) and returns an image plus element geometry used by the preview for drag & drop.
Slides 2-10 reuse Slide 1's right-edge handle via `ArtworkRenderer.draw_watermark`.

**Text**: `text_engine.py` tokenises the headline, applies highlight phrases (whole-word, punctuation-insensitive) and wraps/fits it.
Text is drawn per character (`_render_char_sequence`), so kerning pairs are not applied (known limitation).

**Fonts**: `fonts.py` resolves project fonts first, then system fallbacks. One shared `FontResolver` per fonts folder.

**Persistence**: `project_store.py` (`.tbp.json`, schema v8, atomic writes), `settings_store.py` (presets, session), `history.py` (undo/redo).

**Export**: `workers.py` runs in a Qt thread pool; per job it renders all slides, then writes them as one numbered set.

## Known limitations / backlog
- `gui/main_window.py` is ~2,100 lines; split into controllers.
- Per-character text rendering ignores kerning.
- Image/blur caches live per renderer instance; preview workers still create one per run.
- CTA arrow is drawn with aliased lines, not the template's thin glyph.
- Config JSON is not type-validated on load; JSON-to-config code is duplicated in `settings_store.py` and `project_store.py`.
- Fonts to licence-check: Poppins, Noto Sans, Big Shoulders Display, Glacial Indifference, Serithai.
