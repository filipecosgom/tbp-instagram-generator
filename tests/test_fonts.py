from tbp_generator.core.fonts import FontResolver


def test_exact_user_font_filenames_are_detected(tmp_path):
    filenames = (
        "BigShoulders-Bold.ttf",
        "Poppins-SemiBold.ttf",
        "Serithai-Regular.ttf",
    )
    for filename in filenames:
        (tmp_path / filename).write_bytes(b"")

    resolver = FontResolver(tmp_path)

    assert resolver.resolve("headline").path.name == "BigShoulders-Bold.ttf"
    assert resolver.resolve("category").path.name == "Poppins-SemiBold.ttf"
    assert resolver.resolve("sans").path.name == "Poppins-SemiBold.ttf"
    assert resolver.resolve("watermark").path.name == "Serithai-Regular.ttf"


def test_font_catalog_exposes_selectable_keys(tmp_path):
    import shutil
    from pathlib import Path

    system_font = Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')
    if not system_font.exists():
        return
    shutil.copy(system_font, tmp_path / 'Headline-Medium.ttf')
    shutil.copy(system_font, tmp_path / 'CTA-Regular.ttf')

    resolver = FontResolver(tmp_path)
    options = resolver.available_fonts()

    keys = {choice.key for choice in options}
    assert 'headlinemediumttf' in keys
    assert 'ctaregularttf' in keys
    assert resolver.find_choice('headlinemediumttf') is not None
