from pathlib import Path

from PIL import Image

from tbp_generator.core.validation import validate_item


def test_empty_headline_is_error(tmp_path):
    image_path = tmp_path / "source.png"
    Image.new("RGB", (100, 100)).save(image_path)
    result = validate_item(image_path, "   ", "", "NEWS")
    assert not result.is_valid
    assert any("headline" in error.casefold() for error in result.errors)


def test_missing_highlight_is_warning(tmp_path):
    image_path = tmp_path / "source.png"
    Image.new("RGB", (100, 100)).save(image_path)
    result = validate_item(image_path, "VALID HEADLINE", "MISSING", "NEWS")
    assert result.is_valid
    assert any("MISSING" in warning for warning in result.warnings)


def test_missing_category_falls_back_with_warning(tmp_path):
    image_path = tmp_path / "source.png"
    Image.new("RGB", (100, 100)).save(image_path)
    result = validate_item(image_path, "VALID HEADLINE", "", "")
    assert result.is_valid
    assert result.warnings


def test_partial_word_highlight_is_warned(tmp_path):
    image_path = tmp_path / "source.png"
    Image.new("RGB", (100, 100)).save(image_path)
    result = validate_item(image_path, "BEHEMOTH COVERS VENOM'S SONG", "VENOM", "NEWS")
    assert any("VENOM" in warning for warning in result.warnings)


def test_export_placeholders_are_errors():
    from tbp_generator.core.validation import validate_export_placeholders

    assert len(validate_export_placeholders("", "", "", "")) == 4
    assert validate_export_placeholders("H", "S", "https://theblackplanet.org/x", "Name") == ()
