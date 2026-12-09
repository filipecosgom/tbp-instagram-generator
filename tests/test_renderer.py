from pathlib import Path

from PIL import Image

from tbp_generator.core.config import DEFAULT_CONFIG
from tbp_generator.core.exporter import save_png_srgb
from tbp_generator.core.renderer import ArtworkRenderer


def test_renderer_outputs_exact_canvas_and_png(tmp_path):
    source_path = tmp_path / "source.jpg"
    Image.new("RGB", (1600, 900), (20, 60, 80)).save(source_path)
    fonts_dir = tmp_path / "fonts"
    renderer = ArtworkRenderer(fonts_dir)
    result = renderer.render(
        source_path,
        "ANALEPSY REVEAL NEW BAND LINEUP",
        "ANALEPSY",
        "NEWS",
    )
    assert result.image.size == (1080, 1350)
    output = tmp_path / "news_analepsy_001.png"
    save_png_srgb(result.image, output)
    with Image.open(output) as exported:
        assert exported.size == (1080, 1350)
        assert exported.format == "PNG"
        assert exported.mode == "RGB"


def test_export_embeds_srgb_profile_when_supported(tmp_path):
    source_path = tmp_path / "source.jpg"
    Image.new("RGB", (1920, 1080), (10, 20, 30)).save(source_path)
    renderer = ArtworkRenderer(tmp_path / "fonts")
    result = renderer.render(source_path, "SHORT HEADLINE", "SHORT", "NEWS")
    output = tmp_path / "output.png"
    save_png_srgb(result.image, output)
    with Image.open(output) as exported:
        assert exported.info.get("icc_profile") is not None


def test_corrupt_source_raises_clear_error(tmp_path):
    source_path = tmp_path / "broken.jpg"
    source_path.write_bytes(b"not an image")
    renderer = ArtworkRenderer(tmp_path / "fonts")
    try:
        renderer.render(source_path, "HEADLINE", "", "NEWS")
    except ValueError as exc:
        assert "Não foi possível abrir" in str(exc)
    else:
        raise AssertionError("Expected ValueError for corrupt image")


def test_headline_is_bottom_anchored_with_configured_cta_gap(tmp_path):
    from tbp_generator.core.config import DEFAULT_CONFIG

    source_path = tmp_path / "source.jpg"
    Image.new("RGB", (1600, 900), (20, 60, 80)).save(source_path)
    renderer = ArtworkRenderer(tmp_path / "fonts")
    result = renderer.render(source_path, "SHORT HEADLINE", "SHORT", "REPORT", config=DEFAULT_CONFIG)

    actual_gap = result.cta_top - (result.headline_y + result.headline_layout.height)
    assert actual_gap == DEFAULT_CONFIG.headline_to_cta_gap


def test_headline_can_exceed_old_320px_limit_when_space_is_available(tmp_path):
    from dataclasses import replace

    from tbp_generator.core.config import DEFAULT_CONFIG

    source_path = tmp_path / "source.jpg"
    Image.new("RGB", (1600, 900), (20, 60, 80)).save(source_path)
    renderer = ArtworkRenderer(tmp_path / "fonts")
    config = replace(
        DEFAULT_CONFIG,
        headline_top=650,
        headline_max_font_size=90,
        headline_min_font_size=70,
        headline_to_cta_gap=20,
    )
    result = renderer.render(
        source_path,
        "FIRST LINE\nSECOND LINE\nTHIRD LINE\nFOURTH LINE\nFIFTH LINE",
        "",
        "REPORT",
        config=config,
    )

    assert result.headline_layout.height > 320
    assert not result.headline_layout.overflow


