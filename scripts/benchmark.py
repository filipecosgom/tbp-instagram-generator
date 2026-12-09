"""Time Slide 1, Slide 2, gallery montage and a full export set.

Usage (from the repo root, venv active):
    python scripts/benchmark.py [--image PHOTO.jpg] [--repeat 5]

"cold" builds a new renderer per call (what PreviewWorker does today);
"warm" reuses one renderer (what a long-lived preview renderer would do).
Without --image a synthetic 6000x4000 JPEG stands in for a camera photo.
"""

from __future__ import annotations

import argparse
import statistics
import tempfile
import time
from pathlib import Path

from PIL import Image

import tbp_generator
from tbp_generator.core.config import DEFAULT_CONFIG
from tbp_generator.core.exporter import save_png_srgb
from tbp_generator.core.montage_renderer import MontageRenderer
from tbp_generator.core.renderer import ArtworkRenderer
from tbp_generator.core.slide2_renderer import Slide2Renderer
from tbp_generator.models.montage_slide import MontageSlide

FONTS = Path(tbp_generator.__file__).parent / "assets" / "fonts"
HEADLINE = "ANALEPSY REVEAL NEW BAND LINEUP AHEAD OF EUROPEAN TOUR"
HIGHLIGHTS = "ANALEPSY"
SUMMARY = ("The Portuguese death metal band announced two new members and a run of dates across Europe. " * 3).strip()


def synthetic_photo(folder: Path) -> Path:
    path = folder / "synthetic.jpg"
    Image.effect_noise((6000, 4000), 64).convert("RGB").save(path, quality=90)
    return path


def median_ms(fn, repeat: int) -> float:
    times = []
    for _ in range(repeat):
        start = time.perf_counter()
        fn()
        times.append((time.perf_counter() - start) * 1000)
    return statistics.median(times)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--image", type=Path, help="photo to render (default: synthetic 6000x4000 JPEG)")
    parser.add_argument("--repeat", type=int, default=5)
    args = parser.parse_args()

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        photo = args.image or synthetic_photo(tmp_dir)
        cfg = DEFAULT_CONFIG
        montage = MontageSlide([photo, photo], "double_landscape")

        def slide1(r=None):
            return (r or ArtworkRenderer(FONTS)).render(photo, HEADLINE, HIGHLIGHTS, "NEWS", config=cfg)

        def slide2(r=None):
            return (r or Slide2Renderer(FONTS)).render(
                photo, HEADLINE, HIGHLIGHTS, SUMMARY, "https://theblackplanet.org/x", "Photo Credit", config=cfg
            )

        def gallery(r=None):
            return (r or MontageRenderer(FONTS)).render(montage, "Photo Credit", cfg)

        def export_set():
            images = [slide1().image, slide2().image, gallery().image]
            for n, image in enumerate(images, start=1):
                save_png_srgb(image, tmp_dir / f"slide{n}.png")

        warm1, warm2, warm3 = ArtworkRenderer(FONTS), Slide2Renderer(FONTS), MontageRenderer(FONTS)
        slide1(warm1), slide2(warm2), gallery(warm3)  # prime caches

        png = slide1().image
        rows = [
            ("slide1 cold", median_ms(slide1, args.repeat)),
            ("slide1 warm", median_ms(lambda: slide1(warm1), args.repeat)),
            ("slide2 cold", median_ms(slide2, args.repeat)),
            ("slide2 warm", median_ms(lambda: slide2(warm2), args.repeat)),
            ("gallery cold", median_ms(gallery, args.repeat)),
            ("gallery warm", median_ms(lambda: gallery(warm3), args.repeat)),
            ("png save", median_ms(lambda: save_png_srgb(png, tmp_dir / "save.png"), args.repeat)),
            ("export set (3 slides)", median_ms(export_set, args.repeat)),
        ]
        with Image.open(photo) as im:
            size = im.size

    print(f"photo: {photo.name} {size[0]}x{size[1]}, median of {args.repeat}, Pillow {Image.__version__}")
    for name, ms in rows:
        print(f"  {name:<24}{ms:>9.1f} ms")


if __name__ == "__main__":
    main()
