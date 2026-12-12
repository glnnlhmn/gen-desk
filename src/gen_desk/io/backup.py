"""Path: src/gen_desk/io/backup.py

Safe Backup Protocol and snapshot lifecycle manager.

Operational Role:
    Provides pre-mutation snapshot generation, chronological history discovery,
    and atomic snapshot restoration for digital archive files. Enforces zero
    hardcoded folder assumptions by deriving default backup locations relative
    to the target file's parent directory, and guarantees collision-free naming
    via high-resolution timestamps and monotonic tiebreaker counters. Employs
    streamed chunked copy buffers to eliminate in-memory file size limits.
"""

from __future__ import annotations

from collections.abc import Generator
from datetime import UTC, datetime
from pathlib import Path

from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.core.types import BACKUP_TIMESTAMP_SUFFIX_REGEX
from gen_desk.io.atomic import AtomicWriter, atomic_write_stream
from gen_desk.io.errors import BackupError, GDAIOError

__version__ = "1.0.1+build.1"

__all__ = [
    "GDABackupManager",
]


def _parse_backup_entry(
    filename: str,
    target_name: str,
    backup_ext: str,
) -> tuple[str, int] | None:
    """Extract (timestamp_str, collision_counter) from a matching backup filename."""
    prefix = f"{target_name}."
    if not filename.startswith(prefix) or not filename.endswith(backup_ext):
        return None
    middle = filename[len(prefix) : len(filename) - len(backup_ext)]
    match = BACKUP_TIMESTAMP_SUFFIX_REGEX.match(middle)
    if match is None:
        return None
    timestamp_str = match.group(1)
    counter = int(match.group(2)) if match.group(2) else 0
    return timestamp_str, counter


class GDABackupManager(IntrospectableMixin):
    """Manager for automated pre-write Safe Backups and atomic restorations."""

    BACKUP_EXT: str = ".bk"
    TIMESTAMP_FORMAT: str = "%Y%m%d_%H%M%S"
    CHUNK_SIZE: int = 64 * 1024

    @classmethod
    def _stream_file_chunks(cls, file_path: Path) -> Generator[bytes]:
        """Yield binary chunks of a file without exhausting system memory."""
        with open(file_path, "rb") as stream:
            while chunk := stream.read(cls.CHUNK_SIZE):
                yield chunk

    @classmethod
    def resolve_backup_dir(
        cls,
        target_path: Path | str,
        backup_dir: Path | str | None = None,
    ) -> Path:
        """Resolve and ensure the target backup directory.

        Defaults to a sibling 'backups/' directory relative to target_path.parent
        when backup_dir is None.
        """
        target = Path(target_path).resolve()
        destination = (
            Path(backup_dir).resolve() if backup_dir is not None else target.parent / "backups"
        )
        return AtomicWriter.ensure_directory(destination)

    @classmethod
    def create_backup(
        cls,
        target_path: Path | str,
        backup_dir: Path | str | None = None,
    ) -> Path:
        """Create an atomic timestamped snapshot of a target file.

        Generates `[filename].[YYYYMMDD_HHMMSS].bk`, appending a monotonic
        `_[counter]` suffix if multiple snapshots occur within the same second.

        Raises:
            BackupError: If the target does not exist, is a directory, or copying fails.
        """
        target = Path(target_path).resolve()
        if not target.exists():
            raise BackupError(
                f"Cannot create backup: target file '{target}' does not exist.",
                details={"target": str(target)},
            )
        if target.is_dir():
            raise BackupError(
                f"Cannot create backup: target path '{target}' is a directory.",
                details={"target": str(target)},
            )

        destination_dir = cls.resolve_backup_dir(target, backup_dir)
        timestamp = datetime.now(UTC).strftime(cls.TIMESTAMP_FORMAT)
        base_name = f"{target.name}.{timestamp}"

        candidate_path = destination_dir / f"{base_name}{cls.BACKUP_EXT}"
        counter = 1
        while candidate_path.exists():
            candidate_path = destination_dir / f"{base_name}_{counter}{cls.BACKUP_EXT}"
            counter += 1

        try:
            atomic_write_stream(candidate_path, cls._stream_file_chunks(target))
        except (GDAIOError, OSError) as err:
            raise BackupError(
                f"Failed to create backup of '{target}' at '{candidate_path}': {err}",
                details={"target": str(target), "backup": str(candidate_path)},
            ) from err

        return candidate_path

    @classmethod
    def list_backups(
        cls,
        target_path: Path | str,
        backup_dir: Path | str | None = None,
    ) -> list[Path]:
        """Discover matching snapshots for a target file sorted newest first."""
        target = Path(target_path).resolve()
        destination = (
            Path(backup_dir).resolve() if backup_dir is not None else target.parent / "backups"
        )
        if not destination.exists() or not destination.is_dir():
            return []

        matches: list[tuple[tuple[str, int], Path]] = []
        for child in destination.iterdir():
            if not child.is_file():
                continue
            sort_key = _parse_backup_entry(child.name, target.name, cls.BACKUP_EXT)
            if sort_key is not None:
                matches.append((sort_key, child))

        matches.sort(key=lambda item: item[0], reverse=True)
        return [item[1] for item in matches]

    @classmethod
    def restore_backup(
        cls,
        backup_path: Path | str,
        target_path: Path | str,
        *,
        create_backup: bool = False,
        backup_dir: Path | str | None = None,
    ) -> Path:
        """Atomically restore a snapshot file to the target destination.

        Args:
            backup_path: Source snapshot file path.
            target_path: Canonical destination path to overwrite atomically.
            create_backup: When True and target_path already exists, create a
                pre-restore Safe Backup snapshot before overwriting.
            backup_dir: Optional destination folder for the pre-restore snapshot.

        Raises:
            BackupError: If backup_path is missing/directory or restoration fails.
        """
        backup = Path(backup_path).resolve()
        target = Path(target_path).resolve()

        if not backup.exists():
            raise BackupError(
                f"Cannot restore backup: source '{backup}' does not exist.",
                details={"backup": str(backup), "target": str(target)},
            )
        if backup.is_dir():
            raise BackupError(
                f"Cannot restore backup: source '{backup}' is a directory.",
                details={"backup": str(backup), "target": str(target)},
            )

        if create_backup and target.exists():
            cls.create_backup(target_path=target, backup_dir=backup_dir)

        try:
            atomic_write_stream(target, cls._stream_file_chunks(backup))
        except (GDAIOError, OSError) as err:
            raise BackupError(
                f"Failed to restore backup from '{backup}' to '{target}': {err}",
                details={"backup": str(backup), "target": str(target)},
            ) from err

        return target
