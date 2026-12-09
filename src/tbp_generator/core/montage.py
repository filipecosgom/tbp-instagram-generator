from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from tbp_generator.models.montage_slide import MontageSlide


@dataclass(frozen=True, slots=True)
class MontageSuggestion:
    slides: tuple[MontageSlide, ...]
    unused_paths: tuple[Path, ...]
    warnings: tuple[str, ...]


def image_orientation(path: Path) -> str:
    with Image.open(path) as image:
        width, height = image.size
        if image.getexif().get(0x0112) in (5, 6, 7, 8):  # EXIF: rotated 90/270
            width, height = height, width
    return "landscape" if width >= height else "portrait"


def suggest_montages(paths: list[Path], max_slides: int = 8) -> MontageSuggestion:
    """Pair photographs with the same orientation while preserving input order."""
    pending: dict[str, deque[Path]] = {"landscape": deque(), "portrait": deque()}
    pending_order: list[tuple[str, Path]] = []
    proposed: list[MontageSlide] = []
    warnings: list[str] = []

    for path in paths:
        try:
            orientation = image_orientation(path)
        except Exception as exc:
            warnings.append(f"Não foi possível analisar '{path.name}': {exc}")
            continue
        queue = pending[orientation]
        if queue:
            first = queue.popleft()
            try:
                pending_order.remove((orientation, first))
            except ValueError:
                pass
            proposed.append(MontageSlide([first, path], f"double_{orientation}"))
        else:
            queue.append(path)
            pending_order.append((orientation, path))

    for orientation, path in pending_order:
        proposed.append(MontageSlide([path], f"single_{orientation}"))

    used = proposed[:max_slides]
    unused: list[Path] = []
    for slide in proposed[max_slides:]:
        unused.extend(slide.image_paths)
    if unused:
        warnings.append(
            f"Existem {len(unused)} fotografia(s) que não cabem nos Slides 3-10. "
            "Foram usadas as primeiras que couberam."
        )
    return MontageSuggestion(tuple(used), tuple(unused), tuple(warnings))
