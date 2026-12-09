from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageCms


def srgb_profile_bytes() -> bytes | None:
    try:
        profile = ImageCms.createProfile("sRGB")
        return ImageCms.ImageCmsProfile(profile).tobytes()
    except Exception:
        return None


def save_png_srgb(image: Image.Image, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    rgb = image.convert("RGB")
    kwargs: dict[str, object] = {"format": "PNG", "compress_level": 6, "optimize": False}
    profile = srgb_profile_bytes()
    if profile:
        kwargs["icc_profile"] = profile
    rgb.save(destination, **kwargs)
