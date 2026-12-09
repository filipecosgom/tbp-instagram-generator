from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any


@dataclass(frozen=True, slots=True)
class RenderConfig:
    canvas_width: int = 1080
    canvas_height: int = 1350

    # Brand colours
    white: tuple[int, int, int] = (255, 255, 255)
    light_gray: tuple[int, int, int] = (170, 170, 170)
    highlight_orange: tuple[int, int, int] = (255, 106, 0)
    black: tuple[int, int, int] = (0, 0, 0)

    # Background and main-image treatment. A scale of 100 means that the
    # foreground image is resized proportionally to the full canvas height.
    image_scale_percent: int = 100
    image_offset_x: int = 0
    image_offset_y: int = 0
    blur_radius: int = 34
    blurred_background_darken_alpha: int = 55

    # Watermark
    watermark_top: int = 40
    watermark_right: int = 40
    watermark_font_size: int = 32
    watermark_font_name: str = "Auto"
    watermark_tracking: int = 0
    watermark_offset_x: int = 0
    watermark_offset_y: int = 0

    # Optional photographer watermark on the left (bottom-to-top).
    left_watermark_enabled: bool = True
    left_watermark_text: str = ""
    left_watermark_font_name: str = "Auto"
    left_watermark_font_size: int = 26
    left_watermark_left: int = 18
    left_watermark_top: int = 22
    left_watermark_offset_x: int = 0
    left_watermark_offset_y: int = 0

    # Category and divider.
    category_center_y: int = 830
    category_font_size: int = 48
    category_font_name: str = "Auto"
    category_tracking: int = 0
    category_offset_x: int = 0
    category_offset_y: int = 0
    divider_y: int = 884
    divider_width: int = 236
    divider_thickness: int = 3
    divider_offset_x: int = 0
    divider_offset_y: int = 0

    # Headline
    headline_left: int = 120
    headline_right: int = 120
    headline_top: int = 918
    headline_to_cta_gap: int = 24
    headline_vertical_offset: int = 0
    headline_offset_x: int = 0
    headline_max_font_size: int = 118
    headline_min_font_size: int = 70
    headline_line_spacing_ratio: float = 0.04
    headline_font_name: str = "Auto"
    headline_tracking: int = 0
    headline_scale_x_percent: int = 100
    headline_scale_y_percent: int = 100

    # CTA
    cta_bottom_margin: int = 48
    cta_font_size: int = 39
    cta_left_font_name: str = "Auto"
    cta_domain_font_name: str = "Auto"
    cta_left_tracking: int = 0
    cta_domain_tracking: int = 0
    cta_gap: int = 36
    cta_arrow_width: int = 40
    cta_arrow_thickness: int = 3
    cta_arrow_head_size: int = 11
    cta_left_text: str = "Read about it here"
    cta_domain: str = "theblackplanet.org"
    cta_offset_x: int = 0
    cta_offset_y: int = 0

    # Gradient controls expressed as percentages of the full canvas height.
    gradient_transparent_end_pct: int = 55
    gradient_mid_pct: int = 65
    gradient_mid_alpha: int = 153
    gradient_solid_start_pct: int = 85

    @property
    def canvas_size(self) -> tuple[int, int]:
        return self.canvas_width, self.canvas_height

    @property
    def headline_max_width(self) -> int:
        return max(1, self.canvas_width - self.headline_left - self.headline_right)

    @property
    def gradient_stops(self) -> tuple[tuple[float, int], ...]:
        return (
            (0.00, 0),
            (self.gradient_transparent_end_pct / 100.0, 0),
            (self.gradient_mid_pct / 100.0, max(0, min(255, self.gradient_mid_alpha))),
            (self.gradient_solid_start_pct / 100.0, 255),
            (1.00, 255),
        )


