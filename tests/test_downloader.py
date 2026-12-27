from __future__ import annotations

import threading

import pytest

from vidra import downloader


class FakeYoutubeDL:
    instances = []
    info = {
        "title": "Test clip",
        "duration": 125,
        "uploader": "Test channel",
        "formats": [
            {"url": "https://media/video", "format_id": "1080", "height": 1080, "ext": "mp4", "vcodec": "h264", "acodec": "none"},
            {"url": "https://media/video2", "format_id": "720", "height": 720, "ext": "webm", "vcodec": "vp9", "acodec": "opus"},
            {"url": "https://media/audio", "format_id": "audio", "height": None, "ext": "m4a", "vcodec": "none", "acodec": "aac"},
        ],
    }

    def __init__(self, options):
        self.options = options
        self.__class__.instances.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def extract_info(self, _url, download=False):
        assert download is False
        return self.info

    def download(self, _urls):
        self.options_seen = self.options


@pytest.fixture(autouse=True)
def fake_ytdlp(monkeypatch):
    FakeYoutubeDL.instances.clear()
    monkeypatch.setattr(downloader.yt_dlp, "YoutubeDL", FakeYoutubeDL)


def test_inspect_media_returns_video_formats_only():
    result = downloader.inspect_media("https://example.com/watch")

    assert result["title"] == "Test clip"
    assert result["duration"] == 125
    assert [item["height"] for item in result["formats"]] == [1080, 720]


def test_video_download_caps_height_and_sets_mp4(tmp_path):
    downloader.download_media(
        "https://example.com/watch",
        str(tmp_path),
        quality="720",
        embed_metadata=True,
    )

    options = FakeYoutubeDL.instances[-1].options
    assert options["format"] == "bestvideo*[height<=720]+bestaudio/best[height<=720]"
    assert options["merge_output_format"] == "mp4"
    assert {"key": "FFmpegMetadata"} in options["postprocessors"]


def test_audio_download_uses_selected_codec(tmp_path):
    downloader.download_media(
        "https://example.com/watch",
        str(tmp_path),
        mode="audio",
        audio_format="flac",
    )

    options = FakeYoutubeDL.instances[-1].options
    assert options["format"] == "bestaudio/best"
    assert options["postprocessors"][0]["preferredcodec"] == "flac"


def test_subtitle_options_are_optional(tmp_path):
    downloader.download_media(
        "https://example.com/watch",
        str(tmp_path),
        write_subtitles=True,
    )

    options = FakeYoutubeDL.instances[-1].options
    assert options["writesubtitles"] is True
    assert options["writeautomaticsub"] is True
    assert options["subtitleslangs"] == ["en.*", "ru.*"]


def test_invalid_audio_format_is_rejected(tmp_path):
    with pytest.raises(ValueError, match="Неподдерживаемый аудиоформат"):
        downloader.download_media(
            "https://example.com/watch",
            str(tmp_path),
            mode="audio",
            audio_format="exe",
        )


def test_cancel_event_stops_download_from_progress_hook(tmp_path):
    cancel_event = threading.Event()
    cancel_event.set()
    downloader.download_media(
        "https://example.com/watch",
        str(tmp_path),
        cancel_event=cancel_event,
    )
    hook = FakeYoutubeDL.instances[-1].options["progress_hooks"][0]
    with pytest.raises(downloader.DownloadCancelled):
        hook({"status": "downloading"})
