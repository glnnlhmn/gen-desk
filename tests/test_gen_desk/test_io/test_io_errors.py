"""Path: tests/test_gen_desk/test_io/test_io_errors.py

Unit and integrity test suite for the gda.io exception hierarchy.

Operational Role:
    Verifies class inheritance contracts, canonical ClassVar default error codes,
    exit code 4 alignment, details isolation, and integration with
    gda.core.errors.GenealogyDeskError.
"""

from __future__ import annotations

import pytest

from gen_desk.core.errors import GenealogyDeskError
from gen_desk.io.errors import (
    AtomicWriteError,
    BackupError,
    DirectoryCreationError,
    FileLockError,
    FileReadError,
    GDAIOError,
    SerializationError,
)

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Inheritance hierarchy, default error codes, exit code 4, and details.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.parametrize(
    ("exc_cls", "parent_cls", "expected_code"),
    [
        (GDAIOError, GenealogyDeskError, "ERR_IO"),
        (AtomicWriteError, GDAIOError, "ERR_IO_ATOMIC_WRITE"),
        (FileLockError, AtomicWriteError, "ERR_IO_FILE_LOCK"),
        (BackupError, GDAIOError, "ERR_IO_BACKUP"),
        (FileReadError, GDAIOError, "ERR_IO_READ"),
        (SerializationError, GDAIOError, "ERR_IO_SERIALIZATION"),
        (DirectoryCreationError, GDAIOError, "ERR_IO_DIR_CREATE"),
    ],
)
def test_io_error_hierarchy_sets_canonical_codes_and_exit_code(
    exc_cls: type[GDAIOError],
    parent_cls: type[GenealogyDeskError],
    expected_code: str,
) -> None:
    """Verify every gda.io exception inherits cleanly and sets its default code and exit code 4."""
    err = exc_cls("I/O failure", details={"path": "data/test.json"})

    assert isinstance(err, parent_cls)
    assert isinstance(err, GenealogyDeskError)
    assert str(err) == "I/O failure"
    assert err.error_code == expected_code
    assert err.exit_code == 4
    assert err.details == {"path": "data/test.json"}


@pytest.mark.unit
def test_io_error_supports_custom_error_code_and_exit_code_override() -> None:
    """Verify gda.io exceptions honor explicit error_code and exit_code keyword overrides."""
    err = FileReadError(
        "Custom read error",
        error_code="ERR_IO_CUSTOM",
        exit_code=9,
        details={"target": "archive.db"},
    )
    assert err.error_code == "ERR_IO_CUSTOM"
    assert err.exit_code == 9
    assert err.details == {"target": "archive.db"}
