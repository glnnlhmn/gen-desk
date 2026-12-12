"""Path: src/gen_desk/io/atomic.py

Same-directory atomic file staging and replacement engine.

Operational Role:
    Provides context-managed atomic staging to prevent corrupt writes, partial
    payloads, or lock contention during destructive filesystem persistence.
    Stages temporary files via .[filename].[uuid].tmp in the target directory,
    flushes and synchronizes buffers via os.fsync() prior to os.replace commit,
    retries transient Windows sharing/lock violations with exponential backoff,
    and fails fast on permanent OS errors such as EXDEV.
"""

from __future__ import annotations

import os
import time
import uuid
from collections.abc import Generator, Iterable
from contextlib import contextmanager
from pathlib import Path
from typing import IO, Any, Literal

from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.io.errors import AtomicWriteError, DirectoryCreationError, FileLockError

__version__ = "1.0.1+build.1"

__all__ = [
    "AtomicWriter",
    "atomic_write",
    "atomic_write_bytes",
    "atomic_write_stream",
    "atomic_write_text",
]

# Windows access-denied (5), sharing violation (32), and lock violation (33).
_WINDOWS_LOCK_WINERRORS: frozenset[int] = frozenset({5, 32, 33})
_VALID_WRITE_MODES: frozenset[str] = frozenset({"w", "wb", "wt"})


def _is_retryable_lock_error(err: OSError) -> bool:
    """Return True when err represents a transient file-lock or sharing violation."""
    if isinstance(err, PermissionError):
        return True
    winerror = getattr(err, "winerror", None)
    return isinstance(winerror, int) and winerror in _WINDOWS_LOCK_WINERRORS


def _cleanup_staging_file(file_handle: IO[Any] | None, temp_path: Path) -> None:
    """Best-effort close and unlink of an orphaned staging file on rollback."""
    if file_handle is not None and not file_handle.closed:
        try:
            file_handle.close()
        except OSError:
            pass
    if temp_path.exists():
        try:
            temp_path.unlink()
        except OSError:
            pass


class AtomicWriter(IntrospectableMixin):
    """Manager for atomic temporary staging and atomic path replacement."""

    DEFAULT_RETRIES: int = 5
    DEFAULT_BACKOFF_FACTOR: float = 0.05

    @classmethod
    def ensure_directory(cls, directory: Path | str) -> Path:
        """Auto-create parent directory hierarchies if missing.

        Raises:
            DirectoryCreationError: If directory creation fails due to OS or permission errors.
        """
        dir_path = Path(directory).resolve()
        if not dir_path.exists():
            try:
                dir_path.mkdir(parents=True, exist_ok=True)
            except OSError as err:
                raise DirectoryCreationError(
                    f"Failed to create directory structure '{dir_path}': {err}",
                    details={"path": str(dir_path)},
                ) from err
        return dir_path

    @classmethod
    def replace_with_retry(
        cls,
        source: Path | str,
        destination: Path | str,
        max_retries: int = DEFAULT_RETRIES,
        backoff_factor: float = DEFAULT_BACKOFF_FACTOR,
    ) -> None:
        """Replace target file atomically with retry protection for Windows file locks.

        Retries only transient lock/sharing violations (PermissionError or Windows
        winerror 5/32/33). Permanent OS errors (such as EXDEV) fail fast with
        AtomicWriteError.

        Raises:
            ValueError: If max_retries is less than 1.
            AtomicWriteError: If source is missing or a permanent OS error occurs.
            FileLockError: If transient lock retries are exhausted.
        """
        if max_retries < 1:
            raise ValueError(f"max_retries must be >= 1, got {max_retries}.")

        src = Path(source).resolve()
        dst = Path(destination).resolve()

        if not src.exists():
            raise AtomicWriteError(
                f"Atomic source staging file '{src}' does not exist.",
                details={"source": str(src), "destination": str(dst)},
            )

        cls.ensure_directory(dst.parent)

        delay = backoff_factor
        last_error: OSError | None = None

        for attempt in range(1, max_retries + 1):
            try:
                os.replace(src, dst)
                return
            except OSError as err:
                if not _is_retryable_lock_error(err):
                    raise AtomicWriteError(
                        f"Atomic replacement failed for '{dst}': {err}",
                        details={
                            "source": str(src),
                            "destination": str(dst),
                            "errno": err.errno,
                        },
                    ) from err
                last_error = err
                if attempt < max_retries:
                    time.sleep(delay)
                    delay *= 2.0

        raise FileLockError(
            f"Atomic replacement failed for '{dst}' after {max_retries} attempts: {last_error}",
            details={
                "source": str(src),
                "destination": str(dst),
                "attempts": max_retries,
            },
        ) from last_error


