# TBP Instagram Generator

Desktop app (Python, PySide6, Pillow) that builds 1080x1350 Instagram carousels for The Black Planet:
cover (headline with orange highlights), summary slide with QR code, and up to 8 photo-gallery slides.

## Run (Windows)
Double-click `run_app.bat` (creates `.venv`, installs, starts the app). Output goes to `output/`, projects to `saved_projects/`
(both relative to the folder you launch from; both git-ignored).

## Develop
```bash
pip install -e ".[dev]"
ruff check src tests
pytest            # GUI tests need Qt; on Linux set QT_QPA_PLATFORM=offscreen
```

## Layout
- `src/tbp_generator/core` – rendering, text layout, fonts, project/settings storage, export workers (no UI code).
- `src/tbp_generator/gui` – PySide6 windows and panels.
- `src/tbp_generator/models` – plain data classes.
- `src/tbp_generator/assets` – fonts and Qt stylesheet.
- See `docs/ARCHITECTURE.md`, `CHANGELOG.md`, `docs/patch_notes/` (history up to 0.11.3).

## Licence
[PolyForm Noncommercial 1.0.0](https://polyformproject.org/licenses/noncommercial/1.0.0/): personal, educational and other noncommercial use only.
The full text goes in `LICENSE`. Bundled fonts carry their own licences, which this licence does not cover; verify them before publishing (see `docs/ARCHITECTURE.md`).
