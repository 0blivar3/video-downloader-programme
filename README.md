# Vidra

A cross-platform desktop media downloader built with Python, PySide6 and yt-dlp.

> Download only content you own, have permission to save, or that is otherwise legally downloadable. Vidra does not bypass DRM, paywalls, private-account restrictions, or other access controls.

## Features

- Download supported public media URLs through yt-dlp (YouTube, TikTok, Instagram and many other sites).
- Inspect media title, uploader, duration and available video formats.
- Select the best available quality or cap the maximum video height.
- Extract audio to MP3, M4A, WAV, FLAC or Opus.
- Cancel an active download.
- Optionally embed media metadata and the thumbnail cover.
- Optionally download manual and automatic subtitles (English and Russian by default).
- Choose an output directory and monitor progress, speed, ETA and estimated size.
- Background workers keep the interface responsive.
- Automated unit tests run through GitHub Actions.

Actual formats and resolutions depend on the source. Some sites or media require authentication or may restrict downloading; Vidra intentionally does not circumvent access controls.

## Requirements

- Python 3.12+
- FFmpeg and FFprobe available on PATH (required for merging separate video/audio streams, audio conversion, metadata and cover embedding).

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

## Development

Run the unit tests:

```bash
python -m pytest -q
```

## Notes

- Downloads one URL at a time; queue management and playlist controls are planned next.
- Playlist downloads are disabled by default.
- Keep yt-dlp updated: platform extractors can change as websites evolve.

## License

MIT. See [LICENSE](LICENSE).
