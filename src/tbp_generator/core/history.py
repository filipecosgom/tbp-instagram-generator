from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from tbp_generator.core.config import RenderConfig, Slide2Config


@dataclass(frozen=True, slots=True)
class ItemSnapshot:
    category: str
    headline: str
    highlights: str
    checked: bool
    render_config: RenderConfig
    article_url: str = ""
    summary_text: str = ""
    slide2_enabled: bool = True
    author_credit: str = ""
    slide2_config: Slide2Config = Slide2Config()
    asset_role: str = "gallery"
    slide2_use_slide1_headline: bool = True
    slide2_headline: str = ""
    montage_state: tuple[tuple[tuple[Path, ...], str, bool, str, int, int, tuple[int, ...], tuple[int, ...], tuple[int, ...], int], ...] = ()


class SnapshotHistory:
    """Small bounded undo/redo stack for the currently edited item."""

    def __init__(self, limit: int = 100) -> None:
        self.limit = max(2, limit)
        self._states: list[ItemSnapshot] = []
        self._index = -1

    def clear(self) -> None:
        self._states.clear()
        self._index = -1

    def reset(self, snapshot: ItemSnapshot) -> None:
        self._states = [snapshot]
        self._index = 0

    def push(self, snapshot: ItemSnapshot) -> bool:
        if self._index >= 0 and self._states[self._index] == snapshot:
            return False
        if self._index < len(self._states) - 1:
            self._states = self._states[: self._index + 1]
        self._states.append(snapshot)
        if len(self._states) > self.limit:
            excess = len(self._states) - self.limit
            self._states = self._states[excess:]
        self._index = len(self._states) - 1
        return True

    def can_undo(self) -> bool:
        return self._index > 0

    def can_redo(self) -> bool:
        return 0 <= self._index < len(self._states) - 1

    def undo(self) -> ItemSnapshot | None:
        if not self.can_undo():
            return None
        self._index -= 1
        return self._states[self._index]

    def redo(self) -> ItemSnapshot | None:
        if not self.can_redo():
            return None
        self._index += 1
        return self._states[self._index]
