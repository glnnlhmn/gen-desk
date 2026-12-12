"""Path: tests/test_gen_desk/test_model/test_base/test_base_source_metadata.py

Unit and regression test suite verifying gda.model.base.source.metadata.

Operational Role:
    Verifies RecordMetadata creation, optional repository_id handling,
    dict/JSON round-trip fidelity, validation errors, and frozen immutability
    with 100% statement and branch coverage.
"""

from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest

from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import RepositoryID, SourceID
from gen_desk.model.base.source.metadata import RecordMetadata

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Single smoke check verifying RecordMetadata creation and serialization.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_record_metadata_creation_and_roundtrip(golden_guid: str) -> None:
    """Verify RecordMetadata creation, optional repository_id, and serialization."""
    meta = RecordMetadata.create(
        source_id=golden_guid,
        source_urn=" URN:SRC:1880:NH_MERRIMACK:DOC_001 ",
        record_category=" CENSUS ",
        record_type=" US_FEDERAL_POPULATION ",
        repository_id="REP-000001",
    )
    assert meta.source_id == SourceID(golden_guid)
    assert meta.repository_id == RepositoryID("REP-000001")
    assert "RecordMetadata [CENSUS/US_FEDERAL_POPULATION]" in str(meta)
    assert "RecordMetadata(" in repr(meta)
    assert RecordMetadata.from_dict(meta.to_dict()) == meta
    assert RecordMetadata.from_json(meta.to_json()) == meta

    min_meta = RecordMetadata.create(
        source_id=SourceID(golden_guid),
        source_urn="URN:SRC:1880:NH_MERRIMACK:DOC_001",
        record_category="CENSUS",
        record_type="US_FEDERAL_POPULATION",
    )
    assert "repository_id" not in min_meta.to_dict()
    assert RecordMetadata.from_dict(min_meta.to_dict()) == min_meta


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Blank metadata fields and malformed dict/JSON payloads.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_record_metadata_validation_and_deserialization_errors(golden_guid: str) -> None:
    """Verify RecordMetadata rejects empty tokens and invalid dict/JSON payloads."""
    with pytest.raises(ModelFormatError, match="cannot be empty"):
        RecordMetadata.create(golden_guid, " ", "CAT", "TYPE")

    with pytest.raises(ModelFormatError, match="payload must be a dictionary"):
        RecordMetadata.from_dict(123)  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="requires source_id"):
        RecordMetadata.from_dict({"source_id": golden_guid})

    with pytest.raises(ModelFormatError, match="Failed to parse RecordMetadata JSON"):
        RecordMetadata.from_json("{bad")


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Frozen immutability and IntrospectableMixin help discovery.
# ==============================================================================


@pytest.mark.integrity
@pytest.mark.unit
def test_record_metadata_immutability_and_introspection(golden_guid: str) -> None:
    """Verify RecordMetadata is frozen and exposes .help()."""
    meta = RecordMetadata.create(golden_guid, "urn:x", "CAT", "TYPE")
    with pytest.raises((FrozenInstanceError, TypeError, AttributeError)):
        meta.record_type = "OTHER"

    assert "RecordMetadata" in (meta.help(as_str=True) or "")
