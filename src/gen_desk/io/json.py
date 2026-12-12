"""Path: src/gen_desk/io/json.py

Deterministic JSON serialization and atomic persistence engine.

Operational Role:
    Provides canonical JSON encoding, decoding, and filesystem persistence for
    the digital archive. Accepts Windows UTF-8 BOM-prefixed files on read via
    utf-8-sig, enforces strict RFC 8259 deterministic serialization on write
    (UTF-8, 2-space indent, sorted keys, unescaped Unicode, LF line endings,
    allow_nan=False, trailing newline), and manages optional Safe Backups.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.io.atomic import atomic_write_text
from gen_desk.io.backup import GDABackupManager
from gen_desk.io.errors import FileReadError, SerializationError

__version__ = "1.0.1+build.1"

__all__ = [
    "GDAJsonIO",
]


class GDAJsonIO(IntrospectableMixin):
    """Engine for deterministic JSON reading and atomic writing."""

    DEFAULT_INDENT: int = 2

    @classmethod
    def read(cls, file_path: Path | str) -> Any:
        """Read and parse a UTF-8 JSON file (with optional BOM) into native structures.

        Raises:
            FileReadError: If the file does not exist, is a directory, or fails to read.
            SerializationError: If the file contents are empty or malformed JSON.
        """
        target = Path(file_path).resolve()
        if not target.exists():
            raise FileReadError(
                f"Target JSON file '{target}' does not exist.",
                details={"path": str(target)},
            )
        if target.is_dir():
            raise FileReadError(
                f"Target JSON path '{target}' is a directory.",
                details={"path": str(target)},
            )

        try:
            content = target.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError) as err:
            raise FileReadError(
                f"Failed to read JSON file '{target}': {err}",
                details={"path": str(target)},
            ) from err

        try:
            return json.loads(content)
        except json.JSONDecodeError as err:
            raise SerializationError(
                f"Failed to decode JSON from '{target}': {err}",
                details={"path": str(target)},
            ) from err

    @classmethod
    def write(
        cls,
        file_path: Path | str,
        data: Any,
        indent: int = DEFAULT_INDENT,
        sort_keys: bool = True,
        create_backup: bool = False,
        backup_dir: Path | str | None = None,
    ) -> Path:
        """Serialize data to strict deterministic UTF-8 LF JSON and commit atomically.

        Raises:
            SerializationError: If data cannot be serialized (or contains NaN/Infinity).
            BackupError: If create_backup is True and snapshot generation fails.
            AtomicWriteError: If atomic staging or replacement fails.
        """
        target = Path(file_path).resolve()

        # --- Step 1: Deterministic RFC 8259 Serialization ---
        try:
            serialized = (
                json.dumps(
                    data,
                    indent=indent,
                    sort_keys=sort_keys,
                    ensure_ascii=False,
                    allow_nan=False,
                )
                + "\n"
            )
        except (TypeError, ValueError) as err:
            raise SerializationError(
                f"Failed to serialize data to JSON for '{target}': {err}",
                details={"path": str(target)},
            ) from err

        # --- Step 2: Optional Pre-Write Safe Backup ---
        if create_backup and target.exists():
            GDABackupManager.create_backup(target_path=target, backup_dir=backup_dir)

        # --- Step 3: Atomic Disk Commit (LF line endings) ---
        return atomic_write_text(target, serialized, encoding="utf-8", newline="\n")
