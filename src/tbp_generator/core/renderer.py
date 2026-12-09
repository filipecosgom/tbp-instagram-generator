from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass, replace
from pathlib import Path

from PIL import Image, ImageDraw

from tbp_generator.core.config import DEFAULT_CONFIG, RenderConfig, normalise_render_config
from tbp_generator.core.fonts import FontChoice, FontResolver, ResolvedFont, get_font_resolver
from tbp_generator.core.gradient import create_black_gradient
from tbp_generator.core.image_processing import (
    PreparedImage,
    compose_canvas_image,
    create_blurred_background,
    load_source_image,
    resize_foreground_to_canvas_height,
)
from tbp_generator.core.text_engine import HeadlineLayout, build_headline_layout, measure_text_width, parse_highlight_phrases


@dataclass(frozen=True, slots=True)
class ElementBounds:
    x: int
    y: int
    width: int
    height: int

    @property
    def right(self) -> int:
        return self.x + self.width

    @property
    def bottom(self) -> int:
        return self.y + self.height


@dataclass(frozen=True, slots=True)
class RenderGeometry:
    canvas_width: int
    canvas_height: int
    foreground: ElementBounds
    watermark: ElementBounds
    category: ElementBounds
    divider: ElementBounds
    headline: ElementBounds
    headline_safe_area: ElementBounds
    cta: ElementBounds
    left_watermark: ElementBounds = ElementBounds(0, 0, 0, 0)


@dataclass(frozen=True, slots=True)
class RenderResult:
    image: Image.Image
    warnings: tuple[str, ...]
    headline_layout: HeadlineLayout
    foreground_height: int
    headline_y: int
    cta_top: int
    geometry: RenderGeometry


@dataclass(frozen=True, slots=True)
class _CtaMetrics:
    y: int
    top: int
    bottom: int
    left_width: int
    domain_width: int
    left_height: int
    domain_height: int
    total_width: int


@dataclass(frozen=True, slots=True)
class _OverlayResult:
    image: Image.Image
    warnings: tuple[str, ...]
    headline_layout: HeadlineLayout
    headline_y: int
    cta_top: int
    watermark: ElementBounds
    left_watermark: ElementBounds
    category: ElementBounds
    divider: ElementBounds
    headline: ElementBounds
    headline_safe_area: ElementBounds
    cta: ElementBounds


