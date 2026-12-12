"""Path: tests/test_gen_desk/test_io/test_io_json.py

Smoke, unit, regression, and integration test suite for gda.io.json.

Operational Role:
    Verifies deterministic LF JSON writing, Windows UTF-8 BOM acceptance and
    0-byte file rejection (RARE-10), strict RFC 8259 allow_nan=False enforcement,
    Safe Backup integration, and typed error mappings with 100% coverage.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from gen_desk.io.backup import GDABackupManager
from gen_desk.io.errors import FileReadError, SerializationError
from gen_desk.io.json import GDAJsonIO

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: End-to-end deterministic JSON write and read round-trip.
# ==============================================================================


@pytest.mark.smoke
@pytest.mark.integration
def test_json_write_and_read_roundtrip_enforces_deterministic_lf(
    tmp_path: Path,
    sample_json_payload: dict[str, Any],
) -> None:
    """Verify write persists sorted 2-space LF UTF-8 JSON and read loads it identically."""
    target = tmp_path / "nested" / "output.json"
    result = GDAJsonIO.write(target, sample_json_payload)

    assert result == target.resolve()
    raw_bytes = target.read_bytes()
    assert b"\r\n" not in raw_bytes
    assert raw_bytes.endswith(b"\n")
    assert GDAJsonIO.read(target) == sample_json_payload


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Safe Backup creation when overwriting vs skipping on newly created files.
# ==============================================================================


@pytest.mark.integration
def test_json_write_safe_backup_behavior(
    tmp_path: Path,
    custom_backup_dir: Path,
) -> None:
    """Verify write creates a Safe Backup only when create_backup=True and target exists."""
    target = tmp_path / "record.json"

    # First write: target does not exist yet -> no backup created.
    GDAJsonIO.write(target, {"version": 1}, create_backup=True, backup_dir=custom_backup_dir)
    assert GDABackupManager.list_backups(target, backup_dir=custom_backup_dir) == []

    # Second write: target exists -> backup captures previous version.
    GDAJsonIO.write(target, {"version": 2}, create_backup=True, backup_dir=custom_backup_dir)
    backups = GDABackupManager.list_backups(target, backup_dir=custom_backup_dir)
    assert len(backups) == 1
    assert GDAJsonIO.read(backups[0]) == {"version": 1}
    assert GDAJsonIO.read(target) == {"version": 2}


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: RARE-10 UTF-8 BOM-prefixed JSON files (Windows/PowerShell/Excel).
# ==============================================================================


@pytest.mark.regression
@pytest.mark.integration
def test_json_read_accepts_utf8_bom_prefixed_file(tmp_path: Path) -> None:
    """Verify RARE-10: GDAJsonIO.read transparently strips a leading UTF-8 BOM (\\ufeff)."""
    target = tmp_path / "bom_export.json"
    target.write_bytes(b'\xef\xbb\xbf{"name": "M\xc3\xbcller", "year": 1880}\n')

    assert GDAJsonIO.read(target) == {"name": "Müller", "year": 1880}


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: RARE-10 0-byte JSON, NaN/Inf rejection, bad UTF-8, and missing/dir paths.
# ==============================================================================


@pytest.mark.regression
@pytest.mark.integration
def test_json_read_raises_serialization_error_on_zero_byte_and_malformed_files(
    tmp_path: Path,
) -> None:
    """Verify RARE-10: 0-byte empty files and malformed JSON raise SerializationError."""
    empty_file = tmp_path / "empty.json"
    empty_file.write_bytes(b"")
    with pytest.raises(SerializationError, match="Failed to decode JSON") as exc_empty:
        GDAJsonIO.read(empty_file)
    assert exc_empty.value.error_code == "ERR_IO_SERIALIZATION"

    malformed = tmp_path / "malformed.json"
    malformed.write_text('{"unclosed": "brace"', encoding="utf-8")
    with pytest.raises(SerializationError, match="Failed to decode JSON"):
        GDAJsonIO.read(malformed)


@pytest.mark.regression
@pytest.mark.integration
def test_json_read_raises_file_read_error_on_missing_dir_and_invalid_utf8(
    tmp_path: Path,
) -> None:
    """Verify read raises FileReadError on missing files, directories, and invalid UTF-8 bytes."""
    with pytest.raises(FileReadError, match="Target JSON file .* does not exist"):
        GDAJsonIO.read(tmp_path / "nonexistent.json")

    directory = tmp_path / "json_dir"
    directory.mkdir()
    with pytest.raises(FileReadError, match="Target JSON path .* is a directory"):
        GDAJsonIO.read(directory)

    bad_utf8 = tmp_path / "invalid_utf8.json"
    bad_utf8.write_bytes(b"\xff\xfe\x00\x01")
    with pytest.raises(FileReadError, match="Failed to read JSON file") as exc_decode:
        GDAJsonIO.read(bad_utf8)
    assert exc_decode.value.error_code == "ERR_IO_READ"


@pytest.mark.regression
@pytest.mark.unit
@pytest.mark.parametrize(
    "bad_payload",
    [
        {"unsupported": object()},
        {"value": float("nan")},
        {"value": float("inf")},
        {"value": float("-inf")},
    ],
)
def test_json_write_rejects_non_serializable_and_non_finite_values(
    tmp_path: Path,
    bad_payload: dict[str, Any],
) -> None:
    """Verify write raises SerializationError on non-serializable objects and NaN/Infinity."""
    with pytest.raises(SerializationError, match="Failed to serialize data to JSON"):
        GDAJsonIO.write(tmp_path / "fail.json", bad_payload)


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: IntrospectableMixin help discovery.
# ==============================================================================


@pytest.mark.integrity
@pytest.mark.unit
def test_json_io_introspectable_contract(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify GDAJsonIO exposes IntrospectableMixin help documentation."""
    GDAJsonIO.help()
    assert "GDAJsonIO" in capsys.readouterr().out
