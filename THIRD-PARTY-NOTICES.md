# Third-party software notices

## FFmpeg and FFprobe

The Windows builds download standalone FFmpeg and FFprobe executables from the Gyan.dev FFmpeg Windows builds distribution:

- Project/build information: https://www.gyan.dev/ffmpeg/builds/
- Build scripts and release records: https://github.com/GyanD/codexffmpeg
- Upstream project and licensing: https://ffmpeg.org/legal.html

FFmpeg is generally licensed under LGPL 2.1 or later; builds that enable optional GPL components are distributed under the applicable GPL version. The exact license and build configuration can vary between upstream releases. Vidra's Windows packaging workflow copies the license and build README supplied with the selected FFmpeg archive into the build's `ffmpeg` directory when those files are present.

FFmpeg is executed as a separate process; Vidra does not link against FFmpeg libraries. FFmpeg is a separate project and is not affiliated with or endorsed by Vidra.

## Python dependencies

Vidra uses third-party Python packages including PySide6, yt-dlp and pytest. Their licenses and notices are available from their respective upstream projects and package distributions.
