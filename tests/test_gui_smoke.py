import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QThreadPool
from PySide6.QtWidgets import QApplication

from tbp_generator.gui.main_window import MainWindow


@pytest.fixture(autouse=True)
def drain_render_pool():
    # Closed windows leave previews queued on the global pool; they share renderer locks with the next test.
    yield
    QThreadPool.globalInstance().waitForDone()


def test_main_window_starts(tmp_path):
    app = QApplication.instance() or QApplication([])
    (tmp_path / "app" / "assets" / "fonts").mkdir(parents=True)
    window = MainWindow(Path(tmp_path))
    assert "Instagram" in window.windowTitle()
    from tbp_generator import __version__

    assert window.windowTitle().endswith(f"— Version {__version__}")
    window.close()


def test_visual_settings_round_trip(tmp_path):
    from dataclasses import replace

    from tbp_generator.core.config import DEFAULT_CONFIG
    from tbp_generator.gui.settings_panel import LayoutSettingsPanel

    app = QApplication.instance() or QApplication([])
    panel = LayoutSettingsPanel()
    expected = replace(
        DEFAULT_CONFIG,
        watermark_top=77,
        watermark_right=66,
        image_scale_percent=115,
        image_offset_x=-90,
        headline_to_cta_gap=33,
    )
    panel.set_config(expected)
    actual = panel.config()

    assert actual.watermark_top == 77
    assert actual.watermark_right == 66
    assert actual.image_scale_percent == 115
    assert actual.image_offset_x == -90
    assert actual.headline_to_cta_gap == 33
    assert isinstance(actual.image_scale_percent, int)
    assert isinstance(actual.headline_line_spacing_ratio, float)
    panel.close()


def test_slide2_settings_round_trip():
    from dataclasses import replace

    from tbp_generator.core.config import DEFAULT_SLIDE2_CONFIG
    from tbp_generator.gui.slide2_settings_panel import Slide2SettingsPanel

    app = QApplication.instance() or QApplication([])
    panel = Slide2SettingsPanel()
    expected = replace(
        DEFAULT_SLIDE2_CONFIG,
        headline_max_font_size=48,
        summary_max_font_size=26,
        summary_justify=False,
        qr_size=210,
        background_blur_radius=52,
    )
    panel.set_config(expected)
    actual = panel.config()

    assert actual.headline_max_font_size == 48
    assert actual.summary_max_font_size == 26
    assert actual.summary_justify is False
    assert actual.qr_size == 210
    assert actual.background_blur_radius == 52
    panel.close()


def test_settings_panel_reflows_between_one_two_and_three_columns():
    from PySide6.QtTest import QTest

    from tbp_generator.gui.settings_panel import LayoutSettingsPanel

    app = QApplication.instance() or QApplication([])
    panel = LayoutSettingsPanel()
    # The offscreen platform's fallback font makes the bottom button bar ~950 px wide, clamping the panel.
    panel.layout().itemAt(1).widget().hide()
    panel.resize(1250, 800)
    panel.show()
    app.processEvents()
    QTest.qWait(60)
    assert panel.column_count == 3

    panel.resize(800, 800)
    app.processEvents()
    QTest.qWait(60)
    assert panel.column_count == 2

    panel.resize(500, 800)
    app.processEvents()
    QTest.qWait(60)
    assert panel.column_count == 1
    panel.close()


def test_preview_widget_drag_reports_canvas_delta_and_overlay_toggle():
    from PIL import Image
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest

    from tbp_generator.core.renderer import ElementBounds, RenderGeometry
    from tbp_generator.gui.preview_widget import PreviewWidget

    app = QApplication.instance() or QApplication([])
    geometry = RenderGeometry(
        canvas_width=1080,
        canvas_height=1350,
        foreground=ElementBounds(0, 0, 1080, 1350),
        watermark=ElementBounds(1000, 40, 32, 420),
        category=ElementBounds(450, 800, 180, 50),
        divider=ElementBounds(420, 880, 240, 3),
        headline=ElementBounds(120, 920, 840, 250),
        headline_safe_area=ElementBounds(120, 900, 840, 300),
        cta=ElementBounds(100, 1270, 880, 45),
    )
    widget = PreviewWidget()
    widget.resize(560, 720)
    widget.set_pil_image(Image.new("RGB", (1080, 1350), "black"), geometry)
    widget.show()
    app.processEvents()
    widget.repaint()
    app.processEvents()

    deltas: list[tuple[int, int]] = []
    widget.imageDragDelta.connect(lambda x, y: deltas.append((x, y)))
    rect = widget.display_rect
    start = QPoint(round(rect.center().x()), round(rect.center().y()))
    end = QPoint(start.x() + 40, start.y() + 30)
    QTest.mousePress(widget, Qt.MouseButton.LeftButton, pos=start)
    QTest.mouseMove(widget, end, delay=10)
    QTest.mouseRelease(widget, Qt.MouseButton.LeftButton, pos=end)
    app.processEvents()

    assert deltas
    assert deltas[-1][0] > 0
    assert deltas[-1][1] > 0
    widget.set_overlays_visible(True)
    assert widget.overlays_visible
    widget.close()


