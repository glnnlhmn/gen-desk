"""Path: tests/test_gen_desk/test_model/test_source/test_cemetery/test_cemetery_marker_errors.py

Atomized boundary and validation failure tests for cemetery marker models.

Operational Role:
    Exercises empty interment guards, bool-as-int rejection, invalid enum and
    date payloads, wrong category/record_type rejection, and malformed
    dict/JSON deserialization across MarkerInterment and CemeteryMarkerRecord.
"""

from __future__ import annotations

from typing import Any

import pytest
from tests.test_gen_desk.conftest import INVALID_BOOL_VALUES
from tests.test_gen_desk.test_model.conftest import SAMPLE_SOURCE_UUID_1

from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import RepositoryID, SourceID
from gen_desk.model.atom.urn import SourceURN
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.source.cemetery import CemeteryMarkerRecord, MarkerInterment

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Empty interment sequence boundary enforcement on CemeteryMarkerRecord.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_cemetery_marker_rejects_empty_interments(
    golden_audit: AuditStamp,
    canonical_source_urn: SourceURN,
) -> None:
    """Verify CemeteryMarkerRecord requires at least one MarkerInterment."""
    with pytest.raises(ModelFormatError, match="requires at least one MarkerInterment"):
        CemeteryMarkerRecord(
            source_id=SourceID(SAMPLE_SOURCE_UUID_1),
            source_urn=canonical_source_urn,
            description="Empty interments boundary",
            repository_id=RepositoryID("REP-000001"),
            audit=golden_audit,
            cemetery_name_raw="Old North Cemetery",
            interments=(),
        )


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Parametrized validation errors for MarkerInterment and CemeteryMarkerRecord.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize("bad_bool", INVALID_BOOL_VALUES, ids=["true", "false"])
def test_marker_interment_rejects_bool_as_age(bad_bool: bool) -> None:
    """Verify MarkerInterment.create rejects boolean values passed to age_at_death."""
    with pytest.raises(ModelFormatError, match="Invalid 'age_at_death' payload"):
        MarkerInterment.create(inscribed_name="Test Subject", age_at_death=bad_bool)


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("kwargs", "match_pattern"),
    [
        ({"inscribed_name": "   "}, "inscribed_name"),
        ({"inscribed_name": "Test", "birth_date": 1867}, "Invalid 'birth_date' payload"),
    ],
    ids=["blank-inscribed-name", "int-birth-date"],
)
def test_marker_interment_create_validation_errors(
    kwargs: dict[str, Any],
    match_pattern: str,
) -> None:
    """Verify MarkerInterment.create rejects blank names and invalid date payloads."""
    with pytest.raises(ModelFormatError, match=match_pattern):
        MarkerInterment.create(**kwargs)


@pytest.mark.unit
@pytest.mark.regression
def test_marker_interment_deserialization_errors() -> None:
    """Verify MarkerInterment.from_dict and from_json reject malformed payloads."""
    with pytest.raises(ModelFormatError, match="must be a dictionary"):
        MarkerInterment.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="requires 'inscribed_name'"):
        MarkerInterment.from_dict({})

    with pytest.raises(ModelFormatError, match="Failed to parse MarkerInterment JSON"):
        MarkerInterment.from_json("{bad-json")


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("overrides", "match_pattern"),
    [
        ({"record_type": SourceRecordType.BIRTH_CERTIFICATE}, "requires record_type in"),
        ({"cemetery_name_raw": "   "}, "cemetery_name_raw"),
        ({"marker_type": "PYRAMID"}, "Invalid MarkerType value"),
    ],
    ids=["invalid-record-type", "blank-cemetery-name", "invalid-marker-type"],
)
def test_cemetery_marker_create_validation_errors(
    canonical_source_urn: SourceURN,
    overrides: dict[str, Any],
    match_pattern: str,
) -> None:
    """Verify CemeteryMarkerRecord.create enforces record_type, cemetery name, and marker_type."""
    base_args: dict[str, Any] = {
        "source_id": SAMPLE_SOURCE_UUID_1,
        "source_urn": canonical_source_urn,
        "description": "Validation check",
        "repository_id": "REP-000001",
        "cemetery_name_raw": "Old North Cemetery",
        "interments": [{"inscribed_name": "Hannah Kimball"}],
    }
    base_args.update(overrides)
    with pytest.raises(ModelFormatError, match=match_pattern):
        CemeteryMarkerRecord.create(**base_args)


@pytest.mark.unit
@pytest.mark.regression
def test_cemetery_marker_direct_category_and_from_dict_errors(
    golden_audit: AuditStamp,
    canonical_source_urn: SourceURN,
) -> None:
    """Verify CemeteryMarkerRecord rejects wrong category and malformed dict payloads."""
    with pytest.raises(ModelFormatError, match="requires record_category CEMETERY"):
        CemeteryMarkerRecord(
            source_id=SourceID(SAMPLE_SOURCE_UUID_1),
            source_urn=canonical_source_urn,
            record_category=SourceRecordCategory.VITAL,
            description="Wrong category",
            repository_id=RepositoryID("REP-000001"),
            audit=golden_audit,
            cemetery_name_raw="Old North Cemetery",
            interments=(MarkerInterment.create(inscribed_name="Hannah Kimball"),),
        )

    minimal = CemeteryMarkerRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=canonical_source_urn,
        description="Baseline valid payload",
        repository_id="REP-000001",
        cemetery_name_raw="Old North Cemetery",
        interments=[{"inscribed_name": "Hannah Kimball"}],
        audit=golden_audit,
    )
    base_dict = minimal.to_dict()

    with pytest.raises(ModelFormatError, match="must be a dictionary"):
        CemeteryMarkerRecord.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="requires source_id"):
        CemeteryMarkerRecord.from_dict({"source_id": SAMPLE_SOURCE_UUID_1})

    with pytest.raises(ModelFormatError, match="requires record_category CEMETERY"):
        CemeteryMarkerRecord.from_dict({**base_dict, "record_category": "LEGAL"})

    with pytest.raises(ModelFormatError, match="'interments' must be a list or tuple"):
        CemeteryMarkerRecord.from_dict({**base_dict, "interments": "not-a-list"})

    with pytest.raises(ModelFormatError, match="audit must be an AuditStamp or dictionary"):
        CemeteryMarkerRecord.from_dict({**base_dict, "audit": "bad"})