def test_cta_vector_arrow_is_drawn_without_font_glyph(tmp_path):
    from PIL import ImageDraw

    from tbp_generator.core.config import DEFAULT_CONFIG

    renderer = ArtworkRenderer(tmp_path / "fonts")
    canvas = Image.new("RGB", DEFAULT_CONFIG.canvas_size, (0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    metrics = renderer._measure_cta(draw, DEFAULT_CONFIG)
    renderer._draw_cta(draw, metrics, DEFAULT_CONFIG)

    arrow_start = round((DEFAULT_CONFIG.canvas_width - metrics.total_width) / 2 + metrics.left_width + DEFAULT_CONFIG.cta_gap)
    centre_y = (metrics.top + metrics.bottom) // 2
    region = canvas.crop(
        (
            arrow_start,
            centre_y - DEFAULT_CONFIG.cta_arrow_head_size - 2,
            arrow_start + DEFAULT_CONFIG.cta_arrow_width + 2,
            centre_y + DEFAULT_CONFIG.cta_arrow_head_size + 3,
        )
    )
    assert any(
        region.getpixel((x, y)) != (0, 0, 0)
        for y in range(region.height)
        for x in range(region.width)
    )


def test_renderer_returns_overlay_geometry_and_foreground_offsets(tmp_path):
    from dataclasses import replace

    from tbp_generator.core.config import DEFAULT_CONFIG

    source_path = tmp_path / "source.jpg"
    Image.new("RGB", (1600, 900), (20, 60, 80)).save(source_path)
    renderer = ArtworkRenderer(tmp_path / "fonts")
    config = replace(DEFAULT_CONFIG, image_offset_x=73, image_offset_y=-41)
    result = renderer.render(source_path, "GEOMETRY TEST", "GEOMETRY", "REPORT", config=config)

    expected_width = round(1600 * (1350 / 900))
    expected_x = (1080 - expected_width) // 2 + 73
    assert result.geometry.foreground.x == expected_x
    assert result.geometry.foreground.y == -41
    assert result.geometry.foreground.height == 1350
    assert result.geometry.headline.width > 0
    assert result.geometry.cta.width > 0
    assert result.geometry.headline_safe_area.bottom <= result.geometry.cta.y


def test_renderer_reuses_cached_photographic_layers_for_offset_only_changes(tmp_path):
    from dataclasses import replace

    from tbp_generator.core.config import DEFAULT_CONFIG

    source_path = tmp_path / "source.jpg"
    Image.new("RGB", (1600, 900), (20, 60, 80)).save(source_path)
    renderer = ArtworkRenderer(tmp_path / "fonts")
    renderer.render(source_path, "CACHE TEST", "CACHE", "NEWS", config=DEFAULT_CONFIG)
    background_count = len(renderer._background_cache)
    foreground_count = len(renderer._foreground_cache)

    renderer.render(
        source_path,
        "CACHE TEST",
        "CACHE",
        "NEWS",
        config=replace(DEFAULT_CONFIG, image_offset_x=120, image_offset_y=55),
    )
    assert len(renderer._background_cache) == background_count
    assert len(renderer._foreground_cache) == foreground_count


def test_renderer_cache_key_tolerates_legacy_list_colours(tmp_path):
    from dataclasses import replace
    from tbp_generator.core.config import DEFAULT_CONFIG

    source_path = tmp_path / "source.jpg"
    Image.new("RGB", (1600, 900), (20, 60, 80)).save(source_path)
    renderer = ArtworkRenderer(tmp_path / "fonts")
    legacy_config = replace(DEFAULT_CONFIG, white=[255, 255, 255], light_gray=[170, 170, 170])

    result = renderer.render(source_path, "LEGACY SETTINGS", "LEGACY", "NEWS", config=legacy_config)
    assert result.image.size == (1080, 1350)


def test_renderer_applies_drag_offsets_to_all_slide1_elements(tmp_path):
    from dataclasses import replace

    from tbp_generator.core.config import DEFAULT_CONFIG

    source_path = tmp_path / "source.jpg"
    Image.new("RGB", (1600, 900), (20, 60, 80)).save(source_path)
    renderer = ArtworkRenderer(tmp_path / "fonts")
    base = renderer.render(source_path, "OFFSET TEST", "OFFSET", "NEWS", config=DEFAULT_CONFIG)
    moved_config = replace(
        DEFAULT_CONFIG,
        watermark_offset_x=25,
        watermark_offset_y=30,
        category_offset_x=-35,
        category_offset_y=40,
        divider_offset_x=45,
        divider_offset_y=-20,
        headline_offset_x=55,
        headline_vertical_offset=35,
        cta_offset_x=-60,
        cta_offset_y=25,
    )
    moved = renderer.render(source_path, "OFFSET TEST", "OFFSET", "NEWS", config=moved_config)

    assert moved.geometry.watermark.x == base.geometry.watermark.x + 25
    assert moved.geometry.watermark.y == base.geometry.watermark.y + 30
    assert moved.geometry.category.x == base.geometry.category.x - 35
    assert moved.geometry.category.y == base.geometry.category.y + 40
    assert moved.geometry.divider.x == base.geometry.divider.x + 45
    assert moved.geometry.divider.y == base.geometry.divider.y - 20
    assert moved.geometry.headline.x == base.geometry.headline.x + 55
    assert moved.geometry.headline.y == base.geometry.headline.y + 35
    assert moved.geometry.cta.x == base.geometry.cta.x - 60
    assert moved.geometry.cta.y == base.geometry.cta.y + 25


def test_slide1_left_photographer_watermark_can_be_shown_and_hidden(tmp_path):
    from dataclasses import replace

    source = tmp_path / "source-left-watermark.jpg"
    Image.new("RGB", (1600, 900), (45, 55, 65)).save(source)
    renderer = ArtworkRenderer(tmp_path / "fonts")

    visible = renderer.render(
        source,
        "LEFT WATERMARK TEST",
        "",
        "NEWS",
        config=replace(DEFAULT_CONFIG, left_watermark_enabled=True, left_watermark_text="RICARDO SILVA"),
    )
    hidden = renderer.render(
        source,
        "LEFT WATERMARK TEST",
        "",
        "NEWS",
        config=replace(DEFAULT_CONFIG, left_watermark_enabled=False),
    )

    assert visible.geometry.left_watermark.height > visible.geometry.left_watermark.width
    assert hidden.geometry.left_watermark.width == 0
    assert hidden.geometry.left_watermark.height == 0
