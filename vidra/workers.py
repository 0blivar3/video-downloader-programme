"""Background workers so network and FFmpeg work never block the UI."""
from __future__ import annotations

import threading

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
    cancelled = Signal()

    def __init__(
        self,
        url: str,
        folder: str,
        mode: str,
        quality: str,
        audio_format: str,
        embed_metadata: bool = True,
        embed_thumbnail: bool = False,
        write_subtitles: bool = False,
    ):
        super().__init__()
        self.args = (url, folder, mode, quality, audio_format)
        self.options = (embed_metadata, embed_thumbnail, write_subtitles)
        self.cancel_event = threading.Event()

    def cancel(self) -> None:
        self.cancel_event.set()

    def run(self) -> None:
        try:
            download_media(
                *self.args,
                progress_callback=self.progress.emit,
                cancel_event=self.cancel_event,
                embed_metadata=self.options[0],
                embed_thumbnail=self.options[1],
                write_subtitles=self.options[2],
            )
            if self.cancel_event.is_set():
                self.cancelled.emit()
            else:
                self.succeeded.emit()
        except Exception as exc:
            if self.cancel_event.is_set():
                self.cancelled.emit()
            else:
                self.failed.emit(str(exc))
