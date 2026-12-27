"""Background workers so network, hashing and FFmpeg work never block the UI."""
from __future__ import annotations

import logging
import threading
from pathlib import Path

from PySide6.QtCore import QThread, Signal

from .downloader import download_media, inspect_media
from .integrity import snapshot_directory, update_manifest, verify_manifest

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


class IntegrityWorker(QThread):
    succeeded = Signal(dict)
    failed = Signal(str)

    def __init__(self, folder: str):
        super().__init__()
        self.folder = folder

    def run(self) -> None:
        try:
            self.succeeded.emit(verify_manifest(self.folder))
        except Exception as exc:
            logger.exception("Download integrity verification failed")
            self.failed.emit(str(exc))


class DownloadWorker(QThread):
    progress = Signal(dict)
    succeeded = Signal()
    failed = Signal(str)
    cancelled = Signal()
    integrity_result = Signal(dict)

    def __init__(
        self, url: str, folder: str, mode: str, quality: str, audio_format: str,
        embed_metadata: bool = True, embed_thumbnail: bool = False,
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
            output_dir = Path(self.args[1]).expanduser()
            before = snapshot_directory(output_dir)
            download_media(
                *self.args, progress_callback=self.progress.emit,
                cancel_event=self.cancel_event, embed_metadata=self.options[0],
                embed_thumbnail=self.options[1], write_subtitles=self.options[2],
            )
            if self.cancel_event.is_set():
                logger.info("Download cancelled by user")
                self.cancelled.emit()
                return

            try:
                after = snapshot_directory(output_dir)
                changed = [
                    path for path, signature in after.items()
                    if before.get(path) != signature
                    and not Path(path).name.endswith((".part", ".ytdl", ".tmp", ".temp"))
                ]
                if changed:
                    result = update_manifest(output_dir, changed)
                    logger.info("Recorded SHA-256 checksums for %d changed file(s)", result["updated"])
                    self.integrity_result.emit(result)
                else:
                    logger.warning("No changed output files found for checksum recording")
                    self.integrity_result.emit({"updated": 0, "total": 0, "manifest": ""})
            except Exception:
                logger.exception("Could not save download checksum manifest")
                self.integrity_result.emit({"error": "Не удалось сохранить контрольные суммы."})

            logger.info("Download completed successfully")
            self.succeeded.emit()
        except Exception as exc:
            if self.cancel_event.is_set():
                logger.info("Download cancelled while stopping")
                self.cancelled.emit()
            else:
                logger.exception("Download failed")
                self.failed.emit(str(exc))
