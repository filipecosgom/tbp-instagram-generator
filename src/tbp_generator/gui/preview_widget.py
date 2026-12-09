from __future__ import annotations

from dataclasses import dataclass

from PIL import Image
from PIL.ImageQt import ImageQt
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QKeyEvent, QMouseEvent, QPainter, QPen, QPixmap, QWheelEvent
from PySide6.QtWidgets import QSizePolicy, QWidget

from tbp_generator.core.renderer import ElementBounds, RenderGeometry
from tbp_generator.core.slide2_renderer import Slide2Geometry
from tbp_generator.core.montage_renderer import MontageGeometry


@dataclass(frozen=True, slots=True)
class _OverlayStyle:
    label: str
    color: QColor
    bounds: ElementBounds
    dashed: bool = False


class PreviewWidget(QWidget):
    """Canvas preview with artwork dragging, view zoom, panning and debug overlays."""

    imageDragStarted = Signal()
    imageDragDelta = Signal(int, int)
    imageDragFinished = Signal()
    elementDragStarted = Signal(str)
    elementDragDelta = Signal(str, int, int)
    elementDragFinished = Signal(str)
    zoomChanged = Signal(int, bool)  # percentage, fit mode
    montageImageActivated = Signal(int)

    MIN_ZOOM = 10
    MAX_ZOOM = 400
    ZOOM_STEP = 10

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumSize(360, 450)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self._source_pixmap: QPixmap | None = None
        self._geometry: RenderGeometry | Slide2Geometry | MontageGeometry | None = None
        self._display_rect = QRectF()
        self._message = "Selecione uma imagem para gerar a previsualização."
        self._overlays_visible = False

        self._dragging_artwork = False
        self._drag_target = ""
        self._drag_start_canvas = QPointF()
        self._panning_view = False
        self._pan_start_widget = QPointF()
        self._pan_origin = QPointF()
        self._pan_offset = QPointF()
        self._space_pressed = False

        self._fit_mode = True
        self._zoom_percent = 100

    @property
    def overlays_visible(self) -> bool:
        return self._overlays_visible

    @property
    def display_rect(self) -> QRectF:
        return QRectF(self._calculate_display_rect())

    @property
    def fit_mode(self) -> bool:
        return self._fit_mode

    @property
    def zoom_percent(self) -> int:
        if self._fit_mode:
            return self._fit_zoom_percent()
        return self._zoom_percent

    @property
    def pan_offset(self) -> QPointF:
        return QPointF(self._pan_offset)

    def set_pil_image(self, image: Image.Image, geometry: RenderGeometry | Slide2Geometry | MontageGeometry | None = None) -> None:
        qimage = ImageQt(image.convert("RGBA"))
        self._source_pixmap = QPixmap.fromImage(qimage.copy())
        self._geometry = geometry
        self._message = ""
        self._clamp_pan()
        self._display_rect = self._calculate_display_rect()
        self.update()
        self._emit_zoom_changed()

    def set_geometry(self, geometry: RenderGeometry | Slide2Geometry | MontageGeometry | None) -> None:
        self._geometry = geometry
        self.update()

    def set_overlays_visible(self, visible: bool) -> None:
        self._overlays_visible = bool(visible)
        self.update()

    def clear_preview(self, message: str = "Sem previsualização.") -> None:
        self._source_pixmap = None
        self._geometry = None
        self._message = message
        self._display_rect = QRectF()
        self.update()

    def set_fit_mode(self) -> None:
        self._fit_mode = True
        self._pan_offset = QPointF()
        self._display_rect = self._calculate_display_rect()
        self.update()
        self._emit_zoom_changed()

    def set_zoom_percent(self, percent: int, anchor: QPointF | None = None) -> None:
        percent = max(self.MIN_ZOOM, min(self.MAX_ZOOM, int(percent)))
        old_rect = self._calculate_display_rect()
        if anchor is None:
            anchor = QPointF(self.width() / 2, self.height() / 2)
        source_anchor = self._widget_to_source(anchor, old_rect)

        self._fit_mode = False
        self._zoom_percent = percent
        self._reposition_for_anchor(anchor, source_anchor)
        self._clamp_pan()
        self._display_rect = self._calculate_display_rect()
        self.update()
        self._emit_zoom_changed()

    def zoom_in(self) -> None:
        current = self.zoom_percent
        target = ((current + self.ZOOM_STEP - 1) // self.ZOOM_STEP) * self.ZOOM_STEP
        if target <= current:
            target += self.ZOOM_STEP
        self.set_zoom_percent(target)

    def zoom_out(self) -> None:
        current = self.zoom_percent
        target = (current // self.ZOOM_STEP) * self.ZOOM_STEP
        if target >= current:
            target -= self.ZOOM_STEP
        self.set_zoom_percent(target)

    def reset_to_100_percent(self) -> None:
        self.set_zoom_percent(100)

    def reset_view_pan(self) -> None:
        self._pan_offset = QPointF()
        self._clamp_pan()
        self.update()

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().resizeEvent(event)
        self._clamp_pan()
        self._display_rect = self._calculate_display_rect()
        self.update()
        if self._fit_mode:
            self._emit_zoom_changed()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt API
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        painter.fillRect(self.rect(), QColor("#111111"))
        painter.setPen(QPen(QColor("#333333"), 1))
        painter.drawRect(self.rect().adjusted(0, 0, -1, -1))

        if self._source_pixmap is None:
            painter.setPen(QColor("#aaaaaa"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, self._message)
            return

        self._display_rect = self._calculate_display_rect()
        painter.save()
        painter.setClipRect(self.rect().adjusted(1, 1, -1, -1))
        painter.drawPixmap(self._display_rect, self._source_pixmap, QRectF(self._source_pixmap.rect()))
        if self._overlays_visible and self._geometry is not None:
            self._draw_overlays(painter)
        painter.restore()

    def _fit_scale(self) -> float:
        if self._source_pixmap is None or self._source_pixmap.isNull():
            return 1.0
        margin = 8.0
        available_w = max(1.0, self.width() - margin * 2)
        available_h = max(1.0, self.height() - margin * 2)
        return min(available_w / self._source_pixmap.width(), available_h / self._source_pixmap.height())

    def _fit_zoom_percent(self) -> int:
        return max(1, round(self._fit_scale() * 100))

    def _current_scale(self) -> float:
        return self._fit_scale() if self._fit_mode else self._zoom_percent / 100.0

    def _calculate_display_rect(self) -> QRectF:
        if self._source_pixmap is None or self._source_pixmap.isNull():
            return QRectF()
        scale = self._current_scale()
        width = self._source_pixmap.width() * scale
        height = self._source_pixmap.height() * scale
        center_x = self.width() / 2 + self._pan_offset.x()
        center_y = self.height() / 2 + self._pan_offset.y()
        return QRectF(center_x - width / 2, center_y - height / 2, width, height)

    def _widget_to_source(self, point: QPointF, rect: QRectF | None = None) -> QPointF:
        rect = rect or self._display_rect
        if self._source_pixmap is None or rect.isEmpty():
            return QPointF(0.5, 0.5)
        return QPointF(
            (point.x() - rect.left()) / rect.width(),
            (point.y() - rect.top()) / rect.height(),
        )

    def _reposition_for_anchor(self, widget_anchor: QPointF, source_anchor: QPointF) -> None:
        if self._source_pixmap is None:
            return
        scale = self._current_scale()
        width = self._source_pixmap.width() * scale
        height = self._source_pixmap.height() * scale
        desired_left = widget_anchor.x() - source_anchor.x() * width
        desired_top = widget_anchor.y() - source_anchor.y() * height
        self._pan_offset = QPointF(
            desired_left + width / 2 - self.width() / 2,
            desired_top + height / 2 - self.height() / 2,
        )

    def _clamp_pan(self) -> None:
        if self._source_pixmap is None or self._fit_mode:
            self._pan_offset = QPointF()
            return
        scale = self._current_scale()
        image_w = self._source_pixmap.width() * scale
        image_h = self._source_pixmap.height() * scale
        viewport_w = max(1.0, float(self.width()))
        viewport_h = max(1.0, float(self.height()))

        max_x = max(0.0, (image_w - viewport_w) / 2)
        max_y = max(0.0, (image_h - viewport_h) / 2)
        self._pan_offset.setX(max(-max_x, min(max_x, self._pan_offset.x())))
        self._pan_offset.setY(max(-max_y, min(max_y, self._pan_offset.y())))

    def _widget_to_canvas(self, point: QPointF) -> QPointF:
        if self._geometry is None or self._display_rect.isEmpty():
            return QPointF()
        x = (point.x() - self._display_rect.left()) * self._geometry.canvas_width / self._display_rect.width()
        y = (point.y() - self._display_rect.top()) * self._geometry.canvas_height / self._display_rect.height()
        return QPointF(x, y)

    def _canvas_rect_to_widget(self, bounds: ElementBounds) -> QRectF:
        assert self._geometry is not None
        sx = self._display_rect.width() / self._geometry.canvas_width
        sy = self._display_rect.height() / self._geometry.canvas_height
        return QRectF(
            self._display_rect.left() + bounds.x * sx,
            self._display_rect.top() + bounds.y * sy,
            bounds.width * sx,
            bounds.height * sy,
        )

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt API
        self.setFocus(Qt.FocusReason.MouseFocusReason)
        pan_requested = event.button() == Qt.MouseButton.MiddleButton or (
            event.button() == Qt.MouseButton.LeftButton and self._space_pressed
        )
        if pan_requested and self._source_pixmap is not None:
            self._panning_view = True
            self._pan_start_widget = event.position()
            self._pan_origin = QPointF(self._pan_offset)
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self.grabMouse()
            event.accept()
            return

        if (
            event.button() == Qt.MouseButton.LeftButton
            and self._source_pixmap is not None
            and self._geometry is not None
            and self._display_rect.contains(event.position())
        ):
            canvas_point = self._widget_to_canvas(event.position())
            target = self._hit_test_element(canvas_point)
            if target:
                self._dragging_artwork = True
                self._drag_target = target
                self._drag_start_canvas = canvas_point
                self.setCursor(Qt.CursorShape.ClosedHandCursor)
                self.grabMouse()
                self.elementDragStarted.emit(target)
                if target in {"image", "background"}:
                    self.imageDragStarted.emit()
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt API
        if self._panning_view:
            delta = event.position() - self._pan_start_widget
            self._pan_offset = self._pan_origin + delta
            self._clamp_pan()
            self.update()
            event.accept()
            return
        if self._dragging_artwork:
            current = self._widget_to_canvas(event.position())
            delta = current - self._drag_start_canvas
            dx, dy = round(delta.x()), round(delta.y())
            self.elementDragDelta.emit(self._drag_target, dx, dy)
            if self._drag_target in {"image", "background"}:
                self.imageDragDelta.emit(dx, dy)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt API
        if self._panning_view and event.button() in (Qt.MouseButton.LeftButton, Qt.MouseButton.MiddleButton):
            self._panning_view = False
            self.releaseMouse()
            self._update_cursor()
            event.accept()
            return
        if self._dragging_artwork and event.button() == Qt.MouseButton.LeftButton:
            target = self._drag_target
            current = self._widget_to_canvas(event.position())
            delta = current - self._drag_start_canvas
            moved = abs(delta.x()) > 4 or abs(delta.y()) > 4
            self._dragging_artwork = False
            self._drag_target = ""
            self.releaseMouse()
            self._update_cursor()
            if target.startswith("gallery_image_") and not moved:
                try:
                    self.montageImageActivated.emit(int(target.rsplit("_", 1)[1]))
                except ValueError:
                    pass
            self.elementDragFinished.emit(target)
            if target in {"image", "background"}:
                self.imageDragFinished.emit()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt API
        if event.button() == Qt.MouseButton.LeftButton and self._source_pixmap is not None:
            if self._fit_mode:
                self.set_zoom_percent(100, anchor=event.position())
            else:
                self.set_fit_mode()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def wheelEvent(self, event: QWheelEvent) -> None:  # noqa: N802 - Qt API
        if self._source_pixmap is not None and (event.modifiers() & Qt.KeyboardModifier.ControlModifier):
            steps = event.angleDelta().y() / 120
            if steps:
                target = self.zoom_percent + round(steps * self.ZOOM_STEP)
                self.set_zoom_percent(target, anchor=event.position())
            event.accept()
            return
        super().wheelEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802 - Qt API
        if event.key() == Qt.Key.Key_Space and not event.isAutoRepeat():
            self._space_pressed = True
            self._update_cursor()
            event.accept()
            return
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event: QKeyEvent) -> None:  # noqa: N802 - Qt API
        if event.key() == Qt.Key.Key_Space and not event.isAutoRepeat():
            self._space_pressed = False
            self._update_cursor()
            event.accept()
            return
        super().keyReleaseEvent(event)

    def _hit_test_element(self, point: QPointF) -> str:
        if self._geometry is None:
            return ""
        x, y = point.x(), point.y()
        if isinstance(self._geometry, MontageGeometry):
            # Later images are pasted above earlier ones in overlapping editorial
            # layouts, so hit-test them first.
            candidates = tuple(
                (f"gallery_image_{index}", bounds)
                for index, bounds in reversed(tuple(enumerate(self._geometry.image_bounds)))
            )
        elif isinstance(self._geometry, Slide2Geometry):
            candidates = (
                ("watermark", self._geometry.watermark),
                ("left_watermark", self._geometry.left_watermark),
                ("headline", self._geometry.headline),
                ("divider", self._geometry.divider),
                ("qr", self._geometry.qr),
                ("credit", self._geometry.credit),
                ("summary", self._geometry.summary),
                ("background", self._geometry.background),
            )
        else:
            candidates = (
                ("watermark", self._geometry.watermark),
                ("left_watermark", self._geometry.left_watermark),
                ("category", self._geometry.category),
                ("divider", self._geometry.divider),
                ("headline", self._geometry.headline),
                ("cta", self._geometry.cta),
                ("image", self._geometry.foreground),
            )
        for name, bounds in candidates:
            if bounds.width <= 0 or bounds.height <= 0:
                continue
            padding = 8 if min(bounds.width, bounds.height) < 20 else 3
            if (
                bounds.x - padding <= x <= bounds.right + padding
                and bounds.y - padding <= y <= bounds.bottom + padding
            ):
                return name
        return ""

    def _update_cursor(self) -> None:
        if self._panning_view or self._dragging_artwork:
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
        elif self._space_pressed:
            self.setCursor(Qt.CursorShape.SizeAllCursor)
        else:
            self.setCursor(Qt.CursorShape.OpenHandCursor)

    def _emit_zoom_changed(self) -> None:
        self.zoomChanged.emit(self.zoom_percent, self._fit_mode)

    def _draw_overlays(self, painter: QPainter) -> None:
        assert self._geometry is not None
        if isinstance(self._geometry, MontageGeometry):
            styles = tuple(
                _OverlayStyle(f"FOTO {index + 1}", QColor("#00c8ff"), bounds)
                for index, bounds in enumerate(self._geometry.image_bounds)
            ) + (
                _OverlayStyle("WATERMARK DIR.", QColor("#c977ff"), self._geometry.right_watermark),
                _OverlayStyle("WATERMARK ESQ.", QColor("#56e27f"), self._geometry.left_watermark),
            )
        elif isinstance(self._geometry, Slide2Geometry):
            styles = (
                _OverlayStyle("FUNDO", QColor("#00c8ff"), self._geometry.background),
                _OverlayStyle("WATERMARK", QColor("#c977ff"), self._geometry.watermark),
                _OverlayStyle("WATERMARK ESQ.", QColor("#56e27f"), self._geometry.left_watermark),
                _OverlayStyle("HEADLINE", QColor("#ff7a21"), self._geometry.headline),
                _OverlayStyle("LINHA", QColor("#56e27f"), self._geometry.divider),
                _OverlayStyle("RESUMO", QColor("#ffd54a"), self._geometry.summary, True),
                _OverlayStyle("QR", QColor("#68a7ff"), self._geometry.qr),
                _OverlayStyle("CRÉDITO", QColor("#f3d447"), self._geometry.credit),
            )
        else:
            styles = (
                _OverlayStyle("IMAGEM", QColor("#00c8ff"), self._geometry.foreground),
                _OverlayStyle("WATERMARK", QColor("#c977ff"), self._geometry.watermark),
                _OverlayStyle("WATERMARK ESQ.", QColor("#56e27f"), self._geometry.left_watermark),
                _OverlayStyle("CATEGORIA", QColor("#68a7ff"), self._geometry.category),
                _OverlayStyle("LINHA", QColor("#56e27f"), self._geometry.divider),
                _OverlayStyle("ÁREA ÚTIL HEADLINE", QColor("#ffd54a"), self._geometry.headline_safe_area, True),
                _OverlayStyle("HEADLINE", QColor("#ff7a21"), self._geometry.headline),
                _OverlayStyle("CTA", QColor("#f3d447"), self._geometry.cta),
            )
        painter.save()
        font = QFont(self.font())
        font.setPointSize(8)
        font.setBold(True)
        painter.setFont(font)
        for style in styles:
            rect = self._canvas_rect_to_widget(style.bounds)
            pen = QPen(style.color, 1.4)
            if style.dashed:
                pen.setStyle(Qt.PenStyle.DashLine)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(rect)
            self._draw_overlay_label(painter, style, rect)
        painter.restore()

    def _draw_overlay_label(self, painter: QPainter, style: _OverlayStyle, rect: QRectF) -> None:
        bounds = style.bounds
        text = f"{style.label}  x:{bounds.x} y:{bounds.y}  {bounds.width}×{bounds.height}"
        metrics = painter.fontMetrics()
        text_rect = metrics.boundingRect(text).adjusted(-5, -3, 5, 3)
        x = max(self._display_rect.left(), min(rect.left(), self._display_rect.right() - text_rect.width()))
        y = rect.top() - text_rect.height() - 2
        if y < self._display_rect.top():
            y = rect.top() + 2
        label_rect = QRectF(x, y, text_rect.width(), text_rect.height())
        painter.fillRect(label_rect, QColor(0, 0, 0, 190))
        painter.setPen(style.color)
        painter.drawText(label_rect, Qt.AlignmentFlag.AlignCenter, text)
