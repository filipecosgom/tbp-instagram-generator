from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image


@dataclass(slots=True)
class MontageSlide:
    """One gallery slide (Slides 3-10) made from one or two photographs."""

    image_paths: list[Path] = field(default_factory=list)
    layout: str = "single_portrait"
    left_watermark_enabled: bool = True
    left_watermark_text: str = ""
    image_gap: int = 0
    image_border_px: int = 0
    image_scale_percent: list[int] = field(default_factory=list)
    image_offset_x: list[int] = field(default_factory=list)
    image_offset_y: list[int] = field(default_factory=list)
    selected_image_index: int = 0
    preview: Image.Image | None = None
    preview_geometry: object | None = None

    @property
    def image_count(self) -> int:
        return len(self.image_paths)

    def ensure_image_controls(self) -> None:
        count = len(self.image_paths)
        while len(self.image_scale_percent) < count:
            self.image_scale_percent.append(100)
        while len(self.image_offset_x) < count:
            self.image_offset_x.append(0)
        while len(self.image_offset_y) < count:
            self.image_offset_y.append(0)
        self.image_scale_percent = self.image_scale_percent[:count]
        self.image_offset_x = self.image_offset_x[:count]
        self.image_offset_y = self.image_offset_y[:count]
        if count:
            self.selected_image_index = max(0, min(self.selected_image_index, count - 1))
        else:
            self.selected_image_index = 0

    def image_controls(self, index: int) -> tuple[int, int, int]:
        self.ensure_image_controls()
        if not (0 <= index < len(self.image_paths)):
            return 100, 0, 0
        return (
            int(self.image_scale_percent[index]),
            int(self.image_offset_x[index]),
            int(self.image_offset_y[index]),
        )

    def set_image_controls(self, index: int, *, scale: int | None = None, x: int | None = None, y: int | None = None) -> None:
        self.ensure_image_controls()
        if not (0 <= index < len(self.image_paths)):
            return
        if scale is not None:
            self.image_scale_percent[index] = max(25, min(300, int(scale)))
        if x is not None:
            self.image_offset_x[index] = max(-2000, min(2000, int(x)))
        if y is not None:
            self.image_offset_y[index] = max(-2000, min(2000, int(y)))
