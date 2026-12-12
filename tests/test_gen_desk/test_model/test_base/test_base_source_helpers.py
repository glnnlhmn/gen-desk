"""Path: tests/test_gen_desk/test_model/test_base/test_base_source_helpers.py

Unit and regression test suite for gda.model.base._coerce and gda.model.base.source._helpers.

Operational Role:
    Verifies typed AtomID/UUIDv4Str coercion, optional enum coercion, EventDate
    and Age coercion/serialization (including strict bool-as-int rejection),
    MediaID deduplication, and build_source_kwargs envelope assembly with 100%
    statement and branch coverage.
"""

from __future__ import annotations

from typing import Any

import pytest
from tests.test_gen_desk.conftest import INVALID_BOOL_VALUES

from gen_desk.core.enums.core import AssociatedRole
from gen_desk.core.enums.sources import SourceRecordCategory
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import IndividualID, MediaID, RepositoryID, SourceID
from gen_desk.model.atom.urn import SourceURN
from gen_desk.model.base._coerce import (
    coerce_id,
    coerce_optional_enum,
    coerce_optional_id,
)
from gen_desk.model.base.age import Age
from gen_desk.model.base.association import AssociatedIndividual
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.base.source._helpers import (
    build_source_kwargs,
    coerce_age,
    coerce_event_date,
    coerce_optional_age,
    coerce_optional_event_date,
    deduplicate_media_ids,
    serialize_age,
)
from gen_desk.model.base.tombstone import Tombstone

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Representative valid coercion and SourceRecord envelope assembly checks.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_build_source_kwargs_normalizes_full_envelope(
    golden_guid: str,
    golden_audit: AuditStamp,
    sample_source_urn: SourceURN,
) -> None:
    """Verify build_source_kwargs normalizes IDs, URNs, enums, media, people, and tombstones."""
    mid = MediaID("f0000000-0000-4000-8000-000000000001")
    person = AssociatedIndividual.create(individual_id="IND-000001", role=AssociatedRole.WITNESS)
    tomb = Tombstone[SourceID](
        is_deprecated=True,
        deprecated_at=golden_audit.updated_at,
        superseded_by=SourceID("b2c3d4e5-f6a7-4b8c-9d0e-1f2a3b4c5d6e"),
    )

    kwargs = build_source_kwargs(
        source_id=f" {golden_guid} ",
        source_urn=sample_source_urn.value,
        record_category="vital",
        description="  Birth Register Entry  ",
        repository_id=" REP-000001 ",
        audit=golden_audit,
        media_ids=[mid, mid.value],
        associated_people=[person, person.to_dict()],
        tombstone=tomb,
    )
    assert kwargs["source_id"] == SourceID(golden_guid)
    assert kwargs["source_urn"] == sample_source_urn
    assert kwargs["record_category"] is SourceRecordCategory.VITAL
    assert kwargs["description"] == "Birth Register Entry"
    assert kwargs["repository_id"] == RepositoryID("REP-000001")
    assert kwargs["media_ids"] == [mid]
    assert len(kwargs["associated_people"]) == 2
    assert kwargs["tombstone"] is tomb


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Typed ID/enum coercers, EventDate/Age helpers, and MediaID dedup.
# ==============================================================================


@pytest.mark.unit
def test_coerce_id_and_optional_helpers(golden_guid: str) -> None:
    """Verify coerce_id, coerce_optional_id, and coerce_optional_enum preserve concrete types."""
    ind = IndividualID("IND-000001")
    sid = SourceID(golden_guid)

    assert coerce_id(ind, IndividualID) is ind
    assert coerce_id(" IND-000001 ", IndividualID) == ind
    assert coerce_id(sid, SourceID) is sid
    assert coerce_id(f" {golden_guid} ", SourceID) == sid

    assert coerce_optional_id(None, IndividualID) is None
    assert coerce_optional_id("IND-000001", IndividualID) == ind

    assert coerce_optional_enum(SourceRecordCategory, None, "record_category") is None
    assert (
        coerce_optional_enum(SourceRecordCategory, "census", "record_category")
        is SourceRecordCategory.CENSUS
    )


