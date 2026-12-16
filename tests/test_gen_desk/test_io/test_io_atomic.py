"""Path: tests/test_gen_desk/test_io/test_io_atomic.py

Smoke, unit, regression, and integration test suite for gda.io.atomic.

Operational Role:
    Verifies same-directory atomic staging, parent directory auto-creation,
    buffer flushing with os.fsync(), Windows lock retry mechanics, fail-fast
    EXDEV handling (RARE-09), mode/retry validation, newline control, and
    text/bytes/stream convenience helpers with 100% statement and branch coverage.
"""

from __future__ import annotations

import errno
from pathlib import Path
from typing import Any, cast
from unittest.mock import MagicMock

import pytest

from gen_desk.io.atomic import (
    AtomicWriter,
    atomic_write,
    atomic_write_bytes,
    atomic_write_stream,
    atomic_write_text,
)
from gen_desk.io.errors import AtomicWriteError, DirectoryCreationError, FileLockError

__version__ = "1.1.1+build.2"


class _SharingViolationOSError(OSError):
    """Test OSError subclass carrying a Windows sharing-violation code."""

    winerror: int = 32


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: End-to-end atomic text persistence and replacement lifecycle.
# ==============================================================================


@pytest.mark.smoke
@pytest.mark.integration
def test_atomic_write_text_persists_and_replaces_cleanly(tmp_path: Path) -> None:
    """Verify atomic_write_text creates parent directories and commits UTF-8 content."""
    target = tmp_path / "nested" / "record.txt"
    result = atomic_write_text(target, "line1\nline2\n", newline="\n")

    assert result == target.resolve()
    assert target.read_bytes() == b"line1\nline2\n"
    assert list(target.parent.glob(".*.tmp")) == []


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Directory provisioning, single-pass replace, bytes, and chunked streams.
# ==============================================================================


@pytest.mark.integration
def test_ensure_directory_creates_missing_and_is_idempotent(tmp_path: Path) -> None:
    """Verify ensure_directory creates missing hierarchies and succeeds on existing dirs."""
    deep_path = tmp_path / "deep" / "nested" / "target"
    created = AtomicWriter.ensure_directory(deep_path)
    assert created.is_dir()
    assert created == deep_path.resolve()

    again = AtomicWriter.ensure_directory(deep_path)
    assert again == deep_path.resolve()


@pytest.mark.integration
def test_replace_with_retry_succeeds_immediately(tmp_path: Path) -> None:
    """Verify clean single-pass replacement succeeds when destination is unlocked."""
    src = tmp_path / "temp_file.tmp"
    dst = tmp_path / "final_dest.txt"
    src.write_text("initial payload", encoding="utf-8")

    AtomicWriter.replace_with_retry(src, dst)
    assert not src.exists()
    assert dst.read_text(encoding="utf-8") == "initial payload"


@pytest.mark.integration
def test_atomic_write_bytes_and_stream_persist_binary_payloads(tmp_path: Path) -> None:
    """Verify atomic_write_bytes and atomic_write_stream commit binary payloads atomically."""
    bytes_target = tmp_path / "blob.bin"
    assert atomic_write_bytes(bytes_target, b"\x00\x01\x02\xff") == bytes_target.resolve()
    assert bytes_target.read_bytes() == b"\x00\x01\x02\xff"

    stream_target = tmp_path / "stream.bin"
    chunks = [b"chunk-1-", b"chunk-2-", b"chunk-3"]
    assert atomic_write_stream(stream_target, chunks) == stream_target.resolve()
    assert stream_target.read_bytes() == b"chunk-1-chunk-2-chunk-3"


