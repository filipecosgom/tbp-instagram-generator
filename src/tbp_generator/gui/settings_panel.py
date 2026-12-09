from __future__ import annotations

from contextlib import ExitStack
from dataclasses import replace

from PySide6.QtCore import QSignalBlocker, QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QLineEdit,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from tbp_generator.core.config import DEFAULT_CONFIG, RenderConfig
from tbp_generator.gui.numeric_slider import NumericSlider


class LayoutSettingsPanel(QWidget):
    settingsChanged = Signal()
    previewRequested = Signal()
    applyToCheckedRequested = Signal()
    applyGroupToCheckedRequested = Signal(str)
    resetRequested = Signal()
    loadPresetRequested = Signal(str)
    savePresetRequested = Signal()
    deletePresetRequested = Signal(str)
    saveCurrentAsDefaultRequested = Signal()
    loadSavedDefaultRequested = Signal()

    FONT_FIELDS = {
        "headline_font_name",
        "category_font_name",
        "cta_left_font_name",
        "cta_domain_font_name",
        "watermark_font_name",
        "left_watermark_font_name",
    }

    FLOAT_FIELDS = {"headline_line_spacing_ratio"}

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._config = DEFAULT_CONFIG
        self._controls: dict[str, NumericSlider] = {}
        self._font_controls: dict[str, QComboBox] = {}
        self._group_boxes: list[QGroupBox] = []
        self._loading = False
        self._current_columns = 1
        self._font_options: list[tuple[str, str]] = [("Auto", "Auto")]
        self._preset_names: list[str] = []
        self._reflow_timer = QTimer(self)
        self._reflow_timer.setSingleShot(True)
        self._reflow_timer.timeout.connect(self._reflow_groups)
        self._build_ui()
        self.set_config(DEFAULT_CONFIG)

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

        preset_group, preset_form = self._group("Presets e sessão")
        self.preset_combo = QComboBox()
        self.preset_combo.setMinimumWidth(180)
        self.load_preset_button = QPushButton("Carregar preset")
        self.load_preset_button.clicked.connect(lambda: self.loadPresetRequested.emit(self.preset_combo.currentText().strip()))
        preset_row = QWidget()
        preset_row_layout = QHBoxLayout(preset_row)
        preset_row_layout.setContentsMargins(0, 0, 0, 0)
        preset_row_layout.addWidget(self.preset_combo, 1)
        preset_row_layout.addWidget(self.load_preset_button)
        preset_form.addRow("Preset:", preset_row)

        save_preset = QPushButton("Guardar preset atual")
        save_preset.clicked.connect(self.savePresetRequested)
        preset_form.addRow("", save_preset)

        delete_preset = QPushButton("Apagar preset selecionado")
        delete_preset.clicked.connect(lambda: self.deletePresetRequested.emit(self.preset_combo.currentText().strip()))
        preset_form.addRow("", delete_preset)

        save_default = QPushButton("Guardar settings como padrão")
        save_default.clicked.connect(self.saveCurrentAsDefaultRequested)
        preset_form.addRow("", save_default)

        load_default = QPushButton("Carregar settings guardadas")
        load_default.clicked.connect(self.loadSavedDefaultRequested)
        preset_form.addRow("", load_default)
        self._register_group(preset_group)

        image_group, image_form = self._group("Imagem principal")
        self._add_int(image_form, "image_scale_percent", "Escala:", 25, 250, "%", "100% corresponde à altura total de 1350 px.")
        self._add_int(image_form, "image_offset_x", "Deslocamento X:", -1500, 1500, " px", "Valor positivo move a imagem para a direita.")
        self._add_int(image_form, "image_offset_y", "Deslocamento Y:", -1500, 1500, " px", "Valor positivo move a imagem para baixo.")
        self._add_int(image_form, "blur_radius", "Desfoque do fundo:", 0, 120, " px")
        self._add_int(image_form, "blurred_background_darken_alpha", "Escurecimento:", 0, 255, "", "0 não escurece; 255 deixa o fundo quase preto.")
        self._register_group(image_group)

        watermark_group, watermark_form = self._group("@THEBLACKPLANET_ZINE")
        self._add_font_selector(watermark_form, "watermark_font_name", "Fonte:")
        self._add_int(watermark_form, "watermark_font_size", "Tamanho:", 8, 120, " px")
        self._add_int(watermark_form, "watermark_tracking", "Tracking:", -20, 80, " px")
        self._add_int(watermark_form, "watermark_top", "Margem superior:", 0, 1350, " px")
        self._add_int(watermark_form, "watermark_right", "Margem direita:", 0, 1080, " px")
        self._add_int(watermark_form, "watermark_offset_x", "Deslocamento X:", -1500, 1500, " px")
        self._add_int(watermark_form, "watermark_offset_y", "Deslocamento Y:", -1500, 1500, " px")
        self._register_group(watermark_group)

        left_watermark_group, left_watermark_form = self._group("Watermark do fotógrafo — esquerda")
        self.left_watermark_enabled_checkbox = QCheckBox("Mostrar no Slide 1")
        self.left_watermark_enabled_checkbox.toggled.connect(self._emit_changed)
        left_watermark_form.addRow("", self.left_watermark_enabled_checkbox)
        self.left_watermark_text_edit = QLineEdit()
        self.left_watermark_text_edit.setPlaceholderText("Herdado da autoria ou PHOTOGRAPHER")
        self.left_watermark_text_edit.textChanged.connect(self._emit_changed)
        left_watermark_form.addRow("Texto:", self.left_watermark_text_edit)
        self._add_font_selector(left_watermark_form, "left_watermark_font_name", "Fonte:")
        self._add_int(left_watermark_form, "left_watermark_font_size", "Tamanho:", 8, 100, " px")
        self._add_int(left_watermark_form, "left_watermark_left", "Margem esquerda:", 0, 300, " px")
        self._add_int(left_watermark_form, "left_watermark_top", "Margem superior:", 0, 500, " px")
        self._add_int(left_watermark_form, "left_watermark_offset_x", "Deslocamento X:", -1500, 1500, " px")
        self._add_int(left_watermark_form, "left_watermark_offset_y", "Deslocamento Y:", -1500, 1500, " px")
        self._register_group(left_watermark_group)

        category_group, category_form = self._group("Categoria e linha")
        self._add_font_selector(category_form, "category_font_name", "Fonte categoria:")
        self._add_int(category_form, "category_font_size", "Tamanho:", 10, 180, " px")
        self._add_int(category_form, "category_tracking", "Tracking:", -20, 80, " px")
        self._add_int(category_form, "category_center_y", "Centro Y categoria:", 0, 1350, " px")
        self._add_int(category_form, "category_offset_x", "Categoria X:", -1500, 1500, " px")
        self._add_int(category_form, "category_offset_y", "Categoria Y:", -1500, 1500, " px")
        self._add_int(category_form, "divider_y", "Posição Y da linha:", 0, 1350, " px")
        self._add_int(category_form, "divider_width", "Largura da linha:", 20, 1000, " px")
        self._add_int(category_form, "divider_thickness", "Espessura da linha:", 1, 20, " px")
        self._add_int(category_form, "divider_offset_x", "Linha X:", -1500, 1500, " px")
        self._add_int(category_form, "divider_offset_y", "Linha Y:", -1500, 1500, " px")
        self._register_group(category_group)

        headline_group, headline_form = self._group("Headline")
        self._add_font_selector(headline_form, "headline_font_name", "Fonte:")
        self._add_int(headline_form, "headline_max_font_size", "Fonte máxima:", 70, 250, " px")
        self._add_int(headline_form, "headline_min_font_size", "Fonte mínima:", 70, 250, " px")
        self._add_int(headline_form, "headline_tracking", "Tracking:", -20, 80, " px")
        self._add_int(headline_form, "headline_scale_x_percent", "Escala horizontal:", 50, 150, "%")
        self._add_int(headline_form, "headline_scale_y_percent", "Escala vertical:", 50, 150, "%")
        self._add_float(headline_form, "headline_line_spacing_ratio", "Espaço entre linhas:", 0.0, 0.30, 0.01, " × fonte")
        self._add_int(headline_form, "headline_left", "Margem esquerda:", 0, 500, " px")
        self._add_int(headline_form, "headline_right", "Margem direita:", 0, 500, " px")
        self._add_int(headline_form, "headline_top", "Limite superior:", 0, 1300, " px", "A headline é ancorada ao CTA; este valor apenas impede que suba demasiado.")
        self._add_int(headline_form, "headline_to_cta_gap", "Distância ao CTA:", 0, 300, " px")
        self._add_int(headline_form, "headline_offset_x", "Deslocamento X:", -1500, 1500, " px")
        self._add_int(headline_form, "headline_vertical_offset", "Deslocamento Y:", -1500, 1500, " px", "Valor positivo move todo o bloco para baixo.")
        self._register_group(headline_group)

        cta_group, cta_form = self._group("Call-to-action")
        self._add_font_selector(cta_form, "cta_left_font_name", "Fonte texto CTA:")
        self._add_font_selector(cta_form, "cta_domain_font_name", "Fonte domínio:")
        self._add_int(cta_form, "cta_font_size", "Tamanho da fonte:", 15, 100, " px")
        self._add_int(cta_form, "cta_left_tracking", "Tracking texto:", -20, 80, " px")
        self._add_int(cta_form, "cta_domain_tracking", "Tracking domínio:", -20, 80, " px")
        self._add_int(cta_form, "cta_bottom_margin", "Margem inferior:", 0, 300, " px")
        self._add_int(cta_form, "cta_gap", "Espaçamento:", 0, 150, " px")
        self._add_int(cta_form, "cta_arrow_width", "Largura da seta:", 10, 150, " px")
        self._add_int(cta_form, "cta_arrow_thickness", "Espessura da seta:", 1, 12, " px")
        self._add_int(cta_form, "cta_arrow_head_size", "Tamanho da ponta:", 3, 50, " px")
        self._add_int(cta_form, "cta_offset_x", "Deslocamento X:", -1500, 1500, " px")
        self._add_int(cta_form, "cta_offset_y", "Deslocamento Y:", -1500, 1500, " px")
        self._register_group(cta_group)

        gradient_group, gradient_form = self._group("Gradiente")
        self._add_int(gradient_form, "gradient_transparent_end_pct", "Fim transparência:", 0, 95, "%")
        self._add_int(gradient_form, "gradient_mid_pct", "Stop intermédio:", 0, 100, "%")
        self._add_int(gradient_form, "gradient_mid_alpha", "Opacidade intermédia:", 0, 255, "")
        self._add_int(gradient_form, "gradient_solid_start_pct", "Início preto sólido:", 0, 100, "%")
        self._register_group(gradient_group)

        self.scroll.setWidget(self.body)
        outer.addWidget(self.scroll, 1)

        buttons = QWidget()
        button_layout = QHBoxLayout(buttons)
        button_layout.setContentsMargins(0, 6, 0, 0)
        preview = QPushButton("Atualizar preview")
        preview.clicked.connect(self.previewRequested)
        button_layout.addWidget(preview)
        reset = QPushButton("Repor predefinições")
        reset.clicked.connect(self.resetRequested)
        button_layout.addWidget(reset)
        self.apply_group_combo = QComboBox()
        self.apply_group_combo.addItems([
            "Layout completo", "Imagem principal", "Watermark", "Categoria e linha",
            "Headline", "Call-to-action", "Gradiente", "Tipografia",
        ])
        self.apply_group_combo.setToolTip("Escolha que parte das settings será aplicada às imagens marcadas.")
        button_layout.addWidget(self.apply_group_combo)
        apply_checked = QPushButton("Aplicar às marcadas")
        apply_checked.clicked.connect(
            lambda: self.applyGroupToCheckedRequested.emit(self.apply_group_combo.currentText())
        )
        button_layout.addWidget(apply_checked)
        outer.addWidget(buttons)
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
        for index, box in enumerate(self._group_boxes):
            row, column = divmod(index, columns)
            self.body_grid.addWidget(box, row, column)
        final_row = (len(self._group_boxes) + columns - 1) // columns
        self.body_grid.setRowStretch(final_row, 1)
        for column in range(3):
            self.body_grid.setColumnStretch(column, 1 if column < columns else 0)

    def _group(self, title: str) -> tuple[QGroupBox, QFormLayout]:
        box = QGroupBox(title)
        box.setMinimumWidth(250)
        layout = QFormLayout(box)
        layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        return box, layout

    def _register_group(self, box: QGroupBox) -> None:
        self._group_boxes.append(box)

    def _add_font_selector(self, form: QFormLayout, field: str, label: str) -> None:
        combo = QComboBox()
        combo.setMinimumWidth(180)
        combo.currentTextChanged.connect(self._emit_changed)
        form.addRow(label, combo)
        self._font_controls[field] = combo
        self._refresh_font_control(combo)

    def _add_int(
        self,
        form: QFormLayout,
        field: str,
        label: str,
        minimum: int,
        maximum: int,
        suffix: str = "",
        tooltip: str = "",
    ) -> None:
        control = NumericSlider(minimum, maximum, step=1, suffix=suffix)
        if tooltip:
            control.setToolTip(tooltip)
        control.valueChanged.connect(self._emit_changed)
        form.addRow(label, control)
        self._controls[field] = control

    def _add_float(
        self,
        form: QFormLayout,
        field: str,
        label: str,
        minimum: float,
        maximum: float,
        step: float,
        suffix: str = "",
    ) -> None:
        control = NumericSlider(minimum, maximum, step=step, suffix=suffix, decimals=2)
        control.valueChanged.connect(self._emit_changed)
        form.addRow(label, control)
        self._controls[field] = control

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
                index = combo.findText(current_text)
                if index >= 0:
                    combo.setCurrentIndex(index)
                else:
                    combo.setCurrentIndex(0)
            else:
                combo.setCurrentIndex(0)

    def set_font_options(self, options: list[tuple[str, str]]) -> None:
        self._font_options = [("Auto", "Auto")] + [(key, label) for key, label in options if key != "Auto"]
        for combo in self._font_controls.values():
            self._refresh_font_control(combo)

    def set_preset_names(self, names: list[str], selected: str | None = None) -> None:
        self._preset_names = list(names)
        current = selected or self.preset_combo.currentText()
        with QSignalBlocker(self.preset_combo):
            self.preset_combo.clear()
            self.preset_combo.addItems(self._preset_names)
            if current:
                index = self.preset_combo.findText(current)
                if index >= 0:
                    self.preset_combo.setCurrentIndex(index)

    def set_config(self, config: RenderConfig) -> None:
        self._config = config
        self._loading = True
        try:
            with ExitStack() as stack:
                for control in self._controls.values():
                    stack.enter_context(QSignalBlocker(control))
                for control in self._font_controls.values():
                    stack.enter_context(QSignalBlocker(control))
                for field, control in self._controls.items():
                    control.setValue(getattr(config, field))
                for field, combo in self._font_controls.items():
                    value = getattr(config, field)
                    index = combo.findData(value)
                    if index < 0:
                        index = combo.findText(value)
                    combo.setCurrentIndex(index if index >= 0 else 0)
                with QSignalBlocker(self.left_watermark_enabled_checkbox), QSignalBlocker(self.left_watermark_text_edit):
                    self.left_watermark_enabled_checkbox.setChecked(config.left_watermark_enabled)
                    self.left_watermark_text_edit.setText(config.left_watermark_text)
        finally:
            self._loading = False

    def set_image_offsets(self, x: int, y: int, emit_changed: bool = True) -> None:
        x_control = self._controls["image_offset_x"]
        y_control = self._controls["image_offset_y"]
        x = max(x_control.minimum(), min(x_control.maximum(), int(x)))
        y = max(y_control.minimum(), min(y_control.maximum(), int(y)))
        with QSignalBlocker(x_control), QSignalBlocker(y_control):
            x_control.setValue(x)
            y_control.setValue(y)
        if emit_changed and not self._loading:
            self.settingsChanged.emit()

    def image_offsets(self) -> tuple[int, int]:
        return (
            int(self._controls["image_offset_x"].value()),
            int(self._controls["image_offset_y"].value()),
        )

    def set_element_offsets(self, element: str, x: int, y: int, emit_changed: bool = True) -> None:
        mapping = {
            "image": ("image_offset_x", "image_offset_y"),
            "watermark": ("watermark_offset_x", "watermark_offset_y"),
            "left_watermark": ("left_watermark_offset_x", "left_watermark_offset_y"),
            "category": ("category_offset_x", "category_offset_y"),
            "divider": ("divider_offset_x", "divider_offset_y"),
            "headline": ("headline_offset_x", "headline_vertical_offset"),
            "cta": ("cta_offset_x", "cta_offset_y"),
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
            "image": ("image_offset_x", "image_offset_y"),
            "watermark": ("watermark_offset_x", "watermark_offset_y"),
            "left_watermark": ("left_watermark_offset_x", "left_watermark_offset_y"),
            "category": ("category_offset_x", "category_offset_y"),
            "divider": ("divider_offset_x", "divider_offset_y"),
            "headline": ("headline_offset_x", "headline_vertical_offset"),
            "cta": ("cta_offset_x", "cta_offset_y"),
        }
        fields = mapping.get(element)
        if not fields:
            return 0, 0
        return int(self._controls[fields[0]].value()), int(self._controls[fields[1]].value())

    def config(self) -> RenderConfig:
        values: dict[str, int | float | str] = {}
        for field, control in self._controls.items():
            raw_value = control.value()
            values[field] = raw_value if field in self.FLOAT_FIELDS else int(round(raw_value))
        for field, combo in self._font_controls.items():
            values[field] = str(combo.currentData() or "Auto")
        values["left_watermark_enabled"] = self.left_watermark_enabled_checkbox.isChecked()
        values["left_watermark_text"] = self.left_watermark_text_edit.text()

        max_size = int(values["headline_max_font_size"])
        min_size = int(values["headline_min_font_size"])
        if min_size > max_size:
            max_size = min_size
            values["headline_max_font_size"] = max_size

        return replace(self._config, **values)
