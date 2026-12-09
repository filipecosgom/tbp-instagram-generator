# Patch Notes v0.10.1

## Slide 2 progressive generation
- Slide 2 preview no longer waits for all Slide 2 fields to be filled.
- As soon as an image is available, Slide 2 can be rendered and previewed.
- Slide 2 now updates progressively as the article URL, summary, and other fields are filled in.

## Placeholder behaviour
- If the Slide 2 **headline** is empty, a temporary placeholder headline is rendered.
- If the **summary** is empty, a temporary placeholder summary is rendered.
- If the **article URL** is empty, a placeholder QR block is rendered instead of failing.

## Validation changes
- Missing or incomplete Slide 2 content is now reported as **warnings**, not blocking errors.
- Slide 2 preview uses permissive validation so it can render immediately after the image is chosen.

## Notes
- Export still warns when Slide 2 content is incomplete, but generation is no longer blocked by empty Slide 2 fields.
