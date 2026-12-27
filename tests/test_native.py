from __future__ import annotations

import hashlib

import pytest

from vidra import native


def test_inspect_file_returns_size_and_sha256(tmp_path):
    sample = tmp_path / "sample.bin"
    content = b"Vidra native module test\x00\x01"
    sample.write_bytes(content)

    result = native.inspect_file(sample)

    assert result["size_bytes"] == len(content)
    assert result["sha256"] == hashlib.sha256(content).hexdigest()
    assert result["backend"] in {"python", "rust"}


def test_inspect_file_handles_empty_file(tmp_path):
    sample = tmp_path / "empty.bin"
    sample.write_bytes(b"")

    result = native.inspect_file(sample)

    assert result["size_bytes"] == 0
    assert result["sha256"] == hashlib.sha256(b"").hexdigest()


def test_inspect_file_reports_missing_file(tmp_path):
    with pytest.raises(OSError):
        native.inspect_file(tmp_path / "missing.bin")
