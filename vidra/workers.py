"""Background workers so network and FFmpeg work never block the UI."""
from __future__ import annotations

from PySide6.QtCore import QThread, Signal

from .downloader import download_media, inspect_media


class InspectWorker(QThread):
    succeeded = Signal(dict)
    failed = Signal(str)

    def __init__(self, url: str):
        super().__init__()
        self.url = url

    def run(self) -> None:
        try:
            self.succeeded.emit(inspect_media(self.url))
        except Exception as exc:
            self.failed.emit(str(exc))


class DownloadWorker(QThread):
    progress = Signal(dict)
    succeeded = Signal()
    failed = Signal(str)

    def __init__(self, url: str, folder: str, mode: str, quality: str, audio_format: str):
        super().__init__()
        self.args = (url, folder, mode, quality, audio_format)

    def run(self) -> None:
        try:
            download_media(*self.args, progress_callback=self.progress.emit)
            self.succeeded.emit()
        except Exception as exc:
            self.failed.emit(str(exc))
