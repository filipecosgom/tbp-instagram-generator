# Patch Notes v0.11.2

## Gallery image controls
- Clicking a photograph in Slides 3–10 now selects that photograph instead of immediately opening replacement.
- The Gallery Settings panel now shows per-photo controls for:
  - scale;
  - X offset;
  - Y offset;
  - replacement.
- Gallery photographs can also be dragged directly in the preview; X/Y values update automatically.
- Per-photo transforms are saved in projects, autosave and undo/redo history.

## Thumbnail image picker
- Replacing a gallery photograph now uses a thumbnail grid instead of a filename-only dropdown.
- Filenames remain available below the thumbnails and full paths remain available as tooltips.

## Landscape montage defaults
- Two horizontal photographs now each occupy exactly half of the slide by default.
- Each photograph fills 100% of the slide width.
- A controlled crop is applied inside each half-slide frame where required, without distorting aspect ratio.
- The configurable gap remains available between photographs.

## Slide 2 settings UI
- Slide 2 setting groups now adapt their height to their content.
- Every Slide 2 settings group can be collapsed or expanded from its title.
- This applies to Headline Content, Headline, Summary, both watermarks, Credit, QR and Background.

## Numeric controls
- Every shared numeric slider now has an editable value field.
- Users can click the value, type an exact number and press Enter or leave the field to apply it.
- Mouse-wheel and slider interaction remain supported.

## UI cleanup
- Removed duplicate toolbar actions for Definir como base, Adicionar à Galeria, Montagem sugerida and Remover marcadas.
- These actions now remain in the contextual image-list toolbar only.
- Delete remains available as a shortcut on Remover marcadas.

## Compatibility
- Project schema updated to v7.
- Older projects remain supported and receive default per-image controls automatically.

## Verification
- 64 non-GUI tests passed.
- Application compileall passed.
