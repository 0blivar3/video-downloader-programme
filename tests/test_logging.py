from __future__ import annotations

import logging

from vidra.logging_setup import configure_logging


def test_configure_logging_creates_log_directory(monkeypatch, tmp_path):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr("vidra.logging_setup._preferred_log_directory", lambda: tmp_path / "Vidra" / "logs")

    log_dir = configure_logging()
    logging.getLogger("test").warning("diagnostic test entry")

    log_file = log_dir / "vidra.log"
    assert log_file.exists()
    assert "diagnostic test entry" in log_file.read_text(encoding="utf-8")
