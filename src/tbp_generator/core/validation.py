from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

from .config import SUPPORTED_IMAGE_EXTENSIONS
from .text_engine import apply_highlights, parse_highlight_phrases


@dataclass(frozen=True, slots=True)
class ValidationResult:
    errors: tuple[str, ...]
    warnings: tuple[str, ...]

    @property
    def is_valid(self) -> bool:
        return not self.errors


def validate_item(image_path: Path, headline: str, highlights_raw: str, category: str) -> ValidationResult:
    errors: list[str] = []
    warnings: list[str] = []

    if not image_path.exists() or not image_path.is_file():
        errors.append("O ficheiro de imagem não existe.")
    elif image_path.suffix.lower() not in SUPPORTED_IMAGE_EXTENSIONS:
        errors.append(f"Formato de imagem não suportado: {image_path.suffix}")

    if not headline.strip():
        errors.append("A headline está vazia.")

    if not category.strip():
        warnings.append("A categoria está vazia; será utilizada NEWS.")

    for phrase in parse_highlight_phrases(highlights_raw):
        matched = any(token.highlighted for line in apply_highlights(headline, [phrase]) for token in line)
        if not matched:
            warnings.append(f"O destaque '{phrase}' não corresponde a palavras inteiras da headline e não será aplicado.")

    return ValidationResult(tuple(errors), tuple(warnings))


def validate_slide2_preview_context(image_path: Path) -> ValidationResult:
    """Permissive validation for Slide 2 preview.

    Slide 2 should be renderable immediately after the image is selected, even if
    the headline, summary or article URL are still empty.
    """
    errors: list[str] = []
    if not image_path.exists() or not image_path.is_file():
        errors.append("O ficheiro de imagem não existe.")
    elif image_path.suffix.lower() not in SUPPORTED_IMAGE_EXTENSIONS:
        errors.append(f"Formato de imagem não suportado: {image_path.suffix}")
    return ValidationResult(tuple(errors), ())


def validate_slide2_content(article_url: str, summary_text: str, slide2_enabled: bool = True) -> ValidationResult:
    """Soft validation for Slide 2 content.

    Missing or incomplete fields should no longer block generation. Instead, the
    app renders placeholder/partial content and surfaces warnings so the user can
    continue editing progressively.
    """
    warnings: list[str] = []
    if not slide2_enabled:
        return ValidationResult((), ())

    cleaned_url = article_url.strip()
    cleaned_summary = summary_text.strip()

    if not cleaned_url:
        warnings.append("O URL do artigo do Slide 2 ainda não foi preenchido; será mostrado um QR placeholder.")
    else:
        parsed = urlparse(cleaned_url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            warnings.append("O URL do artigo do Slide 2 parece inválido; confirme antes de exportar.")

    if not cleaned_summary:
        warnings.append("O resumo da notícia do Slide 2 ainda não foi preenchido.")
    else:
        if len(cleaned_summary) < 140:
            warnings.append("O resumo do Slide 2 é bastante curto; confirme se o conteúdo é suficiente.")
        if len(cleaned_summary) > 1400:
            warnings.append("O resumo do Slide 2 é longo; a composição pode ficar densa.")

    return ValidationResult((), tuple(warnings))


def validate_export_placeholders(
    slide2_headline: str,
    summary_text: str,
    article_url: str,
    photographer: str,
) -> tuple[str, ...]:
    """Errors for content that would otherwise export as visible placeholder text."""
    errors: list[str] = []
    if not slide2_headline.strip():
        errors.append("A headline do Slide 2 está vazia (seria exportado 'INSERT HEADLINE').")
    if not summary_text.strip():
        errors.append("O resumo do Slide 2 está vazio (seria exportado texto placeholder).")
    parsed = urlparse(article_url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        errors.append("O URL do artigo está vazio ou inválido (o QR seria um placeholder).")
    if not photographer.strip():
        errors.append("Falta o crédito do fotógrafo (seria exportado 'PHOTOGRAPHER').")
    return tuple(errors)
