"""Path: tests/test_gen_desk/test_model/test_source/test_publications/test_publications_periodical_core.py

Atomized core behavior, property-based, and invariant tests for periodicals.

Operational Role:
    Exercises PublicationEntry and PeriodicalArticleRecord creation, category
    and record_type normalization, PUB_CODE_REGEX enforcement, guarded evolve()
    coercion, flatten_entries() tabular projection, Hypothesis JSON round-trip
    invariants, and runtime frozen immutability.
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
from tests.test_gen_desk.test_model.test_source.conftest import SAMPLE_PARENT_SOURCE_UUID

from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.enums.vital import EducationLevel
from gen_desk.model.atom.id import MediaID, OrganizationID, RepositoryID, SourceID
from gen_desk.model.atom.urn import SourceURN
from gen_desk.model.base.association import AssociatedIndividual
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.source.publications import PeriodicalArticleRecord, PublicationEntry

__version__ = "1.0.1+build.1"

_ST_TRIMMED_TEXT = st.text(
    alphabet=st.characters(blacklist_categories=("Cc", "Cs")),
    min_size=1,
    max_size=40,
).filter(lambda s: s == s.strip() and len(s) > 0)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: End-to-end PublicationEntry + PeriodicalArticleRecord round-trip check.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_periodical_article_record_smoke_create_and_roundtrip(
    golden_audit: AuditStamp,
    sample_source_tombstone: Tombstone[SourceID],
    sample_source_associated_person: AssociatedIndividual,
) -> None:
    """Verify PublicationEntry and PeriodicalArticleRecord full serialization and flattening."""
    pub_date = EventDate.create("1918")
    e1 = PublicationEntry.create(
        line_number=1,
        subject_name_verbatim="  Samuel H. Abbott  ",
        individual_id="IND-000001",
        role_or_class_raw="Senior Class President",
        page_or_plate="p. 24, top left",
        remarks_raw="Classical Course; Debating Society",
    )
    e2 = PublicationEntry.create(line_number=2, subject_name_verbatim="Ruth E. Colby")

    rec = PeriodicalArticleRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn="URN:SRC:1918:US_NH_CONCORD:CHS_YEARBOOK_1918_P24",
        description="Concord High School 1918 Yearbook Senior Portraits Page 24.",
        repository_id="REP-000001",
        publication_title_raw="  The Concordian (1918)  ",
        date_published=pub_date,
        publication_kind="  yearbook  ",
        record_category="education",
        record_type="yearbook_page",
        parent_source_id=SAMPLE_PARENT_SOURCE_UUID,
        pub_code="  chs_concordian  ",
        institution_or_publisher_raw="Concord High School",
        institution_org_id="ORG-000020",
        author_or_editor_raw="Class of 1918 Editorial Board",
        article_or_chapter_title="Senior Class Biographies",
        volume_issue="Vol. XII",
        page_or_plate="p. 24",
        education_level="hs",
        entries=[e1, e2],
        audit=golden_audit,
        media_ids=[SAMPLE_MEDIA_UUID_1],
        associated_people=[sample_source_associated_person],
        tombstone=sample_source_tombstone,
    )

    assert rec.publication_title_raw == "The Concordian (1918)"
    assert rec.publication_kind == "YEARBOOK"
    assert rec.pub_code == "CHS_CONCORDIAN"
    assert rec.parent_source_id == SourceID(SAMPLE_PARENT_SOURCE_UUID)
    assert rec.institution_org_id == OrganizationID("ORG-000020")
    assert rec.education_level is EducationLevel.HS
    assert rec.entry_count == 2
    assert str(rec) == "PeriodicalArticleRecord [The Concordian (1918)] (1918)"

    flat = rec.flatten_entries()
    assert len(flat) == 2
    assert flat[0]["subject_name_verbatim"] == "Samuel H. Abbott"
    assert flat[0]["publication_title_raw"] == "The Concordian (1918)"
    assert flat[1]["subject_name_verbatim"] == "Ruth E. Colby"

    payload = rec.to_dict()
    assert payload["education_level"] == "HS"
    assert len(payload["entries"]) == 2
    assert PeriodicalArticleRecord.from_dict(payload) == rec
    assert PeriodicalArticleRecord.from_json(rec.to_json()) == rec


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Entry serialization, minimal round-trip, evolve(), and Hypothesis.
# ==============================================================================


@pytest.mark.unit
def test_publication_entry_minimal_serialization() -> None:
    """Verify PublicationEntry omits None optional fields and round-trips via dict/JSON."""
    entry = PublicationEntry.create(line_number=2, subject_name_verbatim="  Ruth E. Colby  ")
    assert entry.subject_name_verbatim == "Ruth E. Colby"
    assert str(entry) == "Line 2: Ruth E. Colby"

    entry_dict = entry.to_dict()
    for opt_key in ("individual_id", "role_or_class_raw", "page_or_plate", "remarks_raw"):
        assert opt_key not in entry_dict
    assert PublicationEntry.from_dict(entry_dict) == entry
    assert PublicationEntry.from_json(entry.to_json()) == entry


@pytest.mark.unit
def test_periodical_minimal_roundtrip_evolve_and_direct_objects(
    golden_audit: AuditStamp,
    canonical_source_urn: SourceURN,
) -> None:
    """Verify minimal PeriodicalArticleRecord round-trip, evolve(), and pre-typed payloads."""
    minimal = PeriodicalArticleRecord.create(
        source_id=SourceID(SAMPLE_SOURCE_UUID_1),
        source_urn=canonical_source_urn,
        description="History of Merrimack and Belknap Counties biographical sketch.",
        repository_id=RepositoryID("REP-000001"),
        publication_title_raw="History of Merrimack and Belknap Counties, New Hampshire",
        date_published="1885",
        record_category=SourceRecordCategory.NARRATIVE,
        record_type=SourceRecordType.MEMOIR,
        audit=golden_audit,
        media_ids=[MediaID(SAMPLE_MEDIA_UUID_1)],
    )
    assert minimal.entry_count == 0
    assert minimal.flatten_entries() == ()

    min_dict = minimal.to_dict()
    for opt_key in (
        "parent_source_id",
        "pub_code",
        "institution_or_publisher_raw",
        "institution_org_id",
        "author_or_editor_raw",
        "article_or_chapter_title",
        "volume_issue",
        "page_or_plate",
        "education_level",
    ):
        assert opt_key not in min_dict
    assert PeriodicalArticleRecord.from_dict(min_dict) == minimal

    evolved = minimal.evolve(
        education_level="grad",
        volume_issue="Vol. XIII",
    )
    assert evolved is not minimal
    assert evolved.education_level is EducationLevel.GRAD
    assert evolved.volume_issue == "Vol. XIII"

    # Direct constructor normalizes whitespace/case and accepts pre-typed from_dict objects.
    direct = PeriodicalArticleRecord(
        source_id=SourceID(SAMPLE_SOURCE_UUID_1),
        source_urn=canonical_source_urn,
        description="Direct init test",
        repository_id=RepositoryID("REP-000001"),
        audit=golden_audit,
        publication_title_raw="  Trimmed Title  ",
        date_published=EventDate.create("1885"),
        publication_kind="  county_history  ",
        pub_code="  merr_hist  ",
    )
    assert direct.publication_title_raw == "Trimmed Title"
    assert direct.publication_kind == "COUNTY_HISTORY"
    assert direct.pub_code == "MERR_HIST"

    entry = PublicationEntry.create(line_number=1, subject_name_verbatim="Samuel H. Abbott")
    direct_payload: dict[str, Any] = {
        **direct.to_dict(),
        "audit": golden_audit,
        "date_published": direct.date_published,
        "entries": [entry],
    }
    restored_direct = PeriodicalArticleRecord.from_dict(direct_payload)
    assert restored_direct.entries == (entry,)


@pytest.mark.unit
@given(
    line_number=st.integers(min_value=1, max_value=500),
    subject_name=_ST_TRIMMED_TEXT,
    role_or_class=st.one_of(st.none(), _ST_TRIMMED_TEXT),
)
def test_publication_entry_hypothesis_roundtrip_and_whitespace_idempotence(
    line_number: int,
    subject_name: str,
    role_or_class: str | None,
) -> None:
    """Verify Hypothesis-generated PublicationEntry instances round-trip losslessly via JSON."""
    entry = PublicationEntry.create(
        line_number=line_number,
        subject_name_verbatim=f"  {subject_name}  ",
        role_or_class_raw=role_or_class,
    )
    assert entry.subject_name_verbatim == subject_name
    assert PublicationEntry.from_json(entry.to_json()) == entry


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Runtime frozen immutability checks across periodical models.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
def test_periodical_runtime_immutability(
    golden_audit: AuditStamp,
    canonical_source_urn: SourceURN,
) -> None:
    """Verify PublicationEntry and PeriodicalArticleRecord reject runtime attribute mutation."""
    entry = PublicationEntry.create(line_number=1, subject_name_verbatim="Samuel H. Abbott")
    assert_model_frozen_attr(entry, "subject_name_verbatim", "Mutated Name")

    rec = PeriodicalArticleRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=canonical_source_urn,
        description="Immutability check",
        repository_id="REP-000001",
        publication_title_raw="The Concordian",
        date_published="1918",
        entries=[entry],
        audit=golden_audit,
    )
    assert_model_frozen_attr(rec, "publication_title_raw", "Mutated Title")
    assert_model_frozen_attr(rec, "source_id", SourceID(SAMPLE_SOURCE_UUID_1))
