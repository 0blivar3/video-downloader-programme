"""Background workers so network and FFmpeg work never block the UI."""
from __future__ import annotations

import logging
import threading

from PySide6.QtCore import QThread, Signal

from .downloader import download_media, inspect_media

logger = logging.getLogger("vidra.workers")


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
            logger.exception("Media inspection failed")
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
            logger.info("Download started (mode=%s, quality=%s)", self.args[2], self.args[3])
            download_media(
                *self.args,
                progress_callback=self.progress.emit,
                cancel_event=self.cancel_event,
                embed_metadata=self.options[0],
                embed_thumbnail=self.options[1],
                write_subtitles=self.options[2],
            )
            if self.cancel_event.is_set():
                logger.info("Download cancelled by user")
                self.cancelled.emit()
            else:
                logger.info("Download completed successfully")
                self.succeeded.emit()
        except Exception as exc:
            if self.cancel_event.is_set():
                logger.info("Download cancelled while stopping")
                self.cancelled.emit()
            else:
                logger.exception("Download failed")
                self.failed.emit(str(exc))
