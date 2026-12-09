# CLAUDE.md

Read `docs/HANDOFF.md` first (state, decisions, backlog). This file holds only the working rules.

## Project
Python 3.11+ / PySide6 / Pillow desktop app generating 1080x1350 Instagram carousels for The Black Planet.
Package: `src/tbp_generator/` (`core/` rendering+storage, `gui/` Qt, `models/`, `assets/`). UI strings are Portuguese; code, docs and commits are English.

## Commands (Windows, from the repo root)
```
py -3 -m venv .venv && .venv\Scripts\activate
pip install -e ".[dev]"
ruff check src tests
pytest                      # GUI tests need Qt; headless: set QT_QPA_PLATFORM=offscreen
python -m tbp_generator.main
```

## Rules
- Keep `core/` free of Qt imports (only `core/workers.py` may use Qt).
- Fix root causes in shared code; add a regression test for every bug fix.
- Never change slide visuals without the owner's OK: the current look is the approved one (the JSON in `docs/design/` is only a rough description).
- Right-edge `@THEBLACKPLANET_ZINE` handle is ONE shared setting (Slide 1 "Watermark") for all slides.
- Export must be blocked while placeholder text would render (see `validate_export_placeholders`).
- Renderers are not thread-safe; preview workers run in a Qt thread pool. Do not share a renderer instance across threads without a lock.
- Do not delete user files (`output/`, `saved_projects/`, old zips). Update `CHANGELOG.md` and bump `__version__` for user-visible changes.