@dataclass(frozen=True, slots=True)
class Slide2Config:
    headline_font_name: str = "Auto"
    headline_max_font_size: int = 42
    headline_min_font_size: int = 32
    headline_top: int = 74
    headline_left: int = 80
    headline_right: int = 80
    headline_line_spacing: int = 8
    headline_max_lines: int = 2
    headline_offset_x: int = 0
    headline_offset_y: int = 0
    divider_visible: bool = True
    divider_offset_x: int = 0
    divider_offset_y: int = 0
    divider_width: int = 900
    divider_thickness: int = 3

    summary_font_name: str = "Auto"
    summary_max_font_size: int = 28
    summary_min_font_size: int = 21
    summary_left: int = 78
    summary_top: int = 234
    summary_right: int = 86
    summary_bottom: int = 88
    summary_line_gap: int = 10
    summary_paragraph_gap: int = 18
    summary_justify: bool = True
    summary_offset_x: int = 0
    summary_offset_y: int = 0

    left_watermark_enabled: bool = True
    left_watermark_text: str = ""
    left_watermark_font_name: str = "Auto"
    left_watermark_font_size: int = 26
    left_watermark_left: int = 18
    left_watermark_top: int = 22
    left_watermark_offset_x: int = 0
    left_watermark_offset_y: int = 0

    credit_font_name: str = "Auto"
    credit_font_size: int = 28
    credit_left: int = 78
    credit_bottom: int = 72
    credit_offset_x: int = 0
    credit_offset_y: int = 0

    qr_size: int = 178
    qr_right: int = 78
    qr_bottom: int = 92
    qr_text_gap: int = 14
    qr_offset_x: int = 0
    qr_offset_y: int = 0

    background_blur_radius: int = 44
    background_darken_alpha: int = 48
    background_overlay_alpha: int = 64
    background_brightness_percent: int = 116
    background_contrast_percent: int = 105
    background_offset_x: int = 0
    background_offset_y: int = 0


DEFAULT_CONFIG = RenderConfig()
DEFAULT_SLIDE2_CONFIG = Slide2Config()


def _normalise_dataclass(config: Any, default_config: Any):
    updates: dict[str, object] = {}
    for field in default_config.__dataclass_fields__:
        value = getattr(config, field)
        default_value = getattr(default_config, field)
        if isinstance(default_value, tuple) and isinstance(value, list):
            updates[field] = tuple(value)
    return replace(config, **updates) if updates else config


def normalise_render_config(config: RenderConfig) -> RenderConfig:
    """Restore tuple-backed values that may have arrived from legacy JSON arrays."""
    return _normalise_dataclass(config, DEFAULT_CONFIG)


def normalise_slide2_config(config: Slide2Config) -> Slide2Config:
    return _normalise_dataclass(config, DEFAULT_SLIDE2_CONFIG)


DEFAULT_CATEGORIES = (
    "NEWS",
    "REPORT",
    "REVIEW",
    "INTERVIEW",
    "PREMIERE",
    "FEATURE",
    "ALERT",
)

SUPPORTED_IMAGE_EXTENSIONS = {
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
    ".bmp",
    ".tif",
    ".tiff",
}

LAYOUT_FIELD_GROUPS: dict[str, tuple[str, ...]] = {
    "Layout completo": tuple(RenderConfig.__dataclass_fields__.keys()),
    "Imagem principal": (
        "image_scale_percent", "image_offset_x", "image_offset_y", "blur_radius", "blurred_background_darken_alpha",
    ),
    "Watermark": (
        "watermark_top", "watermark_right", "watermark_font_size", "watermark_font_name", "watermark_tracking",
        "watermark_offset_x", "watermark_offset_y",
        "left_watermark_enabled", "left_watermark_text", "left_watermark_font_name", "left_watermark_font_size",
        "left_watermark_left", "left_watermark_top", "left_watermark_offset_x", "left_watermark_offset_y",
    ),
    "Categoria e linha": (
        "category_center_y", "category_font_size", "category_font_name", "category_tracking",
        "category_offset_x", "category_offset_y", "divider_y", "divider_width", "divider_thickness",
        "divider_offset_x", "divider_offset_y",
    ),
    "Headline": (
        "headline_left", "headline_right", "headline_top", "headline_to_cta_gap", "headline_vertical_offset",
        "headline_max_font_size", "headline_min_font_size", "headline_line_spacing_ratio", "headline_font_name",
        "headline_tracking", "headline_scale_x_percent", "headline_scale_y_percent", "headline_offset_x",
    ),
    "Call-to-action": (
        "cta_bottom_margin", "cta_font_size", "cta_left_font_name", "cta_domain_font_name",
        "cta_left_tracking", "cta_domain_tracking", "cta_gap", "cta_arrow_width", "cta_arrow_thickness",
        "cta_arrow_head_size", "cta_left_text", "cta_domain", "cta_offset_x", "cta_offset_y",
    ),
    "Gradiente": (
        "gradient_transparent_end_pct", "gradient_mid_pct", "gradient_mid_alpha", "gradient_solid_start_pct",
    ),
    "Tipografia": (
        "watermark_font_name", "watermark_font_size", "watermark_tracking",
        "category_font_name", "category_font_size", "category_tracking",
        "headline_font_name", "headline_max_font_size", "headline_min_font_size", "headline_tracking",
        "headline_scale_x_percent", "headline_scale_y_percent", "headline_line_spacing_ratio",
        "cta_left_font_name", "cta_domain_font_name", "cta_font_size", "cta_left_tracking", "cta_domain_tracking",
    ),
}