class ArtworkRenderer:
    """Render final artwork with caches suited to interactive preview editing."""

    _CACHE_LIMIT = 16
    _OVERLAY_CACHE_LIMIT = 32
    _SOURCE_CACHE_LIMIT = 4  # full-resolution decodes (~70 MB each for 24 MP); renderer lives all session

    def __init__(self, fonts_dir: Path, config: RenderConfig = DEFAULT_CONFIG) -> None:
        self.config = config
        self.fonts = get_font_resolver(fonts_dir)
        self._source_cache: OrderedDict[tuple[str, int, int], Image.Image] = OrderedDict()
        self._background_cache: OrderedDict[tuple[object, ...], Image.Image] = OrderedDict()
        self._foreground_cache: OrderedDict[tuple[object, ...], Image.Image] = OrderedDict()
        self._overlay_cache: OrderedDict[tuple[object, ...], _OverlayResult] = OrderedDict()
        self._probe = Image.new("RGBA", (4, 4), (0, 0, 0, 0))
        self._probe_draw = ImageDraw.Draw(self._probe)

    def available_font_options(self) -> list[tuple[str, str]]:
        return [(choice.key, choice.display_name) for choice in self.fonts.available_fonts()]

    def _resolve_font_for_config(self, role: str, cfg: RenderConfig) -> ResolvedFont:
        preferred = {
            "headline": cfg.headline_font_name,
            "watermark": cfg.watermark_font_name,
            "category": cfg.category_font_name,
            "cta_left": cfg.cta_left_font_name,
            "cta_domain": cfg.cta_domain_font_name,
            "sans": cfg.cta_left_font_name,
        }.get(role, "Auto")
        base_role = "sans" if role in {"cta_left", "cta_domain", "sans"} else role
        return self.fonts.resolve(base_role, preferred)

    def font_warnings(self, config: RenderConfig | None = None) -> list[str]:
        cfg = normalise_render_config(config or self.config)
        warnings: list[str] = []
        unique: set[tuple[Path, str]] = set()
        roles = ("headline", "watermark", "category", "cta_left", "cta_domain")
        for role in roles:
            resolved = self._resolve_font_for_config(role, cfg)
            key = (resolved.path, role)
            if key in unique:
                continue
            unique.add(key)
            if resolved.warning:
                warnings.append(resolved.warning)
        return warnings

    def clear_image_cache(self) -> None:
        self._source_cache.clear()
        self._background_cache.clear()
        self._foreground_cache.clear()

    def clear_overlay_cache(self) -> None:
        self._overlay_cache.clear()

    def _font(self, resolved: ResolvedFont, size: int):
        return self.fonts.load(resolved, size)

    @staticmethod
    def _remember(cache: OrderedDict, key: tuple[object, ...], value, limit: int = _CACHE_LIMIT):
        cache[key] = value
        cache.move_to_end(key)
        while len(cache) > limit:
            cache.popitem(last=False)
        return value

    def _source_identity(self, image_path: Path) -> tuple[str, int, int]:
        stat = image_path.stat()
        return str(image_path.resolve()), stat.st_mtime_ns, stat.st_size

    def _load_cached_source(self, image_path: Path) -> tuple[tuple[str, int, int], Image.Image]:
        identity = self._source_identity(image_path)
        cached = self._source_cache.get(identity)
        if cached is not None:
            self._source_cache.move_to_end(identity)
            return identity, cached

        canonical = identity[0]
        for key in tuple(self._source_cache):
            if key[0] == canonical and key != identity:
                self._source_cache.pop(key, None)
        source = load_source_image(image_path)
        return identity, self._remember(self._source_cache, identity, source, self._SOURCE_CACHE_LIMIT)

    def _prepare_image(self, image_path: Path, cfg: RenderConfig) -> PreparedImage:
        identity, source = self._load_cached_source(image_path)
        background_key = (
            *identity,
            cfg.canvas_width,
            cfg.canvas_height,
            cfg.blur_radius,
            cfg.blurred_background_darken_alpha,
        )
        background = self._background_cache.get(background_key)
        if background is None:
            background = create_blurred_background(
                source,
                cfg.canvas_size,
                cfg.blur_radius,
                cfg.blurred_background_darken_alpha,
            )
            self._remember(self._background_cache, background_key, background)
        else:
            self._background_cache.move_to_end(background_key)

        foreground_key = (*identity, cfg.canvas_height, cfg.image_scale_percent)
        foreground = self._foreground_cache.get(foreground_key)
        if foreground is None:
            foreground = resize_foreground_to_canvas_height(
                source,
                cfg.canvas_height,
                cfg.image_scale_percent,
            )
            self._remember(self._foreground_cache, foreground_key, foreground)
        else:
            self._foreground_cache.move_to_end(foreground_key)

        return compose_canvas_image(
            background,
            foreground,
            cfg.canvas_size,
            cfg.image_offset_x,
            cfg.image_offset_y,
        )

    @staticmethod
    def _freeze_cache_value(value):
        if isinstance(value, list):
            return tuple(ArtworkRenderer._freeze_cache_value(item) for item in value)
        if isinstance(value, tuple):
            return tuple(ArtworkRenderer._freeze_cache_value(item) for item in value)
        if isinstance(value, dict):
            return tuple(sorted((key, ArtworkRenderer._freeze_cache_value(item)) for key, item in value.items()))
        return value

    @staticmethod
    def _overlay_config_key(cfg: RenderConfig) -> tuple[object, ...]:
        cache_cfg = replace(
            cfg,
            image_scale_percent=100,
            image_offset_x=0,
            image_offset_y=0,
            blur_radius=0,
            blurred_background_darken_alpha=0,
        )
        return tuple(
            ArtworkRenderer._freeze_cache_value(getattr(cache_cfg, field))
            for field in RenderConfig.__dataclass_fields__
        )

    def _get_overlay(
        self,
        headline: str,
        highlights_raw: str,
        category: str,
        cfg: RenderConfig,
    ) -> _OverlayResult:
        key = (
            headline.upper(),
            highlights_raw,
            (category or "NEWS").upper(),
            self._overlay_config_key(cfg),
        )
        cached = self._overlay_cache.get(key)
        if cached is not None:
            self._overlay_cache.move_to_end(key)
            return cached
        overlay = self._render_overlay(headline, highlights_raw, category, cfg)
        return self._remember(self._overlay_cache, key, overlay, self._OVERLAY_CACHE_LIMIT)

    def render(
        self,
        image_path: Path,
        headline: str,
        highlights_raw: str,
        category: str = "NEWS",
        config: RenderConfig | None = None,
    ) -> RenderResult:
        cfg = normalise_render_config(config or self.config)
        prepared = self._prepare_image(image_path, cfg)
        overlay = self._get_overlay(headline, highlights_raw, category, cfg)
        canvas = Image.alpha_composite(prepared.image.convert("RGBA"), overlay.image)

        geometry = RenderGeometry(
            canvas_width=cfg.canvas_width,
            canvas_height=cfg.canvas_height,
            foreground=ElementBounds(
                prepared.foreground_x,
                prepared.foreground_y,
                prepared.foreground_width,
                prepared.foreground_height,
            ),
            watermark=overlay.watermark,
            left_watermark=overlay.left_watermark,
            category=overlay.category,
            divider=overlay.divider,
            headline=overlay.headline,
            headline_safe_area=overlay.headline_safe_area,
            cta=overlay.cta,
        )
        return RenderResult(
            image=canvas.convert("RGB"),
            warnings=overlay.warnings,
            headline_layout=overlay.headline_layout,
            foreground_height=prepared.foreground_height,
            headline_y=overlay.headline_y,
            cta_top=overlay.cta_top,
            geometry=geometry,
        )

    def _render_overlay(
        self,
        headline: str,
        highlights_raw: str,
        category: str,
        cfg: RenderConfig,
    ) -> _OverlayResult:
        warnings = list(dict.fromkeys(self.font_warnings(cfg)))
        overlay = create_black_gradient(cfg.canvas_width, cfg.canvas_height, cfg.gradient_stops)
        draw = ImageDraw.Draw(overlay)

        watermark_bounds = self.draw_watermark(overlay, cfg)
        left_watermark_bounds = self._draw_left_watermark(overlay, cfg)
        category_bounds = self._draw_category(overlay, (category or "NEWS").upper(), cfg)
        divider_bounds = self._draw_divider(draw, cfg)

        cta_metrics = self._measure_cta(cfg)
        available_height = max(1, cta_metrics.top - cfg.headline_to_cta_gap - cfg.headline_top)
        highlights = parse_highlight_phrases(highlights_raw)
        layout = build_headline_layout(
            draw=draw,
            headline=headline.upper(),
            highlight_phrases=highlights,
            font_loader=lambda size: self._font(self._resolve_font_for_config("headline", cfg), size),
            max_width=cfg.headline_max_width,
            preferred_height=available_height,
            max_height=available_height,
            max_font_size=max(cfg.headline_max_font_size, cfg.headline_min_font_size),
            min_font_size=min(cfg.headline_min_font_size, cfg.headline_max_font_size),
            line_spacing_ratio=cfg.headline_line_spacing_ratio,
            tracking=cfg.headline_tracking,
            scale_x_percent=cfg.headline_scale_x_percent,
            scale_y_percent=cfg.headline_scale_y_percent,
        )

        headline_y = cta_metrics.top - cfg.headline_to_cta_gap - layout.height
        if headline_y < cfg.headline_top:
            headline_y = cfg.headline_top
        headline_y += cfg.headline_vertical_offset

        if layout.overflow:
            warnings.append(
                "A headline não cabe integralmente entre o limite superior e o CTA com o tamanho mínimo configurado. "
                "A exportação é permitida, mas o layout deve ser revisto."
            )
        if layout.font_size <= cfg.headline_min_font_size and layout.overflow:
            warnings.append(f"Foi atingido o tamanho mínimo de {cfg.headline_min_font_size} px para a headline.")

        headline_bounds = self._draw_headline(overlay, layout, headline_y, cfg)
        cta_bounds = self._draw_cta(overlay, cta_metrics, cfg)

        actual_gap = cta_bounds.y - (headline_y + layout.height)
        if actual_gap < 20:
            warnings.append(
                f"A distância entre a headline e o CTA ficou em {actual_gap} px; recomenda-se um mínimo de 20 px."
            )
        if cfg.headline_left + cfg.headline_right >= cfg.canvas_width:
            warnings.append("As margens laterais da headline deixam uma largura útil inválida.")

        safe_bottom = max(cfg.headline_top, cta_bounds.y - cfg.headline_to_cta_gap)
        safe_area = ElementBounds(
            cfg.headline_left,
            cfg.headline_top,
            cfg.headline_max_width,
            max(0, safe_bottom - cfg.headline_top),
        )
        return _OverlayResult(
            image=overlay,
            warnings=tuple(dict.fromkeys(warnings)),
            headline_layout=layout,
            headline_y=headline_y,
            cta_top=cta_bounds.y,
            watermark=watermark_bounds,
            left_watermark=left_watermark_bounds,
            category=category_bounds,
            divider=divider_bounds,
            headline=headline_bounds,
            headline_safe_area=safe_area,
            cta=cta_bounds,
        )

    def _char_sequence_from_tokens(self, line: tuple, white: tuple[int, int, int], orange: tuple[int, int, int]) -> list[tuple[str, tuple[int, int, int]]]:
        chars: list[tuple[str, tuple[int, int, int]]] = []
        for index, token in enumerate(line):
            segment = ("" if index == 0 else " ") + token.text
            color = orange if token.highlighted else white
            chars.extend((ch, color) for ch in segment)
        return chars

    def _text_char_sequence(self, text: str, color: tuple[int, int, int]) -> list[tuple[str, tuple[int, int, int]]]:
        return [(ch, color) for ch in text]

    def _render_char_sequence(
        self,
        chars: list[tuple[str, tuple[int, int, int]]],
        font,
        tracking: int = 0,
        scale_x_percent: int = 100,
        scale_y_percent: int = 100,
    ) -> tuple[Image.Image, int, int]:
        bbox = self._probe_draw.textbbox((0, 0), "HGY", font=font)
        base_height = max(1, bbox[3] - bbox[1])
        ascent_shift = -bbox[1]
        char_widths = [float(self._probe_draw.textlength(ch, font=font)) for ch, _ in chars]
        raw_width = 0.0
        if chars:
            raw_width = sum(char_widths)
            raw_width += tracking * max(0, len(chars) - 1)
        base_width = max(1, int(round(raw_width)))
        # Extra bottom room so descenders (g, p, y) are not clipped.
        descent = font.getmetrics()[1]
        img = Image.new("RGBA", (base_width + 8, base_height + 8 + descent), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        x = 4.0
        y = 4 + ascent_shift
        for (ch, color), ch_w in zip(chars, char_widths):
            draw.text((x, y), ch, font=font, fill=(*color, 255))
            x += ch_w + tracking
        target_width = max(1, round(base_width * max(1, scale_x_percent) / 100.0))
        target_height = max(1, round(base_height * max(1, scale_y_percent) / 100.0))
        if target_width != base_width or target_height != base_height:
            img = img.resize((target_width + 8, target_height + 8 + round(descent * max(1, scale_y_percent) / 100.0)), Image.Resampling.BICUBIC)
        return img, target_width, target_height

    def draw_watermark(self, canvas: Image.Image, cfg: RenderConfig) -> ElementBounds:
        resolved = self._resolve_font_for_config("watermark", cfg)
        font = self._font(resolved, cfg.watermark_font_size)
        text = "@THEBLACKPLANET_ZINE"
        strip, width, height = self._render_char_sequence(
            self._text_char_sequence(text, cfg.white),
            font,
            tracking=cfg.watermark_tracking,
        )
        rotated = strip.rotate(-90, expand=True, resample=Image.Resampling.BICUBIC)
        x = cfg.canvas_width - cfg.watermark_right - rotated.width + cfg.watermark_offset_x
        y = cfg.watermark_top + cfg.watermark_offset_y
        canvas.paste(rotated, (x, y), rotated)
        return ElementBounds(x, y, rotated.width, rotated.height)

    def _draw_left_watermark(self, canvas: Image.Image, cfg: RenderConfig) -> ElementBounds:
        if not cfg.left_watermark_enabled:
            return ElementBounds(0, 0, 0, 0)
        resolved = self.fonts.resolve("watermark", cfg.left_watermark_font_name)
        font = self._font(resolved, cfg.left_watermark_font_size)
        text = (cfg.left_watermark_text or "PHOTOGRAPHER").strip()
        strip, _width, _height = self._render_char_sequence(
            self._text_char_sequence(text, cfg.white),
            font,
            tracking=0,
        )
        rotated = strip.rotate(90, expand=True, resample=Image.Resampling.BICUBIC)
        x = cfg.left_watermark_left + cfg.left_watermark_offset_x
        y = cfg.left_watermark_top + cfg.left_watermark_offset_y
        canvas.paste(rotated, (x, y), rotated)
        return ElementBounds(x, y, rotated.width, rotated.height)

    def _draw_category(self, canvas: Image.Image, category: str, cfg: RenderConfig) -> ElementBounds:
        resolved = self._resolve_font_for_config("category", cfg)
        font = self._font(resolved, cfg.category_font_size)
        glyphs, width, height = self._render_char_sequence(
            self._text_char_sequence(category, cfg.white),
            font,
            tracking=cfg.category_tracking,
        )
        x = round((cfg.canvas_width - width) / 2) + cfg.category_offset_x
        y = round(cfg.category_center_y - height / 2) + cfg.category_offset_y
        canvas.paste(glyphs, (x - 4, y - 4), glyphs)
        return ElementBounds(x, y, width, height)

    def _draw_divider(self, draw: ImageDraw.ImageDraw, cfg: RenderConfig) -> ElementBounds:
        left = (cfg.canvas_width - cfg.divider_width) // 2 + cfg.divider_offset_x
        divider_y = cfg.divider_y + cfg.divider_offset_y
        draw.rectangle(
            (left, divider_y, left + cfg.divider_width, divider_y + cfg.divider_thickness - 1),
            fill=cfg.light_gray,
        )
        return ElementBounds(left, divider_y, cfg.divider_width, cfg.divider_thickness)

    def _draw_headline(
        self,
        canvas: Image.Image,
        layout: HeadlineLayout,
        start_y: int,
        cfg: RenderConfig,
    ) -> ElementBounds:
        resolved = self._resolve_font_for_config("headline", cfg)
        font = self._font(resolved, layout.font_size)
        y = start_y
        for line in layout.lines:
            if not line:
                y += layout.line_height + layout.line_spacing
                continue
            chars = self._char_sequence_from_tokens(line, cfg.white, cfg.highlight_orange)
            line_img, width, height = self._render_char_sequence(
                chars,
                font,
                tracking=cfg.headline_tracking,
                scale_x_percent=cfg.headline_scale_x_percent,
                scale_y_percent=cfg.headline_scale_y_percent,
            )
            x = round((cfg.canvas_width - width) / 2) + cfg.headline_offset_x
            canvas.paste(line_img, (x - 4, y - 4), line_img)
            y += layout.line_height + layout.line_spacing
        return ElementBounds(round((cfg.canvas_width - layout.width) / 2) + cfg.headline_offset_x, start_y, layout.width, layout.height)

    def _measure_cta(self, draw_or_cfg, cfg: RenderConfig | None = None) -> _CtaMetrics:
        if cfg is None:
            cfg = draw_or_cfg
        left_font = self._font(self._resolve_font_for_config("cta_left", cfg), cfg.cta_font_size)
        domain_font = self._font(self._resolve_font_for_config("cta_domain", cfg), cfg.cta_font_size)
        left_width = measure_text_width(self._probe_draw, cfg.cta_left_text, left_font, cfg.cta_left_tracking, 100)
        domain_width = measure_text_width(self._probe_draw, cfg.cta_domain, domain_font, cfg.cta_domain_tracking, 100)
        left_bbox = self._probe_draw.textbbox((0, 0), "Hg", font=left_font)
        domain_bbox = self._probe_draw.textbbox((0, 0), "Hg", font=domain_font)
        left_height = left_bbox[3] - left_bbox[1]
        domain_height = domain_bbox[3] - domain_bbox[1]
        text_height = max(left_height, domain_height)
        total = left_width + cfg.cta_gap + cfg.cta_arrow_width + cfg.cta_gap + domain_width
        y = cfg.canvas_height - cfg.cta_bottom_margin - text_height
        return _CtaMetrics(
            y=y,
            top=y,
            bottom=y + text_height,
            left_width=left_width,
            domain_width=domain_width,
            left_height=left_height,
            domain_height=domain_height,
            total_width=total,
        )

    def _draw_cta(self, canvas_or_draw, metrics: _CtaMetrics, cfg: RenderConfig) -> ElementBounds:
        canvas = getattr(canvas_or_draw, "_image", canvas_or_draw)
        left_font = self._font(self._resolve_font_for_config("cta_left", cfg), cfg.cta_font_size)
        domain_font = self._font(self._resolve_font_for_config("cta_domain", cfg), cfg.cta_font_size)
        start_x = round((cfg.canvas_width - metrics.total_width) / 2) + cfg.cta_offset_x
        x = start_x
        top = metrics.top + cfg.cta_offset_y
        bottom = metrics.bottom + cfg.cta_offset_y

        left_img, _, left_h = self._render_char_sequence(
            self._text_char_sequence(cfg.cta_left_text, cfg.light_gray),
            left_font,
            tracking=cfg.cta_left_tracking,
        )
        left_y = top + max(0, (bottom - top - left_h) // 2)
        canvas.paste(left_img, (x - 4, left_y - 4), left_img)
        x += metrics.left_width + cfg.cta_gap

        draw = ImageDraw.Draw(canvas)
        centre_y = (top + bottom) // 2
        arrow_start_x = x
        arrow_end_x = x + cfg.cta_arrow_width
        head = max(3, min(cfg.cta_arrow_head_size, cfg.cta_arrow_width // 2))
        draw.line((arrow_start_x, centre_y, arrow_end_x, centre_y), fill=cfg.light_gray, width=max(1, cfg.cta_arrow_thickness))
        draw.line((arrow_end_x - head, centre_y - head, arrow_end_x, centre_y), fill=cfg.light_gray, width=max(1, cfg.cta_arrow_thickness))
        draw.line((arrow_end_x - head, centre_y + head, arrow_end_x, centre_y), fill=cfg.light_gray, width=max(1, cfg.cta_arrow_thickness))
        x += cfg.cta_arrow_width + cfg.cta_gap

        domain_img, _, domain_h = self._render_char_sequence(
            self._text_char_sequence(cfg.cta_domain, cfg.white),
            domain_font,
            tracking=cfg.cta_domain_tracking,
        )
        domain_y = top + max(0, (bottom - top - domain_h) // 2)
        canvas.paste(domain_img, (x - 4, domain_y - 4), domain_img)
        return ElementBounds(start_x, top, metrics.total_width, max(1, bottom - top))
