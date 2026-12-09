from __future__ import annotations

import os
from functools import lru_cache
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from PIL import ImageFont


@lru_cache(maxsize=None)
def _font_identity(path: str) -> tuple[str, str]:
    """(family, style) of a font file; cached because opening fonts is the slow part."""
    try:
        family, style = ImageFont.truetype(path, size=24).getname()
        return family or Path(path).stem, style or "Regular"
    except OSError:
        return Path(path).stem, "Regular"


@lru_cache(maxsize=None)
def get_font_resolver(fonts_dir: Path) -> "FontResolver":
    """One resolver per fonts folder, shared by every renderer (read-only after init)."""
    return FontResolver(fonts_dir)


@dataclass(frozen=True, slots=True)
class FontChoice:
    key: str
    family: str
    style: str
    path: Path

    @property
    def display_name(self) -> str:
        family = self.family or self.path.stem
        style = self.style or "Regular"
        return f"{family} — {style}"


@dataclass(frozen=True, slots=True)
class ResolvedFont:
    path: Path
    is_fallback: bool
    role: str
    label: str

    @property
    def warning(self) -> str | None:
        if not self.is_fallback:
            return None
        return f"A fonte principal para '{self.role}' não foi encontrada; foi utilizada '{self.label}'."


class FontResolver:
    """Resolve project fonts first, then safe cross-platform fallbacks."""

    HEADLINE_HINTS = ("bigshouldersdisplay", "big-shoulders-display", "big_shoulders_display", "bigshoulders", "big-shoulders", "big_shoulders")
    WATERMARK_HINTS = ("serithai", "seri-thai", "seri_thai")
    SANS_HINTS = ("poppins", "inter", "lato", "segoeui", "arial")

    def __init__(self, fonts_dir: Path) -> None:
        self.fonts_dir = fonts_dir
        self.fonts_dir.mkdir(parents=True, exist_ok=True)
        self._font_files = self._discover_font_files()
        self._font_choices = self._build_font_choices(self._font_files)

    def _discover_font_files(self) -> list[Path]:
        extensions = {".ttf", ".otf", ".ttc"}
        return sorted(
            (p for p in self.fonts_dir.rglob("*") if p.is_file() and p.suffix.lower() in extensions),
            key=lambda p: p.name.casefold(),
        )

    @staticmethod
    def _normalise_name(value: str | Path) -> str:
        if isinstance(value, Path):
            value = value.stem
        return "".join(ch for ch in str(value).casefold() if ch.isalnum())

    def _build_font_choices(self, paths: list[Path]) -> list[FontChoice]:
        choices: list[FontChoice] = []
        for path in paths:
            family, style = self._extract_font_identity(path)
            key = self._normalise_name(path.name)
            choices.append(FontChoice(key=key, family=family, style=style, path=path))
        return choices

    @staticmethod
    def _extract_font_identity(path: Path) -> tuple[str, str]:
        return _font_identity(str(path))

    def available_fonts(self) -> list[FontChoice]:
        return list(self._font_choices)

    def find_choice(self, key_or_label: str | None) -> FontChoice | None:
        if not key_or_label or key_or_label == "Auto":
            return None
        needle = self._normalise_name(key_or_label)
        for choice in self._font_choices:
            if needle in {choice.key, self._normalise_name(choice.display_name), self._normalise_name(choice.path.name)}:
                return choice
        return None

    def _match_project_font(self, hints: Iterable[str], prefer_bold: bool = False) -> Path | None:
        normalised_hints = tuple(self._normalise_name(h) for h in hints)
        candidates: list[Path] = []
        for path in self._font_files:
            stem = self._normalise_name(path)
            if any(hint in stem for hint in normalised_hints):
                candidates.append(path)
        if not candidates:
            return None
        if prefer_bold:
            bold = [p for p in candidates if any(term in p.stem.casefold() for term in ("bold", "black", "heavy", "extra"))]
            if bold:
                return bold[0]
        return candidates[0]

    @staticmethod
    def _system_candidates(role: str) -> list[Path]:
        windir = Path(os.environ.get("WINDIR", r"C:\Windows"))
        if role == "headline":
            names = [
                windir / "Fonts" / "bahnschrift.ttf",
                windir / "Fonts" / "arialnb.ttf",
                Path("/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf"),
                Path("/usr/share/fonts/truetype/lato/Lato-Heavy.ttf"),
            ]
        elif role == "watermark":
            names = [
                windir / "Fonts" / "segoeui.ttf",
                windir / "Fonts" / "arial.ttf",
                Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
                Path("/usr/share/fonts/truetype/lato/Lato-Regular.ttf"),
            ]
        else:
            names = [
                windir / "Fonts" / "segoeui.ttf",
                windir / "Fonts" / "arial.ttf",
                Path("/usr/share/fonts/opentype/inter/InterDisplay-Medium.otf"),
                Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
                Path("/usr/share/fonts/truetype/lato/Lato-Regular.ttf"),
            ]
        return names

    def resolve(self, role: str, preferred: str | None = None) -> ResolvedFont:
        role = role.casefold()

        if preferred:
            choice = self.find_choice(preferred)
            if choice is not None:
                return ResolvedFont(choice.path, False, role, choice.display_name)

        if role == "headline":
            project = self._match_project_font(self.HEADLINE_HINTS, prefer_bold=True)
        elif role == "watermark":
            project = self._match_project_font(self.WATERMARK_HINTS)
        else:
            project = self._match_project_font(self.SANS_HINTS, prefer_bold=(role == "category"))

        if project:
            family, style = self._extract_font_identity(project)
            return ResolvedFont(project, False, role, f"{family} — {style}")

        for candidate in self._system_candidates(role):
            if candidate.exists():
                family, style = self._extract_font_identity(candidate)
                return ResolvedFont(candidate, True, role, f"{family} — {style}")

        raise FileNotFoundError(
            f"Não foi encontrada uma fonte utilizável para '{role}'. Coloque ficheiros TTF/OTF em {self.fonts_dir}."
        )

    @staticmethod
    def load(resolved: ResolvedFont, size: int) -> ImageFont.FreeTypeFont:
        font = ImageFont.truetype(str(resolved.path), size=size)
        if resolved.role == "headline":
            try:
                names = font.get_variation_names()
                preferred = next(
                    (name for name in names if any(weight in name.decode("utf-8", "ignore").casefold() for weight in ("bold", "black", "heavy"))),
                    None,
                )
                if preferred is not None:
                    font.set_variation_by_name(preferred)
            except (AttributeError, OSError, StopIteration):
                pass
        return font
