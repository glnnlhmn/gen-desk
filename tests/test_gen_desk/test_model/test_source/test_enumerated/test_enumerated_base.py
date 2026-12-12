"""Path: tests/test_gen_desk/test_model/test_source/test_enumerated/test_enumerated_base.py

Atomized behavioral test suite for EnumeratedRollRecord domain entity.

Operational Role:
    Verifies base enumerated roll instantiation, jurisdiction and enumerator
    string hygiene, guarded evolve() coercion, bool-as-int year rejection,
    validate_schedule_year_bounds(), coercion/serialization helpers, Hypothesis
    round-trip properties, runtime frozen immutability, and deserialization
    error branches.
"""

from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st
from tests.test_gen_desk.conftest import INVALID_BOOL_VALUES
from tests.test_gen_desk.test_model.conftest import assert_model_frozen_attr

from gen_desk.core.enums.fiscal import CitizenshipStatus
from gen_desk.core.enums.sources import SourceRecordCategory
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import LocationID, RepositoryID, SourceID, TranscriptID
from gen_desk.model.atom.urn import ArchivalURN, CensusUrn, SourceURN
from gen_desk.model.atom.year import HistoricalYear
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.source.enumerated.base import (
    EnumeratedRollRecord,
    coerce_field_value,
    serialize_primitive_value,
    validate_schedule_year_bounds,
)

__version__ = "1.0.1+build.1"

