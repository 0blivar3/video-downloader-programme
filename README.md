# Vidra

A cross-platform desktop media downloader built with Python, PySide6, yt-dlp and an optional Rust native module.

> Download only content you own, have permission to save, or that is otherwise legally downloadable. Vidra does not bypass DRM, paywalls, private-account restrictions, or other access controls.

## Features

- Download supported public media URLs through yt-dlp (YouTube, TikTok, Instagram and many other sites).
- Inspect media title, uploader, duration and available video formats.
- Select the best available quality or cap the maximum video height.
- Extract audio to MP3, M4A, WAV, FLAC or Opus.
- Add multiple downloads to a FIFO queue, reorder waiting tasks by priority and run one download at a time by default.
- Pause and resume queued (not currently running) tasks, cancel active downloads, retry failures and clear completed history.
- Automatic retry for transient download failures, with a bounded exponential delay.
- Queue task history and progress, speed, ETA and estimated size.
- Optionally embed media metadata and the thumbnail cover.
- Optionally download manual and automatic subtitles.
- Choose an output directory and monitor progress.
- Improved dark desktop interface with a live event panel.
- Rotating diagnostic logs with timestamps, severity levels and full Python tracebacks.
- Parallel file inspection and SHA-256 hashing in Rust (Rayon), with a pure-Python fallback.
- Automatic SHA-256 manifests for newly downloaded files and integrity checks that detect missing or modified files.
- Windows x64 single-file executable and portable ZIP builds through GitHub Actions.

The queue is session-scoped: task URLs are kept in memory and are not written to settings or history files, since URLs can contain private or temporary access tokens. Completed and failed tasks remain visible in the queue until the application is closed or the history is cleared. A running yt-dlp job cannot be reliably paused; cancel it and enqueue/retry it later instead. yt-dlp's continuation support can reuse partial downloads when the source allows it.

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

The Rust module provides streaming file inspection and parallel SHA-256 hashing. After a successful download, Vidra updates `.vidra-manifest.json` in the selected folder for files created or changed by that download. Use **Проверить SHA-256** in the folder section to detect missing, truncated or modified files later. The manifest is a local integrity record, not a digital signature. It detects changes made after the checksum was recorded; it does not authenticate the source or prove that the original download was correct. Keep a backup if you need protection against someone changing both the media and its manifest. If the Rust extension is unavailable, the same features use Python's hashlib and thread pool.

## Windows builds

Open the repository's **Actions → Windows builds** workflow and choose **Run workflow**. When it finishes, download either artifact:

- **Vidra-Windows-x64-exe** — one executable file.
- **Vidra-Portable-Windows-x64** — ZIP containing the portable application folder.

Both builds bundle FFmpeg and FFprobe as well as the compiled Rust extension. Extract the portable ZIP to a writable folder before launching Vidra.exe.

Pushing a version tag such as v0.5.0 also creates a GitHub Release with both build files attached.

## Logs and troubleshooting

- In the application, choose **Open logs folder** to access the diagnostic log.
- The main file is vidra.log; rotated backups are retained automatically.
- Logs include timestamps, severity, component names, yt-dlp messages, application/runtime versions, the active native backend and full uncaught exception tracebacks.
- In a portable Windows build, logs are written to a logs folder beside Vidra.exe. If that location is not writable, Vidra falls back to the user's local application data folder.
- Before sharing logs publicly, review them for private URLs or other personal information.

## Development

Run unit tests with `python -m pytest -q`. The CI workflow also builds the Rust extension, runs native unit tests and tests the Python integration. The Rust source is under `rust/`; Python wrappers, queue management and integrity-manifest handling are under `vidra/`.

Playlist downloads are disabled by default. Keep yt-dlp updated because platform extractors can change as websites evolve.

## License

MIT. See LICENSE.