@pytest.mark.unit
def test_event_date_age_and_media_helpers() -> None:
    """Verify EventDate, Age, serialize_age, and deduplicate_media_ids happy paths."""
    ev = EventDate.create("1880-05-14")
    assert coerce_event_date(ev, "dob") is ev
    assert coerce_event_date("1880-05-14", "dob") == ev
    assert coerce_event_date(ev.to_dict(), "dob") == ev
    assert coerce_optional_event_date(None, "dob") is None
    assert coerce_optional_event_date("1880-05-14", "dob") == ev

    full_age = Age(raw_text="42y 3m 5d", years=42, months=3, days=5)
    assert coerce_age(full_age, "age") is full_age
    assert coerce_age({"raw_text": "42y 3m 5d", "years": 42, "months": 3, "days": 5}, "age") == (
        full_age
    )
    assert coerce_age(42, "age") == Age(years=42)
    assert coerce_age("about 42", "age") == Age(raw_text="about 42")
    assert coerce_optional_age(None, "age") is None
    assert coerce_optional_age(42, "age") == Age(years=42)

    assert serialize_age(full_age) == {
        "raw_text": "42y 3m 5d",
        "years": 42,
        "months": 3,
        "days": 5,
    }
    assert serialize_age(Age(years=10)) == {"years": 10}
    assert serialize_age(Age(raw_text="infant")) == {"raw_text": "infant"}

    m1 = MediaID("aaaa1111-1111-4111-8111-111111111111")
    m2 = MediaID("bbbb2222-2222-4222-8222-222222222222")
    assert deduplicate_media_ids(None) == []
    assert deduplicate_media_ids([m1, m1.value, m2, m2]) == [m1, m2]


@pytest.mark.unit
def test_build_source_kwargs_defaults_and_dict_tombstone(
    golden_guid: str,
    golden_audit: AuditStamp,
    sample_source_urn: SourceURN,
) -> None:
    """Verify build_source_kwargs handles None defaults and dict-serialized tombstones."""
    minimal = build_source_kwargs(
        source_id=golden_guid,
        source_urn=sample_source_urn,
        record_category=SourceRecordCategory.CENSUS,
        description="Minimal Source",
        repository_id="REP-000001",
    )
    assert isinstance(minimal["audit"], AuditStamp)
    assert minimal["media_ids"] == []
    assert minimal["associated_people"] == []
    assert minimal["tombstone"] is None

    with_dict_tomb = build_source_kwargs(
        source_id=golden_guid,
        source_urn=sample_source_urn,
        record_category=SourceRecordCategory.CENSUS,
        description="Dict Tombstone Source",
        repository_id="REP-000001",
        tombstone={
            "is_deprecated": True,
            "deprecated_at": golden_audit.updated_at.value,
            "superseded_by": None,
        },
    )
    assert isinstance(with_dict_tomb["tombstone"], Tombstone)
    assert with_dict_tomb["tombstone"].is_deprecated is True


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Bool-as-int rejection, invalid payloads, and blank description guards.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize("bad_bool", INVALID_BOOL_VALUES, ids=["true", "false"])
def test_coerce_age_rejects_booleans_as_integers(bad_bool: bool) -> None:
    """Verify coerce_age rejects bool inputs rather than coercing True/False to 1/0."""
    with pytest.raises(ModelFormatError, match="Invalid 'age_at_death' payload"):
        coerce_age(bad_bool, "age_at_death")


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize("bad_date", [12345, [1880], True], ids=["int", "list", "bool"])
def test_coerce_event_date_rejects_invalid_types(bad_date: Any) -> None:
    """Verify coerce_event_date rejects non-EventDate/dict/str inputs with ModelFormatError."""
    with pytest.raises(ModelFormatError, match="Invalid 'event_date' payload"):
        coerce_event_date(bad_date, "event_date")


@pytest.mark.unit
@pytest.mark.regression
def test_build_source_kwargs_rejects_blank_description(
    golden_guid: str,
    sample_source_urn: SourceURN,
) -> None:
    """Verify build_source_kwargs raises ModelFormatError on whitespace-only description."""
    with pytest.raises(ModelFormatError, match="description cannot be empty"):
        build_source_kwargs(
            source_id=golden_guid,
            source_urn=sample_source_urn,
            record_category=SourceRecordCategory.CENSUS,
            description="   ",
            repository_id="REP-000001",
        )
