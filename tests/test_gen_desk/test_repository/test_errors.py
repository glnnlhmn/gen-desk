"""Path: tests/test_gen_desk/test_repository/test_errors.py

Unit and integrity tests for GDA repository domain exceptions.

Operational Role:
    1:1 verification suite for src/gda/repository/errors.py. Validates
    RepositoryError inheritance from GenealogyDeskError, dual RecordNotFoundError
    inheritance with gda.db.exceptions.RecordNotFoundError, and structured
    metadata population across all repository exception classes.
"""

from __future__ import annotations

import pytest

import gen_desk.repository.errors as err_mod
from gen_desk.core.errors import GenealogyDeskError
from gen_desk.db.exceptions import RecordNotFoundError as DbRecordNotFoundError
from gen_desk.repository.errors import (
    DuplicateRecordError,
    QueryValidationError,
    RecordNotFoundError,
    RepositoryError,
)

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Public __all__ manifest and core exception hierarchy smoke checks.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
@pytest.mark.integrity
def test_repository_errors_dunder_all_and_hierarchy() -> None:
    """Verify gda.repository.errors.__all__ and exception inheritance hierarchy."""
    assert err_mod.__all__ == sorted(err_mod.__all__)

    base_err = RepositoryError("Base repo failure", details={"op": "select"})
    assert isinstance(base_err, GenealogyDeskError)
    assert base_err.message == "Base repo failure"
    assert base_err.details == {"op": "select"}

    q_err = QueryValidationError("Unsafe column", details={"col": "bad;drop"})
    assert isinstance(q_err, RepositoryError)
    assert q_err.details == {"col": "bad;drop"}

    not_found = RecordNotFoundError("vital_births", "bir_001")
    assert isinstance(not_found, RepositoryError)
    assert isinstance(not_found, DbRecordNotFoundError)


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Structured metadata population for RecordNotFoundError and DuplicateRecordError.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.parametrize(
    ("table", "identifier", "field", "extra_details", "expected_field"),
    [
        ("vital_births", "bir_001", None, None, "id"),
        ("vital_births", "urn:gda:birth:001", "canonical_urn", {"attempt": 2}, "canonical_urn"),
    ],
    ids=["default-id-field", "custom-urn-field-with-details"],
)
def test_record_not_found_error_metadata(
    table: str,
    identifier: str,
    field: str | None,
    extra_details: dict[str, object] | None,
    expected_field: str,
) -> None:
    """Verify RecordNotFoundError populates table, field, and identifier metadata."""
    err = (
        RecordNotFoundError(table, identifier, field=field, details=extra_details)
        if field is not None
        else RecordNotFoundError(table, identifier, details=extra_details)
    )
    assert err.table_name == table
    assert err.field == expected_field
    assert err.identifier == identifier
    assert table in err.message
    assert f"{expected_field}='{identifier}'" in err.message
    assert err.details["table_name"] == table
    assert err.details["field"] == expected_field
    assert err.details["identifier"] == identifier
    if extra_details:
        for k, v in extra_details.items():
            assert err.details[k] == v


@pytest.mark.unit
@pytest.mark.parametrize(
    ("extra_details", "expected_constraint"),
    [
        (None, None),
        ({"constraint": "PRIMARY KEY"}, "PRIMARY KEY"),
    ],
    ids=["basic-duplicate", "duplicate-with-constraint-detail"],
)
def test_duplicate_record_error_metadata(
    extra_details: dict[str, object] | None,
    expected_constraint: str | None,
) -> None:
    """Verify DuplicateRecordError captures table_name, identifier, and extra details."""
    err = DuplicateRecordError("land_deeds", "deed_100", details=extra_details)
    assert err.table_name == "land_deeds"
    assert err.identifier == "deed_100"
    assert "land_deeds" in err.message
    assert err.details["table_name"] == "land_deeds"
    assert err.details["identifier"] == "deed_100"
    if expected_constraint is not None:
        assert err.details["constraint"] == expected_constraint


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Placeholder group for boundary parity.
# ==============================================================================


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Placeholder group for negative parity.
# ==============================================================================


# ==============================================================================
# GROUP 5: Filesystem, CLI & Integration
# Note: Placeholder group for integration parity.
# ==============================================================================


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Placeholder group for invariant parity.
# ==============================================================================
