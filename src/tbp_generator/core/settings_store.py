from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

from tbp_generator.core.config import DEFAULT_CONFIG, RenderConfig


def builtin_presets() -> dict[str, RenderConfig]:
    return {
        "Predefinição padrão": DEFAULT_CONFIG,
        "TBP Slim Headline": RenderConfig(
            headline_tracking=2,
            headline_scale_x_percent=84,
            headline_scale_y_percent=112,
            category_font_size=44,
            cta_font_size=36,
            cta_bottom_margin=50,
        ),
        "TBP Slim + Tight CTA": RenderConfig(
            headline_tracking=1,
            headline_scale_x_percent=84,
            headline_scale_y_percent=110,
            headline_to_cta_gap=20,
            cta_font_size=36,
            cta_gap=30,
            cta_bottom_margin=46,
        ),
        "TBP Report Compact": RenderConfig(
            category_center_y=824,
            category_font_size=46,
            divider_y=878,
            headline_tracking=1,
            headline_scale_x_percent=86,
            headline_scale_y_percent=108,
            headline_to_cta_gap=20,
            cta_font_size=37,
            cta_gap=34,
            cta_bottom_margin=46,
        ),
    }


class SettingsStore:
    def __init__(self, root_dir: Path) -> None:
        self.root_dir = root_dir
        self.root_dir.mkdir(parents=True, exist_ok=True)
        self.user_presets_path = self.root_dir / "presets.json"
        self.session_path = self.root_dir / "session.json"
        self.startup_default_path = self.root_dir / "startup_default.json"

    @staticmethod
    def _config_from_mapping(data: dict | None) -> RenderConfig:
        if not data:
            return DEFAULT_CONFIG
        valid: dict[str, object] = {}
        for field in RenderConfig.__dataclass_fields__:
            if field not in data:
                continue
            value = data[field]
            default_value = getattr(DEFAULT_CONFIG, field)
            # JSON serialises tuples (notably RGB colours) as arrays. Restore
            # their immutable tuple form before constructing RenderConfig so
            # the frozen dataclass remains hashable for renderer cache keys.
            if isinstance(default_value, tuple) and isinstance(value, list):
                value = tuple(value)
            valid[field] = value
        return RenderConfig(**valid)

    @staticmethod
    def _config_to_mapping(config: RenderConfig) -> dict:
        return asdict(config)

    def list_presets(self) -> list[str]:
        names = list(builtin_presets().keys())
        names.extend(sorted(self._load_user_preset_map().keys(), key=str.casefold))
        return names

    def is_builtin_preset(self, name: str) -> bool:
        return name in builtin_presets()

    def load_preset(self, name: str) -> RenderConfig | None:
        if name in builtin_presets():
            return builtin_presets()[name]
        data = self._load_user_preset_map().get(name)
        return self._config_from_mapping(data) if data else None

    def save_user_preset(self, name: str, config: RenderConfig) -> None:
        name = name.strip()
        if not name:
            raise ValueError("O nome do preset não pode estar vazio.")
        if self.is_builtin_preset(name):
            raise ValueError("Não é possível substituir um preset incorporado. Escolha outro nome.")
        data = self._load_user_preset_map()
        data[name] = self._config_to_mapping(config)
        payload = {"schema_version": 1, "presets": data}
        self.user_presets_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def delete_user_preset(self, name: str) -> bool:
        if self.is_builtin_preset(name):
            return False
        data = self._load_user_preset_map()
        existed = name in data
        if existed:
            data.pop(name, None)
            payload = {"schema_version": 1, "presets": data}
            self.user_presets_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return existed

    def load_last_used(self) -> RenderConfig | None:
        return self._load_single_config_file(self.session_path)

    def save_last_used(self, config: RenderConfig) -> None:
        self._save_single_config_file(self.session_path, config)

    def load_startup_default(self) -> RenderConfig | None:
        return self._load_single_config_file(self.startup_default_path)

    def save_startup_default(self, config: RenderConfig) -> None:
        self._save_single_config_file(self.startup_default_path, config)

    def _load_single_config_file(self, path: Path) -> RenderConfig | None:
        if not path.exists():
            return None
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None
        if isinstance(payload, dict) and "config" in payload:
            payload = payload.get("config")
        return self._config_from_mapping(payload if isinstance(payload, dict) else None)

    def _save_single_config_file(self, path: Path, config: RenderConfig) -> None:
        payload = {"schema_version": 1, "config": self._config_to_mapping(config)}
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def _load_user_preset_map(self) -> dict[str, dict]:
        if not self.user_presets_path.exists():
            return {}
        try:
            payload = json.loads(self.user_presets_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
        if not isinstance(payload, dict):
            return {}
        # Migration: v0.6 stored the preset map directly. v0.7 wraps it with a schema version.
        preset_map = payload.get("presets", payload)
        if not isinstance(preset_map, dict):
            return {}
        return {str(key): value for key, value in preset_map.items() if isinstance(value, dict)}