def test_main_window_schedules_debounced_preview_on_layout_change(tmp_path):
    from PIL import Image as PILImage

    app = QApplication.instance() or QApplication([])
    (tmp_path / "app" / "assets" / "fonts").mkdir(parents=True)
    source = tmp_path / "source.jpg"
    PILImage.new("RGB", (1200, 800), "black").save(source)
    window = MainWindow(Path(tmp_path))
    window._add_paths([source])
    app.processEvents()
    window.headline_edit.setPlainText("AUTOMATIC PREVIEW TEST")
    app.processEvents()
    assert window._auto_preview_timer.isActive()
    window.close()


def test_main_window_drag_updates_item_config_and_xy_controls(tmp_path):
    from PIL import Image as PILImage

    app = QApplication.instance() or QApplication([])
    (tmp_path / "app" / "assets" / "fonts").mkdir(parents=True)
    source = tmp_path / "drag-source.jpg"
    PILImage.new("RGB", (1600, 900), "black").save(source)
    window = MainWindow(Path(tmp_path))
    window._add_paths([source])
    app.processEvents()
    window.headline_edit.setPlainText("DRAG POSITION TEST")
    window.update_preview()

    window._on_preview_drag_started()
    window._on_preview_drag_delta(125, -75)
    item = window.items[0]
    assert item.render_config.image_offset_x == 125
    assert item.render_config.image_offset_y == -75
    assert window.settings_panel.image_offsets() == (125, -75)
    window._on_preview_drag_finished()
    window.close()


def test_auto_preview_can_be_disabled_without_losing_manual_preview(tmp_path):
    from PIL import Image as PILImage

    app = QApplication.instance() or QApplication([])
    (tmp_path / "app" / "assets" / "fonts").mkdir(parents=True)
    source = tmp_path / "manual-source.jpg"
    PILImage.new("RGB", (1200, 800), "black").save(source)
    window = MainWindow(Path(tmp_path))
    window._add_paths([source])
    app.processEvents()
    window.auto_preview_checkbox.setChecked(False)
    window.headline_edit.setPlainText("MANUAL PREVIEW TEST")
    app.processEvents()
    assert not window._auto_preview_timer.isActive()
    window.update_preview()
    from PySide6.QtTest import QTest
    for _ in range(500):  # up to 10 s: first previews compete with Slide 2 and gallery renders
        app.processEvents()
        if window.items[0].preview is not None:
            break
        QTest.qWait(20)
    assert window.items[0].preview is not None
    window.close()


def test_preview_zoom_fit_manual_and_limits():
    from PIL import Image

    from tbp_generator.gui.preview_widget import PreviewWidget

    app = QApplication.instance() or QApplication([])
    widget = PreviewWidget()
    widget.resize(560, 720)
    widget.set_pil_image(Image.new("RGB", (1080, 1350), "black"))
    widget.show()
    app.processEvents()

    assert widget.fit_mode
    fit_percent = widget.zoom_percent
    assert 1 <= fit_percent < 100

    widget.set_zoom_percent(150)
    assert not widget.fit_mode
    assert widget.zoom_percent == 150
    assert widget.display_rect.width() > widget.width()

    widget.set_zoom_percent(999)
    assert widget.zoom_percent == 400
    widget.set_zoom_percent(1)
    assert widget.zoom_percent == 10

    widget.set_fit_mode()
    assert widget.fit_mode
    widget.close()


