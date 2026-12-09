from __future__ import annotations

from PIL import Image


def _interpolate_alpha(position: float, stops: tuple[tuple[float, int], ...]) -> int:
    if position <= stops[0][0]:
        return stops[0][1]
    if position >= stops[-1][0]:
        return stops[-1][1]
    for (left_pos, left_alpha), (right_pos, right_alpha) in zip(stops, stops[1:]):
        if left_pos <= position <= right_pos:
            span = right_pos - left_pos
            if span <= 0:
                return right_alpha
            ratio = (position - left_pos) / span
            return round(left_alpha + (right_alpha - left_alpha) * ratio)
    return stops[-1][1]


def create_black_gradient(
    width: int,
    height: int,
    stops: tuple[tuple[float, int], ...],
) -> Image.Image:
    """Create a transparent-to-black vertical overlay from top to bottom."""
    if width <= 0 or height <= 0:
        raise ValueError("Gradient dimensions must be positive.")
    if not stops:
        raise ValueError("At least one gradient stop is required.")

    sorted_stops = tuple(sorted(stops, key=lambda item: item[0]))
    row = Image.new("RGBA", (1, height))
    pixels = row.load()
    denominator = max(1, height - 1)
    for y in range(height):
        alpha = _interpolate_alpha(y / denominator, sorted_stops)
        pixels[0, y] = (0, 0, 0, alpha)
    return row.resize((width, height))
