"""Path: tests/test_gen_desk/test_model/test_source/test_other/test_other_miscellaneous.py

Atomized unit, regression, property-based, and invariant tests for OtherMiscellaneousRecord.

Operational Role:
    Exercises OtherMiscellaneousRecord creation, URN:OTHER and URN:SRC
    resolution, category and record_type bounds, defensive custom_fields copying,
    guarded evolve() coercion, Hypothesis JSON round-trip invariants, runtime
    frozen immutability, and defensive deserialization boundaries.
"""

from __future__ import annotations

from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st
from tests.test_gen_desk.test_model.conftest import (
    SAMPLE_MEDIA_UUID_1,
    SAMPLE_SOURCE_UUID_1,
    assert_model_frozen_attr,
)

from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import LocationID, MediaID, RepositoryID, SourceID
from gen_desk.model.atom.urn import ArchivalURN
from gen_desk.model.base.association import AssociatedIndividual
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.source.other import OtherMiscellaneousRecord

__version__ = "1.0.1+build.1"

_URN_OTHER = "URN:OTHER:1884:US_NH_CONCORD:MASONIC_DUES_RECEIPT_19"
_URN_SRC = "URN:SRC:1891:US_NH_CONCORD:TIN_TYPE_PORTRAIT_04"

_ST_TRIMMED_TEXT = st.text(
    alphabet=st.characters(blacklist_categories=("Cc", "Cs")),
    min_size=1,
    max_size=40,
).filter(lambda s: s == s.strip() and len(s) > 0)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: End-to-end OtherMiscellaneousRecord creation, custom_fields isolation, JSON.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_other_miscellaneous_record_smoke_roundtrip(
    golden_audit: AuditStamp,
    sample_source_tombstone: Tombstone[SourceID],
    sample_source_associated_person: AssociatedIndividual,
) -> None:
    """Verify OtherMiscellaneousRecord full metadata, custom_fields isolation, and serialization."""
    item_dt = EventDate.create("1884-11-10")
    raw_custom = {"dues_paid": "$2.50", "lodge_number": "No. 11"}

    rec = OtherMiscellaneousRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=_URN_OTHER,
        description="Blazing Star Lodge No. 11 Annual Dues Receipt for George W. Abbott.",
        repository_id="REP-000001",
        item_date=item_dt,
        record_category="fraternal",
        record_type="receipt",
        organization_or_entity_name="Blazing Star Lodge No. 11, F. & A. M.",
        organization_location_id="LOC-000001",
        custom_fields=raw_custom,
        item_note="Printed receipt signed by Lodge Secretary.",
        audit=golden_audit,
        media_ids=[SAMPLE_MEDIA_UUID_1],
        associated_people=[sample_source_associated_person],
        tombstone=sample_source_tombstone,
    )

    # Mutating caller dict does not mutate record state.
    raw_custom["dues_paid"] = "$999.00"
    assert rec.custom_fields["dues_paid"] == "$2.50"
    assert rec.organization_location_id == LocationID("LOC-000001")
    assert (
        str(rec)
        == "OtherMiscellaneousRecord [RECEIPT] Blazing Star Lodge No. 11 Annual Dues Receipt for George W. Abbott."
    )

    payload = rec.to_dict()
    assert payload["custom_fields"]["lodge_number"] == "No. 11"
    assert OtherMiscellaneousRecord.from_dict(payload) == rec
    assert OtherMiscellaneousRecord.from_json(rec.to_json()) == rec


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Minimal round-trip, guarded evolve(), pre-typed payloads, and Hypothesis.
# ==============================================================================


@pytest.mark.unit
def test_other_miscellaneous_minimal_evolve_and_direct_objects(
    golden_audit: AuditStamp,
) -> None:
    """Verify minimal round-trip, guarded evolve() coercion, and direct object pass-through."""
    minimal = OtherMiscellaneousRecord.create(
        source_id=SourceID(SAMPLE_SOURCE_UUID_1),
        source_urn=_URN_SRC,
        description="Tintype studio portrait of Mary E. Abbott.",
        repository_id=RepositoryID("REP-000001"),
        item_date="1891-06-01",
        record_category=SourceRecordCategory.EPHEMERA,
        record_type=SourceRecordType.PHOTO,
        audit=golden_audit,
        media_ids=[MediaID(SAMPLE_MEDIA_UUID_1)],
    )
    assert minimal.to_dict()["custom_fields"] == {}
    assert OtherMiscellaneousRecord.from_dict(minimal.to_dict()) == minimal

    evolved = minimal.evolve(
        organization_location_id="LOC-000005",
        custom_fields={"studio": "Kimball Studio"},
        item_note="Glass plate negative",
    )
    assert evolved is not minimal
    assert evolved.organization_location_id == LocationID("LOC-000005")
    assert evolved.custom_fields == {"studio": "Kimball Studio"}
    assert evolved.item_note == "Glass plate negative"

    direct_urn_rec = OtherMiscellaneousRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=ArchivalURN(_URN_OTHER),
        description="Direct ArchivalURN instance check.",
        repository_id="REP-000001",
        item_date=EventDate.create("1884-11-10"),
        audit=golden_audit,
    )
    direct_payload: dict[str, Any] = {
        **direct_urn_rec.to_dict(),
        "audit": golden_audit,
        "item_date": direct_urn_rec.item_date,
    }
    assert OtherMiscellaneousRecord.from_dict(direct_payload) == direct_urn_rec


