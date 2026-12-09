from __future__ import annotations

from contextlib import ExitStack
from dataclasses import replace

from PySide6.QtCore import QSignalBlocker, QTimer, Signal, Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from tbp_generator.core.config import DEFAULT_SLIDE2_CONFIG, Slide2Config
from tbp_generator.gui.numeric_slider import NumericSlider

class CollapsibleGroupBox(QGroupBox):
    """Compact settings group whose body can be collapsed from its title checkbox."""

    def __init__(self, title: str, parent: QWidget | None = None) -> None:
        super().__init__(title, parent)
        self.setCheckable(True)
        self.setChecked(True)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(8, 12, 8, 8)
        outer.setSpacing(0)
        self.content = QWidget(self)
        self.form = QFormLayout(self.content)
        self.form.setContentsMargins(0, 0, 0, 0)
        self.form.setHorizontalSpacing(12)
        self.form.setVerticalSpacing(8)
        outer.addWidget(self.content)
        self.toggled.connect(self._set_expanded)

    def _set_expanded(self, expanded: bool) -> None:
        self.content.setVisible(expanded)
        self.setFlat(not expanded)
        self.updateGeometry()


class Slide2SettingsPanel(QWidget):
    settingsChanged = Signal()
    previewRequested = Signal()
    applyToCheckedRequested = Signal()
    resetRequested = Signal()
    contentChanged = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._config = DEFAULT_SLIDE2_CONFIG
        self._loading = False
        self._controls: dict[str, NumericSlider] = {}
        self._font_controls: dict[str, QComboBox] = {}
        self._checkbox_controls: dict[str, QCheckBox] = {}
        self._font_options: list[tuple[str, str]] = [("Auto", "Auto")]
        self._group_boxes: list[CollapsibleGroupBox] = []
        self._current_columns = 1
        self._reflow_timer = QTimer(self)
        self._reflow_timer.setSingleShot(True)
        self._reflow_timer.timeout.connect(self._reflow_groups)
        self._build_ui()
        self.set_config(DEFAULT_SLIDE2_CONFIG)
        self.set_headline_content(True, "")

    @property
    def column_count(self) -> int:
        return self._current_columns

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.body = QWidget()
        self.body_grid = QGridLayout(self.body)
        self.body_grid.setContentsMargins(4, 4, 4, 4)
        self.body_grid.setHorizontalSpacing(8)
        self.body_grid.setVerticalSpacing(0)

        for group in (
            self._build_headline_content_group(),
            self._build_headline_group(),
            self._build_summary_group(),
            self._build_left_watermark_group(),
            self._build_credit_group(),
            self._build_qr_group(),
            self._build_background_group(),
        ):
            self._group_boxes.append(group)

        self.scroll.setWidget(self.body)
        outer.addWidget(self.scroll, 1)

        actions = QWidget()
        actions_layout = QHBoxLayout(actions)
        actions_layout.setContentsMargins(0, 6, 0, 0)
        preview_btn = QPushButton("Atualizar preview")
        preview_btn.clicked.connect(self.previewRequested)
        actions_layout.addWidget(preview_btn)
        reset_btn = QPushButton("Repor Slide 2")
        reset_btn.clicked.connect(self.resetRequested)
        actions_layout.addWidget(reset_btn)
        apply_btn = QPushButton("Aplicar às marcadas")
        apply_btn.clicked.connect(self.applyToCheckedRequested)
        actions_layout.addWidget(apply_btn)
        actions_layout.addStretch(1)
        outer.addWidget(actions)
        self._reflow_timer.start(0)

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().resizeEvent(event)
        self._reflow_timer.start(25)

    def _target_columns(self) -> int:
        width = self.scroll.viewport().width() if hasattr(self, "scroll") else self.width()
        if width >= 1180:
            return 3
        if width >= 680:
            return 2
        return 1

    def _reflow_groups(self) -> None:
        columns = self._target_columns()
        self._current_columns = columns
        while self.body_grid.count():
            item = self.body_grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(self.body)
        for index, group in enumerate(self._group_boxes):
            row = index // columns
            column = index % columns
            self.body_grid.addWidget(group, row, column)
        for column in range(columns):
            self.body_grid.setColumnStretch(column, 1)
        self.body_grid.setAlignment(Qt.AlignmentFlag.AlignTop)

    def _group(self, title: str) -> tuple[CollapsibleGroupBox, QFormLayout]:
        box = CollapsibleGroupBox(title)
        return box, box.form

    def _build_headline_content_group(self) -> QGroupBox:
        group, form = self._group("Conteúdo da headline")
        self.use_slide1_headline_checkbox = QCheckBox("Usar headline do Slide 1")
        self.use_slide1_headline_checkbox.toggled.connect(self._on_headline_mode_changed)
        form.addRow("", self.use_slide1_headline_checkbox)
        self.slide2_headline_edit = QLineEdit()
        self.slide2_headline_edit.setPlaceholderText("Headline específica do Slide 2")
        self.slide2_headline_edit.textChanged.connect(lambda _text: self.contentChanged.emit())
        form.addRow("Headline própria:", self.slide2_headline_edit)
        return group

    def _on_headline_mode_changed(self, checked: bool) -> None:
        self.slide2_headline_edit.setEnabled(not checked)
        if not self._loading:
            self.contentChanged.emit()

    def set_headline_content(self, use_slide1: bool, text: str) -> None:
        self._loading = True
        try:
            with QSignalBlocker(self.use_slide1_headline_checkbox), QSignalBlocker(self.slide2_headline_edit):
                self.use_slide1_headline_checkbox.setChecked(bool(use_slide1))
                self.slide2_headline_edit.setText(text)
                self.slide2_headline_edit.setEnabled(not use_slide1)
        finally:
            self._loading = False

    def headline_content(self) -> tuple[bool, str]:
        return self.use_slide1_headline_checkbox.isChecked(), self.slide2_headline_edit.text()

    def _build_headline_group(self) -> QGroupBox:
        group, form = self._group("Headline do Slide 2")
        self._add_font(form, "headline_font_name", "Fonte:")
        self._add_int(form, "headline_max_font_size", "Tamanho máximo:", 18, 120, " px")
        self._add_int(form, "headline_min_font_size", "Tamanho mínimo:", 16, 120, " px")
        self._add_int(form, "headline_top", "Margem superior:", 0, 400, " px")
        self._add_int(form, "headline_left", "Margem esquerda:", 0, 250, " px")
        self._add_int(form, "headline_right", "Margem direita:", 0, 250, " px")
        self._add_int(form, "headline_line_spacing", "Espaçamento linhas:", 0, 40, " px")
        self._add_int(form, "headline_max_lines", "Máx. linhas:", 1, 4)
        self._add_int(form, "headline_offset_x", "Deslocamento X:", -1500, 1500, " px")
        self._add_int(form, "headline_offset_y", "Deslocamento Y:", -1500, 1500, " px")
        self._add_checkbox(form, "divider_visible", "Mostrar linha")
        self._add_int(form, "divider_offset_x", "Linha X:", -1500, 1500, " px")
        self._add_int(form, "divider_offset_y", "Linha Y:", -1500, 1500, " px")
        self._add_int(form, "divider_width", "Largura da linha:", 40, 1000, " px")
        self._add_int(form, "divider_thickness", "Espessura da linha:", 1, 20, " px")
        return group

    def _build_summary_group(self) -> QGroupBox:
        group, form = self._group("Resumo / corpo do texto")
        self._add_font(form, "summary_font_name", "Fonte:")
        self._add_int(form, "summary_max_font_size", "Tamanho máximo:", 14, 80, " px")
        self._add_int(form, "summary_min_font_size", "Tamanho mínimo:", 12, 80, " px")
        self._add_int(form, "summary_left", "Margem esquerda:", 0, 240, " px")
        self._add_int(form, "summary_top", "Margem superior:", 0, 500, " px")
        self._add_int(form, "summary_right", "Margem direita:", 0, 240, " px")
        self._add_int(form, "summary_bottom", "Margem inferior:", 0, 240, " px")
        self._add_int(form, "summary_line_gap", "Espaçamento linhas:", 0, 30, " px")
        self._add_int(form, "summary_paragraph_gap", "Espaçamento parágrafos:", 0, 40, " px")
        self._add_int(form, "summary_offset_x", "Deslocamento X:", -1500, 1500, " px")
        self._add_int(form, "summary_offset_y", "Deslocamento Y:", -1500, 1500, " px")
        self._add_checkbox(form, "summary_justify", "Texto justificado")
        return group

    def _build_left_watermark_group(self) -> QGroupBox:
        group, form = self._group("Watermark do fotógrafo — esquerda")
        self._add_checkbox(form, "left_watermark_enabled", "Mostrar neste slide")
        self.left_watermark_text_edit = QLineEdit()
        self.left_watermark_text_edit.setPlaceholderText("Herdado da autoria ou PHOTOGRAPHER")
        self.left_watermark_text_edit.textChanged.connect(self._emit_changed)
        form.addRow("Texto:", self.left_watermark_text_edit)
        self._add_font(form, "left_watermark_font_name", "Fonte:")
        self._add_int(form, "left_watermark_font_size", "Tamanho:", 12, 80, " px")
        self._add_int(form, "left_watermark_left", "Margem esquerda:", 0, 180, " px")
        self._add_int(form, "left_watermark_top", "Margem superior:", 0, 300, " px")
        self._add_int(form, "left_watermark_offset_x", "Deslocamento X:", -1500, 1500, " px")
        self._add_int(form, "left_watermark_offset_y", "Deslocamento Y:", -1500, 1500, " px")
        return group

    def _build_credit_group(self) -> QGroupBox:
        group, form = self._group("Crédito / autoria")
        self._add_font(form, "credit_font_name", "Fonte:")
        self._add_int(form, "credit_font_size", "Tamanho:", 12, 80, " px")
        self._add_int(form, "credit_left", "Margem esquerda:", 0, 250, " px")
        self._add_int(form, "credit_bottom", "Margem inferior:", 0, 200, " px")
        self._add_int(form, "credit_offset_x", "Deslocamento X:", -1500, 1500, " px")
        self._add_int(form, "credit_offset_y", "Deslocamento Y:", -1500, 1500, " px")
        return group

    def _build_qr_group(self) -> QGroupBox:
        group, form = self._group("QR code")
        self._add_int(form, "qr_size", "Tamanho:", 60, 320, " px")
        self._add_int(form, "qr_right", "Margem direita:", 0, 200, " px")
        self._add_int(form, "qr_bottom", "Margem inferior:", 0, 240, " px")
        self._add_int(form, "qr_text_gap", "Distância texto ↔ QR:", 0, 60, " px")
        self._add_int(form, "qr_offset_x", "Deslocamento X:", -1500, 1500, " px")
        self._add_int(form, "qr_offset_y", "Deslocamento Y:", -1500, 1500, " px")
        return group

    def _build_background_group(self) -> QGroupBox:
        group, form = self._group("Fundo do Slide 2")
        self._add_int(form, "background_blur_radius", "Blur:", 0, 100, " px")
        self._add_int(form, "background_darken_alpha", "Escurecimento base:", 0, 255)
        self._add_int(form, "background_overlay_alpha", "Overlay escuro:", 0, 255)
        self._add_int(form, "background_brightness_percent", "Brilho:", 50, 180, "%")
        self._add_int(form, "background_contrast_percent", "Contraste:", 50, 180, "%")
        self._add_int(form, "background_offset_x", "Deslocamento X:", -1500, 1500, " px")
        self._add_int(form, "background_offset_y", "Deslocamento Y:", -1500, 1500, " px")
        return group

    def _add_int(self, form: QFormLayout, field: str, label: str, minimum: int, maximum: int, suffix: str = "") -> None:
        control = NumericSlider(minimum, maximum, step=1, suffix=suffix)
        control.valueChanged.connect(self._emit_changed)
        form.addRow(label, control)
        self._controls[field] = control

    def _add_font(self, form: QFormLayout, field: str, label: str) -> None:
        combo = QComboBox()
        combo.setMinimumWidth(160)
        combo.currentIndexChanged.connect(self._emit_changed)
        form.addRow(label, combo)
        self._font_controls[field] = combo
        self._refresh_font_control(combo)

    def _add_checkbox(self, form: QFormLayout, field: str, label: str) -> None:
        checkbox = QCheckBox(label)
        checkbox.toggled.connect(self._emit_changed)
        form.addRow("", checkbox)
        self._checkbox_controls[field] = checkbox

    def _emit_changed(self) -> None:
        if not self._loading:
            self.settingsChanged.emit()

    def _refresh_font_control(self, combo: QComboBox) -> None:
        current_data = combo.currentData()
        current_text = combo.currentText()
        with QSignalBlocker(combo):
            combo.clear()
            for key, label in self._font_options:
                combo.addItem(label, key)
            index = combo.findData(current_data)
            if index >= 0:
                combo.setCurrentIndex(index)
            elif current_text:
                idx = combo.findText(current_text)
                combo.setCurrentIndex(idx if idx >= 0 else 0)
            else:
                combo.setCurrentIndex(0)

    def set_font_options(self, options: list[tuple[str, str]]) -> None:
        self._font_options = [("Auto", "Auto")] + [(key, label) for key, label in options if key != "Auto"]
        for combo in self._font_controls.values():
            self._refresh_font_control(combo)

    def set_config(self, config: Slide2Config) -> None:
        self._config = config
        self._loading = True
        try:
            with ExitStack() as stack:
                for control in self._controls.values():
                    stack.enter_context(QSignalBlocker(control))
                for combo in self._font_controls.values():
                    stack.enter_context(QSignalBlocker(combo))
                for checkbox in self._checkbox_controls.values():
                    stack.enter_context(QSignalBlocker(checkbox))
                for field, control in self._controls.items():
                    control.setValue(getattr(config, field))
                for field, combo in self._font_controls.items():
                    value = getattr(config, field)
                    index = combo.findData(value)
                    if index < 0:
                        index = combo.findText(value)
                    combo.setCurrentIndex(index if index >= 0 else 0)
                for field, checkbox in self._checkbox_controls.items():
                    checkbox.setChecked(bool(getattr(config, field)))
                with QSignalBlocker(self.left_watermark_text_edit):
                    self.left_watermark_text_edit.setText(config.left_watermark_text)
        finally:
            self._loading = False

    def set_element_offsets(self, element: str, x: int, y: int, emit_changed: bool = True) -> None:
        mapping = {
            "background": ("background_offset_x", "background_offset_y"),
            "headline": ("headline_offset_x", "headline_offset_y"),
            "divider": ("divider_offset_x", "divider_offset_y"),
            "summary": ("summary_offset_x", "summary_offset_y"),
            "left_watermark": ("left_watermark_offset_x", "left_watermark_offset_y"),
            "credit": ("credit_offset_x", "credit_offset_y"),
            "qr": ("qr_offset_x", "qr_offset_y"),
        }
        fields = mapping.get(element)
        if not fields:
            return
        x_control = self._controls[fields[0]]
        y_control = self._controls[fields[1]]
        x = max(x_control.minimum(), min(x_control.maximum(), int(x)))
        y = max(y_control.minimum(), min(y_control.maximum(), int(y)))
        with QSignalBlocker(x_control), QSignalBlocker(y_control):
            x_control.setValue(x)
            y_control.setValue(y)
        if emit_changed and not self._loading:
            self.settingsChanged.emit()

    def element_offsets(self, element: str) -> tuple[int, int]:
        mapping = {
            "background": ("background_offset_x", "background_offset_y"),
            "headline": ("headline_offset_x", "headline_offset_y"),
            "divider": ("divider_offset_x", "divider_offset_y"),
            "summary": ("summary_offset_x", "summary_offset_y"),
            "left_watermark": ("left_watermark_offset_x", "left_watermark_offset_y"),
            "credit": ("credit_offset_x", "credit_offset_y"),
            "qr": ("qr_offset_x", "qr_offset_y"),
        }
        fields = mapping.get(element)
        if not fields:
            return 0, 0
        return int(self._controls[fields[0]].value()), int(self._controls[fields[1]].value())

    def config(self) -> Slide2Config:
        values: dict[str, int | str | bool] = {}
        for field, control in self._controls.items():
            values[field] = int(control.value())
        for field, combo in self._font_controls.items():
            values[field] = str(combo.currentData() or "Auto")
        for field, checkbox in self._checkbox_controls.items():
            values[field] = checkbox.isChecked()
        values["left_watermark_text"] = self.left_watermark_text_edit.text()

        if values["headline_min_font_size"] > values["headline_max_font_size"]:
            values["headline_max_font_size"] = values["headline_min_font_size"]
        if values["summary_min_font_size"] > values["summary_max_font_size"]:
            values["summary_max_font_size"] = values["summary_min_font_size"]
        return replace(self._config, **values)
