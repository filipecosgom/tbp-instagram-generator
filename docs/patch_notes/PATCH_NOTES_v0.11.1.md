# Patch Notes v0.11.1

## Gallery spacing control
- Added an **Intervalo entre fotos** slider to **Definições Galeria**.
- The interval can be adjusted independently for each generated gallery slide.
- The control supports the mouse wheel and displays the current value in pixels.
- The default interval is now **0 px**, removing the fixed black separator previously visible between two horizontal photos.
- When a larger interval is selected, the exposed area uses a blurred photographic background instead of a flat black bar.
- The interval setting is saved in projects, autosave and undo/redo history.

## Immediate gallery thumbnails
- After **Montagem sugerida**, all Slides 3–10 are rendered automatically in a background batch.
- Their slide-selector thumbnails are populated without requiring the user to click each slide first.
- Thumbnails appear progressively as each montage finishes rendering.
- The currently selected gallery slide updates automatically when its background render completes.

## Compatibility
- Project schema updated to **v6**.
- Older projects remain compatible and use a 0 px gallery interval by default.

## Verification
- 61 core/renderer tests passed.
- 32 GUI tests are included, including new coverage for the spacing control and automatic thumbnail rendering.
- Full application and test compile check passed.
