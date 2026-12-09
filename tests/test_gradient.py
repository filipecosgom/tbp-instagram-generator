from tbp_generator.core.gradient import create_black_gradient


def test_gradient_key_stops():
    gradient = create_black_gradient(2, 101, ((0.0, 0), (0.55, 0), (0.65, 153), (0.85, 255), (1.0, 255)))
    assert gradient.getpixel((0, 0))[3] == 0
    assert gradient.getpixel((0, 55))[3] == 0
    assert 145 <= gradient.getpixel((0, 65))[3] <= 160
    assert gradient.getpixel((0, 85))[3] == 255
    assert gradient.getpixel((0, 100))[3] == 255
