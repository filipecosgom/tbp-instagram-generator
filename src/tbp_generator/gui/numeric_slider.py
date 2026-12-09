from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QSlider, QWidget


class WheelSlider(QSlider):
    """Horizontal slider with predictable mouse-wheel increments."""

    def wheelEvent(self, event: QWheelEvent) -> None:  # noqa: N802 - Qt API
        steps = event.angleDelta().y() / 120
        if steps:
            self.setValue(self.value() + round(steps) * max(1, self.singleStep()))
            event.accept()
            return
        super().wheelEvent(event)


class NumericSlider(QWidget):
    """Slider with an editable numeric value and mouse-wheel support."""

    valueChanged = Signal(object)

    def __init__(
        self,
        minimum: float,
        maximum: float,
        *,
        step: float = 1.0,
        suffix: str = "",
        decimals: int = 0,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._minimum = float(minimum)
        self._maximum = float(maximum)
        self._step = max(0.000001, float(step))
        self._suffix = suffix
        self._decimals = max(0, int(decimals))
        self._scale = round(1.0 / self._step) if self._step < 1 else 1

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self.slider = WheelSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(self._to_internal(self._minimum), self._to_internal(self._maximum))
        self.slider.setSingleStep(max(1, self._to_internal(self._minimum + self._step) - self._to_internal(self._minimum)))
        self.slider.setPageStep(max(1, self.slider.singleStep() * 5))
        self.slider.valueChanged.connect(self._on_slider_changed)
        layout.addWidget(self.slider, 1)

        self.value_edit = QLineEdit()
        self.value_edit.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.value_edit.setFixedWidth(86)
        self.value_edit.editingFinished.connect(self._apply_typed_value)
        layout.addWidget(self.value_edit)
        # Compatibility with older tests/code that referenced value_label.
        self.value_label = self.value_edit
        self._update_editor()
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def wheelEvent(self, event: QWheelEvent) -> None:  # noqa: N802 - Qt API
        steps = event.angleDelta().y() / 120
        if steps:
            self.slider.setValue(self.slider.value() + round(steps) * max(1, self.slider.singleStep()))
            event.accept()
            return
        super().wheelEvent(event)

    def _to_internal(self, value: float) -> int:
        return round(float(value) * self._scale)

    def _from_internal(self, value: int) -> float:
        return float(value) / self._scale

    def _on_slider_changed(self, _value: int) -> None:
        self._update_editor()
        self.valueChanged.emit(self.value())

    def _format_value(self, value: float) -> str:
        text = f"{value:.{self._decimals}f}" if self._decimals else str(int(round(value)))
        return text + self._suffix

    def _update_editor(self) -> None:
        self.value_edit.setText(self._format_value(self.value()))

    def _apply_typed_value(self) -> None:
        # No QValidator: it would reject the visible suffix; bad input reverts below, range is clamped in setValue.
        text = self.value_edit.text().strip().removesuffix(self._suffix.strip()).strip().replace(",", ".")
        try:
            value = float(text)
        except ValueError:
            self._update_editor()
            return
        self.setValue(value)

    def value(self) -> float:
        return self._from_internal(self.slider.value())

    def setValue(self, value: float) -> None:  # noqa: N802
        value = max(self._minimum, min(self._maximum, float(value)))
        self.slider.setValue(self._to_internal(value))
        self._update_editor()

    def minimum(self) -> float:
        return self._minimum

    def maximum(self) -> float:
        return self._maximum

    def setToolTip(self, text: str) -> None:  # noqa: N802
        super().setToolTip(text)
        self.slider.setToolTip(text)
        self.value_edit.setToolTip(text)
