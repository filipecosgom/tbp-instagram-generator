from __future__ import annotations

import logging
import logging.handlers
import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication, QMessageBox

from tbp_generator.gui.main_window import MainWindow
from tbp_generator.core.app_paths import user_data_dir


def project_root() -> Path:
    """Workspace holding output/ and saved_projects/ (the launch directory)."""
    return Path.cwd()


def configure_logging() -> None:
    logs = user_data_dir() / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        handlers=[
            logging.handlers.RotatingFileHandler(logs / "app.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )


def main() -> int:
    root = project_root()
    configure_logging()
    app = QApplication(sys.argv)
    app.setApplicationName("The Black Planet Instagram Generator")
    app.setOrganizationName("The Black Planet")
    style_path = Path(__file__).resolve().parent / "assets" / "style.qss"
    if style_path.exists():
        app.setStyleSheet(style_path.read_text(encoding="utf-8"))
    try:
        window = MainWindow(root)
        window.show()
        return app.exec()
    except Exception as exc:
        logging.exception("Fatal application error")
        QMessageBox.critical(None, "Erro fatal", str(exc))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
