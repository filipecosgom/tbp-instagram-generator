from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

from tbp_generator.core.config import (
    DEFAULT_CONFIG,
    DEFAULT_SLIDE2_CONFIG,
    RenderConfig,
    Slide2Config,
    normalise_render_config,
    normalise_slide2_config,
)
from tbp_generator.core.fonts import FontResolver, ResolvedFont, get_font_resolver
from tbp_generator.core.image_processing import create_blurred_background, load_source_image, prepare_canvas_image
from tbp_generator.core.qr_code import make_qr_image
from tbp_generator.core.renderer import ArtworkRenderer, ElementBounds
from tbp_generator.core.text_engine import TextToken, apply_highlights, parse_highlight_phrases


@dataclass(frozen=True, slots=True)
class Slide2Geometry:
    canvas_width: int
    canvas_height: int
    background: ElementBounds
    watermark: ElementBounds
    headline: ElementBounds
    divider: ElementBounds
    summary: ElementBounds
    qr: ElementBounds
    credit: ElementBounds
    left_watermark: ElementBounds = ElementBounds(0, 0, 0, 0)


@dataclass(frozen=True, slots=True)
class Slide2RenderResult:
    image: Image.Image
    warnings: tuple[str, ...]
    geometry: Slide2Geometry


@dataclass(frozen=True, slots=True)
class _SummaryLine:
    words: tuple[str, ...]
    y: int
    max_width: int
    last_in_paragraph: bool


