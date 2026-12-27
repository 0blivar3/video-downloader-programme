"""Vidra desktop application."""
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import Qt, QSettings
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QCheckBox, QFileDialog, QFrame, QHBoxLayout,
    QLabel, QLineEdit, QMainWindow, QMessageBox, QProgressBar, QPushButton,
    QRadioButton, QComboBox, QVBoxLayout, QWidget,
)

from .workers import DownloadWorker, InspectWorker


STYLESHEET = """
QWidget { background: #10141d; color: #e8edf5; font-family: 'Segoe UI', sans-serif; font-size: 10pt; }
QMainWindow { background: #10141d; }
QFrame#Card { background: #191f2b; border: 1px solid #2a3445; border-radius: 14px; }
QLabel#Brand { font-size: 25pt; font-weight: 700; color: #f5f7fb; }
QLabel#Muted { color: #95a2b7; }
QLineEdit, QComboBox { background: #111722; border: 1px solid #354156; border-radius: 8px; padding: 10px; }
QLineEdit:focus, QComboBox:focus { border: 1px solid #7c8cff; }
QPushButton { background: #293449; border: 0; border-radius: 8px; padding: 10px 16px; font-weight: 600; }
QPushButton:hover { background: #35445e; }
QPushButton:disabled { color: #687386; background: #202938; }
QPushButton#Primary { background: #6878f5; color: white; }
QPushButton#Primary:hover { background: #7b89ff; }
QPushButton#Danger { background: #713d49; color: white; }
QPushButton#Danger:hover { background: #8c4b5a; }
QRadioButton, QCheckBox { spacing: 8px; }
QProgressBar { background: #111722; border: 0; border-radius: 6px; height: 12px; text-align: center; }
QProgressBar::chunk { background: #7785ff; border-radius: 6px; }
"""


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Vidra — Video Downloader")
        self.setMinimumSize(780, 720)
        self.settings = QSettings("Vidra", "Vidra")
        self.metadata = None
        self.inspect_worker = None
        self.download_worker = None
        self._build_ui()
        self.folder.setText(self.settings.value("download_folder", str(Path.home() / "Downloads")))

    def _build_ui(self):
        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setContentsMargins(34, 26, 34, 28)
        layout.setSpacing(16)

        header = QHBoxLayout()
        title_box = QVBoxLayout()
        brand = QLabel("vidra")
        brand.setObjectName("Brand")
        subtitle = QLabel("Загружай медиа. Без лишних действий.")
        subtitle.setObjectName("Muted")
        title_box.addWidget(brand)
        title_box.addWidget(subtitle)
        header.addLayout(title_box)
        header.addStretch()
        version = QLabel("DESKTOP  ·  0.2.0")
        version.setObjectName("Muted")
        header.addWidget(version, alignment=Qt.AlignTop)
        layout.addLayout(header)

        source_card = self._card(layout, "Источник")
        source_row = QHBoxLayout()
        self.url = QLineEdit()
        self.url.setPlaceholderText("Вставь ссылку на YouTube, TikTok, Instagram и другую платформу…")
        self.url.returnPressed.connect(self.inspect)
        self.inspect_button = QPushButton("Проверить")
        self.inspect_button.setObjectName("Primary")
        self.inspect_button.clicked.connect(self.inspect)
        source_row.addWidget(self.url, 1)
        source_row.addWidget(self.inspect_button)
        source_card.addLayout(source_row)
        self.info = QLabel("Вставь ссылку и нажми «Проверить», чтобы получить информацию о медиа.")
        self.info.setObjectName("Muted")
        self.info.setWordWrap(True)
        source_card.addWidget(self.info)

        options = self._card(layout, "Параметры загрузки")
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
        quality_row.addWidget(QLabel("Максимальное качество"))
        self.quality = QComboBox()
        self.quality.addItem("Максимально доступное", "best")
        quality_row.addWidget(self.quality, 1)
        quality_row.addWidget(QLabel("Формат аудио"))
        self.audio_format = QComboBox()
        self.audio_format.addItems(["mp3", "m4a", "wav", "flac", "opus"])
        quality_row.addWidget(self.audio_format)
        options.addLayout(quality_row)

        processing_row = QHBoxLayout()
        self.embed_metadata = QCheckBox("Встроить метаданные")
        self.embed_metadata.setChecked(True)
        self.embed_thumbnail = QCheckBox("Встроить обложку")
        self.write_subtitles = QCheckBox("Скачать субтитры")
        processing_row.addWidget(self.embed_metadata)
        processing_row.addWidget(self.embed_thumbnail)
        processing_row.addWidget(self.write_subtitles)
        processing_row.addStretch()
        options.addLayout(processing_row)

        folder_card = self._card(layout, "Сохранение")
        folder_row = QHBoxLayout()
        self.folder = QLineEdit()
        self.folder.setReadOnly(True)
        self.browse = QPushButton("Выбрать папку")
        self.browse.clicked.connect(self.choose_folder)
        folder_row.addWidget(self.folder, 1)
        folder_row.addWidget(self.browse)
        folder_card.addLayout(folder_row)

        progress_card = self._card(layout, "Прогресс")
        self.status = QLabel("Ожидание загрузки")
        self.status.setObjectName("Muted")
        progress_card.addWidget(self.status)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        progress_card.addWidget(self.progress)
        self.details = QLabel("Скорость: —    Осталось: —    Размер: —")
        self.details.setObjectName("Muted")
        progress_card.addWidget(self.details)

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
        self.download_button.setMinimumWidth(150)
        self.download_button.clicked.connect(self.download)
        footer.addWidget(self.download_button)
        layout.addLayout(footer)
        self.setCentralWidget(root)
        self.setStyleSheet(STYLESHEET)

    def _card(self, parent_layout, heading):
        card = QFrame()
        card.setObjectName("Card")
        box = QVBoxLayout(card)
        box.setContentsMargins(18, 15, 18, 17)
        box.setSpacing(12)
        label = QLabel(heading)
        label.setStyleSheet("font-weight: 700; color: #cbd5e5;")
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

    def inspect(self):
        url = self.url.text().strip()
        if not url:
            QMessageBox.warning(self, "Нет ссылки", "Сначала вставь ссылку на видео.")
            return
        if self.inspect_worker and self.inspect_worker.isRunning():
            return
        self.inspect_button.setEnabled(False)
        self.status.setText("Получаем информацию о медиа…")
        self.inspect_worker = InspectWorker(url)
        self.inspect_worker.succeeded.connect(self._inspect_done)
        self.inspect_worker.failed.connect(self._worker_error)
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
            url,
            self.folder.text(),
            mode,
            self.quality.currentData() or "best",
            self.audio_format.currentText(),
            self.embed_metadata.isChecked(),
            self.embed_thumbnail.isChecked(),
            self.write_subtitles.isChecked(),
        )
        self.download_worker.progress.connect(self._progress_update)
        self.download_worker.succeeded.connect(self._download_done)
        self.download_worker.cancelled.connect(self._download_cancelled)
        self.download_worker.failed.connect(self._worker_error)
        self.download_worker.finished.connect(self._download_finished)
        self.download_worker.start()

    def cancel_download(self):
        if self.download_worker and self.download_worker.isRunning():
            self.cancel_button.setEnabled(False)
            self.status.setText("Отменяем загрузку…")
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

    def _worker_error(self, message):
        self.status.setText("Не удалось выполнить операцию.")
        QMessageBox.critical(self, "Ошибка", message)

    def _download_finished(self):
        self.download_button.setEnabled(True)
        self.inspect_button.setEnabled(True)
        self.cancel_button.setEnabled(False)


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Vidra")
    app.setOrganizationName("Vidra")
    window = MainWindow()
    window.show()
    return app.exec()