@contextmanager
def atomic_write(
    file_path: Path | str,
    mode: Literal["w", "wb", "wt"] = "w",
    encoding: str | None = "utf-8",
    newline: str | None = None,
    max_retries: int = AtomicWriter.DEFAULT_RETRIES,
    backoff_factor: float = AtomicWriter.DEFAULT_BACKOFF_FACTOR,
) -> Generator[IO[Any]]:
    """Context manager staging file writes atomically in the destination directory.

    Stages payloads via .[filename].[uuid].tmp, calls flush() and os.fsync() prior
    to committing via os.replace, and cleans up orphaned staging files on error.

    Args:
        file_path: Destination path for the file.
        mode: Write mode ('w', 'wb', or 'wt'). Append modes are rejected to
            prevent accidental truncation/overwrite of existing files.
        encoding: File encoding standard (defaults to 'utf-8'; ignored in binary mode).
        newline: Optional newline translation mode (ignored in binary mode).
        max_retries: Retry attempts for Windows file-locking retry protection.
        backoff_factor: Exponential backoff delay factor in seconds.

    Raises:
        ValueError: If mode is not one of 'w', 'wb', or 'wt'.
        AtomicWriteError: If staging file allocation, syncing, or replacement fails.
        FileLockError: If replacement retries are exhausted.
        DirectoryCreationError: If parent directory creation fails.
    """
    if mode not in _VALID_WRITE_MODES:
        raise ValueError(
            f"Unsupported atomic_write mode: {mode!r}. Expected one of 'w', 'wb', 'wt'."
        )

    target = Path(file_path).resolve()
    AtomicWriter.ensure_directory(target.parent)

    token = uuid.uuid4().hex
    temp_path = target.parent / f".{target.name}.{token}.tmp"

    open_kwargs: dict[str, Any] = {}
    if "b" not in mode:
        open_kwargs["encoding"] = encoding
        open_kwargs["newline"] = newline

    file_handle: IO[Any] | None = None
    try:
        try:
            file_handle = open(temp_path, mode, **open_kwargs)
        except OSError as err:
            raise AtomicWriteError(
                f"Failed to open temporary staging file '{temp_path}': {err}",
                details={"path": str(temp_path)},
            ) from err

        yield file_handle

        file_handle.flush()
        try:
            os.fsync(file_handle.fileno())
        except (OSError, ValueError):
            pass
        file_handle.close()
        file_handle = None

        AtomicWriter.replace_with_retry(
            source=temp_path,
            destination=target,
            max_retries=max_retries,
            backoff_factor=backoff_factor,
        )
    except Exception:
        _cleanup_staging_file(file_handle, temp_path)
        raise


def atomic_write_text(
    target_path: Path | str,
    content: str,
    encoding: str = "utf-8",
    newline: str | None = None,
    max_retries: int = AtomicWriter.DEFAULT_RETRIES,
    backoff_factor: float = AtomicWriter.DEFAULT_BACKOFF_FACTOR,
) -> Path:
    """Write text content atomically to disk and return the resolved target Path."""
    target = Path(target_path).resolve()
    with atomic_write(
        file_path=target,
        mode="w",
        encoding=encoding,
        newline=newline,
        max_retries=max_retries,
        backoff_factor=backoff_factor,
    ) as stream:
        stream.write(content)
    return target


def atomic_write_bytes(
    target_path: Path | str,
    data: bytes,
    max_retries: int = AtomicWriter.DEFAULT_RETRIES,
    backoff_factor: float = AtomicWriter.DEFAULT_BACKOFF_FACTOR,
) -> Path:
    """Write raw binary bytes atomically to disk and return the resolved target Path."""
    target = Path(target_path).resolve()
    with atomic_write(
        file_path=target,
        mode="wb",
        encoding=None,
        max_retries=max_retries,
        backoff_factor=backoff_factor,
    ) as stream:
        stream.write(data)
    return target


def atomic_write_stream(
    target_path: Path | str,
    chunks: Iterable[bytes],
    max_retries: int = AtomicWriter.DEFAULT_RETRIES,
    backoff_factor: float = AtomicWriter.DEFAULT_BACKOFF_FACTOR,
) -> Path:
    """Stream chunks of binary data atomically to disk and return the resolved target Path."""
    target = Path(target_path).resolve()
    with atomic_write(
        file_path=target,
        mode="wb",
        encoding=None,
        max_retries=max_retries,
        backoff_factor=backoff_factor,
    ) as stream:
        for chunk in chunks:
            stream.write(chunk)
    return target