class Slide2Renderer:
    """Render the second Instagram slide with headline, summary, QR and watermark."""

    def __init__(self, fonts_dir: Path, config: RenderConfig = DEFAULT_CONFIG) -> None:
        self.config = config
        self.fonts = get_font_resolver(fonts_dir)
        self._handle = ArtworkRenderer(fonts_dir, config)  # draws the shared right-edge handle
        self._probe = Image.new("RGBA", (4, 4), (0, 0, 0, 0))
        self._probe_draw = ImageDraw.Draw(self._probe)

    def _headline_for_render(self, headline: str) -> tuple[str, str | None]:
        cleaned = " ".join(headline.split())
        if cleaned:
            return cleaned.upper(), None
        return "INSERT HEADLINE", "A headline do Slide 2 ainda não foi preenchida."

    def _summary_for_render(self, summary_text: str) -> tuple[str, str | None]:
        cleaned = summary_text.strip()
        if cleaned:
            return summary_text, None
        placeholder = (
            "The article summary will appear here.\n\n"
            "Fill in the Slide 2 summary field and the layout will update automatically."
        )
        return placeholder, "O resumo do Slide 2 ainda não foi preenchido; foi usado um texto placeholder."

    def _resolve_font_for_config(self, role: str, visual_cfg: RenderConfig, slide2_cfg: Slide2Config) -> ResolvedFont:
        preferred = {
            "headline": slide2_cfg.headline_font_name or visual_cfg.headline_font_name,
            "summary": slide2_cfg.summary_font_name or visual_cfg.cta_left_font_name,
            "credit": slide2_cfg.credit_font_name or visual_cfg.cta_domain_font_name,
        }.get(role, "Auto")
        base_role = "sans" if role in {"summary", "credit"} else role
        return self.fonts.resolve(base_role, preferred)

    def _font(self, role: str, visual_cfg: RenderConfig, slide2_cfg: Slide2Config, size: int):
        return self.fonts.load(self._resolve_font_for_config(role, visual_cfg, slide2_cfg), size)

    def _font_warnings(self, visual_cfg: RenderConfig, slide2_cfg: Slide2Config) -> list[str]:
        warnings: list[str] = []
        for role in ("headline", "summary", "credit"):
            resolved = self._resolve_font_for_config(role, visual_cfg, slide2_cfg)
            if resolved.warning and resolved.warning not in warnings:
                warnings.append(resolved.warning)
        return warnings

    def render(
        self,
        image_path: Path,
        headline: str,
        highlights_raw: str,
        summary_text: str,
        article_url: str,
        author_credit: str = "",
        config: RenderConfig | None = None,
        slide2_config: Slide2Config | None = None,
    ) -> Slide2RenderResult:
        visual_cfg = normalise_render_config(config or self.config)
        slide2_cfg = normalise_slide2_config(slide2_config or DEFAULT_SLIDE2_CONFIG)
        source = load_source_image(image_path)

        # Start from the exact image treatment used by Slide 1 (scale and X/Y
        # position included), then apply the Slide 2 blur/overlay treatment.
        slide1_base = prepare_canvas_image(
            source,
            visual_cfg.canvas_size,
            visual_cfg.blur_radius,
            visual_cfg.blurred_background_darken_alpha,
            visual_cfg.image_scale_percent,
            visual_cfg.image_offset_x,
            visual_cfg.image_offset_y,
        ).image
        background = slide1_base.filter(ImageFilter.GaussianBlur(max(0, slide2_cfg.background_blur_radius)))
        if slide2_cfg.background_darken_alpha > 0:
            darkness = max(0.0, min(1.0, 1.0 - slide2_cfg.background_darken_alpha / 255.0))
            background = ImageEnhance.Brightness(background).enhance(darkness)
        if slide2_cfg.background_offset_x or slide2_cfg.background_offset_y:
            fallback = create_blurred_background(source, visual_cfg.canvas_size, slide2_cfg.background_blur_radius, 0)
            shifted = fallback.copy()
            shifted.paste(background, (slide2_cfg.background_offset_x, slide2_cfg.background_offset_y))
            background = shifted
        background = ImageEnhance.Brightness(background).enhance(slide2_cfg.background_brightness_percent / 100.0)
        background = ImageEnhance.Contrast(background).enhance(slide2_cfg.background_contrast_percent / 100.0)
        canvas = background.convert("RGBA")
        overlay = Image.new(
            "RGBA",
            visual_cfg.canvas_size,
            (0, 0, 0, max(0, min(255, slide2_cfg.background_overlay_alpha))),
        )
        canvas = Image.alpha_composite(canvas, overlay)
        draw = ImageDraw.Draw(canvas)
        warnings = self._font_warnings(visual_cfg, slide2_cfg)

        render_headline, headline_warning = self._headline_for_render(headline)
        render_summary, summary_warning = self._summary_for_render(summary_text)
        if headline_warning and headline_warning not in warnings:
            warnings.append(headline_warning)
        if summary_warning and summary_warning not in warnings:
            warnings.append(summary_warning)
        if not article_url.strip():
            warnings.append("O URL do artigo do Slide 2 ainda não foi preenchido; foi usado um QR placeholder.")

        background_bounds = ElementBounds(0, 0, visual_cfg.canvas_width, visual_cfg.canvas_height)
        watermark_bounds = self._draw_watermark(canvas, visual_cfg, slide2_cfg)
        left_watermark_bounds = self._draw_left_watermark(canvas, visual_cfg, slide2_cfg, author_credit)

        watermark_reserved_x = watermark_bounds.x - visual_cfg.watermark_offset_x
        headline_base_left = slide2_cfg.headline_left
        headline_base_right = min(
            visual_cfg.canvas_width - slide2_cfg.headline_right,
            watermark_reserved_x - 24,
        )
        headline_bounds = self._draw_headline(
            canvas,
            draw,
            render_headline,
            highlights_raw,
            visual_cfg,
            slide2_cfg,
            base_left=headline_base_left,
            base_right=headline_base_right,
        )

        divider_width = min(slide2_cfg.divider_width, max(1, headline_base_right - headline_base_left))
        divider_left = headline_base_left + slide2_cfg.divider_offset_x
        divider_right = divider_left + divider_width
        divider_y = slide2_cfg.summary_top - 28 + slide2_cfg.divider_offset_y
        divider_thickness = max(1, slide2_cfg.divider_thickness)
        if slide2_cfg.divider_visible:
            draw.rectangle(
                (divider_left, divider_y, divider_right, divider_y + divider_thickness - 1),
                fill=visual_cfg.light_gray,
            )
            divider_bounds = ElementBounds(divider_left, divider_y, divider_width, divider_thickness)
        else:
            divider_bounds = ElementBounds(divider_left, divider_y, 0, 0)

        summary_left = slide2_cfg.summary_left + slide2_cfg.summary_offset_x
        summary_right = min(
            visual_cfg.canvas_width - slide2_cfg.summary_right,
            watermark_reserved_x - 24,
        ) + slide2_cfg.summary_offset_x
        summary_top = slide2_cfg.summary_top + slide2_cfg.summary_offset_y
        summary_bottom = visual_cfg.canvas_height - slide2_cfg.summary_bottom + slide2_cfg.summary_offset_y
        if author_credit.strip():
            summary_bottom -= max(10, slide2_cfg.credit_font_size + 18)

        qr_size = slide2_cfg.qr_size
        qr_x = visual_cfg.canvas_width - slide2_cfg.qr_right - qr_size + slide2_cfg.qr_offset_x
        qr_y = visual_cfg.canvas_height - slide2_cfg.qr_bottom - qr_size + slide2_cfg.qr_offset_y
        qr_wrap_bounds = (qr_x - 16, qr_y - 10, qr_x + qr_size + 16, qr_y + qr_size + 12)
        qr_img = make_qr_image(article_url, size=qr_size)
        qr_border = Image.new("RGBA", (qr_size + 12, qr_size + 12), (255, 255, 255, 0))
        border_draw = ImageDraw.Draw(qr_border)
        border_draw.rounded_rectangle(
            (0, 0, qr_size + 11, qr_size + 11),
            radius=10,
            outline=(255, 255, 255, 140),
            width=2,
        )
        qr_border.paste(qr_img.convert("RGBA"), (6, 6))
        canvas.paste(qr_border, (qr_x - 6, qr_y - 6), qr_border)
        qr_bounds = ElementBounds(qr_x - 6, qr_y - 6, qr_size + 12, qr_size + 12)

        body_warnings = self._draw_summary(
            draw,
            render_summary,
            left=summary_left,
            top=summary_top,
            full_right=summary_right,
            bottom=summary_bottom,
            qr_bounds=qr_wrap_bounds,
            qr_gap=slide2_cfg.qr_text_gap,
            visual_cfg=visual_cfg,
            slide2_cfg=slide2_cfg,
        )
        warnings.extend([warning for warning in body_warnings if warning not in warnings])
        summary_bounds = ElementBounds(
            summary_left,
            summary_top,
            max(1, summary_right - summary_left),
            max(1, summary_bottom - summary_top),
        )

        credit_bounds = ElementBounds(0, 0, 0, 0)
        if author_credit.strip():
            credit_font = self._font("credit", visual_cfg, slide2_cfg, slide2_cfg.credit_font_size)
            credit_text = f"Photo: {author_credit.strip()}"  # bundled fonts have no emoji glyphs
            credit_x = slide2_cfg.credit_left + slide2_cfg.credit_offset_x
            credit_y = (
                visual_cfg.canvas_height
                - slide2_cfg.credit_bottom
                - slide2_cfg.credit_font_size
                + slide2_cfg.credit_offset_y
            )
            draw.text(
                (credit_x, credit_y),
                credit_text,
                font=credit_font,
                fill=(*visual_cfg.light_gray, 255),
            )
            bbox = draw.textbbox((credit_x, credit_y), credit_text, font=credit_font)
            credit_bounds = ElementBounds(bbox[0], bbox[1], max(1, bbox[2] - bbox[0]), max(1, bbox[3] - bbox[1]))

        geometry = Slide2Geometry(
            canvas_width=visual_cfg.canvas_width,
            canvas_height=visual_cfg.canvas_height,
            background=background_bounds,
            watermark=watermark_bounds,
            left_watermark=left_watermark_bounds,
            headline=headline_bounds,
            divider=divider_bounds,
            summary=summary_bounds,
            qr=qr_bounds,
            credit=credit_bounds,
        )
        return Slide2RenderResult(image=canvas.convert("RGB"), warnings=tuple(warnings), geometry=geometry)

    def _draw_watermark(self, canvas: Image.Image, visual_cfg: RenderConfig, slide2_cfg: Slide2Config) -> ElementBounds:
        return self._handle.draw_watermark(canvas, visual_cfg)

    def _draw_left_watermark(
        self,
        canvas: Image.Image,
        visual_cfg: RenderConfig,
        slide2_cfg: Slide2Config,
        author_credit: str,
    ) -> ElementBounds:
        if not slide2_cfg.left_watermark_enabled:
            return ElementBounds(0, 0, 0, 0)
        text = (slide2_cfg.left_watermark_text or author_credit or "PHOTOGRAPHER").strip()
        resolved = self.fonts.resolve("watermark", slide2_cfg.left_watermark_font_name)
        font = self.fonts.load(resolved, slide2_cfg.left_watermark_font_size)
        bbox = self._probe_draw.textbbox((0, 0), text, font=font)
        width, height = bbox[2] - bbox[0], bbox[3] - bbox[1]
        text_img = Image.new("RGBA", (width + 16, height + 16), (0, 0, 0, 0))
        ImageDraw.Draw(text_img).text((8 - bbox[0], 8 - bbox[1]), text, font=font, fill=(*visual_cfg.white, 255))
        rotated = text_img.rotate(90, expand=True, resample=Image.Resampling.BICUBIC)
        x = slide2_cfg.left_watermark_left + slide2_cfg.left_watermark_offset_x
        y = slide2_cfg.left_watermark_top + slide2_cfg.left_watermark_offset_y
        canvas.paste(rotated, (x, y), rotated)
        return ElementBounds(x, y, rotated.width, rotated.height)

    def _draw_headline(
        self,
        canvas: Image.Image,
        draw: ImageDraw.ImageDraw,
        headline: str,
        highlights_raw: str,
        visual_cfg: RenderConfig,
        slide2_cfg: Slide2Config,
        *,
        base_left: int,
        base_right: int,
    ) -> ElementBounds:
        highlight_phrases = parse_highlight_phrases(highlights_raw)
        paragraphs = apply_highlights(headline, highlight_phrases)
        max_width = max(200, base_right - base_left)
        font_size = slide2_cfg.headline_max_font_size
        lines: list[tuple[TextToken, ...]] = []
        font = None

        while font_size >= slide2_cfg.headline_min_font_size:
            font = self._font("headline", visual_cfg, slide2_cfg, font_size)
            lines = []
            for paragraph in paragraphs:
                lines.extend(self._wrap_token_paragraph(draw, paragraph, font, max_width))
            if len(lines) <= slide2_cfg.headline_max_lines:
                break
            font_size -= 1

        if font is None:
            font = self._font("headline", visual_cfg, slide2_cfg, slide2_cfg.headline_min_font_size)
        if len(lines) > slide2_cfg.headline_max_lines:
            lines = lines[: slide2_cfg.headline_max_lines]
            if lines and lines[-1]:
                last = list(lines[-1])
                last[-1] = TextToken(last[-1].text + "…", last[-1].highlighted)
                lines[-1] = tuple(last)

        y = slide2_cfg.headline_top + slide2_cfg.headline_offset_y
        block_left = visual_cfg.canvas_width
        block_right = 0
        block_top = y
        block_bottom = y
        for line in lines:
            line_text = " ".join(token.text for token in line)
            bbox = draw.textbbox((0, 0), line_text, font=font)
            line_width = bbox[2] - bbox[0]
            line_height = bbox[3] - bbox[1]
            x = base_left + (max_width - line_width) // 2 + slide2_cfg.headline_offset_x
            self._draw_highlighted_tokens(draw, x, y, line, font, visual_cfg.white, visual_cfg.highlight_orange)
            block_left = min(block_left, x)
            block_right = max(block_right, x + line_width)
            block_bottom = max(block_bottom, y + line_height)
            y += line_height + slide2_cfg.headline_line_spacing

        if not lines:
            return ElementBounds(base_left, block_top, max_width, 1)
        return ElementBounds(block_left, block_top, max(1, block_right - block_left), max(1, block_bottom - block_top))

    def _wrap_token_paragraph(
        self,
        draw: ImageDraw.ImageDraw,
        tokens: list[TextToken],
        font,
        max_width: int,
    ) -> list[tuple[TextToken, ...]]:
        if not tokens:
            return [tuple()]
        lines: list[tuple[TextToken, ...]] = []
        current: list[TextToken] = []
        for token in tokens:
            trial = [*current, token]
            text = " ".join(item.text for item in trial)
            if current and self._text_width(draw, text, font) > max_width:
                lines.append(tuple(current))
                current = [token]
            else:
                current = trial
        if current:
            lines.append(tuple(current))
        return lines

    def _draw_highlighted_tokens(
        self,
        draw: ImageDraw.ImageDraw,
        x: int,
        y: int,
        tokens: tuple[TextToken, ...],
        font,
        white,
        orange,
    ) -> None:
        cursor = float(x)
        for index, token in enumerate(tokens):
            color = orange if token.highlighted else white
            text = ("" if index == 0 else " ") + token.text
            draw.text(
                (round(cursor), y),
                text,
                font=font,
                fill=(*color, 255),
                stroke_width=1,
                stroke_fill=(0, 0, 0, 110),
            )
            cursor += self._probe_draw.textlength(text, font=font)

    def _draw_summary(
        self,
        draw: ImageDraw.ImageDraw,
        summary_text: str,
        *,
        left: int,
        top: int,
        full_right: int,
        bottom: int,
        qr_bounds: tuple[int, int, int, int],
        qr_gap: int,
        visual_cfg: RenderConfig,
        slide2_cfg: Slide2Config,
    ) -> list[str]:
        warnings: list[str] = []
        paragraphs = [paragraph.strip() for paragraph in summary_text.replace("\r", "").split("\n") if paragraph.strip()]
        if not paragraphs:
            return []

        font_size = slide2_cfg.summary_max_font_size
        final_layout: list[_SummaryLine] | None = None
        final_font = None
        final_line_height = 0

        while font_size >= slide2_cfg.summary_min_font_size:
            font = self._font("summary", visual_cfg, slide2_cfg, font_size)
            bbox = draw.textbbox((0, 0), "Ag", font=font)
            line_height = bbox[3] - bbox[1]
            fits, layout = self._layout_summary_lines(
                draw,
                paragraphs,
                font,
                left=left,
                top=top,
                full_right=full_right,
                bottom=bottom,
                line_height=line_height,
                line_gap=slide2_cfg.summary_line_gap,
                para_gap=slide2_cfg.summary_paragraph_gap,
                qr_bounds=qr_bounds,
                qr_gap=qr_gap,
            )
            if fits:
                final_layout = layout
                final_font = font
                final_line_height = line_height
                break
            font_size -= 1

        if final_layout is None or final_font is None:
            warnings.append("O resumo do Slide 2 é longo; foi usado o tamanho mínimo e o texto pode ficar denso.")
            final_font = self._font("summary", visual_cfg, slide2_cfg, slide2_cfg.summary_min_font_size)
            bbox = draw.textbbox((0, 0), "Ag", font=final_font)
            final_line_height = bbox[3] - bbox[1]
            _fits, final_layout = self._layout_summary_lines(
                draw,
                paragraphs,
                final_font,
                left=left,
                top=top,
                full_right=full_right,
                bottom=bottom,
                line_height=final_line_height,
                line_gap=slide2_cfg.summary_line_gap,
                para_gap=slide2_cfg.summary_paragraph_gap,
                qr_bounds=qr_bounds,
                qr_gap=qr_gap,
            )

        fill = (*visual_cfg.white, 255)
        stroke_fill = (0, 0, 0, 110)
        for line in final_layout:
            if line.y + final_line_height > bottom:
                warnings.append("O resumo do Slide 2 não cabe integralmente; parte do texto foi truncada.")
                break
            self._draw_justified_line(
                draw,
                line.words,
                x=left,
                y=line.y,
                font=final_font,
                target_width=line.max_width,
                justify=slide2_cfg.summary_justify and (not line.last_in_paragraph) and len(line.words) > 1,
                fill=fill,
                stroke_fill=stroke_fill,
            )
        return warnings

    def _layout_summary_lines(
        self,
        draw: ImageDraw.ImageDraw,
        paragraphs: list[str],
        font,
        *,
        left: int,
        top: int,
        full_right: int,
        bottom: int,
        line_height: int,
        line_gap: int,
        para_gap: int,
        qr_bounds: tuple[int, int, int, int],
        qr_gap: int,
    ) -> tuple[bool, list[_SummaryLine]]:
        lines: list[_SummaryLine] = []
        y = top
        for paragraph_index, paragraph in enumerate(paragraphs):
            words = paragraph.split()
            if not words:
                continue
            while words:
                right_limit = self._line_right_limit(y, line_height, full_right, qr_bounds, qr_gap)
                max_width = max(140, right_limit - left)
                current_words = [words.pop(0)]
                while words:
                    candidate_words = current_words + [words[0]]
                    candidate = " ".join(candidate_words)
                    if self._text_width(draw, candidate, font) <= max_width:
                        current_words.append(words.pop(0))
                    else:
                        break
                last_in_paragraph = len(words) == 0
                lines.append(_SummaryLine(tuple(current_words), y, max_width, last_in_paragraph))
                y += line_height + line_gap
                if y > bottom + line_gap:
                    return False, lines
            if paragraph_index != len(paragraphs) - 1:
                y += para_gap
                if y > bottom + line_gap:
                    return False, lines
        return True, lines

    def _line_right_limit(
        self,
        y: int,
        line_height: int,
        full_right: int,
        qr_bounds: tuple[int, int, int, int],
        qr_gap: int,
    ) -> int:
        qr_left, qr_top, _qr_right, qr_bottom = qr_bounds
        line_top = y
        line_bottom = y + line_height
        if line_bottom > qr_top and line_top < qr_bottom:
            return qr_left - qr_gap
        return full_right

    def _draw_justified_line(
        self,
        draw: ImageDraw.ImageDraw,
        words: tuple[str, ...],
        *,
        x: int,
        y: int,
        font,
        target_width: int,
        justify: bool,
        fill,
        stroke_fill,
    ) -> None:
        if not justify or len(words) <= 1:
            draw.text((x, y), " ".join(words), font=font, fill=fill, stroke_width=1, stroke_fill=stroke_fill)
            return

        word_widths = [self._text_width(draw, word, font) for word in words]
        base_space = self._text_width(draw, " ", font)
        natural_width = sum(word_widths) + base_space * (len(words) - 1)
        extra = max(0.0, target_width - natural_width)
        extra_gap = extra / (len(words) - 1)

        cursor = float(x)
        for index, word in enumerate(words):
            draw.text((round(cursor), y), word, font=font, fill=fill, stroke_width=1, stroke_fill=stroke_fill)
            cursor += word_widths[index]
            if index < len(words) - 1:
                cursor += base_space + extra_gap

    def _text_width(self, draw: ImageDraw.ImageDraw, text: str, font) -> int:
        bbox = draw.textbbox((0, 0), text, font=font)
        return bbox[2] - bbox[0]
