from PIL import Image

from tbp_generator.core.image_processing import prepare_canvas_image


def test_16_9_foreground_fills_canvas_height_and_is_cropped_horizontally():
    source = Image.new("RGB", (1920, 1080), "blue")
    result = prepare_canvas_image(source, (1080, 1350), blur_radius=4, background_darken_alpha=50)

    assert result.image.size == (1080, 1350)
    assert result.foreground_height == 1350
    assert result.foreground_width == 2400
    assert result.foreground_cropped_horizontally
    assert not result.foreground_has_side_gaps


def test_portrait_foreground_fills_canvas_height_and_keeps_blurred_side_gaps():
    source = Image.new("RGB", (800, 1600), "blue")
    result = prepare_canvas_image(source, (1080, 1350), blur_radius=4, background_darken_alpha=50)

    assert result.image.size == (1080, 1350)
    assert result.foreground_height == 1350
    assert result.foreground_width == 675
    assert not result.foreground_cropped_horizontally
    assert result.foreground_has_side_gaps


def test_square_foreground_is_top_anchored_and_centre_cropped():
    source = Image.new("RGB", (1000, 1000), "blue")
    result = prepare_canvas_image(source, (1080, 1350), blur_radius=4, background_darken_alpha=50)

    assert result.foreground_height == 1350
    assert result.foreground_width == 1350
    assert result.foreground_cropped_horizontally
    assert not result.foreground_has_side_gaps


def test_foreground_scale_and_offsets_are_applied_without_axis_distortion():
    source = Image.new("RGB", (1000, 500), "blue")
    result = prepare_canvas_image(
        source,
        (1080, 1350),
        blur_radius=0,
        background_darken_alpha=0,
        image_scale_percent=80,
        image_offset_x=25,
        image_offset_y=-30,
    )

    assert result.foreground_height == 1080
    assert result.foreground_width == 2160
    assert result.foreground_x == (1080 - 2160) // 2 + 25
    assert result.foreground_y == -30
    assert result.foreground_width / result.foreground_height == 2.0
