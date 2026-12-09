from pathlib import Path

from PIL import Image

from tbp_generator.core.config import DEFAULT_CONFIG
from tbp_generator.core.montage import image_orientation, suggest_montages
from tbp_generator.core.montage_renderer import MontageRenderer
from tbp_generator.models.montage_slide import MontageSlide


def _image(path: Path, size: tuple[int, int], color=(60, 70, 80)) -> Path:
    Image.new("RGB", size, color).save(path)
    return path


def test_orientation_uses_image_dimensions(tmp_path):
    landscape = _image(tmp_path / "landscape.jpg", (1600, 900))
    portrait = _image(tmp_path / "portrait.jpg", (900, 1600))
    assert image_orientation(landscape) == "landscape"
    assert image_orientation(portrait) == "portrait"


def test_suggested_montage_pairs_same_orientation_and_leaves_single(tmp_path):
    paths = [
        _image(tmp_path / "l1.jpg", (1600, 900)),
        _image(tmp_path / "p1.jpg", (900, 1600)),
        _image(tmp_path / "l2.jpg", (1400, 900)),
        _image(tmp_path / "p2.jpg", (900, 1500)),
        _image(tmp_path / "p3.jpg", (800, 1400)),
    ]
    result = suggest_montages(paths)
    layouts = [slide.layout for slide in result.slides]
    assert "double_landscape" in layouts
    assert "double_portrait" in layouts
    assert "single_portrait" in layouts
    assert not result.unused_paths


def test_suggestion_limits_to_eight_slides_and_warns(tmp_path):
    paths = [_image(tmp_path / f"p{i}.jpg", (800, 1400)) for i in range(18)]
    result = suggest_montages(paths, max_slides=8)
    assert len(result.slides) == 8
    assert result.unused_paths
    assert result.warnings


def test_montage_renderer_outputs_canvas_for_supported_layouts(tmp_path):
    landscape1 = _image(tmp_path / "l1.jpg", (1600, 900))
    landscape2 = _image(tmp_path / "l2.jpg", (1500, 950))
    portrait1 = _image(tmp_path / "p1.jpg", (850, 1500))
    portrait2 = _image(tmp_path / "p2.jpg", (900, 1600))
    renderer = MontageRenderer(tmp_path / "fonts")

    slides = [
        MontageSlide([landscape1, landscape2], "double_landscape"),
        MontageSlide([portrait1, portrait2], "double_portrait"),
        MontageSlide([landscape1], "single_landscape"),
        MontageSlide([portrait1], "single_portrait"),
    ]
    for slide in slides:
        result = renderer.render(slide, "Ricardo Silva", DEFAULT_CONFIG)
        assert result.image.size == DEFAULT_CONFIG.canvas_size
        assert result.geometry.image_bounds


def test_montage_renderer_can_hide_left_watermark(tmp_path):
    portrait = _image(tmp_path / "portrait.jpg", (900, 1600))
    renderer = MontageRenderer(tmp_path / "fonts")
    slide = MontageSlide([portrait], "single_portrait", left_watermark_enabled=False)
    result = renderer.render(slide, "Ricardo Silva", DEFAULT_CONFIG)
    assert result.geometry.left_watermark.width == 0


def test_montage_renderer_preserves_source_aspect_ratio(tmp_path):
    landscape = _image(tmp_path / "ratio-landscape.jpg", (1600, 900))
    portrait = _image(tmp_path / "ratio-portrait.jpg", (800, 1400))
    renderer = MontageRenderer(tmp_path / "fonts")

    landscape_result = renderer.render(MontageSlide([landscape], "single_landscape"), "", DEFAULT_CONFIG)
    portrait_result = renderer.render(MontageSlide([portrait], "single_portrait"), "", DEFAULT_CONFIG)

    landscape_bound = landscape_result.geometry.image_bounds[0]
    portrait_bound = portrait_result.geometry.image_bounds[0]
    assert abs((landscape_bound.width / landscape_bound.height) - (1600 / 900)) < 0.01
    assert abs((portrait_bound.width / portrait_bound.height) - (800 / 1400)) < 0.01


