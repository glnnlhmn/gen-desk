"""Path: tests/test_gen_desk/test_model/test_source/test_manuscripts/test_manuscripts_narrative.py

Atomized unit, regression, property-based, and invariant tests for NarrativeManuscriptRecord.

Operational Role:
    Exercises NarrativeManuscriptRecord creation, URN:MS, URN:NARRATIVE, and
    URN:SRC resolution, category and record_type bounds, guarded evolve()
    coercion, Hypothesis JSON round-trip invariants, runtime frozen
    immutability, and defensive validation errors.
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
from gen_desk.model.atom.id import IndividualID, LocationID, MediaID, RepositoryID, SourceID
from gen_desk.model.atom.urn import ArchivalURN, SourceURN
from gen_desk.model.base.association import AssociatedIndividual
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.source.manuscripts import NarrativeManuscriptRecord

__version__ = "1.0.1+build.1"

_ST_TRIMMED_TEXT = st.text(
    alphabet=st.characters(blacklist_categories=("Cc", "Cs")),
    min_size=1,
    max_size=40,
).filter(lambda s: s == s.strip() and len(s) > 0)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: End-to-end NarrativeManuscriptRecord creation and round-trip check.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_narrative_manuscript_record_smoke_create_and_roundtrip(
    golden_audit: AuditStamp,
    sample_source_tombstone: Tombstone[SourceID],
    sample_source_associated_person: AssociatedIndividual,
) -> None:
    """Verify NarrativeManuscriptRecord full metadata and serialization."""
    written_dt = EventDate.create("1863-07-08")

    rec = NarrativeManuscriptRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn="URN:MS:1863:US_NH_HIST:ABBOTT_LETTERS_B2_F4",
        description="Civil War letter from George W. Abbott near Gettysburg to Mary E. Abbott.",
        repository_id="REP-000001",
        title_or_subject="  Letter from Camp near Gettysburg, PA  ",
        record_category="manuscript",
        record_type="personal_letter",
        author_or_sender_raw="George W. Abbott",
        author_or_sender_id="IND-000001",
        recipient_raw="Mary E. Abbott",
        recipient_id="IND-000002",
        collection_name="Abbott Family Papers, 1840-1910",
        box_folder_or_page="Box 2, Folder 4",
        origin_place_raw="Gettysburg, PA",
        origin_place_id="LOC-000050",
        destination_place_raw="Concord, NH",
        destination_place_id="LOC-000001",
        date_written_or_published=written_dt,
        transcript_excerpt="Dear Wife, I take this opportunity after the late battle...",
        audit=golden_audit,
        media_ids=[SAMPLE_MEDIA_UUID_1],
        associated_people=[sample_source_associated_person],
        tombstone=sample_source_tombstone,
    )

    assert rec.title_or_subject == "Letter from Camp near Gettysburg, PA"
    assert rec.author_or_sender_id == IndividualID("IND-000001")
    assert rec.recipient_id == IndividualID("IND-000002")
    assert rec.origin_place_id == LocationID("LOC-000050")
    assert rec.destination_place_id == LocationID("LOC-000001")
    assert (
        str(rec)
        == "NarrativeManuscriptRecord [PERSONAL_LETTER] Letter from Camp near Gettysburg, PA"
    )

    payload = rec.to_dict()
    assert payload["collection_name"] == "Abbott Family Papers, 1840-1910"
    assert NarrativeManuscriptRecord.from_dict(payload) == rec
    assert NarrativeManuscriptRecord.from_json(rec.to_json()) == rec


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Minimal serialization, URN variants, evolve(), and Hypothesis properties.
# ==============================================================================


@pytest.mark.unit
def test_narrative_manuscript_minimal_roundtrip_evolve_and_urn_variants(
    golden_audit: AuditStamp,
    canonical_source_urn: SourceURN,
) -> None:
    """Verify minimal NarrativeManuscriptRecord round-trip, URN variants, and evolve()."""
    minimal = NarrativeManuscriptRecord.create(
        source_id=SourceID(SAMPLE_SOURCE_UUID_1),
        source_urn=canonical_source_urn,
        description="Reminiscences of Early Concord by Samuel H. Abbott.",
        repository_id=RepositoryID("REP-000001"),
        title_or_subject="Reminiscences of Early Concord",
        record_category=SourceRecordCategory.NARRATIVE,
        record_type=SourceRecordType.MEMOIR,
        audit=golden_audit,
        media_ids=[MediaID(SAMPLE_MEDIA_UUID_1)],
    )
    min_dict = minimal.to_dict()
    for opt_key in (
        "author_or_sender_raw",
        "author_or_sender_id",
        "recipient_raw",
        "recipient_id",
        "collection_name",
        "box_folder_or_page",
        "origin_place_raw",
        "origin_place_id",
        "destination_place_raw",
        "destination_place_id",
        "date_written_or_published",
        "transcript_excerpt",
    ):
        assert opt_key not in min_dict
    assert NarrativeManuscriptRecord.from_dict(min_dict) == minimal

    evolved = minimal.evolve(
        source_urn="URN:NARRATIVE:1896:US_NH_CONCORD:ABBOTT_MEMOIR",
        date_written_or_published="1896-03-15",
        box_folder_or_page="Box 2, Folder 5",
    )
    assert evolved is not minimal
    assert evolved.source_urn == ArchivalURN("URN:NARRATIVE:1896:US_NH_CONCORD:ABBOTT_MEMOIR")
    assert evolved.date_written_or_published == EventDate.create("1896-03-15")
    assert evolved.box_folder_or_page == "Box 2, Folder 5"

    # Direct ArchivalURN instance, direct constructor trim, and pre-typed from_dict values.
    ms_urn = ArchivalURN("URN:MS:1863:US_NH_HIST:ABBOTT_LETTERS_B2_F4")
    direct_urn_rec = NarrativeManuscriptRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=ms_urn,
        description="Direct ArchivalURN instance check.",
        repository_id="REP-000001",
        title_or_subject="Letter from Camp near Gettysburg, PA",
        audit=golden_audit,
    )
    assert direct_urn_rec.source_urn == ms_urn

    direct = NarrativeManuscriptRecord(
        source_id=SourceID(SAMPLE_SOURCE_UUID_1),
        source_urn=canonical_source_urn,
        description="Direct trim test",
        repository_id=RepositoryID("REP-000001"),
        audit=golden_audit,
        title_or_subject="  Trimmed Title  ",
    )
    assert direct.title_or_subject == "Trimmed Title"

    written_dt = EventDate.create("1871-01-01")
    direct_payload: dict[str, Any] = {
        **direct.to_dict(),
        "audit": golden_audit,
        "date_written_or_published": written_dt,
    }
    restored_direct = NarrativeManuscriptRecord.from_dict(direct_payload)
    assert restored_direct.date_written_or_published == written_dt


@pytest.mark.unit
@given(title_or_subject=_ST_TRIMMED_TEXT)
def test_narrative_manuscript_hypothesis_roundtrip_and_whitespace_idempotence(
    title_or_subject: str,
) -> None:
    """Verify Hypothesis-generated title_or_subject normalizes and round-trips via JSON."""
    rec = NarrativeManuscriptRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn="URN:NARRATIVE:1871:US_NH_CONCORD:DIARY_VOL_1",
        description="Property-based manuscript record.",
        repository_id="REP-000001",
        title_or_subject=f"  {title_or_subject}  ",
    )
    assert rec.title_or_subject == title_or_subject
    assert NarrativeManuscriptRecord.from_json(rec.to_json()) == rec


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Parametrized URN, category, record_type, title, date, and dict errors.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("overrides", "match_pattern"),
    [
        ({"source_urn": "URN:NARRATIVE:bad"}, "Invalid Manuscript/Narrative URN syntax"),
        ({"record_category": SourceRecordCategory.CENSUS}, "requires record_category in"),
        ({"record_type": SourceRecordType.BIRTH_CERTIFICATE}, "requires record_type in"),
        ({"title_or_subject": "   "}, "title_or_subject"),
        ({"date_written_or_published": 1863}, "Invalid 'date_written_or_published' payload"),
    ],
    ids=[
        "invalid-narrative-urn",
        "invalid-category",
        "invalid-record-type",
        "blank-title",
        "int-written-date",
    ],
)
def test_narrative_manuscript_create_validation_errors(
    canonical_source_urn: SourceURN,
    overrides: dict[str, Any],
    match_pattern: str,
) -> None:
    """Verify NarrativeManuscriptRecord.create enforces URN, category, type, title, and date."""
    base_args: dict[str, Any] = {
        "source_id": SAMPLE_SOURCE_UUID_1,
        "source_urn": canonical_source_urn,
        "description": "Validation check",
        "repository_id": "REP-000001",
        "title_or_subject": "Reminiscences of Early Concord",
    }
    base_args.update(overrides)
    with pytest.raises(ModelFormatError, match=match_pattern):
        NarrativeManuscriptRecord.create(**base_args)


@pytest.mark.unit
@pytest.mark.regression
def test_narrative_manuscript_from_dict_error_branches(
    golden_audit: AuditStamp,
    canonical_source_urn: SourceURN,
) -> None:
    """Verify NarrativeManuscriptRecord.from_dict rejects non-dicts, missing keys, and bad audits."""
    minimal = NarrativeManuscriptRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=canonical_source_urn,
        description="Baseline valid payload",
        repository_id="REP-000001",
        title_or_subject="Reminiscences of Early Concord",
        audit=golden_audit,
    )
    base_dict = minimal.to_dict()

    with pytest.raises(ModelFormatError, match="must be a dictionary"):
        NarrativeManuscriptRecord.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="requires source_id"):
        NarrativeManuscriptRecord.from_dict({"source_id": SAMPLE_SOURCE_UUID_1})

    with pytest.raises(ModelFormatError, match="audit must be an AuditStamp or dictionary"):
        NarrativeManuscriptRecord.from_dict({**base_dict, "audit": 123})


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Runtime frozen immutability checks on NarrativeManuscriptRecord.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
def test_narrative_manuscript_runtime_immutability(
    golden_audit: AuditStamp,
    canonical_source_urn: SourceURN,
) -> None:
    """Verify NarrativeManuscriptRecord rejects runtime attribute mutation on frozen instances."""
    rec = NarrativeManuscriptRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=canonical_source_urn,
        description="Immutability check",
        repository_id="REP-000001",
        title_or_subject="Reminiscences of Early Concord",
        audit=golden_audit,
    )
    assert_model_frozen_attr(rec, "title_or_subject", "Mutated Title")
    assert_model_frozen_attr(rec, "source_id", SourceID(SAMPLE_SOURCE_UUID_1))
