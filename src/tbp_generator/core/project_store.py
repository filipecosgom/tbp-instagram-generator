from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any, TypeVar

from tbp_generator.core.config import (
    DEFAULT_CONFIG,
    DEFAULT_SLIDE2_CONFIG,
    RenderConfig,
    Slide2Config,
)
from tbp_generator.models.image_item import ImageItem
from tbp_generator.models.montage_slide import MontageSlide

SCHEMA_VERSION = 8

T = TypeVar("T", RenderConfig, Slide2Config)


def _dataclass_from_mapping(data: dict[str, Any] | None, default_instance: T, cls: type[T]) -> T:
    if not data:
        return default_instance
    valid: dict[str, Any] = {}
    for field in cls.__dataclass_fields__:
        if field not in data:
            continue
        value = data[field]
        default_value = getattr(default_instance, field)
        if isinstance(default_value, tuple) and isinstance(value, list):
            value = tuple(value)
        valid[field] = value
    return cls(**valid)


def _config_from_mapping(data: dict[str, Any] | None) -> RenderConfig:
    return _dataclass_from_mapping(data, DEFAULT_CONFIG, RenderConfig)


def _slide2_config_from_mapping(data: dict[str, Any] | None) -> Slide2Config:
    return _dataclass_from_mapping(data, DEFAULT_SLIDE2_CONFIG, Slide2Config)


