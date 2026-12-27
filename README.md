# Vidra

A cross-platform desktop media downloader built with Python, PySide6 and yt-dlp.

> Download only content you own, have permission to save, or that is otherwise legally downloadable. Vidra does not bypass DRM, paywalls, private-account restrictions, or other access controls.

## Features

- Download supported public media URLs through yt-dlp (YouTube, TikTok, Instagram and many other sites).
- Inspect media title, uploader, duration and available video formats.
- Select a maximum video height or choose the best available quality.
- Extract audio to MP3, M4A, WAV, FLAC or Opus.
- Choose an output directory and monitor progress, speed, ETA and size.
- Background workers keep the interface responsive.

Actual formats and resolutions depend on the source. Some sites or media require authentication or may restrict downloading; Vidra intentionally does not circumvent access controls.

## Requirements

- Python 3.12+
- FFmpeg and FFprobe available on PATH (required for merging separate video/audio streams and audio conversion).

## Run from source

```bash
python -m venv .venv
# Windows:
.venv\\Scripts\\activate
# macOS / Linux:
source .venv/bin/activate

python -m pip install -r requirements.txt
python main.py
```

## Notes

- The app downloads one URL at a time in this first foundation release.
- Playlist downloads are disabled by default.
- Keep yt-dlp updated: platform extractors can change as websites evolve.

## License

MIT. See [LICENSE](LICENSE).
