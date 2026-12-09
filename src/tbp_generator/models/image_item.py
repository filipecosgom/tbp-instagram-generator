from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image

from tbp_generator.core.config import DEFAULT_CONFIG, DEFAULT_SLIDE2_CONFIG, RenderConfig, Slide2Config
from tbp_generator.core.renderer import RenderGeometry
from tbp_generator.core.slide2_renderer import Slide2Geometry
from tbp_generator.models.montage_slide import MontageSlide


@dataclass(slots=True)
class ImageItem:
    path: Path
    category: str = "NEWS"
    headline: str = ""
    highlights: str = ""
    checked: bool = True
    status: str = "Pendente"
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    preview: Image.Image | None = None
    preview_geometry: RenderGeometry | None = None
    article_url: str = ""
    summary_text: str = ""
    slide2_enabled: bool = True
    author_credit: str = ""
    slide2_preview: Image.Image | None = None
    slide2_preview_geometry: Slide2Geometry | None = None
    render_config: RenderConfig = field(default_factory=lambda: DEFAULT_CONFIG)
    slide2_config: Slide2Config = field(default_factory=lambda: DEFAULT_SLIDE2_CONFIG)
    asset_role: str = "gallery"
    slide2_use_slide1_headline: bool = True
    slide2_headline: str = ""
    montage_slides: list[MontageSlide] = field(default_factory=list)
    montage_warnings: list[str] = field(default_factory=list)

    @property
    def display_name(self) -> str:
        return self.path.name
