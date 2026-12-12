"""Path: src/gen_desk/io/errors.py

Canonical I/O error hierarchy and specialized persistence exceptions.

Operational Role:
    Defines the exception domain for physical disk mutations, atomic staging,
    file locking contention, safe backups, reading, and serialization failures
    within gda.io. Integrates directly with GenealogyDeskError via ClassVar
    default error codes and exit code 4.
"""

from __future__ import annotations

from typing import ClassVar

from gen_desk.core.errors import GenealogyDeskError

__version__ = "1.0.1+build.1"

__all__ = [
    "AtomicWriteError",
    "BackupError",
    "DirectoryCreationError",
    "FileLockError",
    "FileReadError",
    "GDAIOError",
    "SerializationError",
]


class GDAIOError(GenealogyDeskError):
    """Base exception for all physical storage and filesystem persistence failures."""

    DEFAULT_ERROR_CODE: ClassVar[str] = "ERR_IO"
    DEFAULT_EXIT_CODE: ClassVar[int] = 4


class AtomicWriteError(GDAIOError):
    """Raised when an atomic staging, writing, syncing, or file replacement operation fails."""

    DEFAULT_ERROR_CODE: ClassVar[str] = "ERR_IO_ATOMIC_WRITE"


class FileLockError(AtomicWriteError):
    """Raised when temporary file locks or cross-process sharing violations cannot resolve."""

    DEFAULT_ERROR_CODE: ClassVar[str] = "ERR_IO_FILE_LOCK"


class BackupError(GDAIOError):
    """Raised when an automated pre-write Safe Backup creation or restoration fails."""

    DEFAULT_ERROR_CODE: ClassVar[str] = "ERR_IO_BACKUP"


class FileReadError(GDAIOError):
    """Raised when reading or decoding a target file from disk fails."""

    DEFAULT_ERROR_CODE: ClassVar[str] = "ERR_IO_READ"


class SerializationError(GDAIOError):
    """Raised when serializing data to or deserializing data from structured syntax fails."""

    DEFAULT_ERROR_CODE: ClassVar[str] = "ERR_IO_SERIALIZATION"


class DirectoryCreationError(GDAIOError):
    """Raised when an automated parent directory creation path fails."""

    DEFAULT_ERROR_CODE: ClassVar[str] = "ERR_IO_DIR_CREATE"
