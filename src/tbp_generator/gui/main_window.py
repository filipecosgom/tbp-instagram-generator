from __future__ import annotations

import traceback
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QSignalBlocker, Qt, QTimer, QThreadPool, QSize
from PySide6.QtGui import QAction, QColor, QKeySequence, QIcon, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QInputDialog,
    QProgressDialog,
    QDialog,
    QPushButton,
    QScrollArea,
    QSplitter,
    QStatusBar,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from tbp_generator import __version__
from tbp_generator.core.config import DEFAULT_CATEGORIES, DEFAULT_CONFIG, DEFAULT_SLIDE2_CONFIG, SUPPORTED_IMAGE_EXTENSIONS, LAYOUT_FIELD_GROUPS
from tbp_generator.core.exporter import save_png_srgb
from tbp_generator.core.filename_builder import next_available_filename, seed_from_content
from tbp_generator.core.renderer import ArtworkRenderer
from tbp_generator.core.montage import image_orientation, suggest_montages
from tbp_generator.core.montage_renderer import MontageRenderer
from tbp_generator.core.settings_store import SettingsStore
from tbp_generator.core.app_paths import user_data_dir
from tbp_generator.core.project_store import ProjectStore
from tbp_generator.core.history import ItemSnapshot, SnapshotHistory
from tbp_generator.core.workers import PreviewWorker, ExportJob, ExportWorker, MontageBatchPreviewWorker
from tbp_generator.core.validation import (
    validate_export_placeholders,
    validate_item,
    validate_slide2_content,
    validate_slide2_preview_context,
)
from tbp_generator.gui.preview_widget import PreviewWidget
from tbp_generator.gui.settings_panel import LayoutSettingsPanel
from tbp_generator.gui.slide2_settings_panel import Slide2SettingsPanel
from tbp_generator.gui.gallery_settings_panel import GallerySettingsPanel
from tbp_generator.gui.image_picker_dialog import ImagePickerDialog
from tbp_generator.gui.preflight_dialog import PreflightDialog, PreflightRow
from tbp_generator.models.image_item import ImageItem
from tbp_generator.models.montage_slide import MontageSlide


