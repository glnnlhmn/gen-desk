"""Path: tests/test_gen_desk/test_io/test_io_text.py

Smoke, unit, regression, and integration test suite for gda.io.text.

Operational Role:
    Verifies line-ending preserving UTF-8 text/markdown reading, atomic
    persistence, Safe Backup integration, and typed error mappings with
    100% statement and branch coverage.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from gen_desk.io.backup import GDABackupManager
from gen_desk.io.errors import FileReadError
from gen_desk.io.text import GDATextIO

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: End-to-end UTF-8 text write and read round-trip.
# ==============================================================================


@pytest.mark.smoke
@pytest.mark.integration
def test_text_write_and_read_roundtrip_utf8(
    tmp_path: Path,
    sample_text_content: str,
) -> None:
    """Verify write persists UTF-8 text atomically and read loads it verbatim."""
    target = tmp_path / "nested" / "narrative.md"
    result = GDATextIO.write(target, sample_text_content)

    assert result == target.resolve()
    assert GDATextIO.read(target) == sample_text_content


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Safe Backup creation when overwriting vs skipping on newly created files.
# ==============================================================================


@pytest.mark.integration
def test_text_write_safe_backup_behavior(
    tmp_path: Path,
    custom_backup_dir: Path,
) -> None:
    """Verify write creates a Safe Backup only when create_backup=True and target exists."""
    target = tmp_path / "draft.txt"

    GDATextIO.write(target, "initial draft", create_backup=True, backup_dir=custom_backup_dir)
    assert GDABackupManager.list_backups(target, backup_dir=custom_backup_dir) == []

    GDATextIO.write(target, "second revision", create_backup=True, backup_dir=custom_backup_dir)
    backups = GDABackupManager.list_backups(target, backup_dir=custom_backup_dir)
    assert len(backups) == 1
    assert backups[0].read_text(encoding="utf-8") == "initial draft"
    assert GDATextIO.read(target) == "second revision"


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Verbatim LF and CRLF line-ending preservation on Windows.
# ==============================================================================


@pytest.mark.regression
@pytest.mark.integration
@pytest.mark.parametrize(
    ("content", "expected_bytes"),
    [
        ("line1\nline2\n", b"line1\nline2\n"),
        ("line1\r\nline2\r\n", b"line1\r\nline2\r\n"),
    ],
)
def test_text_read_and_write_preserve_exact_line_endings(
    tmp_path: Path,
    content: str,
    expected_bytes: bytes,
) -> None:
    """Verify GDATextIO preserves LF and CRLF line endings verbatim without translation."""
    target = tmp_path / "endings.txt"
    GDATextIO.write(target, content)

    assert target.read_bytes() == expected_bytes
    assert GDATextIO.read(target) == content


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Missing files, directories, and invalid UTF-8 byte sequences.
# ==============================================================================


@pytest.mark.regression
@pytest.mark.integration
def test_text_read_raises_file_read_error_on_missing_dir_and_invalid_utf8(
    tmp_path: Path,
) -> None:
    """Verify read raises FileReadError on missing files, directories, and invalid UTF-8 bytes."""
    with pytest.raises(FileReadError, match="Target text file .* does not exist"):
        GDATextIO.read(tmp_path / "missing_story.txt")

    directory = tmp_path / "text_dir"
    directory.mkdir()
    with pytest.raises(FileReadError, match="Target text path .* is a directory"):
        GDATextIO.read(directory)

    bad_utf8 = tmp_path / "invalid_utf8.txt"
    bad_utf8.write_bytes(b"\xff\xfe\x00\x01")
    with pytest.raises(FileReadError, match="Failed to read text file") as exc_decode:
        GDATextIO.read(bad_utf8)
    assert exc_decode.value.error_code == "ERR_IO_READ"


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: IntrospectableMixin help discovery.
# ==============================================================================


@pytest.mark.integrity
@pytest.mark.unit
def test_text_io_introspectable_contract(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify GDATextIO exposes IntrospectableMixin help documentation."""
    GDATextIO.help()
    assert "GDATextIO" in capsys.readouterr().out
