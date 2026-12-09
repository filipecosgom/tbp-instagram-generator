from dataclasses import replace
from pathlib import Path

from PIL import Image

from tbp_generator.core.config import DEFAULT_CONFIG, DEFAULT_SLIDE2_CONFIG
from tbp_generator.core.project_store import ProjectStore
from tbp_generator.core.slide2_renderer import Slide2Renderer
from tbp_generator.core.validation import validate_slide2_content
from tbp_generator.models.image_item import ImageItem


def test_slide2_renderer_outputs_exact_canvas(tmp_path):
    source_path = tmp_path / "source.jpg"
    Image.new("RGB", (1600, 900), (30, 30, 30)).save(source_path)
    renderer = Slide2Renderer(tmp_path / "fonts")
    result = renderer.render(
        source_path,
        "SUNN O))) AT SERRALVES",
        "SUNN O)))",
        "This is a concise summary of the article that explains the main event and provides enough context for the second slide.",
        "https://example.com/article",
        "Soraia Martins",
        config=DEFAULT_CONFIG,
    )
    assert result.image.size == (1080, 1350)


def test_slide2_background_is_not_flat_black_and_uses_source_texture(tmp_path):
    source_path = tmp_path / "source.jpg"
    img = Image.new("RGB", (1800, 1200))
    for y in range(img.height):
        for x in range(img.width):
            img.putpixel((x, y), ((x * 255) // img.width, (y * 255) // img.height, 90))
    img.save(source_path)

    renderer = Slide2Renderer(tmp_path / "fonts")
    result = renderer.render(
        source_path,
        "BLACK CILICE PORTUGAL",
        "BLACK CILICE",
        "Paragraph one describing the article in a compact but readable way.\n\nParagraph two continues the summary and ensures there is enough content to occupy the body area above the QR code.",
        "https://example.com/article",
        config=DEFAULT_CONFIG,
    )
    sample = result.image.crop((40, 40, 220, 220))
    colors = sample.getcolors(maxcolors=100000)
    assert colors is not None and len(colors) > 8
    assert any(pixel != (0, 0, 0) for _count, pixel in colors)


def test_slide2_uses_space_above_qr_code_for_text(tmp_path):
    source_path = tmp_path / "source.jpg"
    Image.new("RGB", (1600, 900), (70, 50, 40)).save(source_path)
    renderer = Slide2Renderer(tmp_path / "fonts")
    long_summary = (
        "For more than a decade, Black Cilice have occupied a singular position within the international black metal underground. "
        "Emerging from Portugal while maintaining complete anonymity, the project has become one of the country's most respected extreme metal exports, "
        "earning widespread recognition through a prolific catalogue of releases and an uncompromising artistic identity rooted in raw black metal. "
        "Despite performing at festivals and venues across Europe, one milestone had remained absent from the band's history: a concert on home soil. "
        "That changed on June 13, when NAAM Barroselas presented an evening dedicated to underground black metal at DINAAMO, bringing together Consummatio and Black Cilice."
    )
    result = renderer.render(
        source_path,
        "BLACK CILICE PERFORM FIRST-EVER PORTUGUESE CONCERT",
        "BLACK CILICE; CONSUMMATIO",
        long_summary,
        "https://example.com/article",
        config=DEFAULT_CONFIG,
    )
    region_above_qr = result.image.crop((700, 280, 930, 820))
    assert any(sum(pixel) > 640 for pixel in region_above_qr.getdata())


def test_slide2_renderer_honours_custom_qr_and_summary_controls(tmp_path):
    source_path = tmp_path / "source.jpg"
    Image.new("RGB", (1600, 900), (100, 80, 60)).save(source_path)
    renderer = Slide2Renderer(tmp_path / "fonts")
    slide2_config = replace(DEFAULT_SLIDE2_CONFIG, qr_size=220, qr_right=40, summary_right=40, summary_justify=False)
    result = renderer.render(
        source_path,
        "CUSTOM CONTROL TEST",
        "CUSTOM",
        "This paragraph confirms that the renderer accepts the custom Slide 2 configuration and still produces a valid image.",
        "https://example.com/article",
        config=DEFAULT_CONFIG,
        slide2_config=slide2_config,
    )
    assert result.image.size == (1080, 1350)


def test_validate_slide2_content_uses_warnings_instead_of_blocking_errors():
    result = validate_slide2_content("notaurl", "")
    assert not result.errors
    assert any("URL" in warning for warning in result.warnings)
    assert any("resumo" in warning.lower() for warning in result.warnings)


def test_slide2_renderer_accepts_empty_fields_and_still_generates(tmp_path):
    source_path = tmp_path / "source.jpg"
    Image.new("RGB", (1600, 900), (35, 45, 55)).save(source_path)
    renderer = Slide2Renderer(tmp_path / "fonts")
    result = renderer.render(
        source_path,
        "",
        "",
        "",
        "",
        config=DEFAULT_CONFIG,
    )
    assert result.image.size == (1080, 1350)
    assert any("headline" in warning.lower() for warning in result.warnings)
    assert any("placeholder" in warning.lower() or "resumo" in warning.lower() for warning in result.warnings)


def test_project_store_round_trip_preserves_slide2_fields(tmp_path):
    image = tmp_path / "image.jpg"
    image.write_bytes(b"placeholder")
    item = ImageItem(
        path=image,
        headline="TEST",
        highlights="TEST",
        category="REPORT",
        article_url="https://example.com/story",
        summary_text="Summary text for slide 2.",
        slide2_enabled=True,
        author_credit="Soraia Martins",
    )
    store = ProjectStore(tmp_path / "autosave")
    project = tmp_path / "work.tbp.json"
    store.save(project, [item], tmp_path / "output", 0, DEFAULT_CONFIG, DEFAULT_SLIDE2_CONFIG)

    payload = store.load(project)
    loaded = payload["items"][0]
    assert loaded["article_url"] == "https://example.com/story"
    assert loaded["summary_text"] == "Summary text for slide 2."
    assert loaded["slide2_enabled"] is True
    assert loaded["author_credit"] == "Soraia Martins"
    assert loaded["slide2_config"].qr_size == DEFAULT_SLIDE2_CONFIG.qr_size


def test_slide2_highlights_exact_tokens_without_highlighting_following_a(tmp_path):
    source_path = tmp_path / "source.jpg"
    Image.new("RGB", (1600, 900), (30, 30, 30)).save(source_path)
    renderer = Slide2Renderer(tmp_path / "fonts")
    captured = []
    original = renderer._draw_highlighted_tokens

    def capture(draw, x, y, tokens, font, white, orange):
        captured.extend(tokens)
        return original(draw, x, y, tokens, font, white, orange)

    renderer._draw_highlighted_tokens = capture
    renderer.render(
        source_path,
        "SUNN O))) AT SERRALVES A COSMIC JOURNEY",
        "SUNN O))); SERRALVES",
        "This summary is long enough to render the second slide and verify exact headline highlighting behaviour.",
        "https://example.com/article",
        config=DEFAULT_CONFIG,
    )

    a_tokens = [token for token in captured if token.text == "A"]
    serralves_tokens = [token for token in captured if token.text == "SERRALVES"]
    assert a_tokens and all(not token.highlighted for token in a_tokens)
    assert serralves_tokens and all(token.highlighted for token in serralves_tokens)


def test_slide2_geometry_exposes_all_draggable_elements(tmp_path):
    source_path = tmp_path / "source.jpg"
    Image.new("RGB", (1600, 900), (50, 60, 70)).save(source_path)
    renderer = Slide2Renderer(tmp_path / "fonts")
    result = renderer.render(
        source_path,
        "GEOMETRY TEST",
        "GEOMETRY",
        "A useful summary paragraph that creates a visible body text area for the geometry test.",
        "https://example.com/article",
        "Soraia Martins",
        config=DEFAULT_CONFIG,
    )
    geometry = result.geometry
    assert geometry.background.width == 1080
    assert geometry.headline.width > 0
    assert geometry.summary.width > 0
    assert geometry.qr.width > 0
    assert geometry.watermark.height > 0
    assert geometry.credit.width > 0


def test_slide2_renderer_applies_drag_offsets_to_geometry(tmp_path):
    source_path = tmp_path / "source.jpg"
    Image.new("RGB", (1600, 900), (40, 50, 60)).save(source_path)
    renderer = Slide2Renderer(tmp_path / "fonts")
    base = renderer.render(
        source_path,
        "OFFSET TEST",
        "OFFSET",
        "A summary paragraph long enough to create a visible and measurable body text area for the offset test.",
        "https://example.com/article",
        "Soraia Martins",
        config=DEFAULT_CONFIG,
        slide2_config=DEFAULT_SLIDE2_CONFIG,
    )
    moved_config = replace(
        DEFAULT_SLIDE2_CONFIG,
        headline_offset_x=-30,
        headline_offset_y=35,
        divider_offset_x=45,
        divider_offset_y=15,
        summary_offset_x=40,
        summary_offset_y=-20,
        qr_offset_x=-50,
        qr_offset_y=30,
        credit_offset_x=60,
        credit_offset_y=-15,
    )
    moved = renderer.render(
        source_path,
        "OFFSET TEST",
        "OFFSET",
        "A summary paragraph long enough to create a visible and measurable body text area for the offset test.",
        "https://example.com/article",
        "Soraia Martins",
        config=DEFAULT_CONFIG,
        slide2_config=moved_config,
    )

    assert moved.geometry.headline.x == base.geometry.headline.x - 30
    assert moved.geometry.headline.y == base.geometry.headline.y + 35
    assert moved.geometry.divider.x == base.geometry.divider.x + 45
    assert moved.geometry.divider.y == base.geometry.divider.y + 15
    assert moved.geometry.summary.x == base.geometry.summary.x + 40
    assert moved.geometry.summary.y == base.geometry.summary.y - 20
    assert moved.geometry.qr.x == base.geometry.qr.x - 50
    assert moved.geometry.qr.y == base.geometry.qr.y + 30
    assert moved.geometry.credit.x == base.geometry.credit.x + 60
    assert moved.geometry.credit.y == base.geometry.credit.y - 15


def test_slide2_background_changes_when_slide1_position_changes(tmp_path):
    from dataclasses import replace

    source_path = tmp_path / "source_position.jpg"
    image = Image.new("RGB", (1800, 1200))
    for x in range(image.width):
        value = (x * 255) // image.width
        for y in range(image.height):
            image.putpixel((x, y), (value, 40, 120))
    image.save(source_path)
    renderer = Slide2Renderer(tmp_path / "fonts")
    base = renderer.render(
        source_path,
        "POSITION TEST",
        "",
        "Summary text for the test.",
        "https://example.com",
        config=DEFAULT_CONFIG,
    )
    moved = renderer.render(
        source_path,
        "POSITION TEST",
        "",
        "Summary text for the test.",
        "https://example.com",
        config=replace(DEFAULT_CONFIG, image_offset_x=220, image_scale_percent=120),
    )
    assert base.image.tobytes() != moved.image.tobytes()


def test_slide2_custom_divider_size_is_reflected_in_geometry(tmp_path):
    from dataclasses import replace

    source_path = tmp_path / "source_divider.jpg"
    Image.new("RGB", (1600, 900), (40, 50, 60)).save(source_path)
    renderer = Slide2Renderer(tmp_path / "fonts")
    result = renderer.render(
        source_path,
        "DIVIDER TEST",
        "",
        "Summary text for the test.",
        "https://example.com",
        config=DEFAULT_CONFIG,
        slide2_config=replace(DEFAULT_SLIDE2_CONFIG, divider_width=600, divider_thickness=8),
    )
    assert result.geometry.divider.width == 600
    assert result.geometry.divider.height == 8


def test_slide2_left_watermark_inherits_author_and_can_be_hidden(tmp_path):
    source_path = tmp_path / "source-left-watermark.jpg"
    Image.new("RGB", (1600, 900), (45, 55, 65)).save(source_path)
    renderer = Slide2Renderer(tmp_path / "fonts")

    visible = renderer.render(
        source_path,
        "LEFT WATERMARK TEST",
        "",
        "Summary text for the second slide.",
        "https://example.com",
        "Ricardo Silva",
        config=DEFAULT_CONFIG,
        slide2_config=replace(DEFAULT_SLIDE2_CONFIG, left_watermark_enabled=True, left_watermark_text=""),
    )
    hidden = renderer.render(
        source_path,
        "LEFT WATERMARK TEST",
        "",
        "Summary text for the second slide.",
        "https://example.com",
        "Ricardo Silva",
        config=DEFAULT_CONFIG,
        slide2_config=replace(DEFAULT_SLIDE2_CONFIG, left_watermark_enabled=False),
    )

    assert visible.geometry.left_watermark.height > visible.geometry.left_watermark.width
    assert hidden.geometry.left_watermark.width == 0


def test_slide2_qr_offsets_move_both_axes(tmp_path):
    source_path = tmp_path / "source-qr-xy.jpg"
    Image.new("RGB", (1600, 900), (45, 55, 65)).save(source_path)
    renderer = Slide2Renderer(tmp_path / "fonts")
    base = renderer.render(
        source_path,
        "QR XY TEST",
        "",
        "Summary text for the second slide.",
        "https://example.com",
        config=DEFAULT_CONFIG,
    )
    moved = renderer.render(
        source_path,
        "QR XY TEST",
        "",
        "Summary text for the second slide.",
        "https://example.com",
        config=DEFAULT_CONFIG,
        slide2_config=replace(DEFAULT_SLIDE2_CONFIG, qr_offset_x=75, qr_offset_y=-55),
    )
    assert moved.geometry.qr.x == base.geometry.qr.x + 75
    assert moved.geometry.qr.y == base.geometry.qr.y - 55


def test_slide2_divider_can_be_hidden(tmp_path):
    source_path = tmp_path / "source.jpg"
    Image.new("RGB", (1600, 900), (50, 50, 50)).save(source_path)
    renderer = Slide2Renderer(tmp_path / "fonts")
    slide2_config = replace(DEFAULT_SLIDE2_CONFIG, divider_visible=False)
    result = renderer.render(
        source_path,
        "HIDDEN DIVIDER",
        "HIDDEN",
        "Summary body text.",
        "https://example.com/article",
        config=DEFAULT_CONFIG,
        slide2_config=slide2_config,
    )
    assert result.geometry.divider.width == 0
    assert result.geometry.divider.height == 0