def test_preview_view_pan_does_not_emit_artwork_drag():
    from PIL import Image
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest

    from tbp_generator.gui.preview_widget import PreviewWidget

    app = QApplication.instance() or QApplication([])
    widget = PreviewWidget()
    widget.resize(500, 650)
    widget.set_pil_image(Image.new("RGB", (1080, 1350), "black"))
    widget.set_zoom_percent(150)
    widget.show()
    app.processEvents()

    artwork_deltas: list[tuple[int, int]] = []
    widget.imageDragDelta.connect(lambda x, y: artwork_deltas.append((x, y)))
    start = QPoint(widget.width() // 2, widget.height() // 2)
    end = QPoint(start.x() + 80, start.y() + 60)
    QTest.mousePress(widget, Qt.MouseButton.MiddleButton, pos=start)
    QTest.mouseMove(widget, end, delay=10)
    QTest.mouseRelease(widget, Qt.MouseButton.MiddleButton, pos=end)
    app.processEvents()

    assert not artwork_deltas
    assert widget.pan_offset.x() != 0 or widget.pan_offset.y() != 0
    widget.close()


def test_main_window_zoom_controls_update_preview_widget(tmp_path):
    app = QApplication.instance() or QApplication([])
    (tmp_path / "app" / "assets" / "fonts").mkdir(parents=True)
    window = MainWindow(Path(tmp_path))

    window.zoom_combo.setCurrentText("150%")
    app.processEvents()
    assert window.preview_widget.zoom_percent == 150
    assert not window.preview_widget.fit_mode

    window.fit_preview_button.click()
    app.processEvents()
    assert window.preview_widget.fit_mode
    assert window.zoom_combo.currentText() == "Ajustar"
    window.close()


def test_settings_panel_round_trips_selected_font_keys():
    from dataclasses import replace

    from tbp_generator.core.config import DEFAULT_CONFIG
    from tbp_generator.gui.settings_panel import LayoutSettingsPanel

    app = QApplication.instance() or QApplication([])
    panel = LayoutSettingsPanel()
    panel.set_font_options([
        ('headline-mediumttf', 'Headline Medium'),
        ('poppins-regularttf', 'Poppins Regular'),
    ])
    expected = replace(
        DEFAULT_CONFIG,
        headline_font_name='headline-mediumttf',
        category_font_name='poppins-regularttf',
        cta_left_font_name='poppins-regularttf',
        cta_domain_font_name='headline-mediumttf',
        watermark_font_name='poppins-regularttf',
    )
    panel.set_config(expected)
    actual = panel.config()

    assert actual.headline_font_name == 'headline-mediumttf'
    assert actual.category_font_name == 'poppins-regularttf'
    assert actual.cta_left_font_name == 'poppins-regularttf'
    assert actual.cta_domain_font_name == 'headline-mediumttf'
    assert actual.watermark_font_name == 'poppins-regularttf'
    panel.close()


def test_settings_panel_can_receive_preset_names():
    from tbp_generator.gui.settings_panel import LayoutSettingsPanel

    app = QApplication.instance() or QApplication([])
    panel = LayoutSettingsPanel()
    panel.set_preset_names(['Predefinição padrão', 'TBP Slim Headline', 'Meu Preset'], selected='Meu Preset')
    assert panel.preset_combo.currentText() == 'Meu Preset'
    panel.close()


def test_main_window_new_items_use_saved_startup_default(tmp_path):
    from dataclasses import replace
    from PIL import Image as PILImage

    from tbp_generator.core.config import DEFAULT_CONFIG
    from tbp_generator.core.settings_store import SettingsStore

    app = QApplication.instance() or QApplication([])
    startup = replace(DEFAULT_CONFIG, image_offset_x=123, headline_scale_x_percent=85)
    import os
    store = SettingsStore(Path(os.environ['TBP_USER_DATA_DIR']) / 'settings')
    store.save_startup_default(startup)
    (tmp_path / 'app' / 'assets' / 'fonts').mkdir(parents=True)
    source = tmp_path / 'preset-source.jpg'
    PILImage.new('RGB', (1200, 800), 'black').save(source)

    window = MainWindow(Path(tmp_path))
    window._add_paths([source])
    assert window.items[0].render_config.image_offset_x == 123
    assert window.items[0].render_config.headline_scale_x_percent == 85
    window.close()


def test_partial_layout_apply_changes_base_only_and_preserves_gallery_assets(tmp_path):
    from dataclasses import replace
    from PIL import Image as PILImage

    from tbp_generator.core.config import DEFAULT_CONFIG

    app = QApplication.instance() or QApplication([])
    (tmp_path / "app" / "assets" / "fonts").mkdir(parents=True)
    source1 = tmp_path / "one.jpg"
    source2 = tmp_path / "two.jpg"
    PILImage.new("RGB", (1200, 800), "black").save(source1)
    PILImage.new("RGB", (1200, 800), "black").save(source2)
    window = MainWindow(Path(tmp_path))
    window._add_paths([source1, source2])
    window.items[0].render_config = replace(DEFAULT_CONFIG, headline_tracking=8, image_offset_x=50)
    window.items[1].render_config = replace(DEFAULT_CONFIG, headline_tracking=0, image_offset_x=-25)
    window.table.selectRow(0)
    app.processEvents()
    window.settings_panel.set_config(window.items[0].render_config)
    window.apply_layout_group_to_checked("Headline")

    assert window.items[0].render_config.headline_tracking == 8
    assert window.items[0].render_config.image_offset_x == 50
    assert window.items[1].asset_role == "gallery"
    assert window.items[1].render_config.headline_tracking == 0
    assert window.items[1].render_config.image_offset_x == -25
    window.close()


def test_item_history_undo_and_redo(tmp_path):
    from PIL import Image as PILImage

    app = QApplication.instance() or QApplication([])
    (tmp_path / "app" / "assets" / "fonts").mkdir(parents=True)
    source = tmp_path / "history.jpg"
    PILImage.new("RGB", (1200, 800), "black").save(source)
    window = MainWindow(Path(tmp_path))
    window._add_paths([source])
    app.processEvents()
    window.headline_edit.setPlainText("FIRST")
    window._commit_history_snapshot()
    window.headline_edit.setPlainText("SECOND")
    window._commit_history_snapshot()
    window.undo_current_item()
    assert window.items[0].headline == "FIRST"
    window.redo_current_item()
    assert window.items[0].headline == "SECOND"
    window.close()


def test_project_payload_restores_content_and_settings(tmp_path):
    from dataclasses import replace
    from PIL import Image as PILImage

    from tbp_generator.core.config import DEFAULT_CONFIG

    app = QApplication.instance() or QApplication([])
    (tmp_path / "app" / "assets" / "fonts").mkdir(parents=True)
    source = tmp_path / "project.jpg"
    PILImage.new("RGB", (1200, 800), "black").save(source)
    window = MainWindow(Path(tmp_path))
    payload = {
        "output_dir": tmp_path / "exports",
        "current_index": 0,
        "default_config": replace(DEFAULT_CONFIG, headline_tracking=3),
        "items": [{
            "path": source,
            "category": "REPORT",
            "headline": "RESTORED",
            "highlights": "RESTORED",
            "checked": True,
            "render_config": replace(DEFAULT_CONFIG, image_offset_y=77),
        }],
    }
    window._load_project_payload(payload)
    assert window.items[0].headline == "RESTORED"
    assert window.items[0].render_config.image_offset_y == 77
    assert window.output_dir == tmp_path / "exports"
    window.close()


def test_slide2_settings_panel_reflows_between_one_two_and_three_columns():
    from PySide6.QtTest import QTest

    from tbp_generator.gui.slide2_settings_panel import Slide2SettingsPanel

    app = QApplication.instance() or QApplication([])
    panel = Slide2SettingsPanel()
    panel.resize(1250, 800)
    panel.show()
    app.processEvents()
    QTest.qWait(60)
    assert panel.column_count == 3

    panel.resize(800, 800)
    app.processEvents()
    QTest.qWait(60)
    assert panel.column_count == 2

    panel.resize(500, 800)
    app.processEvents()
    QTest.qWait(60)
    assert panel.column_count == 1
    panel.close()


def test_main_window_creates_saved_projects_folder(tmp_path):
    app = QApplication.instance() or QApplication([])
    (tmp_path / "app" / "assets" / "fonts").mkdir(parents=True)
    window = MainWindow(Path(tmp_path))
    assert window.saved_projects_dir == tmp_path / "saved_projects"
    assert window.saved_projects_dir.is_dir()
    window.close()


def test_remove_checked_removes_every_checked_image(tmp_path):
    from PIL import Image as PILImage
    from PySide6.QtCore import Qt

    app = QApplication.instance() or QApplication([])
    (tmp_path / "app" / "assets" / "fonts").mkdir(parents=True)
    paths = []
    for name in ("one.jpg", "two.jpg", "three.jpg"):
        path = tmp_path / name
        PILImage.new("RGB", (1200, 800), "black").save(path)
        paths.append(path)

    window = MainWindow(Path(tmp_path))
    window._add_paths(paths)
    window.items[0].checked = True
    window.items[1].checked = False
    window.items[2].checked = True
    window.table.item(0, window.COL_CHECK).setCheckState(Qt.CheckState.Checked)
    window.table.item(1, window.COL_CHECK).setCheckState(Qt.CheckState.Unchecked)
    window.table.item(2, window.COL_CHECK).setCheckState(Qt.CheckState.Checked)
    app.processEvents()

    window.remove_checked()
    assert len(window.items) == 1
    assert window.items[0].path.name == "two.jpg"
    window.close()


def test_dragging_slide2_qr_updates_xy_controls_and_item_config(tmp_path):
    from PIL import Image as PILImage

    app = QApplication.instance() or QApplication([])
    (tmp_path / "app" / "assets" / "fonts").mkdir(parents=True)
    source = tmp_path / "slide2-drag.jpg"
    PILImage.new("RGB", (1600, 900), "black").save(source)
    window = MainWindow(Path(tmp_path))
    window._add_paths([source])
    app.processEvents()
    window.auto_preview_checkbox.setChecked(False)
    window._preview_slide_kind = "slide2"

    window._on_element_drag_started("qr")
    window._on_element_drag_delta("qr", 90, -45)
    assert window.items[0].slide2_config.qr_offset_x == 90
    assert window.items[0].slide2_config.qr_offset_y == -45
    assert window.slide2_settings_panel.element_offsets("qr") == (90, -45)
    window._on_element_drag_finished("qr")
    window.close()


def test_dragging_slide1_cta_updates_xy_controls_and_item_config(tmp_path):
    from PIL import Image as PILImage

    app = QApplication.instance() or QApplication([])
    (tmp_path / "app" / "assets" / "fonts").mkdir(parents=True)
    source = tmp_path / "slide1-drag.jpg"
    PILImage.new("RGB", (1600, 900), "black").save(source)
    window = MainWindow(Path(tmp_path))
    window._add_paths([source])
    app.processEvents()
    window.auto_preview_checkbox.setChecked(False)
    window._preview_slide_kind = "slide1"

    window._on_element_drag_started("cta")
    window._on_element_drag_delta("cta", -70, 30)
    assert window.items[0].render_config.cta_offset_x == -70
    assert window.items[0].render_config.cta_offset_y == 30
    assert window.settings_panel.element_offsets("cta") == (-70, 30)
    window._on_element_drag_finished("cta")
    window.close()


def test_preview_widget_detects_and_drags_slide2_qr_element():
    from PIL import Image
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest

    from tbp_generator.core.renderer import ElementBounds
    from tbp_generator.core.slide2_renderer import Slide2Geometry
    from tbp_generator.gui.preview_widget import PreviewWidget

    app = QApplication.instance() or QApplication([])
    geometry = Slide2Geometry(
        canvas_width=1080,
        canvas_height=1350,
        background=ElementBounds(0, 0, 1080, 1350),
        watermark=ElementBounds(1020, 50, 30, 420),
        headline=ElementBounds(120, 80, 760, 100),
        divider=ElementBounds(80, 210, 850, 4),
        summary=ElementBounds(80, 240, 850, 1000),
        qr=ElementBounds(780, 1080, 190, 190),
        credit=ElementBounds(80, 1270, 220, 30),
    )
    widget = PreviewWidget()
    widget.resize(560, 720)
    widget.set_pil_image(Image.new("RGB", (1080, 1350), "black"), geometry)
    widget.show()
    app.processEvents()

    events: list[tuple[str, int, int]] = []
    widget.elementDragDelta.connect(lambda name, x, y: events.append((name, x, y)))
    rect = widget.display_rect
    start = QPoint(
        round(rect.left() + (geometry.qr.x + geometry.qr.width / 2) * rect.width() / geometry.canvas_width),
        round(rect.top() + (geometry.qr.y + geometry.qr.height / 2) * rect.height() / geometry.canvas_height),
    )
    end = QPoint(start.x() + 35, start.y() - 20)
    QTest.mousePress(widget, Qt.MouseButton.LeftButton, pos=start)
    QTest.mouseMove(widget, end, delay=10)
    QTest.mouseRelease(widget, Qt.MouseButton.LeftButton, pos=end)
    app.processEvents()

    assert events
    assert events[-1][0] == "qr"
    assert events[-1][1] > 0
    assert events[-1][2] < 0
    widget.close()


def test_numeric_slider_round_trip_and_visible_value():
    from tbp_generator.gui.numeric_slider import NumericSlider

    app = QApplication.instance() or QApplication([])
    slider = NumericSlider(-100, 100, step=1, suffix=" px")
    slider.setValue(37)
    assert slider.value() == 37
    assert slider.value_label.text() == "37 px"
    slider.value_edit.setText("-12 px")
    slider.value_edit.editingFinished.emit()
    assert slider.value() == -12
    slider.value_edit.setText("500")
    slider.value_edit.editingFinished.emit()
    assert slider.value() == 100
    slider.value_edit.setText("abc")
    slider.value_edit.editingFinished.emit()
    assert slider.value_label.text() == "100 px"
    slider.close()


def test_first_import_is_base_and_following_images_are_gallery(tmp_path):
    from PIL import Image as PILImage

    app = QApplication.instance() or QApplication([])
    (tmp_path / "app" / "assets" / "fonts").mkdir(parents=True)
    paths = []
    for index, size in enumerate(((1400, 900), (900, 1400), (1500, 900)), start=1):
        path = tmp_path / f"asset-{index}.jpg"
        PILImage.new("RGB", size, "black").save(path)
        paths.append(path)

    window = MainWindow(Path(tmp_path))
    window._add_paths(paths)
    app.processEvents()

    assert [item.asset_role for item in window.items] == ["base", "gallery", "gallery"]
    assert window.table.item(0, window.COL_ROLE).text().startswith("Base")
    assert window.table.item(1, window.COL_ROLE).text().startswith("Galeria")
    window.close()


def test_define_selected_gallery_image_as_new_base(tmp_path):
    from PIL import Image as PILImage

    app = QApplication.instance() or QApplication([])
    (tmp_path / "app" / "assets" / "fonts").mkdir(parents=True)
    first = tmp_path / "first.jpg"
    second = tmp_path / "second.jpg"
    PILImage.new("RGB", (1400, 900), "black").save(first)
    PILImage.new("RGB", (900, 1400), "black").save(second)

    window = MainWindow(Path(tmp_path))
    window._add_paths([first, second])
    window.items[0].headline = "PRESERVED HEADLINE"
    window.table.selectRow(1)
    app.processEvents()
    window.define_selected_as_base()

    assert window.items[1].asset_role == "base"
    assert window.items[0].asset_role == "gallery"
    assert window.items[1].headline == "PRESERVED HEADLINE"
    assert window._base_index() == 1
    window.close()


def test_suggested_montage_creates_gallery_slides_and_enables_buttons(tmp_path):
    from PIL import Image as PILImage

    app = QApplication.instance() or QApplication([])
    (tmp_path / "app" / "assets" / "fonts").mkdir(parents=True)
    paths = []
    for index, size in enumerate(((1400, 900), (1500, 900), (900, 1400), (950, 1450), (850, 1300)), start=1):
        path = tmp_path / f"montage-{index}.jpg"
        PILImage.new("RGB", size, "black").save(path)
        paths.append(path)

    window = MainWindow(Path(tmp_path))
    window._add_paths(paths)
    app.processEvents()
    window.generate_suggested_montages()
    base = window._base_item()

    assert base is not None
    assert len(base.montage_slides) == 3
    assert window.slide_buttons[2].isEnabled()
    assert window.slide_buttons[3].isEnabled()
    assert window.slide_buttons[4].isEnabled()
    assert not window.slide_buttons[5].isEnabled()
    window.close()


def test_left_panel_uses_vertical_splitter_and_slide_selector_has_ten_buttons(tmp_path):
    from PySide6.QtCore import Qt

    app = QApplication.instance() or QApplication([])
    (tmp_path / "app" / "assets" / "fonts").mkdir(parents=True)
    window = MainWindow(Path(tmp_path))

    assert window.left_vertical_splitter.orientation() == Qt.Orientation.Vertical
    assert window.left_vertical_splitter.count() == 2
    assert len(window.slide_buttons) == 10
    assert window.preview_mode_combo.isHidden()
    window.close()


def test_remove_checked_uses_checkmarks_not_selected_row(tmp_path):
    from PIL import Image as PILImage
    from PySide6.QtCore import Qt

    app = QApplication.instance() or QApplication([])
    (tmp_path / "app" / "assets" / "fonts").mkdir(parents=True)
    paths = []
    for name in ("base.jpg", "gallery-a.jpg", "gallery-b.jpg"):
        path = tmp_path / name
        PILImage.new("RGB", (1200, 800), "black").save(path)
        paths.append(path)

    window = MainWindow(Path(tmp_path))
    window._add_paths(paths)
    window.table.selectRow(2)
    for index, checked in enumerate((False, True, False)):
        window.table.item(index, window.COL_CHECK).setCheckState(
            Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
        )
    app.processEvents()
    window.remove_checked()

    assert [item.path.name for item in window.items] == ["base.jpg", "gallery-b.jpg"]
    assert window.items[0].asset_role == "base"
    window.close()


def test_montage_overlap_hit_test_selects_topmost_photo():
    from PIL import Image
    from PySide6.QtCore import QPointF

    from tbp_generator.core.montage_renderer import MontageGeometry
    from tbp_generator.core.renderer import ElementBounds
    from tbp_generator.gui.preview_widget import PreviewWidget

    app = QApplication.instance() or QApplication([])
    widget = PreviewWidget()
    geometry = MontageGeometry(
        canvas_width=1080,
        canvas_height=1350,
        image_bounds=(
            ElementBounds(100, 100, 600, 900),
            ElementBounds(500, 600, 450, 650),
        ),
        right_watermark=ElementBounds(1020, 20, 30, 420),
        left_watermark=ElementBounds(20, 20, 30, 420),
    )
    widget.set_pil_image(Image.new("RGB", (1080, 1350), "black"), geometry)
    assert widget._hit_test_element(QPointF(550, 650)) == "gallery_image_1"
    widget.close()


def test_gallery_gap_control_updates_selected_montage(tmp_path):
    from PIL import Image as PILImage

    app = QApplication.instance() or QApplication([])
    (tmp_path / "app" / "assets" / "fonts").mkdir(parents=True)
    paths = []
    for index in range(3):
        path = tmp_path / f"gap-ui-{index}.jpg"
        PILImage.new("RGB", (1500, 900), (30 + index * 20, 40, 50)).save(path)
        paths.append(path)

    window = MainWindow(Path(tmp_path))
    window._add_paths(paths)
    app.processEvents()
    window.generate_suggested_montages()
    app.processEvents()
    window._select_slide(3)
    window.gallery_settings_panel.image_gap_slider.setValue(42)
    app.processEvents()

    slide = window._selected_montage_slide()
    assert slide is not None
    assert slide.image_gap == 42
    window.close()


def test_suggested_montages_render_all_thumbnails_without_clicking_each_slide(tmp_path):
    from PIL import Image as PILImage
    from PySide6.QtTest import QTest

    app = QApplication.instance() or QApplication([])
    (tmp_path / "app" / "assets" / "fonts").mkdir(parents=True)
    paths = []
    sizes = ((1500, 900), (1400, 900), (900, 1500), (950, 1450), (1600, 900), (1550, 920))
    for index, size in enumerate(sizes):
        path = tmp_path / f"batch-preview-{index}.jpg"
        PILImage.new("RGB", size, (25 + index * 15, 45, 65)).save(path)
        paths.append(path)

    window = MainWindow(Path(tmp_path))
    window._add_paths(paths)
    app.processEvents()
    window.generate_suggested_montages()

    base = window._base_item()
    assert base is not None and base.montage_slides
    for _ in range(500):  # up to 10 s
        app.processEvents()
        if all(slide.preview is not None for slide in base.montage_slides):
            break
        QTest.qWait(20)

    assert all(slide.preview is not None for slide in base.montage_slides)
    for montage_index in range(len(base.montage_slides)):
        button = window.slide_buttons[montage_index + 2]
        assert not button.icon().isNull()
    window.close()