@pytest.mark.integration
def test_atomic_write_ignores_fsync_os_error_on_unsupported_stream(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Verify atomic_write commits cleanly even when os.fsync raises OSError."""
    target = tmp_path / "fsync_ignored.txt"

    def _raise_fsync(_fd: int) -> None:
        raise OSError("fsync unsupported")

    monkeypatch.setattr("os.fsync", _raise_fsync)
    atomic_write_text(target, "still committed")
    assert target.read_text(encoding="utf-8") == "still committed"


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Transient Windows lock retry recovery (PermissionError and winerror 32).
# ==============================================================================


@pytest.mark.regression
@pytest.mark.integration
def test_replace_with_retry_recovers_after_transient_permission_and_winerror(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Verify replace_with_retry backs off and recovers from PermissionError and winerror 32."""
    src = tmp_path / "staged.tmp"
    dst = tmp_path / "final.txt"
    src.write_text("retry payload", encoding="utf-8")

    attempts = 0

    def _mock_replace(s: Path | str, d: Path | str) -> None:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise PermissionError("Access denied")
        if attempts == 2:
            # Simulate Windows sharing violation (winerror=32) on non-PermissionError OSError.
            raise _SharingViolationOSError("Sharing violation")
        Path(d).write_text(Path(s).read_text(encoding="utf-8"), encoding="utf-8")
        Path(s).unlink()

    sleep_mock = MagicMock()
    monkeypatch.setattr("os.replace", _mock_replace)
    monkeypatch.setattr("time.sleep", sleep_mock)

    AtomicWriter.replace_with_retry(src, dst, max_retries=4, backoff_factor=0.01)
    assert attempts == 3
    assert sleep_mock.call_count == 2
    assert dst.read_text(encoding="utf-8") == "retry payload"


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: RARE-09 EXDEV fail-fast, lock exhaustion, invalid mode/retries, rollback.
# ==============================================================================


@pytest.mark.regression
@pytest.mark.integration
def test_atomic_write_exdev_cross_filesystem_fails_fast_and_cleans_staging(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Verify RARE-09: EXDEV raises AtomicWriteError immediately without retries and unlinks .tmp."""
    target = tmp_path / "cross_volume.txt"
    sleep_mock = MagicMock()

    def _raise_exdev(_src: Path | str, _dst: Path | str) -> None:
        raise OSError(errno.EXDEV, "Invalid cross-device link")

    monkeypatch.setattr("os.replace", _raise_exdev)
    monkeypatch.setattr("time.sleep", sleep_mock)

    with pytest.raises(AtomicWriteError, match="Atomic replacement failed") as exc_info:
        atomic_write_text(target, "payload", max_retries=5, backoff_factor=0.05)

    assert not isinstance(exc_info.value, FileLockError)
    assert exc_info.value.error_code == "ERR_IO_ATOMIC_WRITE"
    assert exc_info.value.details["errno"] == errno.EXDEV
    assert sleep_mock.call_count == 0
    assert not target.exists()
    assert list(tmp_path.glob(".*.tmp")) == []


@pytest.mark.regression
@pytest.mark.integration
def test_replace_with_retry_exhausted_locks_raises_file_lock_error(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Verify FileLockError is raised when PermissionError persists across all retries."""
    src = tmp_path / "locked.tmp"
    dst = tmp_path / "locked.txt"
    src.write_text("data", encoding="utf-8")

    sleep_mock = MagicMock()
    monkeypatch.setattr("os.replace", MagicMock(side_effect=PermissionError("Locked")))
    monkeypatch.setattr("time.sleep", sleep_mock)

    with pytest.raises(FileLockError, match="after 3 attempts") as exc_info:
        AtomicWriter.replace_with_retry(src, dst, max_retries=3, backoff_factor=0.01)

    assert exc_info.value.error_code == "ERR_IO_FILE_LOCK"
    assert sleep_mock.call_count == 2


@pytest.mark.regression
@pytest.mark.unit
@pytest.mark.parametrize("bad_retries", [0, -1])
def test_replace_with_retry_rejects_non_positive_max_retries(
    tmp_path: Path,
    bad_retries: int,
) -> None:
    """Verify replace_with_retry raises ValueError when max_retries < 1."""
    with pytest.raises(ValueError, match="max_retries must be >= 1"):
        AtomicWriter.replace_with_retry(
            tmp_path / "a.tmp",
            tmp_path / "b.txt",
            max_retries=bad_retries,
        )


@pytest.mark.regression
@pytest.mark.unit
def test_replace_with_retry_raises_when_source_missing(tmp_path: Path) -> None:
    """Verify AtomicWriteError is raised if the source staging file does not exist."""
    with pytest.raises(AtomicWriteError, match="Atomic source staging file .* does not exist"):
        AtomicWriter.replace_with_retry(tmp_path / "missing.tmp", tmp_path / "final.txt")


@pytest.mark.regression
@pytest.mark.unit
def test_ensure_directory_raises_on_os_error(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Verify DirectoryCreationError is raised when Path.mkdir fails with OSError."""
    monkeypatch.setattr(Path, "mkdir", MagicMock(side_effect=OSError("Access denied")))
    with pytest.raises(DirectoryCreationError, match="Failed to create directory structure"):
        AtomicWriter.ensure_directory(tmp_path / "denied_dir")


@pytest.mark.regression
@pytest.mark.unit
@pytest.mark.parametrize("bad_mode", ["a", "ab", "r", "r+"])
def test_atomic_write_rejects_unsupported_modes(tmp_path: Path, bad_mode: str) -> None:
    """Verify atomic_write rejects append/read modes with ValueError to prevent silent overwrite."""
    with pytest.raises(ValueError, match="Unsupported atomic_write mode"):
        with atomic_write(tmp_path / "out.txt", mode=cast(Any, bad_mode)):
            pass  # pragma: no cover


@pytest.mark.regression
@pytest.mark.integration
def test_atomic_write_wraps_open_os_error_as_atomic_write_error(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Verify OSError when opening the staging file raises AtomicWriteError."""
    monkeypatch.setattr("builtins.open", MagicMock(side_effect=OSError("Disk full")))
    with pytest.raises(AtomicWriteError, match="Failed to open temporary staging file"):
        with atomic_write(tmp_path / "out.txt"):
            pass  # pragma: no cover


@pytest.mark.regression
@pytest.mark.integration
def test_atomic_write_rolls_back_and_swallows_cleanup_errors(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Verify unhandled exceptions inside atomic_write close/unlink staging files safely."""
    target = tmp_path / "rollback.txt"

    # Standard rollback cleans up temp file and leaves destination untouched.
    with pytest.raises(RuntimeError, match="boom"):
        with atomic_write(target) as stream:
            stream.write("partial")
            raise RuntimeError("boom")
    assert not target.exists()
    assert list(tmp_path.glob(".*.tmp")) == []

    # Cleanup errors on close() and unlink() do not mask the original exception.
    monkeypatch.setattr(Path, "unlink", MagicMock(side_effect=OSError("unlink locked")))
    with pytest.raises(RuntimeError, match="primary"):
        with atomic_write(target) as stream:
            real_close = stream.close

            def _fail_first_then_close() -> None:
                real_close()
                raise OSError("close failed")

            monkeypatch.setattr(stream, "close", _fail_first_then_close)
            raise RuntimeError("primary")


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: IntrospectableMixin help discovery and Windows retry default constant.
# ==============================================================================


@pytest.mark.integrity
@pytest.mark.unit
def test_atomic_writer_defaults_and_introspectable_contract(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Verify AtomicWriter exposes Windows-tuned retry defaults and IntrospectableMixin help."""
    assert AtomicWriter.DEFAULT_RETRIES == 5
    AtomicWriter.help()
    assert "AtomicWriter" in capsys.readouterr().out
