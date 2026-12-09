from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import tbp_generator
from tbp_generator.core.text_engine import apply_highlights, build_headline_layout, parse_highlight_phrases

FONT = Path(tbp_generator.__file__).parent / "assets" / "fonts" / "big-shoulders-display.bold.ttf"


def test_highlight_parser_uses_semicolon_and_deduplicates():
    assert parse_highlight_phrases(" Heavenwood ; Coliseu Box; heavenwood ;; ") == ["Heavenwood", "Coliseu Box"]


def test_multiword_highlight_is_applied():
    paragraphs = apply_highlights("Heavenwood at Coliseu Box", ["Coliseu Box"])
    flags = [token.highlighted for token in paragraphs[0]]
    assert flags == [False, False, True, True]


def test_layout_respects_width_and_max_height_for_normal_headline():
    image = Image.new("RGB", (1080, 1350))
    draw = ImageDraw.Draw(image)
    layout = build_headline_layout(
        draw,
        "ANALEPSY REVEAL NEW BAND LINEUP",
        ["ANALEPSY"],
        lambda size: ImageFont.truetype(str(FONT), size),
        max_width=840,
        preferred_height=260,
        max_height=320,
        max_font_size=118,
        min_font_size=70,
        line_spacing_ratio=0.04,
    )
    assert layout.width <= 840
    assert layout.height <= 320
    assert not layout.overflow
    assert layout.font_size >= 70


def test_manual_break_is_preserved_as_at_least_two_lines():
    image = Image.new("RGB", (1080, 1350))
    draw = ImageDraw.Draw(image)
    layout = build_headline_layout(
        draw,
        "FIRST LINE\nSECOND LINE",
        [],
        lambda size: ImageFont.truetype(str(FONT), size),
        max_width=840,
        preferred_height=260,
        max_height=320,
        max_font_size=118,
        min_font_size=70,
        line_spacing_ratio=0.04,
    )
    assert len(layout.lines) >= 2


def test_extremely_long_headline_reports_overflow_at_minimum_size():
    image = Image.new("RGB", (1080, 1350))
    draw = ImageDraw.Draw(image)
    headline = " ".join(["EXTRAORDINARILYLONGWORD"] * 35)
    layout = build_headline_layout(
        draw,
        headline,
        [],
        lambda size: ImageFont.truetype(str(FONT), size),
        max_width=840,
        preferred_height=260,
        max_height=320,
        max_font_size=118,
        min_font_size=70,
        line_spacing_ratio=0.04,
    )
    assert layout.font_size == 70
    assert layout.overflow
