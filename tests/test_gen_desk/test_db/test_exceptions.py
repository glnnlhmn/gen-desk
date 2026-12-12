"""Path: tests/test_gen_desk/test_db/test_exceptions.py

Behavioral contract and verification test suite for database exception hierarchy.

Operational Role:
    Validates default messages, error code taxonomies, structured detail
    dictionaries, exit codes, inheritance relationships, __all__ export surface,
    and JSON-compatible serialization contracts.
"""

from __future__ import annotations

import pytest

import gen_desk.db.exceptions as db_exc_mod
from gen_desk.core.errors import GenealogyDeskError
from gen_desk.db.exceptions import (
    ConnectionTimeoutError,
    ConstraintViolationError,
    DatabaseConnectionError,
    DatabaseError,
    DatabaseOperationalError,
    DirtyStateError,
    EntityMappingError,
    RecordNotFoundError,
    SchemaMigrationError,
    TransactionError,
)

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Public __all__ manifest and root GenealogyDeskError inheritance.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
@pytest.mark.integrity
def test_database_exceptions_dunder_all_and_root_inheritance() -> None:
    """Verify gda.db.exceptions.__all__ is sorted and DatabaseError extends GenealogyDeskError."""
    expected = [
        "ConnectionTimeoutError",
        "ConstraintViolationError",
        "DatabaseConnectionError",
        "DatabaseError",
        "DatabaseOperationalError",
        "DirtyStateError",
        "EntityMappingError",
        "RecordNotFoundError",
        "SchemaMigrationError",
        "TransactionError",
    ]
    assert db_exc_mod.__all__ == expected
    assert db_exc_mod.__all__ == sorted(db_exc_mod.__all__)

    err = DatabaseError()
    assert isinstance(err, GenealogyDeskError)
    assert isinstance(err, Exception)


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Subclass hierarchy, default codes/messages, and to_dict() contracts.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.parametrize(
    ("exception_cls", "parent_cls"),
    [
        (DatabaseConnectionError, DatabaseError),
        (ConnectionTimeoutError, DatabaseConnectionError),
        (TransactionError, DatabaseError),
        (ConstraintViolationError, DatabaseError),
        (RecordNotFoundError, DatabaseError),
        (SchemaMigrationError, DatabaseError),
        (DatabaseOperationalError, DatabaseError),
        (EntityMappingError, DatabaseError),
        (DirtyStateError, DatabaseError),
    ],
)
def test_database_exceptions_subclass_relationships(
    exception_cls: type[DatabaseError], parent_cls: type[DatabaseError]
) -> None:
    """Verify each database exception subclasses its designated architectural parent."""
    err = exception_cls()
    assert isinstance(err, parent_cls)
    assert isinstance(err, DatabaseError)
    assert isinstance(err, GenealogyDeskError)


@pytest.mark.unit
@pytest.mark.parametrize(
    ("exception_cls", "expected_code", "expected_message_fragment"),
    [
        (DatabaseError, "ERR_DATABASE", "unexpected database error"),
        (DatabaseConnectionError, "ERR_DB_CONNECTION", "Failed to establish"),
        (ConnectionTimeoutError, "ERR_DB_TIMEOUT", "timed out under lock"),
        (TransactionError, "ERR_DB_TRANSACTION", "transaction failed"),
        (ConstraintViolationError, "ERR_DB_CONSTRAINT", "constraint violation"),
        (RecordNotFoundError, "ERR_DB_RECORD_NOT_FOUND", "record was not found"),
        (SchemaMigrationError, "ERR_DB_MIGRATION", "migration failed"),
        (DatabaseOperationalError, "ERR_DB_OPERATIONAL", "driver operational error"),
        (EntityMappingError, "ERR_DB_ENTITY_MAPPING", "map database row"),
        (DirtyStateError, "ERR_DB_DIRTY_STATE", "dirty state conflict"),
    ],
)
def test_database_exceptions_default_instantiation(
    exception_cls: type[DatabaseError],
    expected_code: str,
    expected_message_fragment: str,
) -> None:
    """Verify zero-arg constructors supply canonical error codes and informative messages."""
    err = exception_cls()
    assert err.error_code == expected_code
    assert expected_message_fragment in err.message
    assert str(err) == err.message
    assert err.details == {}
    assert err.exit_code == 1
    assert err.timestamp.endswith("Z")


@pytest.mark.unit
@pytest.mark.parametrize(
    "exception_cls",
    [
        DatabaseError,
        DatabaseConnectionError,
        ConnectionTimeoutError,
        TransactionError,
        ConstraintViolationError,
        RecordNotFoundError,
        SchemaMigrationError,
        DatabaseOperationalError,
        EntityMappingError,
        DirtyStateError,
    ],
)
def test_database_exceptions_to_dict_contract(
    exception_cls: type[DatabaseError],
) -> None:
    """Verify to_dict() returns a structured dictionary suitable for JSON logging."""
    err = exception_cls(details={"attempt": 1})
    payload = err.to_dict()

    assert isinstance(payload, dict)
    assert set(payload.keys()) == {
        "error_code",
        "message",
        "details",
        "timestamp",
        "exit_code",
    }
    assert payload["error_code"] == err.error_code
    assert payload["message"] == err.message
    assert payload["details"] == {"attempt": 1}
    assert payload["timestamp"] == err.timestamp
    assert payload["exit_code"] == 1


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Custom diagnostic payload and contextual metadata binding.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_database_error_custom_parameters_and_contextual_details() -> None:
    """Verify callers can pass custom diagnostic messages, error codes, details, and exit_code."""
    err = DatabaseError(
        message="Corrupted header on database partition",
        error_code="ERR_DB_CORRUPTED_PARTITION",
        details={"partition": "main", "sector": 4096},
        exit_code=2,
    )
    assert err.message == "Corrupted header on database partition"
    assert err.error_code == "ERR_DB_CORRUPTED_PARTITION"
    assert err.details == {"partition": "main", "sector": 4096}
    assert err.exit_code == 2
    assert str(err) == err.message

    c_err = ConstraintViolationError(
        message="Duplicate canonical_urn encountered.",
        details={"table": "locations", "column": "canonical_urn", "value": "urn:gda:loc:us"},
    )
    assert c_err.error_code == "ERR_DB_CONSTRAINT"
    assert c_err.details["table"] == "locations"
