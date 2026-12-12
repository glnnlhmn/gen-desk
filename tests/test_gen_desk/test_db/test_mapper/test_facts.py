"""Path: tests/test_gen_desk/test_db/test_mapper/test_facts.py

Unit, property, and regression verification suite for FactRowMapper.

Operational Role:
    1:1 verification suite for src/gda/db/mapper/facts.py. Validates lossless
    round-trip mapping for Fact entities (with IndividualID or FamilyID
    subjects, EventDate or TimePeriod or None dates, participants, citations,
    Hypothesis property round-trips, and corrupt JSON guards).
"""

from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

import gen_desk.db.mapper.facts as facts_mod
from gen_desk.core.enums.core import AssociatedRole, FactType
from gen_desk.db.exceptions import EntityMappingError
from gen_desk.db.mapper.facts import FactRowMapper
from gen_desk.model.atom.id import FactID
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate, TimePeriod
from gen_desk.model.base.source import SourceReference
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.entity.fact import Fact, FactParticipant

__version__ = "1.0.1+build.1"

_ST_TITLE = (
    st.from_regex(r"[A-Za-z][A-Za-z0-9 '\-]{0,24}", fullmatch=True)
    .map(lambda s: " ".join(s.split()))
    .filter(bool)
)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Public __all__ manifest smoke check.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
@pytest.mark.integrity
def test_facts_mapper_dunder_all() -> None:
    """Verify gda.db.mapper.facts.__all__ is sorted."""
    assert facts_mod.__all__ == ["FactRowMapper"]


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: EventDate, TimePeriod, and undated Fact round-trip variants.
# ==============================================================================


@pytest.mark.integration
def test_fact_row_mapper_round_trip_variants(valid_audit: AuditStamp) -> None:
    """Verify FactRowMapper round-trips EventDate, TimePeriod, and undated Fact entities."""
    cite = SourceReference.create("Town Marriage Records, Vol 1, p. 42")
    part = FactParticipant.create("IND-000002", AssociatedRole.SPOUSE)

    fact = Fact.create(
        fact_id="FID-000001",
        canonical_urn="urn:gda:fact:smith_marriage_1865",
        fact_type=FactType.MARRIAGE,
        title="Marriage Ceremony",
        primary_subject_id="IND-000001",
        date="1865-06-15",
        location_id="LOC-000001",
        site_id="SID-000001",
        value="Ceremony solemnized by Rev. Smith",
        participants=[part],
        citations=[cite],
        audit=valid_audit,
        tombstone=Tombstone(
            is_deprecated=True,
            deprecated_at=valid_audit.updated_at,
            superseded_by=FactID("FID-000002"),
        ),
    )

    mapper = FactRowMapper()
    row_data = mapper.to_row(fact)
    assert row_data["fact_year"] == 1865
    assert row_data["fact_date_sort"] == "1865-06-15"
    assert mapper.from_row(row_data) == fact

    period = TimePeriod(
        start_date=EventDate.create("1880-06-01"),
        end_date=EventDate.create("1880-06-30"),
    )
    fact_period = Fact.create(
        fact_id="FID-000002",
        canonical_urn="urn:gda:fact:census_1880",
        fact_type=FactType.CENSUS,
        title="1880 Federal Census",
        primary_subject_id="FAM-000001",
        date=period,
        site_id="SID-000002",
        audit=valid_audit,
    )
    row_period = mapper.to_row(fact_period)
    assert row_period["fact_year"] == 1880
    assert row_period["fact_date_sort"] == "1880-06-01"
    assert mapper.from_row(row_period) == fact_period

    fact_undated = Fact.create(
        fact_id="FID-000003",
        canonical_urn="urn:gda:fact:undated_1",
        fact_type=FactType.OCCUPATION,
        title="Blacksmith",
        primary_subject_id="IND-000001",
        date=None,
        audit=valid_audit,
    )
    row_undated = mapper.to_row(fact_undated)
    row_undated["participants_json"] = None
    row_undated["citations_json"] = None
    assert row_undated["fact_date_sort"] is None
    assert mapper.from_row(row_undated) == fact_undated


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Hypothesis lossless round-trip property test (GAP-02).
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
@given(
    title=_ST_TITLE,
    fact_type=st.sampled_from(list(FactType)),
)
@settings(max_examples=25)
def test_fact_row_mapper_hypothesis_round_trip(
    title: str,
    fact_type: FactType,
) -> None:
    """Verify FactRowMapper lossless to_row -> from_row round-trip."""
    fact = Fact.create(
        fact_id="FID-000001",
        canonical_urn="urn:gda:fact:prop_test",
        fact_type=fact_type,
        title=title,
        primary_subject_id="IND-000001",
    )
    mapper = FactRowMapper()
    assert mapper.from_row(mapper.to_row(fact)) == fact


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Corrupt rows and malformed JSON columns wrapped in EntityMappingError (GAP-03).
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    "corrupt_column",
    ["date_json", "participants_json", "citations_json", "notes_json"],
)
def test_fact_row_mapper_corrupt_rows_and_json_raise_error(
    valid_audit: AuditStamp,
    corrupt_column: str,
) -> None:
    """Verify FactRowMapper wraps corrupt rows and JSON columns in EntityMappingError."""
    with pytest.raises(EntityMappingError, match="Failed to map row to Fact"):
        FactRowMapper().from_row({"id": None})

    fact = Fact.create(
        fact_id="FID-000001",
        canonical_urn="urn:gda:fact:test",
        fact_type=FactType.BIRTH,
        title="Birth",
        primary_subject_id="IND-000001",
        audit=valid_audit,
    )
    bad_row = FactRowMapper().to_row(fact)
    bad_row[corrupt_column] = "{broken-json"
    with pytest.raises(EntityMappingError, match="Failed to map row to Fact"):
        FactRowMapper().from_row(bad_row)
