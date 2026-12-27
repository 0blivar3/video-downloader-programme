"""yt-dlp integration kept independent from the UI."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

import yt_dlp


ProgressCallback = Callable[[dict[str, Any]], None]


def inspect_media(url: str) -> dict[str, Any]:
    """Return metadata and selectable formats without downloading media."""
    options = {
        "quiet": True,
        "no_warnings": True,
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
        height = item.get("height")
        ext = item.get("ext", "unknown")
        label = f"{height}p" if height else "Неизвестное разрешение"
        if item.get("acodec") == "none":
            label += " · без звука"
        label += f" · {ext.upper()}"
        key = (height, ext, item.get("acodec") == "none")
        if key not in seen:
            formats.append({
                "format_id": item.get("format_id"),
                "height": height or 0,
                "ext": ext,
                "label": label,
                "has_audio": item.get("acodec") != "none",
            })
            seen.add(key)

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
) -> None:
    """Download video or extract audio. FFmpeg is required for merging/conversion."""
    destination = Path(output_dir).expanduser()
    destination.mkdir(parents=True, exist_ok=True)

    def hook(data: dict[str, Any]) -> None:
        if progress_callback:
            progress_callback(data)

    if mode == "audio":
        format_selector = "bestaudio/best"
        postprocessors = [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": audio_format,
            "preferredquality": "192",
        }]
    else:
        if quality == "best":
            format_selector = "bestvideo+bestaudio/best"
        else:
            format_selector = f"bestvideo[height<={quality}]+bestaudio/best[height<={quality}]/best"
        postprocessors = [{
            "key": "FFmpegVideoRemuxer",
            "preferedformat": "mp4",
        }]

    options = {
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
    }
    with yt_dlp.YoutubeDL(options) as ydl:
        ydl.download([url])
