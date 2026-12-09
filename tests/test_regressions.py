from __future__ import annotations

from pathlib import Path

from PIL import Image

from tbp_generator.core.config import DEFAULT_CONFIG
from tbp_generator.core.filename_builder import next_available_slide_set
from tbp_generator.core.montage import image_orientation
from tbp_generator.core.montage_renderer import MontageRenderer
from tbp_generator.core.renderer import ArtworkRenderer
from tbp_generator.core.slide2_renderer import Slide2Renderer
from tbp_generator.models.montage_slide import MontageSlide

FONTS = Path(__file__).resolve().parent.parent / "src" / "tbp_generator" / "assets" / "fonts"


def _photo(tmp_path: Path, size=(1200, 800)) -> Path:
    path = tmp_path / "p.jpg"
    Image.new("RGB", size, (60, 60, 60)).save(path)
    return path


def test_descenders_are_not_clipped():
    renderer = ArtworkRenderer(FONTS)
    font = renderer._font(renderer._resolve_font_for_config("cta_domain", DEFAULT_CONFIG), 39)
    img, _w, _h = renderer._render_char_sequence([(c, (255, 255, 255)) for c in "gpy"], font)
    assert img.getchannel("A").getbbox()[3] < img.height  # transparent row left below the glyphs


def test_exif_rotated_photo_is_portrait(tmp_path):
    path = tmp_path / "rot.jpg"
    exif = Image.Exif()
    exif[0x0112] = 6
    Image.new("RGB", (1200, 800)).save(path, exif=exif)
    assert image_orientation(path) == "portrait"


def test_slide_set_numbering_is_gapless_and_collision_free(tmp_path):
    first = next_available_slide_set(tmp_path, "news", "x", 3)
    assert [p.name for p in first] == ["news_x_001_slide1.png", "news_x_001_slide2.png", "news_x_001_slide3.png"]
    first[0].write_bytes(b"")
    assert next_available_slide_set(tmp_path, "news", "x", 2)[0].name == "news_x_002_slide1.png"


def test_right_handle_is_identical_on_every_slide(tmp_path):
    photo = _photo(tmp_path)
    s1 = ArtworkRenderer(FONTS).render(photo, "H", "", "NEWS").geometry.watermark
    s2 = Slide2Renderer(FONTS).render(photo, "H", "", "S", "https://x.org", "A").geometry.watermark
    g = MontageRenderer(FONTS).render(MontageSlide([photo], "single_landscape"), "A", DEFAULT_CONFIG).geometry.right_watermark
    assert (s1.x, s1.y, s1.width, s1.height) == (s2.x, s2.y, s2.width, s2.height) == (g.x, g.y, g.width, g.height)
