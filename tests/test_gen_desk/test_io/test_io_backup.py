"""Path: tests/test_gen_desk/test_io/test_io_backup.py

Smoke, unit, regression, and integration test suite for gda.io.backup.

Operational Role:
    Verifies Safe Backup snapshot generation, default and explicit destination
    resolution, sub-second collision resolution, natural chronological discovery,
    streamed chunked atomic restoration (including pre-restore backups), and
    error contracts with 100% statement and branch coverage.
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from gen_desk.io.backup import GDABackupManager
from gen_desk.io.errors import AtomicWriteError, BackupError

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: End-to-end snapshot creation, discovery, and atomic restoration.
# ==============================================================================


@pytest.mark.smoke
@pytest.mark.integration
def test_backup_lifecycle_create_list_and_restore(
    tmp_path: Path,
    custom_backup_dir: Path,
) -> None:
    """Verify create_backup, list_backups, and restore_backup round-trip cleanly."""
    target = tmp_path / "registry.json"
    target.write_text('{"version": 1}', encoding="utf-8")

    snapshot = GDABackupManager.create_backup(target, backup_dir=custom_backup_dir)
    assert GDABackupManager.list_backups(target, backup_dir=custom_backup_dir) == [snapshot]

    target.write_text('{"version": 2}', encoding="utf-8")
    restored = GDABackupManager.restore_backup(snapshot, target)
    assert restored == target.resolve()
    assert target.read_text(encoding="utf-8") == '{"version": 1}'


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Directory resolution, collision naming, sorting, and pre-restore backup.
# ==============================================================================


@pytest.mark.integration
def test_resolve_backup_dir_defaults_and_explicit_override(
    tmp_path: Path,
    custom_backup_dir: Path,
) -> None:
    """Verify resolve_backup_dir defaults to sibling backups/ and honors explicit backup_dir."""
    target = tmp_path / "records" / "entities.json"
    default_dir = GDABackupManager.resolve_backup_dir(target)
    assert default_dir == (tmp_path / "records" / "backups").resolve()
    assert default_dir.is_dir()

    explicit_dir = GDABackupManager.resolve_backup_dir(target, backup_dir=custom_backup_dir)
    assert explicit_dir == custom_backup_dir.resolve()
    assert explicit_dir.is_dir()


@pytest.mark.integration
def test_create_backup_resolves_subsecond_collisions(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Verify sub-second collisions append sequential monotonic numeric counters."""
    target = tmp_path / "data.txt"
    target.write_text("v1", encoding="utf-8")

    fixed_time = "20261128_120000"
    mock_dt = MagicMock()
    mock_dt.strftime.return_value = fixed_time
    monkeypatch.setattr(
        "gen_desk.io.backup.datetime", MagicMock(now=MagicMock(return_value=mock_dt))
    )

    b1 = GDABackupManager.create_backup(target)
    target.write_text("v2", encoding="utf-8")
    b2 = GDABackupManager.create_backup(target)
    target.write_text("v3", encoding="utf-8")
    b3 = GDABackupManager.create_backup(target)

    assert [b1.name, b2.name, b3.name] == [
        f"data.txt.{fixed_time}.bk",
        f"data.txt.{fixed_time}_1.bk",
        f"data.txt.{fixed_time}_2.bk",
    ]
    assert [p.name for p in GDABackupManager.list_backups(target)] == [b3.name, b2.name, b1.name]


@pytest.mark.integration
def test_restore_backup_optional_pre_restore_snapshot(
    tmp_path: Path,
    custom_backup_dir: Path,
) -> None:
    """Verify restore_backup snapshots existing target when create_backup=True and skips if absent."""
    snapshot = tmp_path / "old.txt.20261128_120000.bk"
    snapshot.write_text("old content", encoding="utf-8")

    # Target does not exist yet: no pre-restore snapshot created.
    new_target = tmp_path / "fresh.txt"
    GDABackupManager.restore_backup(
        snapshot,
        new_target,
        create_backup=True,
        backup_dir=custom_backup_dir,
    )
    assert new_target.read_text(encoding="utf-8") == "old content"
    assert GDABackupManager.list_backups(new_target, backup_dir=custom_backup_dir) == []

    # Target exists now: pre-restore snapshot captures current content before overwrite.
    new_target.write_text("current content", encoding="utf-8")
    GDABackupManager.restore_backup(
        snapshot,
        new_target,
        create_backup=True,
        backup_dir=custom_backup_dir,
    )
    assert new_target.read_text(encoding="utf-8") == "old content"
    backups = GDABackupManager.list_backups(new_target, backup_dir=custom_backup_dir)
    assert len(backups) == 1
    assert backups[0].read_text(encoding="utf-8") == "current content"


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Missing backup dirs, non-matching files, malformed timestamps, and subdirs.
# ==============================================================================


