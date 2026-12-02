"""Tests for local file discovery used by the FFmpeg picker."""

from __future__ import annotations

from pathlib import Path

from fetchy.core.ffmpeg_files import collect_files, parse_extension_filter


def _touch(path: Path, content: str = "media") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def test_parse_extension_filter() -> None:
    assert parse_extension_filter("") is None
    assert parse_extension_filter("  ") is None
    assert parse_extension_filter("mp4, mkv") == frozenset({"mp4", "mkv"})
    assert parse_extension_filter("*.mp4; .MKV") == frozenset({"mp4", "mkv"})


def test_collect_files_in_one_directory(tmp_path: Path) -> None:
    video = _touch(tmp_path / "video.mp4")
    audio = _touch(tmp_path / "audio.mp3")
    _touch(tmp_path / "notes.txt")
    (tmp_path / "nested").mkdir()

    assert collect_files(tmp_path, None) == [audio, tmp_path / "notes.txt", video]
    assert collect_files(tmp_path, frozenset({"mp4"})) == [video]


def test_collect_files_can_include_subfolders(tmp_path: Path) -> None:
    top = _touch(tmp_path / "top.mkv")
    nested = _touch(tmp_path / "sub" / "nested.mkv")
    _touch(tmp_path / "sub" / "other.mp4")

    assert collect_files(tmp_path, frozenset({"mkv"})) == [top]
    assert collect_files(tmp_path, frozenset({"mkv"}), recursive=True) == [
        top,
        nested,
    ]


def test_collect_files_respects_the_limit(tmp_path: Path) -> None:
    for index in range(3):
        _touch(tmp_path / f"clip-{index}.mp4")

    assert len(collect_files(tmp_path, frozenset({"mp4"}), limit=2)) == 2


def test_collect_files_rejects_missing_directories(tmp_path: Path) -> None:
    assert collect_files(tmp_path / "missing") == []
