# Third-party software notices

## FFmpeg and FFprobe

The Windows builds download standalone FFmpeg and FFprobe executables from the Gyan.dev FFmpeg Windows builds distribution:

- Project/build information: https://www.gyan.dev/ffmpeg/builds/
- Build scripts and release records: https://github.com/GyanD/codexffmpeg
- Upstream project and licensing: https://ffmpeg.org/legal.html

FFmpeg is generally licensed under LGPL 2.1 or later; builds that enable optional GPL components are distributed under the applicable GPL version. The exact license and build configuration can vary between upstream releases. Vidra's Windows packaging workflow copies the license and build README supplied with the selected FFmpeg archive into the build's `ffmpeg` directory when those files are present.

FFmpeg is executed as a separate process; Vidra does not link against FFmpeg libraries. FFmpeg is a separate project and is not affiliated with or endorsed by Vidra.

## Rust dependencies\n\nThe optional native extension uses PyO3 for Python bindings, Rayon for parallel work scheduling, and sha2 for SHA-256 hashing. Their license and source information are available from the corresponding crates.io package records and upstream repositories.\n\n## Python dependencies

Vidra uses third-party Python packages including PySide6, yt-dlp and pytest. Their licenses and notices are available from their respective upstream projects and package distributions.