def test_double_landscape_gap_is_configurable_and_not_rendered_as_black_bar(tmp_path):
    first = _image(tmp_path / "gap-first.jpg", (1600, 900), (140, 80, 40))
    second = _image(tmp_path / "gap-second.jpg", (1600, 900), (40, 100, 150))
    renderer = MontageRenderer(tmp_path / "fonts")

    no_gap = renderer.render(MontageSlide([first, second], "double_landscape", image_gap=0), "", DEFAULT_CONFIG)
    wide_gap = renderer.render(MontageSlide([first, second], "double_landscape", image_gap=80), "", DEFAULT_CONFIG)

    first_no_gap, second_no_gap = no_gap.geometry.image_bounds
    first_wide, second_wide = wide_gap.geometry.image_bounds
    base_distance = second_no_gap.y - first_no_gap.bottom
    spaced_distance = second_wide.y - first_wide.bottom
    assert base_distance == 0
    assert spaced_distance == 80

    # The configured interval uses the blurred photographic background, not a flat black strip.
    centre_strip = wide_gap.image.crop((0, 635, 1080, 715))
    assert any(pixel != (0, 0, 0) for pixel in centre_strip.getdata())


def test_double_portrait_gap_moves_frames_further_apart(tmp_path):
    first = _image(tmp_path / "portrait-gap-first.jpg", (900, 1600), (120, 70, 60))
    second = _image(tmp_path / "portrait-gap-second.jpg", (850, 1500), (50, 90, 130))
    renderer = MontageRenderer(tmp_path / "fonts")

    base = renderer.render(MontageSlide([first, second], "double_portrait", image_gap=0), "", DEFAULT_CONFIG)
    spaced = renderer.render(MontageSlide([first, second], "double_portrait", image_gap=120), "", DEFAULT_CONFIG)

    assert spaced.geometry.image_bounds[1].x > base.geometry.image_bounds[1].x
    assert spaced.geometry.image_bounds[1].y > base.geometry.image_bounds[1].y


def test_double_landscape_default_fills_two_equal_half_slide_regions(tmp_path):
    first = tmp_path / "first-wide.jpg"
    second = tmp_path / "second-wide.jpg"
    Image.new("RGB", (1600, 1000), (180, 40, 40)).save(first)
    Image.new("RGB", (1600, 1000), (40, 80, 180)).save(second)
    renderer = MontageRenderer(tmp_path / "fonts")
    slide = MontageSlide([first, second], "double_landscape", image_gap=0)
    result = renderer.render(slide, "", DEFAULT_CONFIG)
    assert len(result.geometry.image_bounds) == 2
    first_bounds, second_bounds = result.geometry.image_bounds
    assert first_bounds.width == 1080
    assert second_bounds.width == 1080
    assert first_bounds.height + second_bounds.height == 1350
    assert second_bounds.y == first_bounds.height


def test_per_image_scale_and_offsets_change_gallery_render_geometry(tmp_path):
    portrait = tmp_path / "portrait-control.jpg"
    Image.new("RGB", (800, 1400), (90, 110, 130)).save(portrait)
    renderer = MontageRenderer(tmp_path / "fonts")
    base_slide = MontageSlide([portrait], "single_portrait")
    moved_slide = MontageSlide(
        [portrait],
        "single_portrait",
        image_scale_percent=[125],
        image_offset_x=[70],
        image_offset_y=[-45],
    )
    base = renderer.render(base_slide, "", DEFAULT_CONFIG)
    moved = renderer.render(moved_slide, "", DEFAULT_CONFIG)
    assert moved.geometry.image_bounds[0].width > base.geometry.image_bounds[0].width
    assert moved.geometry.image_bounds[0].x != base.geometry.image_bounds[0].x
    assert moved.geometry.image_bounds[0].y != base.geometry.image_bounds[0].y
from dataclasses import replace


def test_gallery_border_renders_white_frame(tmp_path):
    portrait = _image(tmp_path / "border-portrait.jpg", (900, 1600), (80, 110, 140))
    renderer = MontageRenderer(tmp_path / "fonts")
    slide = MontageSlide([portrait], "single_portrait", image_border_px=8)
    result = renderer.render(slide, "", DEFAULT_CONFIG)
    bounds = result.geometry.image_bounds[0]
    sample = result.image.getpixel((bounds.x + 4, bounds.y + 4))
    assert sample == (255, 255, 255)


def test_gallery_left_watermark_inherits_slide1_style_properties(tmp_path):
    portrait = _image(tmp_path / "inherit-left.jpg", (900, 1600), (80, 90, 100))
    renderer = MontageRenderer(tmp_path / "fonts")
    cfg = replace(
        DEFAULT_CONFIG,
        left_watermark_left=42,
        left_watermark_top=65,
        left_watermark_offset_x=7,
        left_watermark_offset_y=9,
    )
    slide = MontageSlide([portrait], "single_portrait", left_watermark_enabled=True, left_watermark_text="Photo")
    result = renderer.render(slide, "", cfg)
    assert result.geometry.left_watermark.x == 49
    assert result.geometry.left_watermark.y == 74