@pytest.mark.unit
@given(note=_ST_TRIMMED_TEXT)
def test_other_miscellaneous_hypothesis_roundtrip(note: str) -> None:
    """Verify Hypothesis-generated item notes round-trip losslessly via JSON."""
    rec = OtherMiscellaneousRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=_URN_SRC,
        description="Property-based miscellaneous record.",
        repository_id="REP-000001",
        item_date="1891-06-01",
        item_note=note,
    )
    assert rec.item_note == note
    assert OtherMiscellaneousRecord.from_json(rec.to_json()) == rec


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Parametrized URN, category, type, date, and from_dict error branches.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("overrides", "match_pattern"),
    [
        ({"source_urn": "URN:OTHER:BAD"}, "Invalid Other URN syntax"),
        ({"record_category": SourceRecordCategory.VITAL}, "requires record_category in"),
        ({"record_type": SourceRecordType.DEATH_CERTIFICATE}, "requires record_type in"),
        ({"item_date": 18841110}, "Invalid 'item_date' payload"),
    ],
    ids=["invalid-other-urn", "invalid-category", "invalid-record-type", "int-item-date"],
)
def test_other_miscellaneous_create_validation_errors(
    overrides: dict[str, Any],
    match_pattern: str,
) -> None:
    """Verify OtherMiscellaneousRecord.create rejects invalid URNs, enums, and dates."""
    base_args: dict[str, Any] = {
        "source_id": SAMPLE_SOURCE_UUID_1,
        "source_urn": _URN_SRC,
        "description": "Validation check",
        "repository_id": "REP-000001",
        "item_date": "1891-06-01",
    }
    base_args.update(overrides)
    with pytest.raises(ModelFormatError, match=match_pattern):
        OtherMiscellaneousRecord.create(**base_args)


@pytest.mark.unit
@pytest.mark.regression
def test_other_miscellaneous_from_dict_error_branches(
    golden_audit: AuditStamp,
) -> None:
    """Verify OtherMiscellaneousRecord.from_dict rejects non-dicts, missing keys, and bad fields."""
    minimal = OtherMiscellaneousRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=_URN_SRC,
        description="Baseline payload",
        repository_id="REP-000001",
        item_date="1891-06-01",
        audit=golden_audit,
    )
    base_dict = minimal.to_dict()

    with pytest.raises(ModelFormatError, match="must be a dictionary"):
        OtherMiscellaneousRecord.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="requires source_id"):
        OtherMiscellaneousRecord.from_dict({"source_id": SAMPLE_SOURCE_UUID_1})

    with pytest.raises(ModelFormatError, match="'custom_fields' must be a dictionary"):
        OtherMiscellaneousRecord.from_dict({**base_dict, "custom_fields": ["not-a-dict"]})

    with pytest.raises(ModelFormatError, match="audit must be an AuditStamp or dictionary"):
        OtherMiscellaneousRecord.from_dict({**base_dict, "audit": "bad"})


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Runtime frozen immutability checks on OtherMiscellaneousRecord.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
def test_other_miscellaneous_runtime_immutability(
    golden_audit: AuditStamp,
) -> None:
    """Verify OtherMiscellaneousRecord rejects runtime attribute mutation on frozen instances."""
    rec = OtherMiscellaneousRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=_URN_SRC,
        description="Immutability check",
        repository_id="REP-000001",
        item_date="1891-06-01",
        audit=golden_audit,
    )
    assert_model_frozen_attr(rec, "item_note", "Mutated Note")
    assert_model_frozen_attr(rec, "source_id", SourceID(SAMPLE_SOURCE_UUID_1))