class ProjectStore:
    def __init__(self, autosave_dir: Path) -> None:
        self.autosave_dir = autosave_dir
        self.autosave_dir.mkdir(parents=True, exist_ok=True)
        self.autosave_path = self.autosave_dir / "current_project.autosave.json"

    def save(
        self,
        path: Path,
        items: list[ImageItem],
        output_dir: Path,
        current_index: int,
        default_config: RenderConfig,
        default_slide2_config: Slide2Config,
    ) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = self._payload(items, output_dir, current_index, default_config, default_slide2_config)
        temp = path.with_suffix(path.suffix + ".tmp")
        temp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(path)

    def load(self, path: Path) -> dict[str, Any]:
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"Não foi possível abrir o projeto: {exc}") from exc
        if not isinstance(payload, dict):
            raise ValueError("O ficheiro de projeto não contém uma estrutura válida.")
        version = int(payload.get("schema_version", 0))
        if version > SCHEMA_VERSION:
            raise ValueError(
                f"O projeto usa o schema {version}, mas esta versão da aplicação suporta até {SCHEMA_VERSION}."
            )
        return self._normalise_payload(payload)

    def save_autosave(
        self,
        items: list[ImageItem],
        output_dir: Path,
        current_index: int,
        default_config: RenderConfig,
        default_slide2_config: Slide2Config,
        source_project: Path | None,
    ) -> None:
        payload = self._payload(items, output_dir, current_index, default_config, default_slide2_config)
        payload["source_project"] = str(source_project) if source_project else None
        temp = self.autosave_path.with_suffix(".tmp")
        temp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(self.autosave_path)

    def has_recoverable_autosave(self, project_path: Path | None = None) -> bool:
        if not self.autosave_path.exists():
            return False
        if project_path is None or not project_path.exists():
            return True
        try:
            return self.autosave_path.stat().st_mtime_ns > project_path.stat().st_mtime_ns
        except OSError:
            return True

    def load_autosave(self) -> dict[str, Any]:
        return self.load(self.autosave_path)

    def clear_autosave(self) -> None:
        self.autosave_path.unlink(missing_ok=True)

    def _payload(
        self,
        items: list[ImageItem],
        output_dir: Path,
        current_index: int,
        default_config: RenderConfig,
        default_slide2_config: Slide2Config,
    ) -> dict[str, Any]:
        return {
            "schema_version": SCHEMA_VERSION,
            "output_dir": str(output_dir),
            "current_index": current_index,
            "default_config": asdict(default_config),
            "default_slide2_config": asdict(default_slide2_config),
            "items": [
                {
                    "path": str(item.path),
                    "category": item.category,
                    "headline": item.headline,
                    "highlights": item.highlights,
                    "checked": item.checked,
                    "article_url": item.article_url,
                    "summary_text": item.summary_text,
                    "slide2_enabled": item.slide2_enabled,
                    "author_credit": item.author_credit,
                    "render_config": asdict(item.render_config),
                    "slide2_config": asdict(item.slide2_config),
                    "asset_role": item.asset_role,
                    "slide2_use_slide1_headline": item.slide2_use_slide1_headline,
                    "slide2_headline": item.slide2_headline,
                    "montage_slides": [
                        {
                            "image_paths": [str(path) for path in slide.image_paths],
                            "layout": slide.layout,
                            "left_watermark_enabled": slide.left_watermark_enabled,
                            "left_watermark_text": slide.left_watermark_text,
                            "image_gap": slide.image_gap,
                            "image_border_px": slide.image_border_px,
                            "image_scale_percent": list(slide.image_scale_percent),
                            "image_offset_x": list(slide.image_offset_x),
                            "image_offset_y": list(slide.image_offset_y),
                            "selected_image_index": slide.selected_image_index,
                        }
                        for slide in item.montage_slides
                    ],
                }
                for item in items
            ],
        }

    def _normalise_payload(self, payload: dict[str, Any]) -> dict[str, Any]:
        items: list[dict[str, Any]] = []
        for raw in payload.get("items", []):
            if not isinstance(raw, dict):
                continue
            items.append(
                {
                    "path": Path(str(raw.get("path", ""))),
                    "category": str(raw.get("category", "NEWS")),
                    "headline": str(raw.get("headline", "")),
                    "highlights": str(raw.get("highlights", "")),
                    "checked": bool(raw.get("checked", True)),
                    "article_url": str(raw.get("article_url", "")),
                    "summary_text": str(raw.get("summary_text", "")),
                    "slide2_enabled": bool(raw.get("slide2_enabled", True)),
                    "author_credit": str(raw.get("author_credit", "")),
                    "render_config": _config_from_mapping(raw.get("render_config")),
                    "slide2_config": _slide2_config_from_mapping(raw.get("slide2_config")),
                    "asset_role": str(raw.get("asset_role", "gallery")),
                    "slide2_use_slide1_headline": bool(raw.get("slide2_use_slide1_headline", True)),
                    "slide2_headline": str(raw.get("slide2_headline", "")),
                    "montage_slides": [
                        MontageSlide(
                            image_paths=[Path(str(value)) for value in slide.get("image_paths", [])],
                            layout=str(slide.get("layout", "single_portrait")),
                            left_watermark_enabled=bool(slide.get("left_watermark_enabled", True)),
                            left_watermark_text=str(slide.get("left_watermark_text", "")),
                            image_gap=max(0, int(slide.get("image_gap", 0))),
                            image_border_px=max(0, int(slide.get("image_border_px", 0))),
                            image_scale_percent=[int(v) for v in slide.get("image_scale_percent", [])],
                            image_offset_x=[int(v) for v in slide.get("image_offset_x", [])],
                            image_offset_y=[int(v) for v in slide.get("image_offset_y", [])],
                            selected_image_index=max(0, int(slide.get("selected_image_index", 0))),
                        )
                        for slide in raw.get("montage_slides", [])
                        if isinstance(slide, dict)
                    ],
                }
            )
        return {
            "schema_version": int(payload.get("schema_version", 0)),
            "output_dir": Path(str(payload.get("output_dir", ""))) if payload.get("output_dir") else None,
            "current_index": int(payload.get("current_index", 0)),
            "default_config": _config_from_mapping(payload.get("default_config")),
            "default_slide2_config": _slide2_config_from_mapping(payload.get("default_slide2_config")),
            "items": items,
            "source_project": Path(str(payload["source_project"])) if payload.get("source_project") else None,
        }