_ST_TRIMMED_TEXT = st.text(
    alphabet=st.characters(blacklist_categories=("Cc", "Cs")),
    min_size=1,
    max_size=40,
).filter(lambda s: s == s.strip() and len(s) > 0)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: End-to-end EnumeratedRollRecord instantiation and round-trip smoke check.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_enumerated_roll_smoke_valid_initialization_and_roundtrip(
    valid_source_id: SourceID,
    valid_census_urn: CensusUrn,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify instantiation, string hygiene, and dict/JSON serialization round-trips."""
    loc_id = LocationID("LOC-000042")
    trn_id = TranscriptID("e1a646d3-9c61-4a70-8b14-c48c8b417c8f")
    tomb = Tombstone[SourceID](
        is_deprecated=True,
        deprecated_at=IsoTimestamp("2026-02-01T00:00:00Z"),
        superseded_by=SourceID("d9a646d3-9c61-4a70-8b14-c48c8b417c8e"),
    )

    rec = EnumeratedRollRecord(
        source_id=valid_source_id,
        source_urn=valid_census_urn,
        record_category=SourceRecordCategory.CENSUS,
        description="1880 Merrimack County Census Roll",
        repository_id=valid_repo_id,
        audit=valid_audit,
        tombstone=tomb,
        enumeration_year=HistoricalYear(1880),
        jurisdiction_raw="  Concord, Merrimack County, New Hampshire  ",
        jurisdiction_id=loc_id,
        enumerator_or_assessor_raw="  John A. White  ",
        transcript_id=trn_id,
    )
    assert rec.jurisdiction_raw == "Concord, Merrimack County, New Hampshire"
    assert rec.jurisdiction_id == loc_id
    assert rec.enumerator_or_assessor_raw == "John A. White"
    assert rec.transcript_id == trn_id
    assert "1880" in str(rec)
    assert "EnumeratedRollRecord(" in repr(rec)

    restored = EnumeratedRollRecord.from_dict(rec.to_dict())
    assert restored == rec
    assert EnumeratedRollRecord.from_json(rec.to_json()) == rec


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Coercion helpers, direct payloads, evolve(), and Hypothesis properties.
# ==============================================================================


@pytest.mark.unit
def test_enumerated_roll_evolve_and_direct_deserialization(
    valid_source_id: SourceID,
    valid_census_urn: CensusUrn,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify guarded evolve() coercion and pre-typed/generic URN from_dict branches."""
    rec = EnumeratedRollRecord(
        source_id=valid_source_id,
        source_urn=valid_census_urn,
        record_category=SourceRecordCategory.CENSUS,
        description="1880 Merrimack County Census Roll",
        repository_id=valid_repo_id,
        audit=valid_audit,
        enumeration_year=HistoricalYear(1880),
        jurisdiction_raw="Concord, NH",
    )

    evolved = rec.evolve(
        enumeration_year=1890,
        jurisdiction_id="LOC-000099",
        enumerator_or_assessor_raw="  Henry A. Kimball  ",
    )
    assert evolved is not rec
    assert evolved.enumeration_year == HistoricalYear(1890)
    assert evolved.jurisdiction_id == LocationID("LOC-000099")
    assert evolved.enumerator_or_assessor_raw == "Henry A. Kimball"

    # Direct already-coerced object pass-through in from_dict.
    direct = EnumeratedRollRecord.from_dict(
        {
            "source_id": valid_source_id,
            "source_urn": SourceURN("URN:SRC:1880:NH_MERRIMACK:ROLL_01"),
            "record_category": SourceRecordCategory.CENSUS,
            "description": "Direct objects",
            "repository_id": valid_repo_id,
            "audit": valid_audit,
            "enumeration_year": HistoricalYear(1880),
            "jurisdiction_raw": "Concord, NH",
            "enumerator_or_assessor_raw": "John A. White",
        }
    )
    assert direct.enumeration_year == HistoricalYear(1880)

    # Generic ArchivalURN deserialization branch.
    generic_urn_rec = EnumeratedRollRecord.from_dict(
        {
            "source_id": str(valid_source_id),
            "source_urn": "URN:CUSTOM:1880:NH:DOC1",
            "record_category": "CENSUS",
            "description": "Generic URN",
            "repository_id": str(valid_repo_id),
            "audit": {
                "created_at": "2026-01-01T00:00:00Z",
                "updated_at": "2026-01-01T00:00:00Z",
            },
            "enumeration_year": 1880,
            "jurisdiction_raw": "Concord, NH",
        }
    )
    assert isinstance(generic_urn_rec.source_urn, ArchivalURN)


@pytest.mark.unit
def test_enumerated_roll_serialization_and_coercion_helpers() -> None:
    """Verify serialize_primitive_value, coerce_field_value, and validate_schedule_year_bounds."""

    class _CustomScalar:
        def __str__(self) -> str:
            return "custom-scalar"

    assert serialize_primitive_value(None) is None
    assert serialize_primitive_value(_CustomScalar()) == "custom-scalar"
    assert serialize_primitive_value(set()) == "set()"
    assert serialize_primitive_value([1, CitizenshipStatus.NATIVE_BORN]) == [1, "NATIVE_BORN"]
    assert coerce_field_value("SourceID", None) is None

    loc = LocationID("LOC-000042")
    assert coerce_field_value("LocationID", loc) is loc
    assert coerce_field_value("LocationID", "LOC-000042") == loc
    assert coerce_field_value("RepositoryID", "REP-000001") == RepositoryID("REP-000001")
    assert coerce_field_value("ArchivalURN", "URN:CENSUS:1880:NH:P1") == CensusUrn(
        "URN:CENSUS:1880:NH:P1"
    )
    assert coerce_field_value("ArchivalURN", "URN:SRC:1880:NH:P1") == SourceURN(
        "URN:SRC:1880:NH:P1"
    )
    assert coerce_field_value("ArchivalURN", "URN:OTHER:1880:NH:P1") == ArchivalURN(
        "URN:OTHER:1880:NH:P1"
    )
    assert coerce_field_value("UnknownType", "raw-value") == "raw-value"
    validate_schedule_year_bounds("SampleSchedule", 1850, frozenset({1850, 1860, 1870}))


@pytest.mark.unit
@given(
    year=st.integers(min_value=1700, max_value=1950),
    jurisdiction=_ST_TRIMMED_TEXT,
)
def test_enumerated_roll_hypothesis_roundtrip_and_whitespace_idempotence(
    year: int,
    jurisdiction: str,
) -> None:
    """Verify Hypothesis-generated EnumeratedRollRecord instances round-trip losslessly via JSON."""
    now = IsoTimestamp("2026-01-01T00:00:00Z")
    rec = EnumeratedRollRecord(
        source_id=SourceID("11111111-1111-4111-8111-111111111111"),
        source_urn=CensusUrn("URN:CENSUS:1880:NH_MERRIMACK:ED178_S12A"),
        record_category=SourceRecordCategory.CENSUS,
        description="Property-based roll check",
        repository_id=RepositoryID("REP-000001"),
        audit=AuditStamp(created_at=now, updated_at=now),
        enumeration_year=HistoricalYear(year),
        jurisdiction_raw=f"  {jurisdiction}  ",
    )
    assert rec.jurisdiction_raw == jurisdiction
    assert EnumeratedRollRecord.from_json(rec.to_json()) == rec


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Parametrized bool-as-int year rejection, year bounds, blank text, serde.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize("bad_bool", INVALID_BOOL_VALUES, ids=["true", "false"])
def test_coerce_field_value_rejects_bool_as_historical_year(bad_bool: bool) -> None:
    """Verify coerce_field_value rejects boolean values for HistoricalYear."""
    with pytest.raises(ModelFormatError, match="Invalid HistoricalYear payload"):
        coerce_field_value("HistoricalYear", bad_bool)


@pytest.mark.unit
@pytest.mark.regression
def test_validate_schedule_year_bounds_rejects_out_of_set_year() -> None:
    """Verify validate_schedule_year_bounds raises ModelFormatError for disallowed years."""
    with pytest.raises(ModelFormatError, match="SampleSchedule enumeration_year must be in"):
        validate_schedule_year_bounds("SampleSchedule", 1900, frozenset({1850, 1860, 1870}))


@pytest.mark.unit
@pytest.mark.regression
def test_enumerated_roll_validation_and_deserialization_errors(
    valid_source_id: SourceID,
    valid_census_urn: CensusUrn,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify ModelFormatError raised on blank strings and malformed dict/JSON payloads."""
    with pytest.raises(ModelFormatError, match="jurisdiction_raw.*cannot be empty"):
        EnumeratedRollRecord(
            source_id=valid_source_id,
            source_urn=valid_census_urn,
            record_category=SourceRecordCategory.CENSUS,
            description="Blank jurisdiction",
            repository_id=valid_repo_id,
            audit=valid_audit,
            enumeration_year=HistoricalYear(1880),
            jurisdiction_raw="   ",
        )

    with pytest.raises(ModelFormatError, match="enumerator_or_assessor_raw.*cannot be empty"):
        EnumeratedRollRecord(
            source_id=valid_source_id,
            source_urn=valid_census_urn,
            record_category=SourceRecordCategory.CENSUS,
            description="Blank enumerator",
            repository_id=valid_repo_id,
            audit=valid_audit,
            enumeration_year=HistoricalYear(1880),
            jurisdiction_raw="Concord, NH",
            enumerator_or_assessor_raw="   ",
        )

    with pytest.raises(ModelFormatError, match="payload must be a dictionary"):
        EnumeratedRollRecord.from_dict("not-a-dict")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="requires source_id"):
        EnumeratedRollRecord.from_dict({})

    with pytest.raises(ModelFormatError, match="audit must be an AuditStamp or dictionary"):
        EnumeratedRollRecord.from_dict(
            {
                "source_id": str(valid_source_id),
                "source_urn": str(valid_census_urn),
                "record_category": "CENSUS",
                "description": "Bad audit",
                "repository_id": str(valid_repo_id),
                "audit": "invalid-audit",
            }
        )

    with pytest.raises(ModelFormatError, match="Failed to parse EnumeratedRollRecord JSON"):
        EnumeratedRollRecord.from_json("{bad-json")


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Runtime frozen immutability checks on EnumeratedRollRecord.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
def test_enumerated_roll_runtime_immutability(
    valid_source_id: SourceID,
    valid_census_urn: CensusUrn,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify EnumeratedRollRecord rejects runtime attribute mutation on frozen instances."""
    rec = EnumeratedRollRecord(
        source_id=valid_source_id,
        source_urn=valid_census_urn,
        record_category=SourceRecordCategory.CENSUS,
        description="Immutability check",
        repository_id=valid_repo_id,
        audit=valid_audit,
        enumeration_year=HistoricalYear(1880),
        jurisdiction_raw="Concord, NH",
    )
    assert_model_frozen_attr(rec, "jurisdiction_raw", "Mutated Town")
    assert_model_frozen_attr(rec, "source_id", valid_source_id)
