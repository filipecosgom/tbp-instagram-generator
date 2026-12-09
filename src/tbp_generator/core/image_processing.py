from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageEnhance, ImageFilter, ImageOps


@dataclass(frozen=True, slots=True)
class PreparedImage:
    image: Image.Image
    foreground_width: int
    foreground_height: int
    foreground_x: int
    foreground_y: int
    foreground_cropped_horizontally: bool
    foreground_has_side_gaps: bool


def load_source_image(path: Path) -> Image.Image:
    try:
        with Image.open(path) as source:
            image = ImageOps.exif_transpose(source)
            return image.convert("RGB")
    except Exception as exc:  # Pillow exposes many format-specific exceptions.
        raise ValueError(f"Não foi possível abrir a imagem '{path.name}': {exc}") from exc


def _cover(image: Image.Image, size: tuple[int, int], offset_x: int = 0, offset_y: int = 0) -> Image.Image:
    target_w, target_h = size
    source_w, source_h = image.size
    scale = max(target_w / source_w, target_h / source_h)
    resized = image.resize((round(source_w * scale), round(source_h * scale)), Image.Resampling.LANCZOS)
    max_left = max(0, resized.width - target_w)
    max_top = max(0, resized.height - target_h)
    left = max(0, min(max_left, (resized.width - target_w) // 2 - int(offset_x)))
    top = max(0, min(max_top, (resized.height - target_h) // 2 - int(offset_y)))
    return resized.crop((left, top, left + target_w, top + target_h))


def create_blurred_background(
    source: Image.Image,
    canvas_size: tuple[int, int],
    blur_radius: int,
    background_darken_alpha: int,
    offset_x: int = 0,
    offset_y: int = 0,
) -> Image.Image:
    """Create the reusable blurred background layer for an artwork."""
    blurred = _cover(source, canvas_size, offset_x, offset_y).filter(ImageFilter.GaussianBlur(max(0, blur_radius)))
    if background_darken_alpha > 0:
        darkness = max(0.0, min(1.0, 1.0 - background_darken_alpha / 255.0))
        blurred = ImageEnhance.Brightness(blurred).enhance(darkness)
    return blurred


def resize_foreground_to_canvas_height(
    source: Image.Image,
    canvas_height: int,
    image_scale_percent: int = 100,
) -> Image.Image:
    """Resize the foreground proportionally; 100% equals the full canvas height."""
    if source.width <= 0 or source.height <= 0:
        raise ValueError("A imagem de origem tem dimensões inválidas.")
    if image_scale_percent <= 0:
        raise ValueError("A escala da imagem principal tem de ser superior a 0%.")

    base_scale = canvas_height / source.height
    scale = base_scale * (image_scale_percent / 100.0)
    foreground_w = max(1, round(source.width * scale))
    foreground_h = max(1, round(source.height * scale))
    return source.resize((foreground_w, foreground_h), Image.Resampling.LANCZOS)


def _paste_clipped(background: Image.Image, foreground: Image.Image, x: int, y: int) -> None:
    """Paste an RGB foreground while safely clipping negative/out-of-canvas coordinates."""
    canvas_w, canvas_h = background.size
    left = max(0, x)
    top = max(0, y)
    right = min(canvas_w, x + foreground.width)
    bottom = min(canvas_h, y + foreground.height)
    if right <= left or bottom <= top:
        return

    crop_left = left - x
    crop_top = top - y
    crop_right = crop_left + (right - left)
    crop_bottom = crop_top + (bottom - top)
    visible = foreground.crop((crop_left, crop_top, crop_right, crop_bottom))
    background.paste(visible, (left, top))


def compose_canvas_image(
    blurred_background: Image.Image,
    foreground: Image.Image,
    canvas_size: tuple[int, int],
    image_offset_x: int = 0,
    image_offset_y: int = 0,
) -> PreparedImage:
    """Compose cached layers with the requested foreground offset."""
    canvas_w, _canvas_h = canvas_size
    base = blurred_background.copy()
    x = (canvas_w - foreground.width) // 2 + image_offset_x
    y = image_offset_y
    _paste_clipped(base, foreground, x, y)

    return PreparedImage(
        image=base,
        foreground_width=foreground.width,
        foreground_height=foreground.height,
        foreground_x=x,
        foreground_y=y,
        foreground_cropped_horizontally=x < 0 or x + foreground.width > canvas_w,
        foreground_has_side_gaps=x > 0 or x + foreground.width < canvas_w,
    )


def prepare_canvas_image(
    source: Image.Image,
    canvas_size: tuple[int, int],
    blur_radius: int,
    background_darken_alpha: int,
    image_scale_percent: int = 100,
    image_offset_x: int = 0,
    image_offset_y: int = 0,
) -> PreparedImage:
    """
    Prepare a blurred cover background plus a controllable foreground image.

    At 100%, the foreground is resized proportionally until its height exactly
    matches the canvas height. It is centred horizontally and anchored to the
    top. The scale and X/Y offsets can then be adjusted without ever stretching
    one axis independently.
    """
    canvas_w, canvas_h = canvas_size
    if canvas_w <= 0 or canvas_h <= 0:
        raise ValueError("O canvas tem dimensões inválidas.")

    background = create_blurred_background(
        source,
        canvas_size,
        blur_radius,
        background_darken_alpha,
    )
    foreground = resize_foreground_to_canvas_height(source, canvas_h, image_scale_percent)
    return compose_canvas_image(
        background,
        foreground,
        canvas_size,
        image_offset_x,
        image_offset_y,
    )
