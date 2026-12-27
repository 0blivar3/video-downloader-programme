"""Optional Rust-backed helpers with reliable Python fallbacks."""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

try:
    from . import _native
except ImportError:  # Native extensions are optional for source installs.
    _native = None


def native_backend() -> str:
    """Return the active implementation name for diagnostics."""
    return "rust" if _native is not None else "python"


def inspect_file(path: str | Path) -> dict[str, Any]:
    """Return a file's size and SHA-256 digest without loading it all into memory."""
    file_path = Path(path).expanduser()
    if _native is not None:
        size_bytes, digest = _native.inspect_file(str(file_path))
        backend = "rust"
    else:
        digest_builder = hashlib.sha256()
        with file_path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest_builder.update(chunk)
        size_bytes = file_path.stat().st_size
        digest = digest_builder.hexdigest()
        backend = "python"

    return {
        "path": str(file_path),
        "size_bytes": size_bytes,
        "sha256": digest,
        "backend": backend,
    }
