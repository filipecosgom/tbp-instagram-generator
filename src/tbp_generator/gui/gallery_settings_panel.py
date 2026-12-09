from __future__ import annotations

from PySide6.QtCore import QSignalBlocker, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFormLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from tbp_generator.gui.numeric_slider import NumericSlider
from tbp_generator.models.montage_slide import MontageSlide


class GallerySettingsPanel(QWidget):
    settingsChanged = Signal()
    suggestedRequested = Signal()
    replaceImageRequested = Signal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._loading = False
        self._slide: MontageSlide | None = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        group = QGroupBox("Slide de galeria selecionado")
        form = QFormLayout(group)
        self.slide_label = QLabel("Selecione um Slide 3–10.")
        form.addRow("Slide:", self.slide_label)
        self.layout_label = QLabel("—")
        form.addRow("Montagem:", self.layout_label)
        self.left_watermark_checkbox = QCheckBox("Mostrar watermark do fotógrafo neste slide")
        self.left_watermark_checkbox.setToolTip("Herdará posição, fonte, tamanho e offsets da watermark do fotógrafo do Slide 1.")
        self.left_watermark_checkbox.toggled.connect(self._emit_changed)
        form.addRow("", self.left_watermark_checkbox)
        self.left_watermark_text = QLineEdit()
        self.left_watermark_text.setPlaceholderText("Herdado da autoria ou PHOTOGRAPHER")
        self.left_watermark_text.textChanged.connect(self._emit_changed)
        form.addRow("Texto watermark:", self.left_watermark_text)

        self.image_gap_slider = NumericSlider(0, 240, step=1, suffix=" px")
        self.image_gap_slider.setToolTip("Define o intervalo entre as duas fotografias.")
        self.image_gap_slider.valueChanged.connect(self._emit_changed)
        form.addRow("Intervalo entre fotos:", self.image_gap_slider)

        self.image_border_slider = NumericSlider(0, 40, step=1, suffix=" px")
        self.image_border_slider.setToolTip("Espessura da border branca em redor de cada fotografia do slide.")
        self.image_border_slider.valueChanged.connect(self._emit_changed)
        form.addRow("Border branca:", self.image_border_slider)
        layout.addWidget(group)

        image_group = QGroupBox("Fotografia selecionada")
        image_form = QFormLayout(image_group)
        self.selected_image_label = QLabel("Clique numa fotografia no preview.")
        self.selected_image_label.setWordWrap(True)
        image_form.addRow("Seleção:", self.selected_image_label)
        self.image_scale_slider = NumericSlider(25, 300, step=1, suffix="%")
        self.image_scale_slider.valueChanged.connect(self._emit_changed)
        image_form.addRow("Escala:", self.image_scale_slider)
        self.image_x_slider = NumericSlider(-2000, 2000, step=1, suffix=" px")
        self.image_x_slider.valueChanged.connect(self._emit_changed)
        image_form.addRow("Deslocamento X:", self.image_x_slider)
        self.image_y_slider = NumericSlider(-2000, 2000, step=1, suffix=" px")
        self.image_y_slider.valueChanged.connect(self._emit_changed)
        image_form.addRow("Deslocamento Y:", self.image_y_slider)
        self.replace_selected = QPushButton("Trocar fotografia selecionada…")
        self.replace_selected.clicked.connect(self._replace_selected)
        image_form.addRow("", self.replace_selected)
        layout.addWidget(image_group)
        layout.addStretch(1)
        self.set_slide(None, None)

    def _replace_selected(self) -> None:
        if self._slide is not None and self._slide.image_paths:
            self.replaceImageRequested.emit(self._slide.selected_image_index)

    def _emit_changed(self) -> None:
        if not self._loading:
            self.settingsChanged.emit()

    def set_slide(self, slide_number: int | None, slide: MontageSlide | None) -> None:
        self._slide = slide
        self._loading = True
        try:
            controls = (
                self.left_watermark_checkbox,
                self.left_watermark_text,
                self.image_gap_slider,
                self.image_border_slider,
                self.image_scale_slider,
                self.image_x_slider,
                self.image_y_slider,
            )
            blockers = [QSignalBlocker(control) for control in controls]
            del blockers
            if slide is None or slide_number is None:
                self.slide_label.setText("Selecione um Slide 3–10.")
                self.layout_label.setText("—")
                self.left_watermark_checkbox.setChecked(False)
                self.left_watermark_text.clear()
                self.image_gap_slider.setValue(0)
                self.image_border_slider.setValue(0)
                self.selected_image_label.setText("Clique numa fotografia no preview.")
                self.setEnabled(False)
                return
            slide.ensure_image_controls()
            self.setEnabled(True)
            self.slide_label.setText(f"Slide {slide_number}")
            labels = {
                "double_landscape": "2 fotografias horizontais",
                "double_portrait": "2 fotografias verticais",
                "single_landscape": "1 fotografia horizontal",
                "single_portrait": "1 fotografia vertical",
            }
            self.layout_label.setText(labels.get(slide.layout, slide.layout))
            self.left_watermark_checkbox.setChecked(slide.left_watermark_enabled)
            self.left_watermark_text.setText(slide.left_watermark_text)
            self.image_gap_slider.setValue(slide.image_gap)
            self.image_gap_slider.setEnabled(len(slide.image_paths) >= 2)
            self.image_border_slider.setValue(slide.image_border_px)
            self._load_selected_image_controls(slide)
        finally:
            self._loading = False

    def _load_selected_image_controls(self, slide: MontageSlide) -> None:
        slide.ensure_image_controls()
        if not slide.image_paths:
            self.selected_image_label.setText("Sem fotografia.")
            self.replace_selected.setEnabled(False)
            return
        index = slide.selected_image_index
        path = slide.image_paths[index]
        scale, x, y = slide.image_controls(index)
        self.selected_image_label.setText(f"Foto {index + 1}: {path.name}")
        self.image_scale_slider.setValue(scale)
        self.image_x_slider.setValue(x)
        self.image_y_slider.setValue(y)
        self.replace_selected.setEnabled(True)

    def select_image(self, index: int) -> None:
        if self._slide is None or not (0 <= index < len(self._slide.image_paths)):
            return
        self._slide.selected_image_index = index
        self._loading = True
        try:
            self._load_selected_image_controls(self._slide)
        finally:
            self._loading = False

    def image_offsets(self, index: int | None = None) -> tuple[int, int]:
        if self._slide is None:
            return 0, 0
        idx = self._slide.selected_image_index if index is None else index
        _scale, x, y = self._slide.image_controls(idx)
        return x, y

    def set_image_offsets(self, index: int, x: int, y: int, emit_changed: bool = True) -> None:
        if self._slide is None or not (0 <= index < len(self._slide.image_paths)):
            return
        self._slide.set_image_controls(index, x=x, y=y)
        if index == self._slide.selected_image_index:
            self._loading = True
            try:
                self.image_x_slider.setValue(x)
                self.image_y_slider.setValue(y)
            finally:
                self._loading = False
        if emit_changed and not self._loading:
            self.settingsChanged.emit()

    def apply_to_slide(self, slide: MontageSlide) -> None:
        slide.ensure_image_controls()
        slide.left_watermark_enabled = self.left_watermark_checkbox.isChecked()
        slide.left_watermark_text = self.left_watermark_text.text()
        slide.image_gap = int(round(self.image_gap_slider.value()))
        slide.image_border_px = int(round(self.image_border_slider.value()))
        if slide.image_paths:
            index = slide.selected_image_index
            slide.set_image_controls(
                index,
                scale=int(round(self.image_scale_slider.value())),
                x=int(round(self.image_x_slider.value())),
                y=int(round(self.image_y_slider.value())),
            )
