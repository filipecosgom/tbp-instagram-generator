from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance

from tbp_generator.core.config import RenderConfig
from tbp_generator.core.fonts import FontResolver, get_font_resolver
from tbp_generator.core.image_processing import create_blurred_background, load_source_image
from tbp_generator.core.renderer import ArtworkRenderer, ElementBounds
from tbp_generator.models.montage_slide import MontageSlide


@dataclass(frozen=True, slots=True)
class MontageGeometry:
    canvas_width: int
    canvas_height: int
    image_bounds: tuple[ElementBounds, ...]
    right_watermark: ElementBounds
    left_watermark: ElementBounds


@dataclass(frozen=True, slots=True)
class MontageRenderResult:
    image: Image.Image
    warnings: tuple[str, ...]
    geometry: MontageGeometry


class MontageRenderer:
    """Render Slides 3-10 with per-image scale/position and gallery frame controls."""

    def __init__(self, fonts_dir: Path) -> None:
        self.fonts = get_font_resolver(fonts_dir)
        self._handle = ArtworkRenderer(fonts_dir)  # shared right-edge handle

    def render(self, slide: MontageSlide, author_credit: str, visual_config: RenderConfig) -> MontageRenderResult:
        if not slide.image_paths:
            raise ValueError("O slide de galeria não contém fotografias.")
        slide.ensure_image_controls()
        sources = [load_source_image(path) for path in slide.image_paths]
        size = visual_config.canvas_size
        warnings: list[str] = []

        if slide.layout == "double_landscape" and len(sources) >= 2:
            canvas, bounds = self._double_landscape(slide, sources[0], sources[1], size)
        elif slide.layout == "double_portrait" and len(sources) >= 2:
            canvas, bounds = self._double_portrait(slide, sources[0], sources[1], size)
        else:
            orientation = "landscape" if sources[0].width >= sources[0].height else "portrait"
            canvas, bound = self._single(slide, sources[0], size, orientation)
            bounds = (bound,)

        canvas = canvas.convert("RGBA")
        right_bounds = self._handle.draw_watermark(canvas, visual_config)
        left_text = (slide.left_watermark_text or author_credit or visual_config.left_watermark_text or "PHOTOGRAPHER").strip()
        left_bounds = ElementBounds(0, 0, 0, 0)
        if slide.left_watermark_enabled and visual_config.left_watermark_enabled:
            left_bounds = self._draw_vertical_watermark(
                canvas,
                left_text,
                side="left",
                font_name=visual_config.left_watermark_font_name,
                font_size=visual_config.left_watermark_font_size,
                margin=visual_config.left_watermark_left,
                top=visual_config.left_watermark_top,
                offset_x=visual_config.left_watermark_offset_x,
                offset_y=visual_config.left_watermark_offset_y,
            )

        return MontageRenderResult(
            canvas.convert("RGB"),
            tuple(warnings),
            MontageGeometry(size[0], size[1], bounds, right_bounds, left_bounds),
        )

    def _single(self, slide: MontageSlide, source: Image.Image, size: tuple[int, int], orientation: str):
        background = create_blurred_background(source, size, 48, 35)
        background = ImageEnhance.Brightness(background).enhance(0.82)
        scale, dx, dy = slide.image_controls(0)
        if orientation == "landscape":
            region = (0, 0, size[0], size[1])
            fitted, x, y = self._cover_region(source, region, scale, dx, dy)
        else:
            region = (12, 12, size[0] - 12, size[1] - 12)
            fitted, x, y = self._fit_region(source, region, scale, dx, dy)
        canvas = background.copy()
        visible = self._paste_clipped(canvas, fitted, x, y, region)
        self._draw_border(canvas, visible, slide.image_border_px)
        return canvas, ElementBounds(x, y, fitted.width, fitted.height)

    def _double_landscape(self, slide: MontageSlide, first: Image.Image, second: Image.Image, size: tuple[int, int]):
        width, height = size
        gap = max(0, min(240, int(slide.image_gap)))
        first_h = max(1, (height - gap) // 2)
        second_h = max(1, height - gap - first_h)
        regions = ((0, 0, width, first_h), (0, first_h + gap, width, height))
        canvas = create_blurred_background(first, size, 48, 42)
        canvas = ImageEnhance.Brightness(canvas).enhance(0.78)
        bounds: list[ElementBounds] = []
        for index, (source, region) in enumerate(zip((first, second), regions)):
            scale, dx, dy = slide.image_controls(index)
            fitted, x, y = self._cover_region(source, region, scale, dx, dy)
            visible = self._paste_clipped(canvas, fitted, x, y, region)
            self._draw_border(canvas, visible, slide.image_border_px)
            bounds.append(visible)
        return canvas, tuple(bounds)

    def _double_portrait(self, slide: MontageSlide, first: Image.Image, second: Image.Image, size: tuple[int, int]):
        width, height = size
        background = create_blurred_background(first, size, 55, 55)
        background = ImageEnhance.Brightness(background).enhance(1.08)
        overlay = Image.new("RGBA", size, (235, 229, 226, 78))
        canvas = Image.alpha_composite(background.convert("RGBA"), overlay).convert("RGB")
        gap = max(0, min(240, int(slide.image_gap)))
        half_gap = gap // 2
        boxes = (
            (58, 46, max(260, 625 - half_gap), max(500, 900 - half_gap)),
            (min(760, 500 + half_gap), min(900, 565 + half_gap), 1015, 1270),
        )
        bounds: list[ElementBounds] = []
        for index, (source, box) in enumerate(zip((first, second), boxes)):
            scale, dx, dy = slide.image_controls(index)
            fitted, x, y = self._fit_region(source, box, scale, dx, dy)
            visible = self._paste_clipped(canvas, fitted, x, y, box)
            self._draw_border(canvas, visible, slide.image_border_px)
            bounds.append(visible)
        return canvas, tuple(bounds)

    def _cover_region(self, source: Image.Image, region: tuple[int, int, int, int], scale_percent: int, dx: int, dy: int):
        left, top, right, bottom = region
        region_w, region_h = right - left, bottom - top
        base_scale = max(region_w / source.width, region_h / source.height)
        scale = base_scale * max(0.25, scale_percent / 100.0)
        width, height = max(1, round(source.width * scale)), max(1, round(source.height * scale))
        fitted = source.resize((width, height), Image.Resampling.LANCZOS)
        x = left + (region_w - width) // 2 + dx
        y = top + (region_h - height) // 2 + dy
        return fitted, x, y

    def _fit_region(self, source: Image.Image, region: tuple[int, int, int, int], scale_percent: int, dx: int, dy: int):
        left, top, right, bottom = region
        region_w, region_h = right - left, bottom - top
        base_scale = min(region_w / source.width, region_h / source.height)
        scale = base_scale * max(0.25, scale_percent / 100.0)
        width, height = max(1, round(source.width * scale)), max(1, round(source.height * scale))
        fitted = source.resize((width, height), Image.Resampling.LANCZOS)
        x = left + (region_w - width) // 2 + dx
        y = top + (region_h - height) // 2 + dy
        return fitted, x, y

    @staticmethod
    def _paste_clipped(canvas: Image.Image, image: Image.Image, x: int, y: int, region: tuple[int, int, int, int]) -> ElementBounds:
        left, top, right, bottom = region
        paste_left, paste_top = max(left, x), max(top, y)
        paste_right, paste_bottom = min(right, x + image.width), min(bottom, y + image.height)
        if paste_right <= paste_left or paste_bottom <= paste_top:
            return ElementBounds(left, top, max(0, right - left), max(0, bottom - top))
        crop = image.crop((paste_left - x, paste_top - y, paste_right - x, paste_bottom - y))
        canvas.paste(crop, (paste_left, paste_top))
        return ElementBounds(paste_left, paste_top, paste_right - paste_left, paste_bottom - paste_top)

    @staticmethod
    def _draw_border(canvas: Image.Image, bounds: ElementBounds, border_px: int) -> None:
        border_px = max(0, min(40, int(border_px)))
        if border_px <= 0 or bounds.width <= 1 or bounds.height <= 1:
            return
        draw = ImageDraw.Draw(canvas)
        half = border_px // 2
        draw.rectangle(
            (bounds.x + half, bounds.y + half, bounds.right - half - 1, bounds.bottom - half - 1),
            outline=(255, 255, 255),
            width=border_px,
        )

    def _draw_vertical_watermark(
        self,
        canvas: Image.Image,
        text: str,
        *,
        side: str,
        font_name: str,
        font_size: int,
        margin: int,
        top: int,
        offset_x: int,
        offset_y: int,
    ) -> ElementBounds:
        resolved = self.fonts.resolve("watermark", font_name)
        font = self.fonts.load(resolved, font_size)
        probe = Image.new("RGBA", (4, 4), (0, 0, 0, 0))
        bbox = ImageDraw.Draw(probe).textbbox((0, 0), text, font=font)
        width, height = bbox[2] - bbox[0], bbox[3] - bbox[1]
        text_img = Image.new("RGBA", (width + 14, height + 14), (0, 0, 0, 0))
        ImageDraw.Draw(text_img).text((7 - bbox[0], 7 - bbox[1]), text, font=font, fill=(255, 255, 255, 240))
        rotated = text_img.rotate(90 if side == "left" else -90, expand=True, resample=Image.Resampling.BICUBIC)
        x = margin if side == "left" else canvas.width - margin - rotated.width
        x += offset_x
        y = top + offset_y
        canvas.paste(rotated, (x, y), rotated)
        return ElementBounds(x, y, rotated.width, rotated.height)
