"""Optional Rust-backed helpers with reliable Python fallbacks."""
from __future__ import annotations

import hashlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

try:
    from . import _native
except ImportError:
    _native = None


def native_backend() -> str:
    return "rust" if _native is not None else "python"


def _inspect_python(path: str | Path) -> dict[str, Any]:
    file_path = Path(path).expanduser()
    digest_builder = hashlib.sha256()
    with file_path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest_builder.update(chunk)
    return {
        "path": str(file_path), "size_bytes": file_path.stat().st_size,
        "sha256": digest_builder.hexdigest(), "backend": "python", "error": None,
    }


def inspect_file(path: str | Path) -> dict[str, Any]:
    """Return a file's size and SHA-256 digest using bounded memory."""
    file_path = Path(path).expanduser()
    if _native is not None:
        size_bytes, digest = _native.inspect_file(str(file_path))
        return {
            "path": str(file_path), "size_bytes": size_bytes, "sha256": digest,
            "backend": "rust", "error": None,
        }
    return _inspect_python(file_path)


def inspect_files(paths: list[str | Path], max_workers: int | None = None) -> list[dict[str, Any]]:
    """Inspect many files concurrently, isolating errors per file."""
    normalized = [str(Path(path).expanduser()) for path in paths]
    if not normalized:
        return []
    if _native is not None and hasattr(_native, "inspect_files"):
        return [
            {"path": path, "size_bytes": size, "sha256": digest,
             "backend": "rust", "error": error}
            for path, size, digest, error in _native.inspect_files(normalized)
        ]

    def inspect_one(path: str) -> dict[str, Any]:
        try:
            return _inspect_python(path)
        except OSError as error:
            return {
                "path": path, "size_bytes": None, "sha256": None,
                "backend": "python", "error": str(error),
            }

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        return list(executor.map(inspect_one, normalized))
