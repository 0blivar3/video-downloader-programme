# Vidra

A cross-platform desktop media downloader built with Python, PySide6, yt-dlp and an optional Rust native module.

> Download only content you own, have permission to save, or that is otherwise legally downloadable. Vidra does not bypass DRM, paywalls, private-account restrictions, or other access controls.

## Features

- Download supported public media URLs through yt-dlp (YouTube, TikTok, Instagram and many other sites).
- Inspect media title, uploader, duration and available video formats.
- Select the best available quality or cap the maximum video height.
- Extract audio to MP3, M4A, WAV, FLAC or Opus.
- Cancel an active download.
- Optionally embed media metadata and the thumbnail cover.
- Optionally download manual and automatic subtitles.
- Choose an output directory and monitor progress, speed, ETA and estimated size.
- Improved dark desktop interface with a live event panel.
- Rotating diagnostic logs with timestamps, severity levels and full Python tracebacks.
- Optional Rust acceleration for file inspection and SHA-256 hashing, with a pure-Python fallback.
- Windows x64 single-file executable and portable ZIP builds through GitHub Actions.

Actual formats and resolutions depend on the source. Some sites or media require authentication or may restrict downloading; Vidra intentionally does not circumvent access controls.

## Run from source

Requirements: Python 3.12+, FFmpeg and FFprobe on PATH. Rust stable is optional unless you want to build the native extension.

```bash
python -m venv .venv
# Windows:
.venv\\Scripts\\activate
# macOS / Linux:
source .venv/bin/activate

python -m pip install -r requirements.txt
python main.py
```

The application works without Rust. To build and install the native extension for development:

```bash
python -m pip install -r requirements-dev.txt
maturin develop --release
python -m pytest -q
```

The Rust module currently provides streaming file-size and SHA-256 inspection. The Python wrapper selects Rust automatically when the extension is installed and otherwise uses hashlib.

## Windows builds

Open the repository's **Actions → Windows builds** workflow and choose **Run workflow**. When it finishes, download either artifact:

- **Vidra-Windows-x64-exe** — one executable file.
- **Vidra-Portable-Windows-x64** — ZIP containing the portable application folder.

Both builds bundle FFmpeg and FFprobe as well as the compiled Rust extension. Extract the portable ZIP to a writable folder before launching Vidra.exe.

Pushing a version tag such as v0.3.0 also creates a GitHub Release with both build files attached.

## Logs and troubleshooting

- In the application, choose **Open logs folder** to access the diagnostic log.
- The main file is vidra.log; rotated backups are retained automatically.
- Logs include timestamps, severity, component names, yt-dlp messages, application/runtime versions, the active native backend and full uncaught exception tracebacks.
- In a portable Windows build, logs are written to a logs folder beside Vidra.exe. If that location is not writable, Vidra falls back to the user's local application data folder.
- Before sharing logs publicly, review them for private URLs or other personal information.

## Development

Run unit tests with python -m pytest -q. The CI workflow also builds and tests the Rust extension.

Playlist downloads are disabled by default. Keep yt-dlp updated because platform extractors can change as websites evolve.

## License

MIT. See LICENSE.