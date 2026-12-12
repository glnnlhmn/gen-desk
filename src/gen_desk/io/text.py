"""Path: src/gen_desk/io/text.py

Normalized UTF-8 text and Markdown atomic persistence engine.

Operational Role:
    Provides canonical, line-ending preserving UTF-8 reading and writing for
    textual documents, narratives, Markdown files, and transcripts within the
    digital archive. Integrates with GDABackupManager for pre-write Safe
    Backups and utilizes atomic_write_text for failure-resilient commits.
"""

from __future__ import annotations

from pathlib import Path

from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.io.atomic import atomic_write_text
from gen_desk.io.backup import GDABackupManager
from gen_desk.io.errors import FileReadError

__version__ = "1.0.1+build.1"

__all__ = [
    "GDATextIO",
]


class GDATextIO(IntrospectableMixin):
    """Engine for line-ending preserving text and Markdown atomic file operations."""

    DEFAULT_ENCODING: str = "utf-8"

    @classmethod
    def read(
        cls,
        file_path: Path | str,
        encoding: str = DEFAULT_ENCODING,
        newline: str | None = "",
    ) -> str:
        """Read a text or Markdown file from disk into a string.

        Defaults to newline="" so original line endings (LF or CRLF) are
        preserved verbatim on Windows.

        Raises:
            FileReadError: If file is missing, points to a directory, or decode fails.
        """
        target = Path(file_path).resolve()
        if not target.exists():
            raise FileReadError(
                f"Target text file '{target}' does not exist.",
                details={"path": str(target)},
            )
        if target.is_dir():
            raise FileReadError(
                f"Target text path '{target}' is a directory.",
                details={"path": str(target)},
            )

        try:
            with target.open("r", encoding=encoding, newline=newline) as stream:
                return stream.read()
        except (OSError, UnicodeDecodeError) as err:
            raise FileReadError(
                f"Failed to read text file '{target}': {err}",
                details={"path": str(target)},
            ) from err

    @classmethod
    def write(
        cls,
        file_path: Path | str,
        content: str,
        encoding: str = DEFAULT_ENCODING,
        newline: str | None = "",
        create_backup: bool = False,
        backup_dir: Path | str | None = None,
    ) -> Path:
        """Write string content atomically to disk with optional Safe Backup.

        Defaults to newline="" so line endings in content are written verbatim
        without Windows CRLF translation.

        Raises:
            BackupError: If create_backup is True and snapshot generation fails.
            AtomicWriteError: If atomic staging or replacement fails.
        """
        target = Path(file_path).resolve()

        if create_backup and target.exists():
            GDABackupManager.create_backup(target_path=target, backup_dir=backup_dir)

        return atomic_write_text(target, content, encoding=encoding, newline=newline)
