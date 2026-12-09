from __future__ import annotations

import re
import unicodedata
from pathlib import Path

from .text_engine import parse_highlight_phrases


def slugify(value: str, fallback: str = "export") -> str:
    normalised = unicodedata.normalize("NFKD", value)
    ascii_value = normalised.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", ascii_value).strip("_").lower()
    return slug or fallback


def seed_from_content(headline: str, highlights_raw: str) -> str:
    highlights = parse_highlight_phrases(highlights_raw)
    source = highlights[0] if highlights else headline.strip()
    first_word = source.split()[0] if source.split() else "export"
    return slugify(first_word)


def next_available_filename(output_dir: Path, category: str, seed: str, extension: str = ".png") -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    category_slug = slugify(category or "news", fallback="news")
    seed_slug = slugify(seed)
    extension = extension if extension.startswith(".") else f".{extension}"
    for index in range(1, 100_000):
        candidate = output_dir / f"{category_slug}_{seed_slug}_{index:03d}{extension.lower()}"
        if not candidate.exists():
            return candidate
    raise RuntimeError("Não foi possível encontrar um nome de ficheiro disponível.")


def next_available_slide_pair(output_dir: Path, category: str, seed: str, extension: str = ".png") -> tuple[Path, Path]:
    base = next_available_filename(output_dir, category, seed, extension)
    stem = base.stem
    extension = base.suffix
    slide1 = base.with_name(f"{stem}_slide1{extension}")
    slide2 = base.with_name(f"{stem}_slide2{extension}")
    return slide1, slide2


def next_available_slide_set(
    output_dir: Path,
    category: str,
    seed: str,
    slide_count: int,
    extension: str = ".png",
) -> list[Path]:
    """Reserve a coherent set of slide filenames sharing one sequence number."""
    output_dir.mkdir(parents=True, exist_ok=True)
    extension = extension if extension.startswith(".") else f".{extension}"
    category_slug = slugify(category or "news", fallback="news")
    seed_slug = slugify(seed)
    for index in range(1, 100_000):
        candidates = [
            output_dir / f"{category_slug}_{seed_slug}_{index:03d}_slide{number}{extension.lower()}"
            for number in range(1, slide_count + 1)
        ]
        if not any(path.exists() for path in candidates):
            return candidates
    raise RuntimeError("Não foi possível encontrar nomes disponíveis para o conjunto de slides.")
