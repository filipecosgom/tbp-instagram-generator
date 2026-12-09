# Patch Notes v0.9.0

## New feature — Slide 2 settings panel
A new **"Definições Slide 2"** panel was added to the UI so the second slide can now be controlled directly from the app.

### Controls added
- **Headline do Slide 2**
  - font
  - max/min font size
  - top, left, right margins
  - line spacing
  - max number of lines
- **Resumo / corpo do texto**
  - font
  - max/min font size
  - top, left, right, bottom margins
  - line spacing
  - paragraph spacing
  - justified text on/off
- **Watermark vertical**
  - font
  - font size
  - top and right margins
- **Crédito / autoria**
  - font
  - font size
  - left and bottom margins
- **QR code**
  - size
  - right and bottom margins
  - text-to-QR gap
- **Fundo do Slide 2**
  - blur
  - base darkening
  - dark overlay opacity
  - brightness
  - contrast

### Workflow improvements
- Added **Apply to checked** for Slide 2 settings.
- Added **Reset Slide 2** to restore default Slide 2 values.
- Slide 2 settings are now loaded per item when you switch images.
- Slide 2 settings are included in:
  - preview rendering
  - export rendering
  - project save/load
  - autosave recovery
  - undo/redo history

## Compatibility
- Project schema updated to **v3**.
- Older projects without Slide 2 settings remain supported and load with defaults.

## Tests
- Full suite passing: **59 tests**.
