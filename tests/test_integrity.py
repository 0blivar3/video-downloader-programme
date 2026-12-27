from __future__ import annotations

import hashlib

import pytest

from vidra.integrity import MANIFEST_NAME, update_manifest, verify_manifest


def test_manifest_round_trip(tmp_path):
    first = tmp_path / "video.mp4"
    second = tmp_path / "audio.m4a"
    first.write_bytes(b"video-data")
    second.write_bytes(b"audio-data")

    created = update_manifest(tmp_path, [first, second])
    report = verify_manifest(tmp_path)

    assert created["updated"] == 2
    assert report["total"] == 2
    assert report["ok"] == 2
    assert report["failed"] == 0
    assert (tmp_path / MANIFEST_NAME).is_file()


def test_manifest_detects_modified_file(tmp_path):
    media = tmp_path / "clip.mp4"
    media.write_bytes(b"original")
    update_manifest(tmp_path, [media])
    media.write_bytes(b"tampered!")

    report = verify_manifest(tmp_path)

    assert report["failed"] == 1
    assert report["counts"]["size_mismatch"] + report["counts"]["hash_mismatch"] == 1


def test_manifest_detects_missing_file(tmp_path):
    media = tmp_path / "clip.mp4"
    media.write_bytes(b"original")
    update_manifest(tmp_path, [media])
    media.unlink()

    report = verify_manifest(tmp_path)

    assert report["counts"]["missing"] == 1
    assert report["failed"] == 1


def test_manifest_rejects_paths_outside_folder(tmp_path):
    outside = tmp_path.parent / "outside.bin"
    outside.write_bytes(b"no")
    try:
        with pytest.raises(ValueError, match="outside"):
            update_manifest(tmp_path, [outside])
    finally:
        outside.unlink(missing_ok=True)


def test_manifest_hash_is_sha256(tmp_path):
    media = tmp_path / "file.bin"
    media.write_bytes(b"known")
    update_manifest(tmp_path, [media])
    report = verify_manifest(tmp_path)
    assert report["ok"] == 1
    expected = hashlib.sha256(b"known").hexdigest()
    import json
    payload = json.loads((tmp_path / MANIFEST_NAME).read_text(encoding="utf-8"))
    assert payload["files"][0]["sha256"] == expected



def test_manifest_detects_same_size_content_change(tmp_path):
    media = tmp_path / "clip.mp4"
    media.write_bytes(b"original")
    update_manifest(tmp_path, [media])
    media.write_bytes(b"modified")

    report = verify_manifest(tmp_path)

    assert report["counts"]["hash_mismatch"] == 1
    assert report["failed"] == 1


def test_manifest_rejects_invalid_checksum_entry(tmp_path):
    import json

    manifest = tmp_path / MANIFEST_NAME
    manifest.write_text(json.dumps({
        "version": 1,
        "algorithm": "sha256",
        "files": [{"path": "clip.mp4", "size_bytes": 2, "sha256": "invalid"}],
    }), encoding="utf-8")

    with pytest.raises(ValueError, match="SHA-256"):
        verify_manifest(tmp_path)
