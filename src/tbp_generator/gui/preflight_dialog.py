from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHeaderView,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)


@dataclass(frozen=True, slots=True)
class PreflightRow:
    index: int
    filename: str
    status: str
    details: str


class PreflightDialog(QDialog):
    def __init__(self, rows: list[PreflightRow], parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Validação antes da exportação")
        self.resize(860, 520)
        layout = QVBoxLayout(self)
        errors = sum(row.status == "Erro" for row in rows)
        warnings = sum(row.status == "Aviso" for row in rows)
        ok = sum(row.status == "OK" for row in rows)
        summary = QLabel(f"Prontas: {ok} · Com avisos: {warnings} · Com erros: {errors}")
        summary.setStyleSheet("font-weight: 600; font-size: 14px;")
        layout.addWidget(summary)

        table = QTableWidget(len(rows), 3)
        table.setHorizontalHeaderLabels(["Imagem", "Estado", "Detalhes"])
        table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.verticalHeader().setVisible(False)
        for row_number, row in enumerate(rows):
            table.setItem(row_number, 0, QTableWidgetItem(row.filename))
            table.setItem(row_number, 1, QTableWidgetItem(row.status))
            table.setItem(row_number, 2, QTableWidgetItem(row.details))
        header = table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(table, 1)

        buttons = QDialogButtonBox()
        self.export_valid_button = buttons.addButton("Exportar válidas", QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.addButton(QDialogButtonBox.StandardButton.Cancel)
        self.export_valid_button.setEnabled(ok + warnings > 0)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
