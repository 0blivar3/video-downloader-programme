"""File logging and UI log forwarding for Vidra."""
from __future__ import annotations

import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from . import __version__


def _preferred_log_directory() -> Path:
    if getattr(sys, "frozen", False):
        executable_dir = Path(sys.executable).resolve().parent
        return executable_dir / "logs"

    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    else:
        base = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state"))
    return base / "Vidra" / "logs"


def configure_logging() -> Path:
    """Configure a rotating UTF-8 log file; return its directory."""
    preferred = _preferred_log_directory()
    candidates = [preferred]
    if os.name == "nt":
        fallback = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
        candidates.append(fallback / "Vidra" / "logs")
    else:
        candidates.append(Path.home() / ".local" / "state" / "Vidra" / "logs")

    log_dir = None
    for candidate in dict.fromkeys(candidates):
        try:
            candidate.mkdir(parents=True, exist_ok=True)
            probe = candidate / ".write-test"
            probe.write_text("", encoding="utf-8")
            probe.unlink(missing_ok=True)
            log_dir = candidate
            break
        except OSError:
            continue

    if log_dir is None:
        log_dir = Path.home() / "Vidra-logs"
        log_dir.mkdir(parents=True, exist_ok=True)

    root = logging.getLogger()
    root.setLevel(logging.DEBUG)
    for handler in list(root.handlers):
        root.removeHandler(handler)
        handler.close()

    file_handler = RotatingFileHandler(
        log_dir / "vidra.log",
        maxBytes=5 * 1024 * 1024,
        backupCount=4,
        encoding="utf-8",
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    ))
    root.addHandler(file_handler)

    logging.captureWarnings(True)
    logging.getLogger(__name__).info("Vidra %s logging initialized at %s", __version__, log_dir)
    return log_dir


class LogEmitter(QObject):
    message = Signal(str)


class QtLogHandler(logging.Handler):
    """Forward formatted log records to a Qt signal safely from worker threads."""

    def __init__(self, emitter: LogEmitter):
        super().__init__(logging.INFO)
        self.emitter = emitter
        self.setFormatter(logging.Formatter("%(asctime)s  %(levelname)s  %(message)s", "%H:%M:%S"))

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self.emitter.message.emit(self.format(record))
        except Exception:
            self.handleError(record)


def install_exception_hooks() -> None:
    """Write uncaught main-thread exceptions with full traceback to the log."""
    def handle_exception(exc_type, exc_value, exc_traceback):
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_traceback)
            return
        logging.getLogger("vidra.crash").critical(
            "Uncaught exception", exc_info=(exc_type, exc_value, exc_traceback)
        )
    sys.excepthook = handle_exception


def diagnostics_summary() -> str:
    import platform
    import yt_dlp

    return (
        f"Vidra: {__version__}\n"
        f"Python: {sys.version.split()[0]}\n"
        f"yt-dlp: {yt_dlp.version.__version__}\n"
        f"OS: {platform.platform()}\n"
        f"Executable: {sys.executable}\n"
        f"Frozen build: {bool(getattr(sys, 'frozen', False))}"
    )
