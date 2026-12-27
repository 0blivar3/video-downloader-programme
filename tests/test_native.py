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


def test_inspect_files_processes_batch_and_isolates_errors(tmp_path):
    first, second, missing = tmp_path / "first.bin", tmp_path / "second.bin", tmp_path / "missing.bin"
    first.write_bytes(b"first")
    second.write_bytes(b"second")
    results = native.inspect_files([first, missing, second])
    assert len(results) == 3
    assert results[0]["sha256"] == hashlib.sha256(b"first").hexdigest()
    assert results[1]["error"]
    assert results[2]["sha256"] == hashlib.sha256(b"second").hexdigest()
