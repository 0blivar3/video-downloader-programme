"""Vidra desktop application."""
from __future__ import annotations

import logging
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QSettings, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QCheckBox, QFileDialog, QFrame, QHBoxLayout,
    QLabel, QLineEdit, QMainWindow, QMessageBox, QProgressBar, QPushButton,
    QRadioButton, QComboBox, QVBoxLayout, QWidget, QPlainTextEdit, QScrollArea,
)

from . import __version__
from .logging_setup import (
    LogEmitter, QtLogHandler, configure_logging, diagnostics_summary,
    install_exception_hooks,
)
from .workers import DownloadWorker, InspectWorker, IntegrityWorker

logger = logging.getLogger("vidra.app")

STYLESHEET = """
QWidget { background: #0d111a; color: #e8edf5; font-family: 'Segoe UI', sans-serif; font-size: 10pt; }
QMainWindow { background: #0d111a; }
QFrame#Card { background: #171e2b; border: 1px solid #29364a; border-radius: 15px; }
QLabel#Brand { font-size: 29pt; font-weight: 800; color: #f5f7fb; letter-spacing: 1px; }
QLabel#Muted { color: #93a2b8; }
QLabel#SectionTitle { font-size: 11pt; font-weight: 700; color: #dce5f2; }
QLabel#Pill { background: #202b40; color: #aebcff; border-radius: 8px; padding: 5px 9px; font-weight: 700; }
QLineEdit, QComboBox { background: #101723; border: 1px solid #34435b; border-radius: 9px; padding: 11px; selection-background-color: #6578ef; }
QLineEdit:focus, QComboBox:focus { border: 1px solid #8291ff; }
QPushButton { background: #29364b; border: 0; border-radius: 9px; padding: 10px 15px; font-weight: 600; }
QPushButton:hover { background: #364761; }
QPushButton:disabled { color: #687386; background: #202938; }
QPushButton#Primary { background: #697bf5; color: white; }
QPushButton#Primary:hover { background: #7d8cff; }
QPushButton#Danger { background: #713d49; color: white; }
QPushButton#Danger:hover { background: #8c4b5a; }
QRadioButton, QCheckBox { spacing: 8px; }
QProgressBar { background: #101723; border: 0; border-radius: 6px; height: 13px; text-align: center; color: #e8edf5; }
QProgressBar::chunk { background: #7888ff; border-radius: 6px; }
QPlainTextEdit { background: #0b1018; border: 1px solid #28354a; border-radius: 9px; color: #aebbd0; font-family: Consolas, monospace; font-size: 9pt; padding: 7px; }
"""

