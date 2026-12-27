"""yt-dlp integration kept independent from the UI."""
from __future__ import annotations

import logging
import sys
import threading
from pathlib import Path
from typing import Any, Callable

import yt_dlp
from yt_dlp.utils import DownloadCancelled

logger = logging.getLogger("vidra.ytdlp")
ProgressCallback = Callable[[dict[str, Any]], None]
AUDIO_FORMATS = {"mp3", "m4a", "wav", "flac", "opus"}


class YtDlpLogger:
    """Route yt-dlp warnings and errors into Vidra's diagnostic log."""

    def debug(self, message: str) -> None:
        if message.startswith("[debug] "):
            logger.debug(message[8:])
        else:
            logger.debug(message)

    def info(self, message: str) -> None:
        logger.info(message)

    def warning(self, message: str) -> None:
        logger.warning(message)

    def error(self, message: str) -> None:
        logger.error(message)


def _bundled_ffmpeg_directory() -> Path | None:
    """Find FFmpeg bundled by the Windows PyInstaller workflow."""
    if not getattr(sys, "frozen", False):
        return None
    root = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    candidate = root / "ffmpeg"
    if (candidate / "ffmpeg.exe").is_file() and (candidate / "ffprobe.exe").is_file():
        return candidate
    return None


def inspect_media(url: str) -> dict[str, Any]:
    """Return metadata and unique, selectable video heights without downloading."""
    options = {
        "quiet": True,
        "no_warnings": True,
        "logger": YtDlpLogger(),
        "noplaylist": True,
        "skip_download": True,
        "extract_flat": False,
    }
    with yt_dlp.YoutubeDL(options) as ydl:
        info = ydl.extract_info(url, download=False)

    formats = []
    seen = set()
    for item in info.get("formats", []):
        if not item.get("url") or item.get("vcodec") == "none":
            continue
        height = item.get("height") or 0
        ext = item.get("ext", "unknown")
        key = (height, ext, item.get("acodec") != "none")
        if key in seen:
            continue
        seen.add(key)
        formats.append({
            "format_id": item.get("format_id"),
            "height": height,
            "ext": ext,
            "label": f"{height}p" if height else f"Видео · {ext.upper()}",
            "has_audio": item.get("acodec") != "none",
        })

    formats.sort(key=lambda f: (f["height"], f["has_audio"], f["ext"]), reverse=True)
    return {
        "title": info.get("title") or "Без названия",
        "thumbnail": info.get("thumbnail"),
        "duration": info.get("duration"),
        "uploader": info.get("uploader") or info.get("channel") or "Неизвестный автор",
        "webpage_url": info.get("webpage_url") or url,
        "formats": formats,
    }


def download_media(
    url: str,
    output_dir: str,
    mode: str = "video",
    quality: str = "best",
    audio_format: str = "mp3",
    progress_callback: ProgressCallback | None = None,
    cancel_event: threading.Event | None = None,
    embed_metadata: bool = True,
    embed_thumbnail: bool = False,
    write_subtitles: bool = False,
    subtitle_languages: str = "en.*,ru.*",
) -> None:
    """Download media. FFmpeg is required for merging and post-processing."""
    destination = Path(output_dir).expanduser()
    destination.mkdir(parents=True, exist_ok=True)

    if mode not in {"video", "audio"}:
        raise ValueError("Неизвестный режим загрузки.")
    if audio_format not in AUDIO_FORMATS:
        raise ValueError(f"Неподдерживаемый аудиоформат: {audio_format}")

    def hook(data: dict[str, Any]) -> None:
        if cancel_event and cancel_event.is_set():
            raise DownloadCancelled("Загрузка отменена пользователем.")
        if progress_callback:
            progress_callback(data)

    if mode == "audio":
        format_selector = "bestaudio/best"
        postprocessors: list[dict[str, Any]] = [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": audio_format,
            "preferredquality": "192",
        }]
    else:
        if quality == "best":
            format_selector = "bestvideo*+bestaudio/best"
        else:
            try:
                max_height = int(quality)
                if max_height < 1:
                    raise ValueError
            except (TypeError, ValueError):
                raise ValueError("Некорректное ограничение качества видео.")
            format_selector = (
                f"bestvideo*[height<={max_height}]+bestaudio/"
                f"best[height<={max_height}]"
            )
        postprocessors = []

    if embed_metadata:
        postprocessors.append({"key": "FFmpegMetadata"})
    if embed_thumbnail:
        postprocessors.append({"key": "EmbedThumbnail"})

    options: dict[str, Any] = {
        "format": format_selector,
        "outtmpl": str(destination / "%(title).180B [%(id)s].%(ext)s"),
        "noplaylist": True,
        "windowsfilenames": True,
        "continuedl": True,
        "retries": 5,
        "fragment_retries": 5,
        "progress_hooks": [hook],
        "postprocessors": postprocessors,
        "quiet": True,
        "no_warnings": True,
        "logger": YtDlpLogger(),
        "merge_output_format": "mp4" if mode == "video" else None,
    }
    ffmpeg_dir = _bundled_ffmpeg_directory()
    if ffmpeg_dir:
        options["ffmpeg_location"] = str(ffmpeg_dir)

    if write_subtitles:
        options.update({
            "writesubtitles": True,
            "writeautomaticsub": True,
            "subtitleslangs": [part.strip() for part in subtitle_languages.split(",") if part.strip()],
            "subtitlesformat": "srt/best",
        })
    with yt_dlp.YoutubeDL(options) as ydl:
        ydl.download([url])
