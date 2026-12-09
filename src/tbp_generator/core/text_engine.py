from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Sequence

from PIL import ImageDraw, ImageFont


@dataclass(frozen=True, slots=True)
class TextToken:
    text: str
    highlighted: bool = False


@dataclass(frozen=True, slots=True)
class HeadlineLayout:
    lines: tuple[tuple[TextToken, ...], ...]
    font_size: int
    line_height: int
    line_spacing: int
    width: int
    height: int
    overflow: bool
    used_extended_height: bool


def parse_highlight_phrases(raw: str) -> list[str]:
    seen: set[str] = set()
    phrases: list[str] = []
    for part in raw.split(";"):
        phrase = " ".join(part.strip().split())
        if not phrase:
            continue
        key = phrase.casefold()
        if key not in seen:
            seen.add(key)
            phrases.append(phrase)
    return phrases


def _normalise_token(value: str) -> str:
    value = unicodedata.normalize("NFKC", value).casefold()
    return "".join(ch for ch in value if ch.isalnum() or ch in ("-", "_"))


def _tokenise_paragraph(paragraph: str) -> list[TextToken]:
    return [TextToken(match.group(0)) for match in re.finditer(r"\S+", paragraph)]


def apply_highlights(headline: str, highlight_phrases: Sequence[str]) -> list[list[TextToken]]:
    headline = headline.upper().replace("\r\n", "\n").replace("\r", "\n")
    paragraphs = headline.split("\n")
    phrase_tokens = [
        [_normalise_token(token) for token in phrase.split() if _normalise_token(token)]
        for phrase in highlight_phrases
    ]
    phrase_tokens = [tokens for tokens in phrase_tokens if tokens]

    result: list[list[TextToken]] = []
    for paragraph in paragraphs:
        tokens = _tokenise_paragraph(paragraph)
        normalised = [_normalise_token(token.text) for token in tokens]
        highlighted = [False] * len(tokens)
        for phrase in phrase_tokens:
            length = len(phrase)
            for start in range(0, len(tokens) - length + 1):
                if normalised[start : start + length] == phrase:
                    for index in range(start, start + length):
                        highlighted[index] = True
        result.append([TextToken(token.text, highlighted[i]) for i, token in enumerate(tokens)])
    return result


def _line_text(tokens: Sequence[TextToken]) -> str:
    return " ".join(token.text for token in tokens)


def measure_text_width(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont,
    tracking: int = 0,
    scale_x_percent: int = 100,
) -> int:
    if not text:
        return 0
    width = float(draw.textlength(text, font=font))
    if len(text) > 1 and tracking:
        width += tracking * (len(text) - 1)
    width *= max(1, scale_x_percent) / 100.0
    return int(round(width))


def _wrap_paragraph(
    tokens: Sequence[TextToken],
    draw: ImageDraw.ImageDraw,
    font: ImageFont.FreeTypeFont,
    max_width: int,
    tracking: int,
    scale_x_percent: int,
) -> list[tuple[TextToken, ...]]:
    if not tokens:
        return [tuple()]

    lines: list[tuple[TextToken, ...]] = []
    current: list[TextToken] = []
    for token in tokens:
        trial = [*current, token]
        width = measure_text_width(draw, _line_text(trial), font, tracking=tracking, scale_x_percent=scale_x_percent)
        if current and width > max_width:
            lines.append(tuple(current))
            current = [token]
        else:
            current = trial
    if current:
        lines.append(tuple(current))
    return lines


def build_headline_layout(
    draw: ImageDraw.ImageDraw,
    headline: str,
    highlight_phrases: Sequence[str],
    font_loader,
    max_width: int,
    preferred_height: int,
    max_height: int,
    max_font_size: int,
    min_font_size: int,
    line_spacing_ratio: float,
    tracking: int = 0,
    scale_x_percent: int = 100,
    scale_y_percent: int = 100,
) -> HeadlineLayout:
    paragraphs = apply_highlights(headline, highlight_phrases)
    last_layout: HeadlineLayout | None = None

    for font_size in range(max_font_size, min_font_size - 1, -1):
        font = font_loader(font_size)
        bbox = draw.textbbox((0, 0), "HGY", font=font)
        base_line_height = max(1, bbox[3] - bbox[1])
        line_height = max(1, round(base_line_height * max(1, scale_y_percent) / 100.0))
        line_spacing = max(2, round(font_size * line_spacing_ratio))

        lines: list[tuple[TextToken, ...]] = []
        for paragraph in paragraphs:
            lines.extend(_wrap_paragraph(paragraph, draw, font, max_width, tracking, scale_x_percent))

        widths = [measure_text_width(draw, _line_text(line), font, tracking=tracking, scale_x_percent=scale_x_percent) for line in lines]
        total_height = len(lines) * line_height + max(0, len(lines) - 1) * line_spacing
        layout = HeadlineLayout(
            lines=tuple(lines),
            font_size=font_size,
            line_height=line_height,
            line_spacing=line_spacing,
            width=max(widths, default=0),
            height=total_height,
            overflow=total_height > max_height or any(width > max_width for width in widths),
            used_extended_height=total_height > preferred_height,
        )
        last_layout = layout
        if not layout.overflow:
            return layout

    assert last_layout is not None
    return last_layout