class MainWindow(QMainWindow):
    def __init__(self, log_dir: Path, log_emitter: LogEmitter):
        super().__init__()
        self.setWindowTitle("Vidra — Video Downloader")
        self.setMinimumSize(760, 760)
        self.resize(900, 900)
        self.settings = QSettings("Vidra", "Vidra")
        self.log_dir = log_dir
        self.log_emitter = log_emitter
        self.metadata = None
        self.inspect_worker = None
        self.download_worker = None
        self.integrity_worker = None
        self._build_ui()
        self.folder.setText(self.settings.value("download_folder", str(Path.home() / "Downloads")))
        self.log_emitter.message.connect(self._append_log)
        self._load_recent_logs()
        logger.info("Vidra %s started", __version__)
        logger.info("%s", diagnostics_summary().replace("\n", " | "))

    def _build_ui(self):
        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setContentsMargins(30, 24, 30, 26)
        layout.setSpacing(14)

        header = QHBoxLayout()
        title_box = QVBoxLayout()
        brand = QLabel("vidra")
        brand.setObjectName("Brand")
        subtitle = QLabel("Загрузка медиа без лишних действий")
        subtitle.setObjectName("Muted")
        title_box.addWidget(brand)
        title_box.addWidget(subtitle)
        header.addLayout(title_box)
        header.addStretch()
        version = QLabel(f"DESKTOP  ·  {__version__}")
        version.setObjectName("Pill")
        header.addWidget(version, alignment=Qt.AlignTop)
        layout.addLayout(header)

        source_card = self._card(layout, "01  Источник")
        source_row = QHBoxLayout()
        self.url = QLineEdit()
        self.url.setClearButtonEnabled(True)
        self.url.setPlaceholderText("Вставь ссылку на YouTube, TikTok, Instagram и другие платформы…")
        self.url.returnPressed.connect(self.inspect)
        self.inspect_button = QPushButton("Проверить ссылку")
        self.inspect_button.setObjectName("Primary")
        self.inspect_button.clicked.connect(self.inspect)
        source_row.addWidget(self.url, 1)
        source_row.addWidget(self.inspect_button)
        source_card.addLayout(source_row)
        self.info = QLabel("После проверки здесь появятся название, автор, длительность и доступные варианты качества.")
        self.info.setObjectName("Muted")
        self.info.setWordWrap(True)
        self.info.setMinimumHeight(42)
        source_card.addWidget(self.info)

        options = self._card(layout, "02  Параметры")
        mode_row = QHBoxLayout()
        self.video_radio = QRadioButton("Видео")
        self.audio_radio = QRadioButton("Только аудио")
        self.video_radio.setChecked(True)
        self.mode_group = QButtonGroup(self)
        self.mode_group.addButton(self.video_radio)
        self.mode_group.addButton(self.audio_radio)
        self.video_radio.toggled.connect(self._mode_changed)
        mode_row.addWidget(self.video_radio)
        mode_row.addWidget(self.audio_radio)
        mode_row.addStretch()
        options.addLayout(mode_row)

        quality_row = QHBoxLayout()
        quality_row.addWidget(QLabel("Качество"))
        self.quality = QComboBox()
        self.quality.addItem("Максимально доступное", "best")
        quality_row.addWidget(self.quality, 1)
        quality_row.addWidget(QLabel("Формат аудио"))
        self.audio_format = QComboBox()
        self.audio_format.addItems(["mp3", "m4a", "wav", "flac", "opus"])
        quality_row.addWidget(self.audio_format)
        options.addLayout(quality_row)

        processing_row = QHBoxLayout()
        self.embed_metadata = QCheckBox("Метаданные")
        self.embed_metadata.setChecked(True)
        self.embed_thumbnail = QCheckBox("Обложка")
        self.write_subtitles = QCheckBox("Субтитры")
        processing_row.addWidget(self.embed_metadata)
        processing_row.addWidget(self.embed_thumbnail)
        processing_row.addWidget(self.write_subtitles)
        processing_row.addStretch()
        options.addLayout(processing_row)

        folder_card = self._card(layout, "03  Куда сохранить")
        folder_row = QHBoxLayout()
        self.folder = QLineEdit()
        self.folder.setReadOnly(True)
        self.open_folder_button = QPushButton("Открыть")
        self.open_folder_button.clicked.connect(self.open_download_folder)
        self.verify_integrity_button = QPushButton("Проверить SHA-256")
        self.verify_integrity_button.clicked.connect(self.verify_integrity)
        self.browse = QPushButton("Изменить папку")
        self.browse.clicked.connect(self.choose_folder)
        folder_row.addWidget(self.folder, 1)
        folder_row.addWidget(self.open_folder_button)
        folder_row.addWidget(self.verify_integrity_button)
        folder_row.addWidget(self.browse)
        folder_card.addLayout(folder_row)

        progress_card = self._card(layout, "04  Состояние загрузки")
        self.status = QLabel("Ожидание ссылки")
        self.status.setObjectName("Muted")
        progress_card.addWidget(self.status)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        progress_card.addWidget(self.progress)
        self.details = QLabel("Скорость: —    Осталось: —    Размер: —")
        self.details.setObjectName("Muted")
        progress_card.addWidget(self.details)

        log_card = self._card(layout, "Диагностика и журнал")
        log_header = QHBoxLayout()
        hint = QLabel("Последние события приложения. Полные traceback сохраняются в файл.")
        hint.setObjectName("Muted")
        log_header.addWidget(hint, 1)
        self.open_logs_button = QPushButton("Открыть папку логов")
        self.open_logs_button.clicked.connect(self.open_log_folder)
        log_header.addWidget(self.open_logs_button)
        log_card.addLayout(log_header)
        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.document().setMaximumBlockCount(250)
        self.log_view.setFixedHeight(145)
        log_card.addWidget(self.log_view)

        footer = QHBoxLayout()
        footer.addWidget(QLabel("Поддержка платформ зависит от yt-dlp."))
        footer.addStretch()
        self.cancel_button = QPushButton("Отменить")
        self.cancel_button.setObjectName("Danger")
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(self.cancel_download)
        footer.addWidget(self.cancel_button)
        self.download_button = QPushButton("↓   Скачать")
        self.download_button.setObjectName("Primary")
        self.download_button.setMinimumWidth(155)
        self.download_button.clicked.connect(self.download)
        footer.addWidget(self.download_button)
        layout.addLayout(footer)
        scroll = QScrollArea()\n        scroll.setWidgetResizable(True)\n        scroll.setFrameShape(QFrame.NoFrame)\n        scroll.setWidget(root)\n        self.setCentralWidget(scroll)
        self.setStyleSheet(STYLESHEET)

    def _card(self, parent_layout, heading):
        card = QFrame()
        card.setObjectName("Card")
        box = QVBoxLayout(card)
        box.setContentsMargins(18, 15, 18, 17)
        box.setSpacing(12)
        label = QLabel(heading)
        label.setObjectName("SectionTitle")
        box.addWidget(label)
        parent_layout.addWidget(card)
        return box

    def _mode_changed(self, is_video):
        self.quality.setEnabled(is_video)
        self.audio_format.setEnabled(not is_video)

    def choose_folder(self):
        selected = QFileDialog.getExistingDirectory(self, "Папка для загрузок", self.folder.text())
        if selected:
            self.folder.setText(selected)
            self.settings.setValue("download_folder", selected)
            logger.info("Download directory changed")

    def open_download_folder(self):
        path = Path(self.folder.text())
        path.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def open_log_folder(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.log_dir)))

    def inspect(self):
        url = self.url.text().strip()
        if not url:
            QMessageBox.warning(self, "Нет ссылки", "Сначала вставь ссылку на видео.")
            return
        if self.inspect_worker and self.inspect_worker.isRunning():
            return
        self.inspect_button.setEnabled(False)
        self.status.setText("Получаем информацию о медиа…")
        logger.info("Media inspection requested")
        self.inspect_worker = InspectWorker(url)
        self.inspect_worker.succeeded.connect(self._inspect_done)
        self.inspect_worker.failed.connect(lambda message: self._worker_error("Не удалось проверить ссылку", message))
        self.inspect_worker.finished.connect(lambda: self.inspect_button.setEnabled(True))
        self.inspect_worker.start()

    def _inspect_done(self, data):
        self.metadata = data
        duration = data.get("duration")
        duration_text = f"{int(duration) // 60}:{int(duration) % 60:02d}" if isinstance(duration, (int, float)) else "—"
        self.info.setText(
            f"{data['title']}\n{data['uploader']}  ·  {duration_text}  ·  "
            f"{len(data['formats'])} вариантов качества"
        )
        heights = sorted({item["height"] for item in data["formats"] if item.get("height")}, reverse=True)
        self.quality.clear()
        self.quality.addItem("Максимально доступное", "best")
        for height in heights:
            label = f"{height}p"
            if height >= 4320:
                label += " · 8K"
            elif height >= 2160:
                label += " · 4K"
            self.quality.addItem(label, str(height))
        self.status.setText("Информация получена. Можно начинать загрузку.")
        logger.info("Media inspected successfully: %s (%d selectable heights)", data.get("title"), len(heights))

    def download(self):
        url = self.url.text().strip()
        if not url:
            QMessageBox.warning(self, "Нет ссылки", "Вставь ссылку на видео.")
            return
        if self.download_worker and self.download_worker.isRunning():
            return
        if not self.folder.text().strip():
            QMessageBox.warning(self, "Нет папки", "Выбери папку для сохранения.")
            return

        self.download_button.setEnabled(False)
        self.inspect_button.setEnabled(False)
        self.cancel_button.setEnabled(True)
        self.progress.setValue(0)
        self.status.setText("Подготовка загрузки…")
        self.details.setText("Скорость: —    Осталось: —    Размер: —")
        mode = "audio" if self.audio_radio.isChecked() else "video"
        self.download_worker = DownloadWorker(
            url, self.folder.text(), mode, self.quality.currentData() or "best",
            self.audio_format.currentText(), self.embed_metadata.isChecked(),
            self.embed_thumbnail.isChecked(), self.write_subtitles.isChecked(),
        )
        self.download_worker.progress.connect(self._progress_update)
        self.download_worker.integrity_result.connect(self._download_integrity_done)
        self.download_worker.succeeded.connect(self._download_done)
        self.download_worker.cancelled.connect(self._download_cancelled)
        self.download_worker.failed.connect(lambda message: self._worker_error("Ошибка загрузки", message))
        self.download_worker.finished.connect(self._download_finished)
        self.download_worker.start()

    def verify_integrity(self):
        if self.download_worker and self.download_worker.isRunning():
            QMessageBox.information(self, "Загрузка выполняется", "Дождись завершения текущей загрузки.")
            return
        if self.integrity_worker and self.integrity_worker.isRunning():
            return
        self.verify_integrity_button.setEnabled(False)
        self.download_button.setEnabled(False)
        self.status.setText("Проверяем контрольные суммы файлов…")
        self.integrity_worker = IntegrityWorker(self.folder.text())
        self.integrity_worker.succeeded.connect(self._integrity_done)
        self.integrity_worker.failed.connect(self._integrity_error)
        self.integrity_worker.finished.connect(self._integrity_finished)
        self.integrity_worker.start()

    def _integrity_finished(self):
        self.verify_integrity_button.setEnabled(True)
        self.download_button.setEnabled(True)

    def _integrity_done(self, report):
        self.status.setText("Проверка целостности завершена.")
        counts = report["counts"]
        lines = [f"Всего файлов: {report['total']}", f"Без изменений: {report['ok']}", f"Проблемы: {report['failed']}"]
        for status, label in (("missing", "Отсутствуют"), ("size_mismatch", "Изменился размер"), ("hash_mismatch", "Изменилось содержимое"), ("unreadable", "Не удалось прочитать")):
            if counts.get(status):
                lines.append(f"{label}: {counts[status]}")
        failures = [item["path"] for item in report["files"] if item["status"] != "ok"]
        if failures:
            lines.extend(["", "Проблемные файлы:", *failures[:12]])
            if len(failures) > 12:
                lines.append(f"…и ещё {len(failures) - 12}")
            QMessageBox.warning(self, "Проверка целостности", "\\n".join(lines))
        else:
            QMessageBox.information(self, "Проверка целостности", "\\n".join(lines))
        logger.info("Integrity verification finished: %d/%d files valid", report["ok"], report["total"])

    def _integrity_error(self, message):
        self.status.setText("Не удалось проверить целостность файлов.")
        logger.error("Integrity verification error: %s", message)
        QMessageBox.warning(self, "Проверка целостности", message)

    def _download_integrity_done(self, result):
        if result.get("error"):
            self.details.setText("SHA-256: не удалось сохранить контрольные суммы")
        elif result.get("updated"):
            self.details.setText(f"Контрольные суммы SHA-256 сохранены для {result['updated']} файлов")
        else:
            self.details.setText("Контрольные суммы SHA-256: новые файлы не обнаружены")

    def cancel_download(self):
        if self.download_worker and self.download_worker.isRunning():
            self.cancel_button.setEnabled(False)
            self.status.setText("Отменяем загрузку…")
            logger.info("User requested download cancellation")
            self.download_worker.cancel()

    def _progress_update(self, data):
        if data.get("status") == "downloading":
            total = data.get("total_bytes") or data.get("total_bytes_estimate")
            downloaded = data.get("downloaded_bytes", 0)
            if total:
                self.progress.setValue(int(downloaded * 100 / total))
            speed = data.get("_speed_str", "—")
            eta = data.get("_eta_str", "—")
            size = data.get("_total_bytes_str") or data.get("_total_bytes_estimate_str", "—")
            self.status.setText("Загрузка…")
            self.details.setText(f"Скорость: {speed}    Осталось: {eta}    Размер: {size}")
        elif data.get("status") == "finished":
            self.progress.setValue(100)
            self.status.setText("Обработка файла…")

    def _download_done(self):
        self.progress.setValue(100)
        self.status.setText("Загрузка завершена успешно.")
        QMessageBox.information(self, "Готово", "Медиафайл успешно сохранён.")

    def _download_cancelled(self):
        self.status.setText("Загрузка отменена.")
        self.progress.setValue(0)

    def _worker_error(self, title, message):
        self.status.setText("Не удалось выполнить операцию.")
        logger.error("%s: %s", title, message)
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Critical)
        box.setWindowTitle(title)
        box.setText(message)
        box.setInformativeText(f"Полный traceback и технические сведения записаны в лог-файл:\n{self.log_dir / 'vidra.log'}")
        box.setStandardButtons(QMessageBox.Ok)
        box.exec()

    def _download_finished(self):
        self.download_button.setEnabled(True)
        self.inspect_button.setEnabled(True)
        self.cancel_button.setEnabled(False)

    def _append_log(self, message):
        self.log_view.appendPlainText(message)

    def _load_recent_logs(self):
        log_file = self.log_dir / "vidra.log"
        if log_file.exists():
            try:
                lines = log_file.read_text(encoding="utf-8", errors="replace").splitlines()
                self.log_view.setPlainText("\n".join(lines[-80:]))
            except OSError:
                logger.exception("Could not read recent log lines")


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Vidra")
    app.setOrganizationName("Vidra")
    log_dir = configure_logging()
    install_exception_hooks()
    emitter = LogEmitter()
    qt_handler = QtLogHandler(emitter)
    logging.getLogger().addHandler(qt_handler)
    window = MainWindow(log_dir, emitter)
    window.show()
    return app.exec()
