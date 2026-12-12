"""Path: tests/test_gen_desk/test_model/test_source/test_manuscripts/test_manuscripts_bible_core.py

Atomized core behavior, property-based, and invariant tests for family Bibles.

Operational Role:
    Exercises BibleRegisterEntry and FamilyBibleRecord creation, URN:MS,
    URN:BIBLE, and URN:SRC resolution, FactType event normalization, guarded
    evolve() coercion, flatten_entries() tabular projection, dict/JSON round-trip
    serialization (including Hypothesis property tests), and runtime frozen
    immutability.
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

from gen_desk.core.enums.core import FactType
from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.model.atom.id import IndividualID, MediaID, RepositoryID, SourceID
from gen_desk.model.atom.urn import ArchivalURN, SourceURN
from gen_desk.model.base.association import AssociatedIndividual
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.source.manuscripts import BibleRegisterEntry, FamilyBibleRecord

__version__ = "1.0.1+build.1"

_ST_TRIMMED_TEXT = st.text(
    alphabet=st.characters(blacklist_categories=("Cc", "Cs")),
    min_size=1,
    max_size=40,
).filter(lambda s: s == s.strip() and len(s) > 0)

_ALLOWED_ENTRY_FACT_TYPES: tuple[FactType, ...] = (
    FactType.BIRTH,
    FactType.BAPTISM,
    FactType.MARRIAGE,
    FactType.DEATH,
    FactType.BURIAL,
    FactType.OTHER,
)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: End-to-end BibleRegisterEntry + FamilyBibleRecord round-trip check.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_family_bible_record_smoke_create_and_roundtrip(
    golden_audit: AuditStamp,
    sample_source_tombstone: Tombstone[SourceID],
    sample_source_associated_person: AssociatedIndividual,
) -> None:
    """Verify BibleRegisterEntry and FamilyBibleRecord full metadata and serialization."""
    b_dt = EventDate.create("1844-05-12")
    e1 = BibleRegisterEntry.create(
        line_number=1,
        subject_name_raw="  George W. Abbott  ",
        event_type="birth",
        subject_id="IND-000001",
        secondary_name_raw="Samuel H. Abbott & Hannah Kimball",
        secondary_id="IND-000002",
        event_date=b_dt,
        place_raw="Concord, NH",
        place_id="LOC-000001",
        transcription_raw="George Washington Abbott born May 12th 1844",
    )
    e2 = BibleRegisterEntry.create(
        line_number=2,
        subject_name_raw="George W. Abbott & Mary E. Rolfe",
        event_type=FactType.MARRIAGE,
    )

    assert e1.subject_name_raw == "George W. Abbott"
    assert e1.event_type is FactType.BIRTH
    assert e2.event_type is FactType.MARRIAGE
    assert str(e1) == "Line 1 [BIRTH]: George W. Abbott"
    assert BibleRegisterEntry.from_json(e1.to_json()) == e1

    rec = FamilyBibleRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn="URN:BIBLE:1842:US_NH_MERRIMACK:ABBOTT_FAMILY_BIBLE",
        description="Abbott Family Bible Vital Register pages.",
        repository_id="REP-000001",
        family_surname="  Abbott  ",
        record_category="manuscript",
        record_type="bible_record",
        edition_imprint="Philadelphia: Jesper Harding, 1842",
        publication_year=1842,
        original_owner_raw="Samuel H. Abbott",
        original_owner_id="IND-000002",
        custodian_or_provenance="New Hampshire Historical Society Manuscript Vault",
        entries=[e1, e2],
        audit=golden_audit,
        media_ids=[SAMPLE_MEDIA_UUID_1],
        associated_people=[sample_source_associated_person],
        tombstone=sample_source_tombstone,
    )

    assert rec.family_surname == "Abbott"
    assert rec.publication_year == 1842
    assert rec.original_owner_id == IndividualID("IND-000002")
    assert rec.entry_count == 2
    assert str(rec) == "FamilyBibleRecord [Abbott] (2 entries)"

    flat = rec.flatten_entries()
    assert len(flat) == 2
    assert flat[0]["subject_name_raw"] == "George W. Abbott"
    assert flat[0]["family_surname"] == "Abbott"

    payload = rec.to_dict()
    assert payload["publication_year"] == 1842
    assert len(payload["entries"]) == 2
    assert FamilyBibleRecord.from_dict(payload) == rec
    assert FamilyBibleRecord.from_json(rec.to_json()) == rec


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Minimal serialization, URN variants, evolve(), and Hypothesis properties.
# ==============================================================================


@pytest.mark.unit
def test_bible_register_entry_minimal_serialization() -> None:
    """Verify BibleRegisterEntry omits None optional fields and round-trips via dict/JSON."""
    entry = BibleRegisterEntry.create(
        line_number=2,
        subject_name_raw="  Hannah Kimball  ",
        event_type=FactType.DEATH,
    )
    assert entry.subject_name_raw == "Hannah Kimball"
    e_dict = entry.to_dict()
    for opt_key in (
        "subject_id",
        "secondary_name_raw",
        "secondary_id",
        "event_date",
        "place_raw",
        "place_id",
        "transcription_raw",
    ):
        assert opt_key not in e_dict
    assert BibleRegisterEntry.from_dict(e_dict) == entry


@pytest.mark.unit
def test_family_bible_minimal_roundtrip_evolve_and_urn_variants(
    golden_audit: AuditStamp,
    canonical_source_urn: SourceURN,
) -> None:
    """Verify minimal FamilyBibleRecord round-trip, URN variants, evolve(), and pre-typed inputs."""
    minimal = FamilyBibleRecord.create(
        source_id=SourceID(SAMPLE_SOURCE_UUID_1),
        source_urn=canonical_source_urn,
        description="Kimball Family Bible Register.",
        repository_id=RepositoryID("REP-000001"),
        family_surname="Kimball",
        record_category=SourceRecordCategory.VITAL,
        record_type=SourceRecordType.BIBLE_RECORD,
        audit=golden_audit,
        media_ids=[MediaID(SAMPLE_MEDIA_UUID_1)],
    )
    assert minimal.entry_count == 0
    assert minimal.flatten_entries() == ()

    min_dict = minimal.to_dict()
    for opt_key in (
        "edition_imprint",
        "publication_year",
        "original_owner_raw",
        "original_owner_id",
        "custodian_or_provenance",
    ):
        assert opt_key not in min_dict
    assert FamilyBibleRecord.from_dict(min_dict) == minimal

    # Guarded evolve() coerces domain IDs/URNs and preserves uncoerced strings.
    evolved = minimal.evolve(
        source_urn="URN:MS:1855:US_NH_MERRIMACK:KIMBALL_BIBLE_MS",
        original_owner_id="IND-000009",
        edition_imprint="New York: American Bible Society, 1845",
    )
    assert evolved is not minimal
    assert evolved.source_urn == ArchivalURN("URN:MS:1855:US_NH_MERRIMACK:KIMBALL_BIBLE_MS")
    assert evolved.original_owner_id == IndividualID("IND-000009")
    assert evolved.edition_imprint == "New York: American Bible Society, 1845"

    # Direct ArchivalURN instance, direct constructor trim, and pre-typed from_dict values.
    bible_urn = ArchivalURN("URN:BIBLE:1842:US_NH_MERRIMACK:ABBOTT_FAMILY_BIBLE")
    direct_urn_rec = FamilyBibleRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=bible_urn,
        description="Direct ArchivalURN instance check.",
        repository_id="REP-000001",
        family_surname="Abbott",
        audit=golden_audit,
    )
    assert direct_urn_rec.source_urn == bible_urn

    direct_e = BibleRegisterEntry(line_number=1, subject_name_raw="  Hannah Kimball  ")
    assert direct_e.subject_name_raw == "Hannah Kimball"

    direct_rec = FamilyBibleRecord(
        source_id=SourceID(SAMPLE_SOURCE_UUID_1),
        source_urn=canonical_source_urn,
        description="Direct trim test",
        repository_id=RepositoryID("REP-000001"),
        audit=golden_audit,
        family_surname="  Trimmed Surname  ",
    )
    assert direct_rec.family_surname == "Trimmed Surname"

    direct_payload: dict[str, Any] = {
        **direct_rec.to_dict(),
        "audit": golden_audit,
        "entries": [direct_e],
    }
    restored_direct = FamilyBibleRecord.from_dict(direct_payload)
    assert restored_direct.entries == (direct_e,)


@pytest.mark.unit
@given(
    line_number=st.integers(min_value=1, max_value=200),
    subject_name=_ST_TRIMMED_TEXT,
    event_type=st.sampled_from(_ALLOWED_ENTRY_FACT_TYPES),
)
def test_bible_register_entry_hypothesis_roundtrip_and_whitespace_idempotence(
    line_number: int,
    subject_name: str,
    event_type: FactType,
) -> None:
    """Verify Hypothesis-generated BibleRegisterEntry instances round-trip losslessly via JSON."""
    entry = BibleRegisterEntry.create(
        line_number=line_number,
        subject_name_raw=f"  {subject_name}  ",
        event_type=event_type,
    )
    assert entry.subject_name_raw == subject_name
    assert entry.event_type is event_type
    assert BibleRegisterEntry.from_json(entry.to_json()) == entry


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Runtime frozen immutability checks across family Bible models.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
def test_family_bible_runtime_immutability(
    golden_audit: AuditStamp,
    canonical_source_urn: SourceURN,
) -> None:
    """Verify BibleRegisterEntry and FamilyBibleRecord reject runtime attribute mutation."""
    entry = BibleRegisterEntry.create(line_number=1, subject_name_raw="Hannah Kimball")
    assert_model_frozen_attr(entry, "subject_name_raw", "Mutated Name")

    rec = FamilyBibleRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=canonical_source_urn,
        description="Immutability check",
        repository_id="REP-000001",
        family_surname="Abbott",
        entries=[entry],
        audit=golden_audit,
    )
    assert_model_frozen_attr(rec, "family_surname", "Mutated Surname")
    assert_model_frozen_attr(rec, "source_id", SourceID(SAMPLE_SOURCE_UUID_1))