@pytest.mark.regression
@pytest.mark.integration
def test_list_backups_handles_missing_dir_and_ignores_unrelated_entries(
    tmp_path: Path,
    custom_backup_dir: Path,
) -> None:
    """Verify list_backups returns [] when dir is absent and ignores non-matching entries."""
    target = tmp_path / "notes.md"
    assert GDABackupManager.list_backups(target, backup_dir=custom_backup_dir) == []

    custom_backup_dir.mkdir(parents=True)
    (custom_backup_dir / "nested_dir").mkdir()
    (custom_backup_dir / "other.md.20261128_120000.bk").write_text("x", encoding="utf-8")
    (custom_backup_dir / "notes.md.not_a_timestamp.bk").write_text("bad", encoding="utf-8")
    (custom_backup_dir / "notes.md.20261128_120000.bk").write_text("v1", encoding="utf-8")
    (custom_backup_dir / "notes.md.20261128_130000.bk").write_text("v2", encoding="utf-8")

    found = GDABackupManager.list_backups(target, backup_dir=custom_backup_dir)
    assert [p.name for p in found] == [
        "notes.md.20261128_130000.bk",
        "notes.md.20261128_120000.bk",
    ]


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Missing/directory targets, missing/directory backups, and I/O failures.
# ==============================================================================


@pytest.mark.regression
@pytest.mark.integration
def test_create_backup_raises_on_missing_directory_or_write_failure(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Verify create_backup raises BackupError on missing target, directory, or write error."""
    with pytest.raises(BackupError, match="target file .* does not exist"):
        GDABackupManager.create_backup(tmp_path / "missing.json")

    dir_target = tmp_path / "dir_target"
    dir_target.mkdir()
    with pytest.raises(BackupError, match="target path .* is a directory"):
        GDABackupManager.create_backup(dir_target)

    valid_file = tmp_path / "valid.txt"
    valid_file.write_text("hello", encoding="utf-8")
    monkeypatch.setattr(
        "gen_desk.io.backup.atomic_write_stream",
        MagicMock(side_effect=AtomicWriteError("disk full")),
    )
    with pytest.raises(BackupError, match="Failed to create backup") as exc_info:
        GDABackupManager.create_backup(valid_file)
    assert exc_info.value.error_code == "ERR_IO_BACKUP"


@pytest.mark.regression
@pytest.mark.integration
def test_restore_backup_raises_on_missing_directory_or_write_failure(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Verify restore_backup raises BackupError on missing source, directory, or write error."""
    target = tmp_path / "dest.txt"

    with pytest.raises(BackupError, match="source .* does not exist"):
        GDABackupManager.restore_backup(tmp_path / "missing.bk", target)

    dir_src = tmp_path / "dir_backup"
    dir_src.mkdir()
    with pytest.raises(BackupError, match="source .* is a directory"):
        GDABackupManager.restore_backup(dir_src, target)

    valid_bk = tmp_path / "valid.bk"
    valid_bk.write_text("backup", encoding="utf-8")
    monkeypatch.setattr(
        "gen_desk.io.backup.atomic_write_stream",
        MagicMock(side_effect=OSError("write failed")),
    )
    with pytest.raises(BackupError, match="Failed to restore backup"):
        GDABackupManager.restore_backup(valid_bk, target)


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: IntrospectableMixin help discovery.
# ==============================================================================


@pytest.mark.integrity
@pytest.mark.unit
def test_backup_manager_introspectable_contract(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify GDABackupManager exposes IntrospectableMixin help documentation."""
    GDABackupManager.help()
    assert "GDABackupManager" in capsys.readouterr().out
