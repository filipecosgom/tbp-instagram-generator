from __future__ import annotations

from PIL import Image, ImageDraw
import qrcode


def _make_placeholder_qr(size: int) -> Image.Image:
    """Return a neutral placeholder block used until the user fills the article URL."""
    size = max(48, int(size))
    img = Image.new("RGB", (size, size), "white")
    draw = ImageDraw.Draw(img)
    border = max(2, size // 32)
    inset = max(8, size // 10)
    draw.rectangle((0, 0, size - 1, size - 1), outline=(0, 0, 0), width=border)
    draw.rectangle((inset, inset, size - inset - 1, size - inset - 1), outline=(90, 90, 90), width=max(1, border - 1))
    # simple crossed placeholder motif
    draw.line((inset, inset, size - inset - 1, size - inset - 1), fill=(90, 90, 90), width=max(2, border))
    draw.line((size - inset - 1, inset, inset, size - inset - 1), fill=(90, 90, 90), width=max(2, border))
    label = "QR"
    bbox = draw.textbbox((0, 0), label)
    text_w = bbox[2] - bbox[0]
    text_h = bbox[3] - bbox[1]
    draw.rectangle(
        (
            size // 2 - text_w // 2 - 8,
            size // 2 - text_h // 2 - 4,
            size // 2 + text_w // 2 + 8,
            size // 2 + text_h // 2 + 4,
        ),
        fill="white",
    )
    draw.text((size // 2 - text_w // 2, size // 2 - text_h // 2), label, fill=(70, 70, 70))
    return img


def make_qr_image(url: str, size: int = 176, border: int = 2) -> Image.Image:
    """Generate a square QR code image for the supplied URL.

    If the URL is empty, a placeholder QR block is returned so Slide 2 can still
    be previewed/exported before the user finishes filling the form.
    """
    if not url or not url.strip():
        return _make_placeholder_qr(size)
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=max(1, int(border)),
    )
    qr.add_data(url.strip())
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
    if img.size != (size, size):
        img = img.resize((size, size), Image.Resampling.NEAREST)
    return img
