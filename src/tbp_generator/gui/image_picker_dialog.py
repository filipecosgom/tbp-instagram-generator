from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageOps
from PIL.ImageQt import ImageQt
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QListWidget, QListWidgetItem, QVBoxLayout


class ImagePickerDialog(QDialog):
    """Thumbnail-based photograph picker for gallery replacements."""

    def __init__(self, paths: list[Path], current: Path | None = None, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Trocar fotografia")
        self.resize(760, 560)
        self._paths = paths

        layout = QVBoxLayout(self)
        label = QLabel("Escolha outra fotografia da Galeria:")
        layout.addWidget(label)

        self.list_widget = QListWidget()
        self.list_widget.setViewMode(QListWidget.ViewMode.IconMode)
        self.list_widget.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.list_widget.setMovement(QListWidget.Movement.Static)
        self.list_widget.setIconSize(QSize(150, 112))
        self.list_widget.setGridSize(QSize(178, 152))
        self.list_widget.setSpacing(8)
        self.list_widget.itemDoubleClicked.connect(lambda _item: self.accept())
        layout.addWidget(self.list_widget, 1)

        current_row = 0
        for index, path in enumerate(paths):
            item = QListWidgetItem(path.name)
            item.setTextAlignment(Qt.AlignmentFlag.AlignHCenter)
            item.setToolTip(str(path))
            item.setData(Qt.ItemDataRole.UserRole, index)
            try:
                with Image.open(path) as source:
                    image = ImageOps.exif_transpose(source).convert("RGB")
                    thumb = ImageOps.contain(image, (150, 112), Image.Resampling.LANCZOS)
                qimage = ImageQt(thumb)
                item.setIcon(QIcon(QPixmap.fromImage(qimage.copy())))
            except Exception:
                pass
            self.list_widget.addItem(item)
            if current is not None and path == current:
                current_row = index

        if self.list_widget.count():
            self.list_widget.setCurrentRow(current_row)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def selected_path(self) -> Path | None:
        item = self.list_widget.currentItem()
        if item is None:
            return None
        index = int(item.data(Qt.ItemDataRole.UserRole))
        return self._paths[index] if 0 <= index < len(self._paths) else None
