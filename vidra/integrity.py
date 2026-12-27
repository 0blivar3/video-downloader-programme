"""SHA-256 manifests for detecting missing or modified Vidra downloads."""
from __future__ import annotations

import json
import logging
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from .native import inspect_files

logger = logging.getLogger("vidra.integrity")
MANIFEST_NAME = ".vidra-manifest.json"
TEMP_SUFFIXES = (".part", ".ytdl", ".tmp", ".temp")


def snapshot_directory(directory: str | Path) -> dict[str, tuple[int, int]]:
    """Capture file sizes and modification times before a download starts."""
    root = Path(directory).expanduser().resolve()
    snapshot: dict[str, tuple[int, int]] = {}
    if not root.exists():
        return snapshot
    for path in root.rglob("*"):
        try:
            if path.is_file() and path.name != MANIFEST_NAME:
                stat = path.stat()
                snapshot[str(path.resolve())] = (stat.st_size, stat.st_mtime_ns)
        except OSError:
            logger.warning("Could not snapshot file: %s", path, exc_info=True)
    return snapshot


def _relative_file(root: Path, candidate: str | Path) -> tuple[Path, str]:
    path = Path(candidate).expanduser().resolve()
    try:
        relative = path.relative_to(root)
    except ValueError as error:
        raise ValueError(f"File is outside the download directory: {candidate}") from error
    if not path.is_file():
        raise FileNotFoundError(path)
    if path.name == MANIFEST_NAME or path.name.endswith(TEMP_SUFFIXES):
        raise ValueError(f"Temporary or manifest file cannot be added: {path.name}")
    return path, relative.as_posix()


def update_manifest(
    directory: str | Path,
    paths: Iterable[str | Path],
) -> dict[str, Any]:
    """Add or refresh checksum entries for files produced by the latest download."""
    root = Path(directory).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    manifest_path = root / MANIFEST_NAME
    entries: dict[str, dict[str, Any]] = {}

    if manifest_path.exists():
        try:
            existing = json.loads(manifest_path.read_text(encoding="utf-8"))
            for entry in existing.get("files", []):
                if isinstance(entry, dict) and isinstance(entry.get("path"), str):
                    entries[entry["path"]] = entry
        except (OSError, json.JSONDecodeError, AttributeError):
            logger.warning("Existing checksum manifest is unreadable; rebuilding it")

    normalized: list[tuple[Path, str]] = [_relative_file(root, item) for item in paths]
    inspected = inspect_files([path for path, _ in normalized])
    failures = [item for item in inspected if item["error"]]
    if failures:
        names = ", ".join(Path(item["path"]).name for item in failures)
        raise OSError(f"Could not calculate checksums for: {names}")

    for item, (_, relative) in zip(inspected, normalized):
        entries[relative] = {
            "path": relative,
            "size_bytes": item["size_bytes"],
            "sha256": item["sha256"],
        }

    payload = {
        "version": 1,
        "algorithm": "sha256",
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "files": sorted(entries.values(), key=lambda entry: entry["path"].casefold()),
    }
    fd, temporary_name = tempfile.mkstemp(prefix=".vidra-manifest-", suffix=".tmp", dir=root)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            json.dump(payload, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        os.replace(temporary_name, manifest_path)
    except Exception:
        try:
            os.unlink(temporary_name)
        except OSError:
            pass
        raise
    return {"manifest": str(manifest_path), "updated": len(normalized), "total": len(entries)}


def verify_manifest(directory: str | Path) -> dict[str, Any]:
    """Verify file presence, size and SHA-256 against the saved manifest."""
    root = Path(directory).expanduser().resolve()
    manifest_path = root / MANIFEST_NAME
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Контрольная сумма ещё не создана: {manifest_path}")
    try:
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"Не удалось прочитать манифест: {error}") from error
    if not isinstance(payload, dict):
        raise ValueError("Манифест должен содержать JSON-объект.")
    if payload.get("version") != 1 or payload.get("algorithm") != "sha256":
        raise ValueError("Неподдерживаемый формат контрольных сумм.")
    entries = payload.get("files")
    if not isinstance(entries, list):
        raise ValueError("Манифест не содержит корректный список файлов.")

    valid_entries: list[dict[str, Any]] = []
    results: list[dict[str, Any]] = []
    seen_paths: set[str] = set()
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
            raise ValueError("Манифест содержит некорректную запись.")
        if not isinstance(entry.get("size_bytes"), int) or entry["size_bytes"] < 0:
            raise ValueError(f"Некорректный размер файла в манифесте: {entry['path']}")
        if not isinstance(entry.get("sha256"), str) or not re.fullmatch(r"[0-9a-fA-F]{64}", entry["sha256"]):
            raise ValueError(f"Некорректная SHA-256 сумма в манифесте: {entry['path']}")
        if entry["path"] in seen_paths:
            raise ValueError(f"Повторяющийся путь в манифесте: {entry['path']}")
        seen_paths.add(entry["path"])
        relative = Path(entry["path"])
        candidate = (root / relative).resolve()
        try:
            candidate.relative_to(root)
        except ValueError as error:
            raise ValueError(f"Недопустимый путь в манифесте: {entry['path']}") from error
        if not candidate.is_file():
            results.append({"path": entry["path"], "status": "missing"})
        else:
            valid_entries.append(entry)

    inspected = inspect_files([root / entry["path"] for entry in valid_entries])
    for entry, item in zip(valid_entries, inspected):
        if item["error"]:
            status = "unreadable"
        elif item["size_bytes"] != entry.get("size_bytes"):
            status = "size_mismatch"
        elif item["sha256"] != entry.get("sha256"):
            status = "hash_mismatch"
        else:
            status = "ok"
        results.append({"path": entry["path"], "status": status})

    counts = {status: sum(item["status"] == status for item in results)
              for status in ("ok", "missing", "size_mismatch", "hash_mismatch", "unreadable")}
    return {
        "manifest": str(manifest_path),
        "total": len(results),
        "ok": counts["ok"],
        "failed": len(results) - counts["ok"],
        "counts": counts,
        "files": results,
    }