class MainWindow(QMainWindow):
    COL_CHECK = 0
    COL_IMAGE = 1
    COL_ROLE = 2
    COL_ORIENTATION = 3
    COL_CATEGORY = 4
    COL_HEADLINE = 5
    COL_HIGHLIGHTS = 6
    COL_STATUS = 7

    AUTO_PREVIEW_DELAY_MS = 220
    TEXT_PREVIEW_DELAY_MS = 320
    DRAG_PREVIEW_INTERVAL_MS = 55

    def __init__(self, project_root: Path) -> None:
        super().__init__()
        self.project_root = project_root
        self.fonts_dir = Path(__file__).resolve().parent.parent / "assets" / "fonts"
        self.output_dir = project_root / "output"
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.saved_projects_dir = project_root / "saved_projects"
        self.saved_projects_dir.mkdir(parents=True, exist_ok=True)
        self.user_data_root = user_data_dir()
        self.settings_store = SettingsStore(self.user_data_root / "settings")
        self.project_store = ProjectStore(self.user_data_root / "autosave")
        self.renderer = ArtworkRenderer(self.fonts_dir)
        self.montage_renderer = MontageRenderer(self.fonts_dir)
        self.thread_pool = QThreadPool.globalInstance()
        self.current_project_path: Path | None = None
        self.project_dirty = False
        self._preview_request_id = 0
        self._preview_request_context: dict[int, tuple[int, bool, int]] = {}
        self._active_export_worker: ExportWorker | None = None
        self._history = SnapshotHistory(limit=120)
        self._history_timer = QTimer(self)
        self._history_timer.setSingleShot(True)
        self._history_timer.timeout.connect(self._commit_history_snapshot)
        self._applying_history = False
        self._autosave_timer = QTimer(self)
        self._autosave_timer.setSingleShot(True)
        self._autosave_timer.timeout.connect(self._perform_autosave)
        self.default_render_config = (
            self.settings_store.load_startup_default()
            or self.settings_store.load_last_used()
            or DEFAULT_CONFIG
        )
        self.default_slide2_config = DEFAULT_SLIDE2_CONFIG
        self.items: list[ImageItem] = []
        self.current_index = -1
        self._loading_editor = False
        self._dragging_preview = False
        self._drag_origin_offsets = (0, 0)
        self._drag_target = ""
        self._preview_slide_kind = "slide1"
        self.current_slide_number = 1
        self.selected_asset_index = -1
        self.slide_buttons: list[QPushButton] = []

        self._auto_preview_timer = QTimer(self)
        self._auto_preview_timer.setSingleShot(True)
        self._auto_preview_timer.timeout.connect(self._auto_refresh_preview)
        self._slide2_cache_timer = QTimer(self)
        self._slide2_cache_timer.setSingleShot(True)
        self._slide2_cache_timer.timeout.connect(self._refresh_slide2_cache)
        self._slide2_cache_request_id = 0
        self._montage_batch_request_id = 0
        self._drag_preview_timer = QTimer(self)
        self._drag_preview_timer.setSingleShot(True)
        self._drag_preview_timer.timeout.connect(self._auto_refresh_preview)
        self._font_warning_timer = QTimer(self)
        self._font_warning_timer.setSingleShot(True)
        self._font_warning_timer.timeout.connect(self._display_font_warning)
        self._pending_font_warnings: list[str] = []
        self._recovery_timer = QTimer(self)
        self._recovery_timer.setSingleShot(True)
        self._recovery_timer.timeout.connect(self._offer_autosave_recovery)

        self._update_window_title()
        self.resize(1580, 960)
        self.setMinimumSize(1120, 720)

        self._build_toolbar()
        self._build_ui()
        self.setStatusBar(QStatusBar())
        self.statusBar().showMessage(f"Pasta de exportação: {self.output_dir}")
        self._show_font_warning_once()
        if self.project_store.has_recoverable_autosave():
            self._recovery_timer.start(350)

    def _build_toolbar(self) -> None:
        toolbar = QToolBar("Ficheiros")
        toolbar.setMovable(False)
        self.addToolBar(toolbar)

        new_project = QAction("Novo", self)
        new_project.setShortcut(QKeySequence.StandardKey.New)
        new_project.triggered.connect(self.new_project)
        toolbar.addAction(new_project)

        open_project = QAction("Abrir projeto", self)
        open_project.setShortcut(QKeySequence.StandardKey.Open)
        open_project.triggered.connect(self.open_project)
        toolbar.addAction(open_project)

        self.save_project_action = QAction("Guardar", self)
        self.save_project_action.setShortcut(QKeySequence.StandardKey.Save)
        self.save_project_action.triggered.connect(self.save_project)
        toolbar.addAction(self.save_project_action)

        save_as = QAction("Guardar como", self)
        save_as.setShortcut(QKeySequence.StandardKey.SaveAs)
        save_as.triggered.connect(self.save_project_as)
        toolbar.addAction(save_as)

        toolbar.addSeparator()

        self.undo_action = QAction("Desfazer", self)
        self.undo_action.setShortcut(QKeySequence.StandardKey.Undo)
        self.undo_action.triggered.connect(self.undo_current_item)
        self.undo_action.setEnabled(False)
        toolbar.addAction(self.undo_action)

        self.redo_action = QAction("Refazer", self)
        self.redo_action.setShortcut(QKeySequence.StandardKey.Redo)
        self.redo_action.triggered.connect(self.redo_current_item)
        self.redo_action.setEnabled(False)
        toolbar.addAction(self.redo_action)

        toolbar.addSeparator()

        add_images = QAction("Adicionar imagens", self)
        add_images.setShortcut(QKeySequence("Ctrl+Shift+O"))
        add_images.triggered.connect(self.add_images)
        toolbar.addAction(add_images)

        add_folder = QAction("Adicionar pasta", self)
        add_folder.triggered.connect(self.add_folder)
        toolbar.addAction(add_folder)

        toolbar.addSeparator()

        choose_output = QAction("Pasta de exportação", self)
        choose_output.triggered.connect(self.choose_output_dir)
        toolbar.addAction(choose_output)

        toolbar.addSeparator()

        export_checked = QAction("Exportar carrossel", self)
        export_checked.setShortcut(QKeySequence("Ctrl+E"))
        export_checked.triggered.connect(self.export_checked)
        toolbar.addAction(export_checked)

        export_all = QAction("Exportar carrossel completo", self)
        export_all.triggered.connect(self.export_all)
        toolbar.addAction(export_all)

    def _build_ui(self) -> None:
        root = QSplitter(Qt.Orientation.Horizontal)
        self.setCentralWidget(root)

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(10, 10, 8, 10)

        self.table = QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels(["✓", "Imagem", "Função", "Orientação", "Categoria", "Headline", "Destaques", "Estado"])
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.itemSelectionChanged.connect(self._on_table_selection_changed)
        self.table.itemChanged.connect(self._on_table_item_changed)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(self.COL_CHECK, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(self.COL_IMAGE, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(self.COL_ROLE, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(self.COL_ORIENTATION, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(self.COL_CATEGORY, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(self.COL_HEADLINE, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(self.COL_HIGHLIGHTS, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(self.COL_STATUS, QHeaderView.ResizeMode.ResizeToContents)
        self.left_vertical_splitter = QSplitter(Qt.Orientation.Vertical)
        self.left_vertical_splitter.setChildrenCollapsible(False)
        self.left_vertical_splitter.setHandleWidth(8)
        asset_container = QWidget()
        asset_layout = QVBoxLayout(asset_container)
        asset_layout.setContentsMargins(0, 0, 0, 0)
        asset_layout.addWidget(self.table, 1)
        asset_buttons = QWidget()
        asset_buttons_layout = QHBoxLayout(asset_buttons)
        asset_buttons_layout.setContentsMargins(0, 4, 0, 0)
        define_base_button = QPushButton("Definir como base")
        define_base_button.clicked.connect(self.define_selected_as_base)
        asset_buttons_layout.addWidget(define_base_button)
        gallery_button = QPushButton("Adicionar à Galeria")
        gallery_button.clicked.connect(self.mark_checked_as_gallery)
        asset_buttons_layout.addWidget(gallery_button)
        montage_button = QPushButton("Montagem sugerida")
        montage_button.clicked.connect(self.generate_suggested_montages)
        asset_buttons_layout.addWidget(montage_button)
        remove_button = QPushButton("Remover marcadas")
        remove_button.setShortcut(QKeySequence.StandardKey.Delete)
        remove_button.clicked.connect(self.remove_checked)
        asset_buttons_layout.addWidget(remove_button)
        asset_buttons_layout.addStretch(1)
        asset_layout.addWidget(asset_buttons)
        self.left_vertical_splitter.addWidget(asset_container)

        self.editor_tabs = QTabWidget()

        content_tab = QWidget()
        editor_layout = QFormLayout(content_tab)

        category_row = QWidget()
        category_layout = QHBoxLayout(category_row)
        category_layout.setContentsMargins(0, 0, 0, 0)
        self.category_combo = QComboBox()
        self.category_combo.setEditable(True)
        self.category_combo.addItems(DEFAULT_CATEGORIES)
        self.category_combo.currentTextChanged.connect(self._on_editor_changed)
        category_layout.addWidget(self.category_combo, 1)
        self.apply_category_button = QPushButton("Aplicar às marcadas")
        self.apply_category_button.clicked.connect(self.apply_category_to_checked)
        category_layout.addWidget(self.apply_category_button)
        editor_layout.addRow("Categoria:", category_row)

        self.headline_edit = QPlainTextEdit()
        self.headline_edit.setPlaceholderText("Escreva a headline. Use Enter para forçar quebras de linha.")
        self.headline_edit.setMaximumBlockCount(20)
        self.headline_edit.textChanged.connect(self._on_editor_changed)
        editor_layout.addRow("Headline:", self.headline_edit)

        self.highlights_edit = QLineEdit()
        self.highlights_edit.setPlaceholderText("Ex.: HEAVENWOOD; COLISEU BOX")
        self.highlights_edit.setToolTip(
            "Separe palavras ou expressões com ponto e vírgula (;). "
            "Exemplo: HEAVENWOOD; COLISEU BOX"
        )
        self.highlights_edit.textChanged.connect(self._on_editor_changed)
        editor_layout.addRow("Destaques (Slide 1):", self.highlights_edit)

        self.slide2_enabled_checkbox = QCheckBox("Gerado automaticamente")
        self.slide2_enabled_checkbox.setChecked(True)
        self.slide2_enabled_checkbox.setEnabled(False)
        editor_layout.addRow("Slide 2:", self.slide2_enabled_checkbox)

        self.article_url_edit = QLineEdit()
        self.article_url_edit.setPlaceholderText("https://theblackplanet.org/... ")
        self.article_url_edit.textChanged.connect(self._on_editor_changed)
        editor_layout.addRow("URL do artigo:", self.article_url_edit)

        self.summary_edit = QPlainTextEdit()
        self.summary_edit.setPlaceholderText("Cole ou escreva aqui o resumo da notícia para o Slide 2.")
        self.summary_edit.setMaximumBlockCount(40)
        self.summary_edit.setMinimumHeight(170)
        self.summary_edit.textChanged.connect(self._on_editor_changed)
        editor_layout.addRow("Resumo da notícia:", self.summary_edit)

        self.author_credit_edit = QLineEdit()
        self.author_credit_edit.setPlaceholderText("Opcional — ex.: Soraia Martins")
        self.author_credit_edit.textChanged.connect(self._on_editor_changed)
        editor_layout.addRow("Crédito / autoria:", self.author_credit_edit)

        button_row = QWidget()
        button_layout = QHBoxLayout(button_row)
        button_layout.setContentsMargins(0, 0, 0, 0)
        self.preview_button = QPushButton("Atualizar preview")
        self.preview_button.clicked.connect(self.update_preview)
        button_layout.addWidget(self.preview_button)
        self.item_status_label = QLabel("Nenhum item selecionado")
        self.item_status_label.setWordWrap(True)
        button_layout.addWidget(self.item_status_label, 1)
        editor_layout.addRow("", button_row)

        self.editor_tabs.addTab(content_tab, "Conteúdo")

        self.settings_panel = LayoutSettingsPanel()
        self.settings_panel.set_font_options(self.renderer.available_font_options())
        self.settings_panel.set_preset_names(self.settings_store.list_presets())
        self.settings_panel.settingsChanged.connect(self._on_layout_changed)
        self.settings_panel.previewRequested.connect(self.update_preview)
        self.settings_panel.applyToCheckedRequested.connect(self.apply_layout_to_checked)
        self.settings_panel.applyGroupToCheckedRequested.connect(self.apply_layout_group_to_checked)
        self.settings_panel.resetRequested.connect(self.reset_layout)
        self.settings_panel.loadPresetRequested.connect(self.load_preset_into_current)
        self.settings_panel.savePresetRequested.connect(self.save_current_as_preset)
        self.settings_panel.deletePresetRequested.connect(self.delete_selected_preset)
        self.settings_panel.saveCurrentAsDefaultRequested.connect(self.save_current_as_startup_default)
        self.settings_panel.loadSavedDefaultRequested.connect(self.load_saved_startup_default)
        self.editor_tabs.addTab(self.settings_panel, "Definições visuais")

        self.slide2_settings_panel = Slide2SettingsPanel()
        self.slide2_settings_panel.set_font_options(self.renderer.available_font_options())
        self.slide2_settings_panel.settingsChanged.connect(self._on_slide2_layout_changed)
        self.slide2_settings_panel.contentChanged.connect(self._on_slide2_headline_content_changed)
        self.slide2_settings_panel.previewRequested.connect(self.update_preview)
        self.slide2_settings_panel.applyToCheckedRequested.connect(self.apply_slide2_layout_to_checked)
        self.slide2_settings_panel.resetRequested.connect(self.reset_slide2_layout)
        self.editor_tabs.addTab(self.slide2_settings_panel, "Definições Slide 2")

        self.gallery_settings_panel = GallerySettingsPanel()
        self.gallery_settings_panel.suggestedRequested.connect(self.generate_suggested_montages)
        self.gallery_settings_panel.replaceImageRequested.connect(self._replace_montage_image)
        self.gallery_settings_panel.settingsChanged.connect(self._on_gallery_settings_changed)
        self.editor_tabs.addTab(self.gallery_settings_panel, "Definições Galeria")

        self.left_vertical_splitter.addWidget(self.editor_tabs)
        self.left_vertical_splitter.setSizes([430, 420])
        left_layout.addWidget(self.left_vertical_splitter, 1)
        root.addWidget(left)

        preview_container = QWidget()
        preview_layout = QVBoxLayout(preview_container)
        preview_layout.setContentsMargins(8, 10, 10, 10)

        preview_header = QWidget()
        preview_header_layout = QHBoxLayout(preview_header)
        preview_header_layout.setContentsMargins(0, 0, 0, 0)
        preview_title = QLabel("Previsualização 1080 × 1350 px")
        preview_title.setStyleSheet("font-weight: 600; font-size: 15px;")
        preview_header_layout.addWidget(preview_title, 1)

        # Kept as an internal compatibility selector; slide navigation is now
        # presented as vertical buttons beside the preview.
        self.preview_mode_combo = QComboBox()
        self.preview_mode_combo.addItems(["Slide 1 (Capa)", "Slide 2 (Resumo)"])
        self.preview_mode_combo.currentIndexChanged.connect(self._on_preview_mode_changed)
        self.preview_mode_combo.hide()

        self.zoom_out_button = QPushButton("−")
        self.zoom_out_button.setFixedWidth(34)
        self.zoom_out_button.setToolTip("Reduzir zoom do preview")
        preview_header_layout.addWidget(self.zoom_out_button)

        self.zoom_combo = QComboBox()
        self.zoom_combo.setEditable(True)
        self.zoom_combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.zoom_combo.addItems(["Ajustar", "25%", "50%", "75%", "100%", "125%", "150%", "200%", "300%", "400%"])
        self.zoom_combo.setCurrentText("Ajustar")
        self.zoom_combo.setMinimumWidth(92)
        self.zoom_combo.setToolTip("Escolha Ajustar ou introduza um valor entre 10% e 400%")
        preview_header_layout.addWidget(self.zoom_combo)

        self.zoom_in_button = QPushButton("+")
        self.zoom_in_button.setFixedWidth(34)
        self.zoom_in_button.setToolTip("Aumentar zoom do preview")
        preview_header_layout.addWidget(self.zoom_in_button)

        self.fit_preview_button = QPushButton("Fit")
        self.fit_preview_button.setToolTip("Ajustar toda a composição à área disponível")
        preview_header_layout.addWidget(self.fit_preview_button)

        self.actual_size_button = QPushButton("100%")
        self.actual_size_button.setToolTip("Mostrar um píxel da imagem por píxel do ecrã")
        preview_header_layout.addWidget(self.actual_size_button)

        self.auto_preview_checkbox = QCheckBox("Preview automático")
        self.auto_preview_checkbox.setChecked(True)
        self.auto_preview_checkbox.setToolTip(
            "Atualiza a previsualização alguns milissegundos depois da última alteração. "
            "Desative esta opção em computadores mais lentos."
        )
        self.auto_preview_checkbox.toggled.connect(self._on_auto_preview_toggled)
        preview_header_layout.addWidget(self.auto_preview_checkbox)
        self.overlay_button = QPushButton("Mostrar overlays")
        self.overlay_button.setCheckable(True)
        self.overlay_button.toggled.connect(self._toggle_overlays)
        preview_header_layout.addWidget(self.overlay_button)
        preview_layout.addWidget(preview_header)

        preview_body = QWidget()
        preview_body_layout = QHBoxLayout(preview_body)
        preview_body_layout.setContentsMargins(10, 10, 0, 10)
        preview_body_layout.setSpacing(10)

        self.slide_button_group = QButtonGroup(self)
        self.slide_button_group.setExclusive(True)
        slide_nav_scroll = QScrollArea()
        slide_nav_scroll.setWidgetResizable(True)
        slide_nav_scroll.setFixedWidth(92)
        slide_nav_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        slide_nav_body = QWidget()
        self.slide_nav_layout = QVBoxLayout(slide_nav_body)
        self.slide_nav_layout.setContentsMargins(0, 0, 0, 0)
        self.slide_nav_layout.setSpacing(8)
        for slide_number in range(1, 11):
            button = QPushButton(str(slide_number))
            button.setCheckable(True)
            button.setMinimumSize(68, 64)
            button.setIconSize(QSize(54, 54))
            button.clicked.connect(lambda checked=False, n=slide_number: self._select_slide(n))
            self.slide_button_group.addButton(button, slide_number)
            self.slide_nav_layout.addWidget(button)
            self.slide_buttons.append(button)
        self.slide_nav_layout.addStretch(1)
        slide_nav_scroll.setWidget(slide_nav_body)
        preview_body_layout.addWidget(slide_nav_scroll)

        self.preview_widget = PreviewWidget()
        self.preview_widget.elementDragStarted.connect(self._on_element_drag_started)
        self.preview_widget.elementDragDelta.connect(self._on_element_drag_delta)
        self.preview_widget.elementDragFinished.connect(self._on_element_drag_finished)
        self.preview_widget.montageImageActivated.connect(self._select_montage_image)
        self.preview_widget.zoomChanged.connect(self._on_preview_zoom_changed)
        self.zoom_out_button.clicked.connect(self.preview_widget.zoom_out)
        self.zoom_in_button.clicked.connect(self.preview_widget.zoom_in)
        self.fit_preview_button.clicked.connect(self.preview_widget.set_fit_mode)
        self.actual_size_button.clicked.connect(self.preview_widget.reset_to_100_percent)
        self.zoom_combo.currentTextChanged.connect(self._on_zoom_combo_changed)
        if self.zoom_combo.lineEdit() is not None:
            self.zoom_combo.lineEdit().editingFinished.connect(self._apply_zoom_combo_text)
        preview_body_layout.addWidget(self.preview_widget, 1)
        preview_layout.addWidget(preview_body, 1)

        drag_hint = QLabel(
            "Arraste diretamente qualquer elemento visível para o reposicionar; os valores X/Y são atualizados nas definições. "
            "Use Ctrl + roda do rato para zoom; Espaço + arrastar ou botão central para navegar no preview ampliado."
        )
        drag_hint.setStyleSheet("color: #888888; font-size: 9pt;")
        drag_hint.setWordWrap(True)
        preview_layout.addWidget(drag_hint)

        self.preview_warnings = QLabel("")
        self.preview_warnings.setWordWrap(True)
        self.preview_warnings.setStyleSheet("color: #d8a82f;")
        preview_layout.addWidget(self.preview_warnings)
        root.addWidget(preview_container)
        root.setSizes([930, 650])
        self._refresh_slide_buttons()

    def _show_font_warning_once(self) -> None:
        self._pending_font_warnings = self.renderer.font_warnings()
        if self._pending_font_warnings:
            self._font_warning_timer.start(200)

    def _display_font_warning(self) -> None:
        # Avoid orphan modal dialogs when a window is created only for automated
        # tests or is closed before the delayed notification is displayed.
        if not self.isVisible() or not self._pending_font_warnings:
            return
        QMessageBox.information(
            self,
            "Fontes em modo fallback",
            "\n".join(self._pending_font_warnings)
            + "\n\nColoque as fontes pretendidas na pasta src/tbp_generator/assets/fonts e reinicie a aplicação. Pode depois escolhê-las no painel Definições visuais.",
        )
        self._pending_font_warnings = []

    def _update_window_title(self) -> None:
        project_name = self.current_project_path.name if self.current_project_path else "Projeto sem nome"
        dirty = " *" if self.project_dirty else ""
        self.setWindowTitle(
            f"The Black Planet — Instagram News Generator — {project_name}{dirty} — Version {__version__}"
        )

    def _mark_project_dirty(self) -> None:
        self.project_dirty = True
        self._update_window_title()
        self._autosave_timer.start(1500)

    def _perform_autosave(self) -> None:
        if not self.items:
            return
        try:
            self.project_store.save_autosave(
                self.items,
                self.output_dir,
                self.current_index,
                self.default_render_config,
                self.default_slide2_config,
                self.current_project_path,
            )
            self.statusBar().showMessage("Projeto guardado automaticamente.", 2500)
        except Exception as exc:
            self.statusBar().showMessage(f"Falha no autosave: {exc}", 5000)

    def _offer_autosave_recovery(self) -> None:
        if not self.isVisible() or not self.project_store.has_recoverable_autosave(self.current_project_path):
            return
        answer = QMessageBox.question(
            self,
            "Recuperar trabalho",
            "Foi encontrada uma versão de recuperação mais recente. Pretende recuperá-la?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            try:
                self._load_project_payload(self.project_store.load_autosave(), recovered=True)
            except Exception as exc:
                QMessageBox.warning(self, "Recuperação falhou", str(exc))
        else:
            self.project_store.clear_autosave()

    def _confirm_discard_changes(self) -> bool:
        if not self.project_dirty:
            return True
        answer = QMessageBox.question(
            self,
            "Alterações não guardadas",
            "O projeto contém alterações não guardadas. Pretende continuar e descartá-las?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes

    def new_project(self) -> None:
        if not self._confirm_discard_changes():
            return
        self.default_slide2_config = DEFAULT_SLIDE2_CONFIG
        self._clear_project_state()
        self.current_project_path = None
        self.project_dirty = False
        self.project_store.clear_autosave()
        self._update_window_title()
        self.statusBar().showMessage("Novo projeto criado.")

    def open_project(self) -> None:
        if not self._confirm_discard_changes():
            return
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Abrir projeto",
            str(self.current_project_path.parent if self.current_project_path else self.saved_projects_dir),
            "Projetos TBP (*.tbp.json *.json)",
        )
        if not path:
            return
        try:
            payload = self.project_store.load(Path(path))
            self.current_project_path = Path(path)
            self._load_project_payload(payload)
            self.project_dirty = False
            self.project_store.clear_autosave()
            self._update_window_title()
            self.statusBar().showMessage(f"Projeto aberto: {path}")
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao abrir projeto", str(exc))

    def save_project(self) -> None:
        if self.current_project_path is None:
            self.save_project_as()
            return
        try:
            self.project_store.save(
                self.current_project_path,
                self.items,
                self.output_dir,
                self.current_index,
                self.default_render_config,
                self.default_slide2_config,
            )
            self.project_dirty = False
            self.project_store.clear_autosave()
            self._update_window_title()
            self.statusBar().showMessage(f"Projeto guardado: {self.current_project_path}")
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao guardar projeto", str(exc))

    def save_project_as(self) -> None:
        default_path = self.current_project_path or (self.saved_projects_dir / "theblackplanet_project.tbp.json")
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Guardar projeto como",
            str(default_path),
            "Projetos TBP (*.tbp.json)",
        )
        if not path:
            return
        destination = Path(path)
        if not destination.name.endswith(".tbp.json"):
            destination = destination.with_name(destination.name + ".tbp.json")
        self.current_project_path = destination
        self.save_project()

    def _clear_project_state(self) -> None:
        self._auto_preview_timer.stop()
        self._drag_preview_timer.stop()
        self._slide2_cache_timer.stop()
        self.items.clear()
        self.table.setRowCount(0)
        self.current_index = -1
        self.selected_asset_index = -1
        self.current_slide_number = 1
        self._preview_slide_kind = "slide1"
        self.preview_widget.clear_preview()
        self.preview_warnings.clear()
        self.settings_panel.set_config(self.default_render_config)
        self.slide2_settings_panel.set_config(self.default_slide2_config)
        self._set_editor_enabled(False)
        self._history.clear()
        self._update_history_actions()
        self._refresh_slide_buttons()

    def _load_project_payload(self, payload: dict, recovered: bool = False) -> None:
        self._clear_project_state()
        output_dir = payload.get("output_dir")
        if output_dir:
            self.output_dir = Path(output_dir)
        self.default_render_config = payload.get("default_config", DEFAULT_CONFIG)
        self.default_slide2_config = payload.get("default_slide2_config", DEFAULT_SLIDE2_CONFIG)
        for raw in payload.get("items", []):
            item = ImageItem(
                path=Path(raw["path"]),
                category=raw.get("category", "NEWS"),
                headline=raw.get("headline", ""),
                highlights=raw.get("highlights", ""),
                checked=raw.get("checked", True),
                article_url=raw.get("article_url", ""),
                summary_text=raw.get("summary_text", ""),
                slide2_enabled=True,
                author_credit=raw.get("author_credit", ""),
                render_config=raw.get("render_config", self.default_render_config),
                slide2_config=raw.get("slide2_config", self.default_slide2_config),
                asset_role=raw.get("asset_role", "gallery"),
                slide2_use_slide1_headline=raw.get("slide2_use_slide1_headline", True),
                slide2_headline=raw.get("slide2_headline", ""),
                montage_slides=raw.get("montage_slides", []),
            )
            if not item.path.exists():
                item.status = "Erro"
                item.errors = ["Ficheiro de imagem não encontrado. Use a localização original ou adicione novamente a imagem."]
            self.items.append(item)
            self._append_table_row(item)
        if self.items:
            if not any(item.asset_role == "base" for item in self.items):
                self.items[0].asset_role = "base"
                self._sync_row(0)
            index = self._base_index()
            self.table.selectRow(index)
            self.current_index = index
            self._refresh_slide_buttons()
        if recovered and payload.get("source_project"):
            self.current_project_path = Path(payload["source_project"])
        self.project_dirty = recovered
        self._update_window_title()
        if recovered:
            self.statusBar().showMessage("Versão de recuperação carregada. Guarde o projeto para confirmar.")

    def add_images(self) -> None:
        filters = "Imagens (*.jpg *.jpeg *.png *.webp *.bmp *.tif *.tiff)"
        paths, _ = QFileDialog.getOpenFileNames(self, "Selecionar imagens", str(Path.home()), filters)
        self._add_paths([Path(path) for path in paths])

    def add_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Selecionar pasta com imagens", str(Path.home()))
        if not folder:
            return
        paths = sorted(
            (path for path in Path(folder).iterdir() if path.is_file() and path.suffix.lower() in SUPPORTED_IMAGE_EXTENSIONS),
            key=lambda path: path.name.casefold(),
        )
        self._add_paths(paths)

    def _add_paths(self, paths: list[Path]) -> None:
        existing = {item.path.resolve() for item in self.items}
        added = 0
        for path in paths:
            resolved = path.resolve()
            if resolved in existing:
                continue
            existing.add(resolved)
            role = "base" if not any(item.asset_role == "base" for item in self.items) else "gallery"
            self.items.append(
                ImageItem(
                    path=resolved,
                    render_config=self.default_render_config,
                    slide2_config=self.default_slide2_config,
                    asset_role=role,
                )
            )
            self._append_table_row(self.items[-1])
            added += 1
        if added:
            if self.current_index < 0:
                self.table.selectRow(self._base_index())
            self._refresh_slide_buttons()
            self._mark_project_dirty()
            self.statusBar().showMessage(f"{added} imagem(ns) adicionada(s). Total: {len(self.items)}")
        elif paths:
            QMessageBox.information(self, "Sem novas imagens", "As imagens selecionadas já se encontram na lista.")

    def _append_table_row(self, item: ImageItem) -> None:
        row = self.table.rowCount()
        self.table.insertRow(row)
        check_item = QTableWidgetItem()
        check_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsSelectable)
        check_item.setCheckState(Qt.CheckState.Checked if item.checked else Qt.CheckState.Unchecked)
        self.table.setItem(row, self.COL_CHECK, check_item)

        name_item = QTableWidgetItem(item.display_name)
        name_item.setToolTip(str(item.path))
        name_item.setFlags(name_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        self.table.setItem(row, self.COL_IMAGE, name_item)

        try:
            orientation = "Horizontal" if image_orientation(item.path) == "landscape" else "Vertical"
        except Exception:
            orientation = "—"
        role_label = "Base (Slides 1–2)" if item.asset_role == "base" else "Galeria (Slides 3–10)"
        for column, text in (
            (self.COL_ROLE, role_label),
            (self.COL_ORIENTATION, orientation),
            (self.COL_CATEGORY, item.category if item.asset_role == "base" else "—"),
            (self.COL_HEADLINE, item.headline if item.asset_role == "base" else "—"),
            (self.COL_HIGHLIGHTS, item.highlights if item.asset_role == "base" else "—"),
            (self.COL_STATUS, item.status),
        ):
            cell = QTableWidgetItem(text)
            cell.setFlags(cell.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, column, cell)
        self._paint_status(row)

    def _base_index(self) -> int:
        for index, item in enumerate(self.items):
            if item.asset_role == "base":
                return index
        return 0 if self.items else -1

    def _base_item(self) -> ImageItem | None:
        index = self._base_index()
        return self.items[index] if 0 <= index < len(self.items) else None

    def _gallery_items(self) -> list[ImageItem]:
        return [item for item in self.items if item.asset_role == "gallery"]

    def _selected_montage_slide(self) -> MontageSlide | None:
        base = self._base_item()
        slide_index = self.current_slide_number - 3
        if base is None or not (0 <= slide_index < len(base.montage_slides)):
            return None
        return base.montage_slides[slide_index]

    def _snapshot_for_item(self, item: ImageItem) -> ItemSnapshot:
        return ItemSnapshot(
            category=item.category,
            headline=item.headline,
            highlights=item.highlights,
            article_url=item.article_url,
            summary_text=item.summary_text,
            slide2_enabled=item.slide2_enabled,
            author_credit=item.author_credit,
            checked=item.checked,
            render_config=item.render_config,
            slide2_config=item.slide2_config,
            asset_role=item.asset_role,
            slide2_use_slide1_headline=item.slide2_use_slide1_headline,
            slide2_headline=item.slide2_headline,
            montage_state=tuple(
                (
                    tuple(slide.image_paths),
                    slide.layout,
                    slide.left_watermark_enabled,
                    slide.left_watermark_text,
                    slide.image_gap,
                    slide.image_border_px,
                    tuple(slide.image_scale_percent),
                    tuple(slide.image_offset_x),
                    tuple(slide.image_offset_y),
                    slide.selected_image_index,
                )
                for slide in item.montage_slides
            ),
        )

    def _schedule_history_commit(self) -> None:
        if not self._applying_history and 0 <= self.current_index < len(self.items):
            self._history_timer.start(450)

    def _commit_history_snapshot(self) -> None:
        if self._applying_history or not (0 <= self.current_index < len(self.items)):
            return
        self._history.push(self._snapshot_for_item(self.items[self.current_index]))
        self._update_history_actions()

    def _update_history_actions(self) -> None:
        if hasattr(self, "undo_action"):
            self.undo_action.setEnabled(self._history.can_undo())
            self.redo_action.setEnabled(self._history.can_redo())

    def _apply_history_snapshot(self, snapshot: ItemSnapshot | None) -> None:
        if snapshot is None or not (0 <= self.current_index < len(self.items)):
            return
        self._applying_history = True
        try:
            item = self.items[self.current_index]
            item.category = snapshot.category
            item.headline = snapshot.headline
            item.highlights = snapshot.highlights
            item.article_url = snapshot.article_url
            item.summary_text = snapshot.summary_text
            item.slide2_enabled = snapshot.slide2_enabled
            item.author_credit = snapshot.author_credit
            item.checked = snapshot.checked
            item.render_config = snapshot.render_config
            item.slide2_config = snapshot.slide2_config
            item.asset_role = snapshot.asset_role
            item.slide2_use_slide1_headline = snapshot.slide2_use_slide1_headline
            item.slide2_headline = snapshot.slide2_headline
            item.montage_slides = [
                MontageSlide(
                    image_paths=list(paths),
                    layout=layout,
                    left_watermark_enabled=enabled,
                    left_watermark_text=watermark_text,
                    image_gap=image_gap,
                    image_border_px=image_border_px,
                    image_scale_percent=list(scales),
                    image_offset_x=list(offsets_x),
                    image_offset_y=list(offsets_y),
                    selected_image_index=selected_index,
                )
                for paths, layout, enabled, watermark_text, image_gap, image_border_px, scales, offsets_x, offsets_y, selected_index in snapshot.montage_state
            ]
            self._load_editor(item)
            self._sync_row(self.current_index)
            check_item = self.table.item(self.current_index, self.COL_CHECK)
            with QSignalBlocker(self.table):
                check_item.setCheckState(Qt.CheckState.Checked if item.checked else Qt.CheckState.Unchecked)
            self._mark_item_pending(item, "Histórico aplicado.")
            self._mark_project_dirty()
            self._schedule_auto_preview(0)
        finally:
            self._applying_history = False
            self._update_history_actions()

    def undo_current_item(self) -> None:
        self._commit_history_snapshot()
        self._apply_history_snapshot(self._history.undo())

    def redo_current_item(self) -> None:
        self._apply_history_snapshot(self._history.redo())

    def _on_table_item_changed(self, item: QTableWidgetItem) -> None:
        if item.column() != self.COL_CHECK:
            return
        row = item.row()
        if 0 <= row < len(self.items):
            self.items[row].checked = item.checkState() == Qt.CheckState.Checked
            self._mark_project_dirty()
            if row == self.current_index:
                self._schedule_history_commit()

    def _on_table_selection_changed(self) -> None:
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            self.selected_asset_index = -1
            if not self.items:
                self.current_index = -1
                self._set_editor_enabled(False)
            return
        selected = rows[0].row()
        if not (0 <= selected < len(self.items)):
            return
        self.selected_asset_index = selected
        base_index = self._base_index()
        if base_index < 0:
            return
        self._auto_preview_timer.stop()
        self._drag_preview_timer.stop()
        self.current_index = base_index
        base = self.items[base_index]
        self._load_editor(base)
        self._history.reset(self._snapshot_for_item(base))
        self._update_history_actions()
        QTimer.singleShot(0, self._auto_refresh_preview)

    def _load_editor(self, item: ImageItem) -> None:
        self._loading_editor = True
        try:
            with QSignalBlocker(self.category_combo), QSignalBlocker(self.headline_edit), QSignalBlocker(self.highlights_edit), QSignalBlocker(self.article_url_edit), QSignalBlocker(self.summary_edit), QSignalBlocker(self.slide2_enabled_checkbox), QSignalBlocker(self.author_credit_edit):
                self.category_combo.setCurrentText(item.category)
                self.headline_edit.setPlainText(item.headline)
                self.highlights_edit.setText(item.highlights)
                self.article_url_edit.setText(item.article_url)
                self.summary_edit.setPlainText(item.summary_text)
                self.slide2_enabled_checkbox.setChecked(True)
                self.author_credit_edit.setText(item.author_credit)
            self.settings_panel.set_config(item.render_config)
            self.slide2_settings_panel.set_config(item.slide2_config)
            self.slide2_settings_panel.set_headline_content(item.slide2_use_slide1_headline, item.slide2_headline)
            self._set_editor_enabled(True)
            self._update_item_status_label(item)
            self._update_preview_mode_visibility()
            self._show_preview_for_current_mode(item)
        finally:
            self._loading_editor = False

    def _show_preview_for_current_mode(self, item: ImageItem) -> None:
        if self.current_slide_number >= 3:
            slide = self._selected_montage_slide()
            if slide is None:
                self.preview_widget.clear_preview(f"O Slide {self.current_slide_number} ainda não foi criado.")
                self.preview_warnings.clear()
                return
            if slide.preview is not None:
                self.preview_widget.set_pil_image(slide.preview, slide.preview_geometry)
                self.preview_warnings.setText("\n".join(item.montage_warnings))
            else:
                self.preview_widget.clear_preview(f"A gerar previsualização do Slide {self.current_slide_number}…")
            return
        if self.current_slide_number == 2:
            if item.slide2_preview is not None:
                self.preview_widget.set_pil_image(item.slide2_preview, item.slide2_preview_geometry)
                self.preview_warnings.setText("\n".join([*item.errors, *item.warnings]))
            else:
                self.preview_widget.clear_preview("A gerar previsualização do Slide 2…")
                self.preview_warnings.clear()
            return
        if item.preview is not None:
            self.preview_widget.set_pil_image(item.preview, item.preview_geometry)
            self.preview_warnings.setText("\n".join([*item.errors, *item.warnings]))
        else:
            self.preview_widget.clear_preview("A gerar previsualização do Slide 1…")
            self.preview_warnings.clear()

    def _update_preview_mode_visibility(self) -> None:
        self._refresh_slide_buttons()
        if not self.items:
            return
        base = self._base_item()
        if base is None:
            return
        if self.current_slide_number == 2 and not base.slide2_enabled:
            self._select_slide(1)

    def _on_preview_mode_changed(self, index: int) -> None:
        self._select_slide(2 if index == 1 else 1)

    def _select_slide(self, slide_number: int) -> None:
        slide_number = max(1, min(10, int(slide_number)))
        base = self._base_item()
        if base is None:
            return
        if slide_number == 2 and not base.slide2_enabled:
            return
        if slide_number >= 3 and slide_number - 3 >= len(base.montage_slides):
            return
        self.current_slide_number = slide_number
        self._preview_slide_kind = "slide1" if slide_number == 1 else ("slide2" if slide_number == 2 else "montage")
        for index, button in enumerate(self.slide_buttons, start=1):
            with QSignalBlocker(button):
                button.setChecked(index == slide_number)
        if slide_number <= 2:
            with QSignalBlocker(self.preview_mode_combo):
                self.preview_mode_combo.setCurrentIndex(slide_number - 1)
        self.gallery_settings_panel.set_slide(slide_number, self._selected_montage_slide() if slide_number >= 3 else None)
        self._show_preview_for_current_mode(base)
        self._schedule_auto_preview(0)

    def _refresh_slide_buttons(self) -> None:
        if not getattr(self, "slide_buttons", None):
            return
        base = self._base_item()
        montage_count = len(base.montage_slides) if base else 0
        for slide_number, button in enumerate(self.slide_buttons, start=1):
            exists = bool(base) and (slide_number == 1 or (slide_number == 2 and base.slide2_enabled) or (3 <= slide_number <= 2 + montage_count))
            button.setEnabled(exists)
            button.setToolTip(
                f"Slide {slide_number}" if exists else f"Slide {slide_number} ainda não criado"
            )
            preview = None
            if base is not None:
                if slide_number == 1:
                    preview = base.preview
                elif slide_number == 2:
                    preview = base.slide2_preview
                elif 0 <= slide_number - 3 < montage_count:
                    preview = base.montage_slides[slide_number - 3].preview
            if preview is not None:
                from PIL.ImageQt import ImageQt
                qimage = ImageQt(preview.convert("RGB").resize((54, 68)))
                button.setIcon(QIcon(QPixmap.fromImage(qimage.copy())))
                button.setText("")
            else:
                button.setIcon(QIcon())
                button.setText(str(slide_number))
        if base and 1 <= self.current_slide_number <= 10:
            self.slide_buttons[self.current_slide_number - 1].setChecked(True)

    def _on_slide2_headline_content_changed(self) -> None:
        if self._loading_editor:
            return
        base = self._base_item()
        if base is None:
            return
        use_slide1, own_headline = self.slide2_settings_panel.headline_content()
        base.slide2_use_slide1_headline = use_slide1
        base.slide2_headline = own_headline
        self._mark_item_pending(base, "Headline do Slide 2 alterada.")
        self._mark_project_dirty()
        self._schedule_history_commit()
        if self.current_slide_number == 2:
            self._schedule_auto_preview(self.TEXT_PREVIEW_DELAY_MS)
        self._slide2_cache_timer.start(self.TEXT_PREVIEW_DELAY_MS + 120)

    def _on_gallery_settings_changed(self) -> None:
        slide = self._selected_montage_slide()
        if slide is None:
            return
        self.gallery_settings_panel.apply_to_slide(slide)
        slide.preview = None
        slide.preview_geometry = None
        self.gallery_settings_panel.set_slide(self.current_slide_number, slide)
        self._mark_project_dirty()
        self._schedule_history_commit()
        self._schedule_auto_preview(self.AUTO_PREVIEW_DELAY_MS)

    def define_selected_as_base(self) -> None:
        if not (0 <= self.selected_asset_index < len(self.items)):
            QMessageBox.information(self, "Sem seleção", "Selecione uma imagem na lista.")
            return
        new_index = self.selected_asset_index
        old_index = self._base_index()
        if new_index == old_index:
            return
        new_base = self.items[new_index]
        old_base = self.items[old_index] if old_index >= 0 else None
        if old_base is not None:
            # Preserve editorial settings when swapping the base photograph.
            for field in (
                "category", "headline", "highlights", "article_url", "summary_text",
                "slide2_enabled", "author_credit", "render_config", "slide2_config",
                "slide2_use_slide1_headline", "slide2_headline", "montage_slides", "montage_warnings",
            ):
                setattr(new_base, field, getattr(old_base, field))
            old_base.asset_role = "gallery"
            old_base.preview = None
            old_base.slide2_preview = None
            old_base.montage_slides = []
            old_base.montage_warnings = []
        new_base.asset_role = "base"
        new_base.montage_slides = [
            slide for slide in new_base.montage_slides
            if all(path != new_base.path for path in slide.image_paths)
        ]
        new_base.preview = None
        new_base.slide2_preview = None
        self.current_index = new_index
        for row in range(len(self.items)):
            self._sync_row(row)
        self._load_editor(new_base)
        self._refresh_slide_buttons()
        self._mark_project_dirty()
        self.statusBar().showMessage(f"'{new_base.display_name}' definida como imagem base.")
        self._schedule_auto_preview(0)

    def mark_checked_as_gallery(self) -> None:
        base_index = self._base_index()
        changed = 0
        for index, item in enumerate(self.items):
            if index != base_index and item.checked and item.asset_role != "gallery":
                item.asset_role = "gallery"
                changed += 1
            elif index != base_index and item.checked:
                changed += 1
            self._sync_row(index)
        self._mark_project_dirty()
        self.statusBar().showMessage(f"{changed} imagem(ns) disponíveis para a galeria.")

    def generate_suggested_montages(self) -> None:
        base = self._base_item()
        if base is None:
            QMessageBox.information(self, "Sem imagem base", "Adicione primeiro uma imagem base.")
            return
        gallery_paths = [item.path for item in self._gallery_items()]
        if not gallery_paths:
            QMessageBox.information(self, "Galeria vazia", "Adicione imagens à Galeria antes de gerar montagens.")
            return
        suggestion = suggest_montages(gallery_paths, max_slides=8)
        base.montage_slides = list(suggestion.slides)
        base.montage_warnings = list(suggestion.warnings)
        self._refresh_slide_buttons()
        self._mark_project_dirty()
        self._schedule_history_commit()
        self._render_all_montage_previews()
        message = f"Foram criados {len(base.montage_slides)} slide(s) de galeria."
        if suggestion.warnings:
            QMessageBox.warning(self, "Montagem sugerida", message + "\n\n" + "\n".join(suggestion.warnings))
        else:
            self.statusBar().showMessage(message)
        if base.montage_slides:
            self._select_slide(3)

    def _select_montage_image(self, image_index: int) -> None:
        slide = self._selected_montage_slide()
        if slide is None or not (0 <= image_index < len(slide.image_paths)):
            return
        slide.selected_image_index = image_index
        self.gallery_settings_panel.select_image(image_index)
        self.statusBar().showMessage(f"Foto {image_index + 1} selecionada no Slide {self.current_slide_number}.")

    def _replace_montage_image(self, image_index: int) -> None:
        slide = self._selected_montage_slide()
        if slide is None or not (0 <= image_index < len(slide.image_paths)):
            return
        gallery = [item.path for item in self._gallery_items()]
        if not gallery:
            return
        current = slide.image_paths[image_index]
        dialog = ImagePickerDialog(gallery, current=current, parent=self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        replacement = dialog.selected_path()
        if replacement is None:
            return
        slide.image_paths[image_index] = replacement
        slide.selected_image_index = image_index
        slide.ensure_image_controls()
        orientations = [image_orientation(path) for path in slide.image_paths]
        if len(slide.image_paths) == 1:
            slide.layout = f"single_{orientations[0]}"
        elif len(set(orientations)) == 1:
            slide.layout = f"double_{orientations[0]}"
        else:
            # Mixed replacements are kept as two images using the portrait editorial layout.
            slide.layout = "double_portrait"
        slide.preview = None
        slide.preview_geometry = None
        self._mark_project_dirty()
        self._schedule_history_commit()
        self._schedule_auto_preview(0)

    def _set_editor_enabled(self, enabled: bool) -> None:
        self.category_combo.setEnabled(enabled)
        self.headline_edit.setEnabled(enabled)
        self.highlights_edit.setEnabled(enabled)
        self.slide2_enabled_checkbox.setEnabled(False)
        self.article_url_edit.setEnabled(enabled)
        self.summary_edit.setEnabled(enabled)
        self.author_credit_edit.setEnabled(enabled)
        self.preview_button.setEnabled(enabled)
        self.settings_panel.setEnabled(enabled)
        self.slide2_settings_panel.setEnabled(enabled)
        self.apply_category_button.setEnabled(bool(self.items))

    def _mark_item_pending(self, item: ImageItem, message: str) -> None:
        item.status = "Pendente"
        item.errors.clear()
        item.warnings.clear()
        self._sync_row(self.current_index)
        if self.auto_preview_checkbox.isChecked():
            self.item_status_label.setText(message + " A preview será atualizada automaticamente.")
        else:
            self.item_status_label.setText(message + " Clique em Atualizar preview.")

    def _on_editor_changed(self) -> None:
        if self._loading_editor or not (0 <= self.current_index < len(self.items)):
            return
        item = self.items[self.current_index]
        item.category = self.category_combo.currentText().strip().upper() or "NEWS"
        item.headline = self.headline_edit.toPlainText()
        item.highlights = self.highlights_edit.text()
        item.slide2_enabled = True
        item.article_url = self.article_url_edit.text()
        item.summary_text = self.summary_edit.toPlainText()
        item.author_credit = self.author_credit_edit.text()
        self._update_preview_mode_visibility()
        self._mark_item_pending(item, "Alterações de conteúdo pendentes.")
        self._mark_project_dirty()
        self._schedule_history_commit()
        self._schedule_auto_preview(self.TEXT_PREVIEW_DELAY_MS)
        self._slide2_cache_timer.start(self.TEXT_PREVIEW_DELAY_MS + 120)

    def _on_layout_changed(self) -> None:
        if self._loading_editor or not (0 <= self.current_index < len(self.items)):
            return
        item = self.items[self.current_index]
        item.render_config = self.settings_panel.config()
        self.default_render_config = item.render_config
        self.settings_store.save_last_used(item.render_config)
        self._mark_item_pending(item, "Definições visuais alteradas.")
        self._mark_project_dirty()
        self._schedule_history_commit()
        if not self._dragging_preview:
            self._schedule_auto_preview(self.AUTO_PREVIEW_DELAY_MS)
        self._slide2_cache_timer.start(self.AUTO_PREVIEW_DELAY_MS + 120)

    def _on_slide2_layout_changed(self) -> None:
        if self._loading_editor or not (0 <= self.current_index < len(self.items)):
            return
        item = self.items[self.current_index]
        item.slide2_config = self.slide2_settings_panel.config()
        self.default_slide2_config = item.slide2_config
        self._mark_item_pending(item, "Definições do Slide 2 alteradas.")
        self._mark_project_dirty()
        self._schedule_history_commit()
        if not self._dragging_preview:
            self._schedule_auto_preview(self.AUTO_PREVIEW_DELAY_MS)
        self._slide2_cache_timer.start(self.AUTO_PREVIEW_DELAY_MS + 120)

    def _refresh_slide2_cache(self) -> None:
        base = self._base_item()
        if base is None or not base.path.exists():
            return
        self._slide2_cache_request_id += 1
        request_id = self._slide2_cache_request_id
        headline = base.headline if base.slide2_use_slide1_headline else base.slide2_headline
        worker = PreviewWorker(
            request_id=request_id,
            fonts_dir=self.fonts_dir,
            image_path=base.path,
            headline=headline,
            highlights=base.highlights,
            category=base.category,
            config=base.render_config,
            slide_kind="slide2",
            summary_text=base.summary_text,
            article_url=base.article_url,
            author_credit=base.author_credit,
            slide2_config=base.slide2_config,
            is_stale=lambda: request_id != self._slide2_cache_request_id,
        )
        worker.signals.finished.connect(self._on_slide2_cache_finished)
        worker.signals.failed.connect(lambda _request_id, _message: None)
        self.thread_pool.start(worker)

    def _on_slide2_cache_finished(self, request_id: int, result) -> None:
        if request_id != self._slide2_cache_request_id:
            return
        base = self._base_item()
        if base is None:
            return
        base.slide2_preview = result.image
        base.slide2_preview_geometry = getattr(result, "geometry", None)
        self._refresh_slide_buttons()
        if self.current_slide_number == 2:
            self._show_preview_for_current_mode(base)

    def _render_all_montage_previews(self) -> None:
        """Render all generated gallery slides immediately for thumbnails and preview."""
        base = self._base_item()
        if base is None or not base.montage_slides:
            self._refresh_slide_buttons()
            return
        self._montage_batch_request_id += 1
        request_id = self._montage_batch_request_id
        for slide in base.montage_slides:
            slide.preview = None
            slide.preview_geometry = None
        self._refresh_slide_buttons()
        self.statusBar().showMessage(
            f"A renderizar {len(base.montage_slides)} slide(s) de galeria em segundo plano…"
        )
        worker = MontageBatchPreviewWorker(
            request_id=request_id,
            fonts_dir=self.fonts_dir,
            slides=tuple(base.montage_slides),
            author_credit=base.author_credit,
            config=base.render_config,
            is_stale=lambda: request_id != self._montage_batch_request_id,
        )
        worker.signals.itemFinished.connect(self._on_montage_batch_item_finished)
        worker.signals.itemFailed.connect(self._on_montage_batch_item_failed)
        worker.signals.finished.connect(self._on_montage_batch_finished)
        self.thread_pool.start(worker)

    def _on_montage_batch_item_finished(self, request_id: int, montage_index: int, result) -> None:
        if request_id != self._montage_batch_request_id:
            return
        base = self._base_item()
        if base is None or not (0 <= montage_index < len(base.montage_slides)):
            return
        slide = base.montage_slides[montage_index]
        slide.preview = result.image
        slide.preview_geometry = getattr(result, "geometry", None)
        for warning in result.warnings:
            if warning not in base.montage_warnings:
                base.montage_warnings.append(warning)
        self._refresh_slide_buttons()
        if self.current_slide_number == montage_index + 3:
            self._show_preview_for_current_mode(base)

    def _on_montage_batch_item_failed(self, request_id: int, montage_index: int, message: str) -> None:
        if request_id != self._montage_batch_request_id:
            return
        base = self._base_item()
        if base is None:
            return
        warning = f"Slide {montage_index + 3}: {message}"
        if warning not in base.montage_warnings:
            base.montage_warnings.append(warning)
        self.preview_warnings.setText("\n".join(base.montage_warnings))

    def _on_montage_batch_finished(self, request_id: int) -> None:
        if request_id != self._montage_batch_request_id:
            return
        base = self._base_item()
        if base is None:
            return
        rendered = sum(1 for slide in base.montage_slides if slide.preview is not None)
        self._refresh_slide_buttons()
        self.statusBar().showMessage(
            f"Miniaturas de galeria prontas: {rendered}/{len(base.montage_slides)} slide(s).",
            5000,
        )

    def _schedule_auto_preview(self, delay_ms: int) -> None:
        if self.auto_preview_checkbox.isChecked() and 0 <= self.current_index < len(self.items):
            self._auto_preview_timer.start(max(0, delay_ms))

    def _on_zoom_combo_changed(self, text: str) -> None:
        if text.strip().casefold() in {"ajustar", "fit"}:
            self.preview_widget.set_fit_mode()
            return
        if text.strip().endswith("%"):
            self._apply_zoom_combo_text()

    def _apply_zoom_combo_text(self) -> None:
        text = self.zoom_combo.currentText().strip().replace("%", "")
        if text.casefold() in {"ajustar", "fit"}:
            self.preview_widget.set_fit_mode()
            return
        try:
            percent = int(round(float(text.replace(",", "."))))
        except ValueError:
            self._on_preview_zoom_changed(self.preview_widget.zoom_percent, self.preview_widget.fit_mode)
            return
        self.preview_widget.set_zoom_percent(percent)

    def _on_preview_zoom_changed(self, percent: int, fit_mode: bool) -> None:
        with QSignalBlocker(self.zoom_combo):
            self.zoom_combo.setCurrentText("Ajustar" if fit_mode else f"{percent}%")
        self.statusBar().showMessage(
            f"Zoom do preview: {'Ajustar (' + str(percent) + '%)' if fit_mode else str(percent) + '%'}"
        )

    def _on_auto_preview_toggled(self, enabled: bool) -> None:
        if enabled:
            self._schedule_auto_preview(0)
            self.statusBar().showMessage("Preview automático ativado.")
        else:
            self._auto_preview_timer.stop()
            self._drag_preview_timer.stop()
            self.statusBar().showMessage("Preview automático desativado; use o botão Atualizar preview.")

    def _toggle_overlays(self, enabled: bool) -> None:
        self.preview_widget.set_overlays_visible(enabled)
        self.overlay_button.setText("Ocultar overlays" if enabled else "Mostrar overlays")

    def _drag_panel(self):
        return self.slide2_settings_panel if self._preview_slide_kind == "slide2" else self.settings_panel

    def _on_element_drag_started(self, element: str) -> None:
        if not (0 <= self.current_index < len(self.items)):
            return
        if self._preview_slide_kind == "montage" and element.startswith("gallery_image_"):
            slide = self._selected_montage_slide()
            if slide is None:
                return
            try:
                image_index = int(element.rsplit("_", 1)[1])
            except ValueError:
                return
            slide.selected_image_index = image_index
            self.gallery_settings_panel.select_image(image_index)
            self._drag_target = element
            self._drag_origin_offsets = self.gallery_settings_panel.image_offsets(image_index)
            self._dragging_preview = True
            self._auto_preview_timer.stop()
            self.statusBar().showMessage(f"A reposicionar foto {image_index + 1}…")
            return
        panel = self._drag_panel()
        self._drag_target = element
        self._drag_origin_offsets = panel.element_offsets(element)
        self._dragging_preview = True
        self._auto_preview_timer.stop()
        self.statusBar().showMessage(f"A reposicionar {element}…")

    def _on_element_drag_delta(self, element: str, delta_x: int, delta_y: int) -> None:
        if (
            not self._dragging_preview
            or element != self._drag_target
            or not (0 <= self.current_index < len(self.items))
        ):
            return
        x = self._drag_origin_offsets[0] + delta_x
        y = self._drag_origin_offsets[1] + delta_y
        if self._preview_slide_kind == "montage" and element.startswith("gallery_image_"):
            slide = self._selected_montage_slide()
            if slide is None:
                return
            image_index = slide.selected_image_index
            self.gallery_settings_panel.set_image_offsets(image_index, x, y, emit_changed=False)
            slide.preview = None
            slide.preview_geometry = None
            if self.auto_preview_checkbox.isChecked() and not self._drag_preview_timer.isActive():
                self._drag_preview_timer.start(self.DRAG_PREVIEW_INTERVAL_MS)
            self.item_status_label.setText(f"Foto {image_index + 1}: X {x} px · Y {y} px")
            return
        panel = self._drag_panel()
        panel.set_element_offsets(element, x, y, emit_changed=False)
        item = self.items[self.current_index]
        if self._preview_slide_kind == "slide2":
            item.slide2_config = self.slide2_settings_panel.config()
            self.default_slide2_config = item.slide2_config
        else:
            item.render_config = self.settings_panel.config()
            self.default_render_config = item.render_config
        item.status = "Pendente"
        item.errors.clear()
        item.warnings.clear()
        self._sync_row(self.current_index)
        actual_x, actual_y = panel.element_offsets(element)
        self.item_status_label.setText(f"{element.capitalize()}: X {actual_x} px · Y {actual_y} px")

        if self.auto_preview_checkbox.isChecked() and not self._drag_preview_timer.isActive():
            self._drag_preview_timer.start(self.DRAG_PREVIEW_INTERVAL_MS)
        if self._preview_slide_kind == "slide1" and not self._slide2_cache_timer.isActive():
            self._slide2_cache_timer.start(self.DRAG_PREVIEW_INTERVAL_MS + 80)

    def _on_element_drag_finished(self, element: str) -> None:
        if not self._dragging_preview:
            return
        self._dragging_preview = False
        self._drag_target = ""
        self._drag_preview_timer.stop()
        if self._preview_slide_kind == "montage" and element.startswith("gallery_image_"):
            slide = self._selected_montage_slide()
            if slide is None:
                return
            x, y = self.gallery_settings_panel.image_offsets(slide.selected_image_index)
            if self.auto_preview_checkbox.isChecked():
                self._auto_refresh_preview()
            self._mark_project_dirty()
            self._schedule_history_commit()
            self.statusBar().showMessage(f"Posição da foto {slide.selected_image_index + 1} atualizada: X {x} px · Y {y} px.")
            return
        panel = self._drag_panel()
        x, y = panel.element_offsets(element)
        if self.auto_preview_checkbox.isChecked():
            self._auto_refresh_preview()
        else:
            self.item_status_label.setText(
                f"Posição de {element} alterada para X {x} px · Y {y} px — clique em Atualizar preview."
            )
        if self._preview_slide_kind == "slide1":
            self._slide2_cache_timer.start(0)
        self._mark_project_dirty()
        self._schedule_history_commit()
        self.statusBar().showMessage(f"Posição de {element} atualizada.")

    # Compatibilidade com integrações e testes anteriores centrados na imagem principal.
    def _on_preview_drag_started(self) -> None:
        self._on_element_drag_started("image")

    def _on_preview_drag_delta(self, delta_x: int, delta_y: int) -> None:
        self._on_element_drag_delta("image", delta_x, delta_y)

    def _on_preview_drag_finished(self) -> None:
        self._on_element_drag_finished("image")

    def load_preset_into_current(self, name: str) -> None:
        if not (0 <= self.current_index < len(self.items)):
            return
        config = self.settings_store.load_preset(name)
        if config is None:
            QMessageBox.warning(self, "Preset não encontrado", f"Não foi possível carregar o preset '{name}'.")
            return
        item = self.items[self.current_index]
        item.render_config = config
        self.settings_panel.set_config(config)
        self.default_render_config = config
        self.settings_store.save_last_used(config)
        self._mark_item_pending(item, f"Preset '{name}' carregado.")
        self._mark_project_dirty()
        self._schedule_history_commit()
        self._schedule_auto_preview(0)

    def save_current_as_preset(self) -> None:
        if not (0 <= self.current_index < len(self.items)):
            return
        name, ok = QInputDialog.getText(self, "Guardar preset", "Nome do preset:")
        if not ok:
            return
        name = name.strip()
        if not name:
            QMessageBox.warning(self, "Nome inválido", "Introduza um nome para o preset.")
            return
        try:
            self.settings_store.save_user_preset(name, self.settings_panel.config())
        except Exception as exc:
            QMessageBox.warning(self, "Não foi possível guardar", str(exc))
            return
        self.settings_panel.set_preset_names(self.settings_store.list_presets(), selected=name)
        self.statusBar().showMessage(f"Preset '{name}' guardado.")

    def delete_selected_preset(self, name: str) -> None:
        if not name:
            return
        if self.settings_store.is_builtin_preset(name):
            QMessageBox.information(self, "Preset incorporado", "Os presets incorporados não podem ser apagados.")
            return
        answer = QMessageBox.question(self, "Apagar preset", f"Pretende apagar o preset '{name}'?")
        if answer != QMessageBox.StandardButton.Yes:
            return
        if self.settings_store.delete_user_preset(name):
            self.settings_panel.set_preset_names(self.settings_store.list_presets())
            self.statusBar().showMessage(f"Preset '{name}' apagado.")

    def save_current_as_startup_default(self) -> None:
        if not (0 <= self.current_index < len(self.items)):
            return
        config = self.settings_panel.config()
        self.settings_store.save_startup_default(config)
        self.default_render_config = config
        self.statusBar().showMessage("Settings atuais guardadas como padrão de arranque.")
        QMessageBox.information(
            self,
            "Settings guardadas",
            "As settings atuais foram guardadas como padrão.\n\nNovas imagens irão usar esta configuração por defeito.",
        )

    def load_saved_startup_default(self) -> None:
        if not (0 <= self.current_index < len(self.items)):
            return
        config = self.settings_store.load_startup_default()
        if config is None:
            QMessageBox.information(self, "Sem settings guardadas", "Ainda não existe uma configuração padrão guardada.")
            return
        item = self.items[self.current_index]
        item.render_config = config
        self.settings_panel.set_config(config)
        self.default_render_config = config
        self.settings_store.save_last_used(config)
        self._mark_item_pending(item, "Configuração padrão carregada.")
        self._mark_project_dirty()
        self._schedule_history_commit()
        self._schedule_auto_preview(0)

    def reset_layout(self) -> None:
        if not (0 <= self.current_index < len(self.items)):
            return
        item = self.items[self.current_index]
        item.render_config = DEFAULT_CONFIG
        self.settings_panel.set_config(DEFAULT_CONFIG)
        self._mark_item_pending(item, "Layout reposto.")
        self._mark_project_dirty()
        self._schedule_history_commit()
        self._schedule_auto_preview(0)

    def reset_slide2_layout(self) -> None:
        if not (0 <= self.current_index < len(self.items)):
            return
        item = self.items[self.current_index]
        item.slide2_config = DEFAULT_SLIDE2_CONFIG
        self.default_slide2_config = DEFAULT_SLIDE2_CONFIG
        self.slide2_settings_panel.set_config(DEFAULT_SLIDE2_CONFIG)
        self._mark_item_pending(item, "Definições do Slide 2 repostas.")
        self._mark_project_dirty()
        self._schedule_history_commit()
        self._schedule_auto_preview(0)

    def apply_slide2_layout_to_checked(self) -> None:
        if not (0 <= self.current_index < len(self.items)):
            return
        config = self.slide2_settings_panel.config()
        changed = 0
        for row, item in enumerate(self.items):
            if item.asset_role == "base":
                item.slide2_config = config
                item.status = "Pendente"
                item.errors.clear()
                item.warnings.clear()
                self._sync_row(row)
                changed += 1
        self.default_slide2_config = config
        self._mark_project_dirty()
        self.statusBar().showMessage(f"Definições do Slide 2 aplicadas a {changed} item(ns).")
        self._schedule_auto_preview(0)

    def apply_layout_to_checked(self) -> None:
        if not (0 <= self.current_index < len(self.items)):
            return
        config = self.settings_panel.config()
        changed = 0
        for row, item in enumerate(self.items):
            if item.asset_role == "base":
                item.render_config = config
                item.status = "Pendente"
                item.errors.clear()
                item.warnings.clear()
                self._sync_row(row)
                changed += 1
        self._mark_project_dirty()
        self.statusBar().showMessage(f"Definições visuais aplicadas a {changed} item(ns).")
        self._schedule_auto_preview(0)

    def apply_layout_group_to_checked(self, group_name: str) -> None:
        if not (0 <= self.current_index < len(self.items)):
            return
        fields = LAYOUT_FIELD_GROUPS.get(group_name)
        if not fields:
            return
        source = self.settings_panel.config()
        changed = 0
        values = {field: getattr(source, field) for field in fields}
        for row, item in enumerate(self.items):
            if item.asset_role == "base":
                item.render_config = replace(item.render_config, **values)
                item.status = "Pendente"
                item.errors.clear()
                item.warnings.clear()
                self._sync_row(row)
                changed += 1
        self._mark_project_dirty()
        self.statusBar().showMessage(f"Grupo '{group_name}' aplicado a {changed} item(ns).")
        self._schedule_auto_preview(0)

    def _sync_row(self, row: int) -> None:
        if not (0 <= row < len(self.items)):
            return
        item = self.items[row]
        role_label = "Base (Slides 1–2)" if item.asset_role == "base" else "Galeria (Slides 3–10)"
        try:
            orientation = "Horizontal" if image_orientation(item.path) == "landscape" else "Vertical"
        except Exception:
            orientation = "—"
        self.table.item(row, self.COL_ROLE).setText(role_label)
        self.table.item(row, self.COL_ORIENTATION).setText(orientation)
        self.table.item(row, self.COL_CATEGORY).setText(item.category if item.asset_role == "base" else "—")
        summary = " / ".join(line.strip() for line in item.headline.splitlines() if line.strip())
        self.table.item(row, self.COL_HEADLINE).setText(summary if item.asset_role == "base" else "—")
        self.table.item(row, self.COL_HIGHLIGHTS).setText(item.highlights if item.asset_role == "base" else "—")
        self.table.item(row, self.COL_STATUS).setText(item.status)
        self._paint_status(row)

    def _paint_status(self, row: int) -> None:
        item = self.items[row]
        cell = self.table.item(row, self.COL_STATUS)
        if item.errors:
            cell.setForeground(QColor("#d9534f"))
        elif item.warnings:
            cell.setForeground(QColor("#d8a82f"))
        elif item.status == "OK":
            cell.setForeground(QColor("#4caf50"))
        else:
            cell.setForeground(QColor("#aaaaaa"))

    def update_preview(self, *_args) -> None:
        self._auto_preview_timer.stop()
        self._drag_preview_timer.stop()
        self._refresh_preview(show_busy_cursor=True, show_dialog_on_error=True)

    def _auto_refresh_preview(self) -> None:
        self._refresh_preview(show_busy_cursor=False, show_dialog_on_error=False)

    def _refresh_preview(self, show_busy_cursor: bool, show_dialog_on_error: bool) -> None:
        base = self._base_item()
        if base is None:
            return
        index = self._base_index()
        slide_number = self.current_slide_number
        montage_slide = self._selected_montage_slide() if slide_number >= 3 else None

        if slide_number >= 3:
            if montage_slide is None:
                self.preview_widget.clear_preview(f"O Slide {slide_number} ainda não foi criado.")
                return
            missing = [path.name for path in montage_slide.image_paths if not path.exists()]
            base.errors = [f"Fotografia não encontrada: {name}" for name in missing]
            base.warnings = list(base.montage_warnings)
        elif slide_number == 2:
            validation = validate_slide2_preview_context(base.path)
            base.errors = list(validation.errors)
            base.warnings = list(validation.warnings)
            slide2_validation = validate_slide2_content(base.article_url, base.summary_text, True)
            base.warnings.extend(w for w in slide2_validation.warnings if w not in base.warnings)
        else:
            validation = validate_item(base.path, base.headline, base.highlights, base.category)
            base.errors = list(validation.errors)
            base.warnings = list(validation.warnings)

        if base.errors:
            base.status = "Erro"
            self._sync_row(index)
            self._update_item_status_label(base)
            self.preview_warnings.setText("\n".join([*base.errors, *base.warnings]))
            self.preview_widget.clear_preview(f"Não foi possível gerar o Slide {slide_number}.")
            return

        self._preview_request_id += 1
        request_id = self._preview_request_id
        self._preview_request_context[request_id] = (index, show_dialog_on_error, slide_number)
        base.status = "A renderizar…"
        self._sync_row(index)
        self.item_status_label.setText(f"A renderizar preview do Slide {slide_number} em segundo plano…")
        if show_busy_cursor:
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)

        slide2_headline = base.headline if base.slide2_use_slide1_headline else base.slide2_headline
        worker = PreviewWorker(
            request_id=request_id,
            fonts_dir=self.fonts_dir,
            image_path=base.path,
            headline=slide2_headline if slide_number == 2 else base.headline,
            highlights=base.highlights,
            category=base.category,
            config=base.render_config,
            slide_kind="montage" if slide_number >= 3 else ("slide2" if slide_number == 2 else "slide1"),
            summary_text=base.summary_text,
            article_url=base.article_url,
            author_credit=base.author_credit,
            slide2_config=base.slide2_config,
            montage_slide=montage_slide,
            is_stale=lambda: request_id != self._preview_request_id,
        )
        worker.signals.finished.connect(self._on_preview_worker_finished)
        worker.signals.failed.connect(self._on_preview_worker_failed)
        self.thread_pool.start(worker)

    def _on_preview_worker_finished(self, request_id: int, result) -> None:
        context = self._preview_request_context.pop(request_id, None)
        if context is None:
            return
        index, _show_dialog, slide_number = context
        if QApplication.overrideCursor() is not None:
            QApplication.restoreOverrideCursor()
        if not (0 <= index < len(self.items)) or request_id != self._preview_request_id:
            return
        base = self.items[index]
        if slide_number >= 3:
            montage_index = slide_number - 3
            if 0 <= montage_index < len(base.montage_slides):
                slide = base.montage_slides[montage_index]
                slide.preview = result.image
                slide.preview_geometry = getattr(result, "geometry", None)
        elif slide_number == 2:
            base.slide2_preview = result.image
            base.slide2_preview_geometry = getattr(result, "geometry", None)
        else:
            base.preview = result.image
            base.preview_geometry = getattr(result, "geometry", None)
        base.warnings.extend(warning for warning in result.warnings if warning not in base.warnings)
        base.status = "Aviso" if base.warnings else "OK"
        self._sync_row(index)
        self._refresh_slide_buttons()
        if index == self.current_index and slide_number == self.current_slide_number:
            self._update_item_status_label(base)
            self._show_preview_for_current_mode(base)

    def _on_preview_worker_failed(self, request_id: int, message: str) -> None:
        context = self._preview_request_context.pop(request_id, None)
        if context is None:
            return
        index, show_dialog, slide_number = context
        if QApplication.overrideCursor() is not None:
            QApplication.restoreOverrideCursor()
        if not (0 <= index < len(self.items)) or request_id != self._preview_request_id:
            return
        base = self.items[index]
        base.errors = [message.split("\n\n", 1)[0]]
        base.status = "Erro"
        self._sync_row(index)
        if index == self.current_index and slide_number == self.current_slide_number:
            self._update_item_status_label(base)
            self.preview_widget.clear_preview(f"Não foi possível gerar o Slide {slide_number}.")
            self.preview_warnings.setText("\n".join([*base.errors, *base.warnings]))
        if show_dialog:
            QMessageBox.critical(self, "Erro ao gerar preview", message)

    def _render_item(
        self,
        item: ImageItem,
        show_dialog_on_error: bool = False,
        show_busy_cursor: bool = False,
    ) -> bool:
        validation = validate_item(item.path, item.headline, item.highlights, item.category)
        item.errors = list(validation.errors)
        item.warnings = list(validation.warnings)
        if item.errors:
            item.status = "Erro"
            return False
        try:
            if show_busy_cursor:
                QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            slide1_config = item.render_config
            if not slide1_config.left_watermark_text.strip() and item.author_credit.strip():
                slide1_config = replace(slide1_config, left_watermark_text=item.author_credit.strip())
            result = self.renderer.render(
                item.path,
                item.headline,
                item.highlights,
                item.category,
                config=slide1_config,
            )
            item.preview = result.image
            item.preview_geometry = result.geometry
            item.warnings.extend(warning for warning in result.warnings if warning not in item.warnings)
            item.status = "Aviso" if item.warnings else "OK"
            return True
        except Exception as exc:
            item.errors.append(str(exc))
            item.status = "Erro"
            if show_dialog_on_error:
                QMessageBox.critical(self, "Erro ao gerar preview", f"{exc}\n\n{traceback.format_exc()}")
            return False
        finally:
            if show_busy_cursor:
                QApplication.restoreOverrideCursor()

    def _update_item_status_label(self, item: ImageItem) -> None:
        messages = [f"Estado: {item.status}"]
        if item.errors:
            messages.append("Erros: " + " | ".join(item.errors))
        elif item.warnings:
            messages.append("Avisos: " + " | ".join(item.warnings))
        self.item_status_label.setText("\n".join(messages))

    def apply_category_to_checked(self) -> None:
        category = self.category_combo.currentText().strip().upper() or "NEWS"
        changed = 0
        for row, item in enumerate(self.items):
            if item.asset_role == "base":
                item.category = category
                item.status = "Pendente"
                item.errors.clear()
                item.warnings.clear()
                self._sync_row(row)
                changed += 1
        if 0 <= self.current_index < len(self.items):
            self._load_editor(self.items[self.current_index])
        self._mark_project_dirty()
        self.statusBar().showMessage(f"Categoria '{category}' aplicada a {changed} item(ns).")
        self._schedule_auto_preview(0)

    def choose_output_dir(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Escolher pasta de exportação", str(self.output_dir))
        if folder:
            self.output_dir = Path(folder)
            self._mark_project_dirty()
            self.statusBar().showMessage(f"Pasta de exportação: {self.output_dir}")

    def remove_checked(self) -> None:
        indices = [index for index, item in enumerate(self.items) if item.checked]
        if not indices and 0 <= self.selected_asset_index < len(self.items):
            indices = [self.selected_asset_index]
        if not indices:
            QMessageBox.information(self, "Nada para remover", "Marque uma ou mais imagens para as remover.")
            return

        if self.isVisible():
            answer = QMessageBox.question(
                self,
                "Remover imagens",
                f"Pretende remover {len(indices)} imagem(ns) marcada(s) do projeto?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return

        self._auto_preview_timer.stop()
        self._drag_preview_timer.stop()
        next_row = min(indices[0], max(0, len(self.items) - len(indices) - 1))
        removed_paths = {self.items[row].path for row in indices}
        removed_base_item = next((self.items[row] for row in indices if self.items[row].asset_role == "base"), None)
        removed_base = removed_base_item is not None
        for row in sorted(indices, reverse=True):
            self.items.pop(row)
            self.table.removeRow(row)
        if self.items and removed_base:
            replacement = self.items[0]
            replacement.asset_role = "base"
            if removed_base_item is not None:
                for field in (
                    "category", "headline", "highlights", "article_url", "summary_text",
                    "slide2_enabled", "author_credit", "render_config", "slide2_config",
                    "slide2_use_slide1_headline", "slide2_headline", "montage_slides", "montage_warnings",
                ):
                    setattr(replacement, field, getattr(removed_base_item, field))
        base = self._base_item()
        if base is not None:
            excluded_paths = set(removed_paths)
            excluded_paths.add(base.path)
            retained_slides = []
            for slide in base.montage_slides:
                slide.image_paths = [path for path in slide.image_paths if path not in excluded_paths]
                if not slide.image_paths:
                    continue
                if len(slide.image_paths) == 1:
                    try:
                        slide.layout = f"single_{image_orientation(slide.image_paths[0])}"
                    except Exception:
                        slide.layout = "single_portrait"
                elif len(slide.image_paths) >= 2:
                    try:
                        orientations = [image_orientation(path) for path in slide.image_paths[:2]]
                        slide.layout = (
                            f"double_{orientations[0]}"
                            if len(set(orientations)) == 1
                            else "double_portrait"
                        )
                    except Exception:
                        slide.layout = "double_portrait"
                slide.preview = None
                slide.preview_geometry = None
                retained_slides.append(slide)
            base.montage_slides = retained_slides
        for row in range(len(self.items)):
            self._sync_row(row)
        self._mark_project_dirty()
        self.current_index = self._base_index()
        if self.items:
            self.table.selectRow(min(next_row, len(self.items) - 1))
            self._refresh_slide_buttons()
        else:
            self.preview_widget.clear_preview()
            self.preview_warnings.clear()
            self._set_editor_enabled(False)
        self.statusBar().showMessage(f"{len(indices)} imagem(ns) removida(s).")

    def remove_current(self) -> None:
        """Compatibility alias; removal now follows the checked rows."""
        self.remove_checked()

    def export_checked(self) -> None:
        base_index = self._base_index()
        self._export_indices([base_index] if base_index >= 0 else [])

    def export_all(self) -> None:
        base_index = self._base_index()
        self._export_indices([base_index] if base_index >= 0 else [])

    def _preflight_rows(self, indices: list[int]) -> tuple[list[PreflightRow], list[int]]:
        from PIL import Image as PILImage

        rows: list[PreflightRow] = []
        valid_indices: list[int] = []
        for index in indices:
            item = self.items[index]
            validation = validate_item(item.path, item.headline, item.highlights, item.category)
            errors = list(validation.errors)
            warnings = list(validation.warnings)
            slide2_validation = validate_slide2_content(item.article_url, item.summary_text, item.slide2_enabled)
            errors.extend(error for error in slide2_validation.errors if error not in errors)
            warnings.extend(w for w in slide2_validation.warnings if w not in warnings)
            slide2_headline = item.headline if item.slide2_use_slide1_headline else item.slide2_headline
            photographer = item.author_credit or item.render_config.left_watermark_text
            placeholder_errors = validate_export_placeholders(slide2_headline, item.summary_text, item.article_url, photographer)
            errors.extend(e for e in placeholder_errors if e not in errors)
            for slide_number, montage_slide in enumerate(item.montage_slides, start=3):
                for path in montage_slide.image_paths:
                    if not path.exists():
                        errors.append(f"Slide {slide_number}: fotografia não encontrada — {path.name}.")
            warnings.extend(w for w in item.montage_warnings if w not in warnings)
            if item.path.exists():
                try:
                    with PILImage.open(item.path) as image:
                        width, height = image.size
                    if width < 1080 and height < 1350:
                        warnings.append(f"Resolução original baixa: {width} × {height} px.")
                except Exception as exc:
                    errors.append(f"Não foi possível inspecionar a imagem: {exc}")
            warnings.extend(w for w in self.renderer.font_warnings(item.render_config) if w not in warnings)
            geometry = item.preview_geometry
            if geometry is not None:
                for label, bounds in (("Headline", geometry.headline), ("CTA", geometry.cta), ("Watermark", geometry.watermark)):
                    if bounds.x < 0 or bounds.y < 0 or bounds.right > geometry.canvas_width or bounds.bottom > geometry.canvas_height:
                        warnings.append(f"{label} está parcialmente fora do canvas.")
            status = "Erro" if errors else ("Aviso" if warnings else "OK")
            details = "; ".join([*errors, *warnings]) or "Pronta para exportar."
            rows.append(PreflightRow(index, item.display_name, status, details))
            if not errors:
                valid_indices.append(index)
        return rows, valid_indices

    def _export_indices(self, indices: list[int]) -> None:
        if not indices:
            QMessageBox.information(self, "Nada para exportar", "Adicione e selecione imagens antes de exportar.")
            return
        if self._active_export_worker is not None:
            QMessageBox.information(self, "Exportação em curso", "Já existe uma exportação em segundo plano.")
            return
        try:
            self.output_dir.mkdir(parents=True, exist_ok=True)
            probe = self.output_dir / ".write_test"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink(missing_ok=True)
        except Exception as exc:
            QMessageBox.critical(self, "Sem permissão", f"Não é possível escrever na pasta de exportação: {exc}")
            return

        rows, valid_indices = self._preflight_rows(indices)
        preflight = PreflightDialog(rows, self)
        if preflight.exec() != QDialog.DialogCode.Accepted:
            return
        if not valid_indices:
            QMessageBox.warning(self, "Sem imagens válidas", "Nenhuma imagem passou a validação pré-exportação.")
            return

        jobs = []
        for index in valid_indices:
            item = self.items[index]
            slide2_headline = item.headline if item.slide2_use_slide1_headline else item.slide2_headline
            jobs.append(
                ExportJob(
                    index=index,
                    image_path=item.path,
                    headline=item.headline,
                    highlights=item.highlights,
                    category=item.category,
                    config=item.render_config,
                    article_url=item.article_url,
                    summary_text=item.summary_text,
                    slide2_enabled=True,
                    author_credit=item.author_credit,
                    slide2_config=item.slide2_config,
                    montage_slides=tuple(item.montage_slides),
                    slide2_headline=slide2_headline,
                )
            )
        worker = ExportWorker(self.fonts_dir, self.output_dir, jobs)
        self._active_export_worker = worker
        progress = QProgressDialog("A preparar exportação…", "Cancelar", 0, len(jobs), self)
        progress.setWindowModality(Qt.WindowModality.NonModal)
        progress.setMinimumDuration(0)
        progress.setAutoClose(False)
        progress.canceled.connect(worker.cancel)
        worker.signals.progress.connect(
            lambda done, total, name: (
                progress.setMaximum(total),
                progress.setValue(done),
                progress.setLabelText(f"A exportar {name}…" if name else "A concluir exportação…"),
            )
        )
        worker.signals.itemFinished.connect(self._on_export_item_finished)
        worker.signals.itemFailed.connect(self._on_export_item_failed)
        worker.signals.finished.connect(lambda exported, warnings, failures: self._on_export_finished(progress, exported, warnings, failures))
        self.thread_pool.start(worker)

    def _on_export_item_finished(self, index: int, payload) -> None:
        if not (0 <= index < len(self.items)):
            return
        item = self.items[index]
        slide1_result = payload["slide1_result"]
        item.preview = slide1_result.image
        item.preview_geometry = slide1_result.geometry
        slide2_result = payload.get("slide2_result")
        if slide2_result is not None:
            item.slide2_preview = slide2_result.image
            item.slide2_preview_geometry = getattr(slide2_result, "geometry", None)
            combined_warnings = list(dict.fromkeys([*slide1_result.warnings, *slide2_result.warnings]))
        else:
            combined_warnings = list(slide1_result.warnings)
        montage_results = payload.get("montage_results", [])
        for montage_index, montage_result in enumerate(montage_results):
            if montage_index < len(item.montage_slides):
                item.montage_slides[montage_index].preview = montage_result.image
                item.montage_slides[montage_index].preview_geometry = montage_result.geometry
                combined_warnings.extend(montage_result.warnings)
        item.warnings = list(dict.fromkeys(combined_warnings))
        item.errors.clear()
        item.status = "Aviso" if item.warnings else "OK"
        self._sync_row(index)
        self._refresh_slide_buttons()

    def _on_export_item_failed(self, index: int, message: str) -> None:
        if not (0 <= index < len(self.items)):
            return
        item = self.items[index]
        item.errors = [message]
        item.status = "Erro"
        self._sync_row(index)

    def _on_export_finished(self, progress, exported, warnings, failures) -> None:
        progress.setValue(progress.maximum())
        progress.close()
        self._active_export_worker = None
        summary = [f"Exportadas: {len(exported)}", f"Falhas: {len(failures)}", f"Com avisos: {len(warnings)}"]
        details: list[str] = []
        if exported:
            details.append("Ficheiros:\n" + "\n".join(exported))
        if warnings:
            details.append("Avisos:\n" + "\n".join(warnings))
        if failures:
            details.append("Falhas:\n" + "\n".join(failures))
        box = QMessageBox(self)
        box.setWindowTitle("Exportação concluída")
        box.setIcon(QMessageBox.Icon.Information if not failures else QMessageBox.Icon.Warning)
        box.setText("\n".join(summary))
        box.setDetailedText("\n\n".join(details))
        box.exec()

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt API
        if self.isVisible() and self.project_dirty:
            answer = QMessageBox.question(
                self,
                "Guardar projeto",
                "Existem alterações não guardadas. Pretende guardar antes de fechar?",
                QMessageBox.StandardButton.Save
                | QMessageBox.StandardButton.Discard
                | QMessageBox.StandardButton.Cancel,
            )
            if answer == QMessageBox.StandardButton.Cancel:
                event.ignore()
                return
            if answer == QMessageBox.StandardButton.Save:
                self.save_project()
                if self.project_dirty:
                    event.ignore()
                    return
            elif answer == QMessageBox.StandardButton.Discard:
                self.project_dirty = False
                self.project_store.clear_autosave()
        if self._active_export_worker is not None:
            self._active_export_worker.cancel()
        if 0 <= self.current_index < len(self.items):
            try:
                self.settings_store.save_last_used(self.settings_panel.config())
                if self.project_dirty:
                    self._perform_autosave()
            except Exception:
                pass
        super().closeEvent(event)
