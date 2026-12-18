"""Path: tests/test_gen_desk/test_repository/test_publications/test_repository.py

Unit, integration, and regression tests for Publications SQLite repositories.

Operational Role:
    1:1 verification suite for src/gda/repository/publications/repository.py.
    Validates CRUD and specialized analytical queries across
    PublicationRepository, NewspaperClipRepository, and
    PeriodicalArticleRepository.
"""

from __future__ import annotations

import pytest

import gen_desk.repository.publications.repository as pub_repo_mod
from gen_desk.core.enums.archival import PublicationFrequency
from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.db.session import DatabaseSessionManager
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import (
    IndividualID,
    LocationID,
    OrganizationID,
    RepositoryID,
    SourceID,
)
from gen_desk.model.atom.urn import SourceURN
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.base.name import NameThing
from gen_desk.model.source.publications import (
    NewspaperClipRecord,
    PeriodicalArticleRecord,
    Publication,
    PublicationEntry,
)
from gen_desk.repository.errors import RecordNotFoundError
from gen_desk.repository.publications.repository import (
    NewspaperClipRepository,
    PeriodicalArticleRepository,
    PublicationRepository,
)

__version__ = "1.1.1+build.2"


def _audit() -> AuditStamp:
    ts = IsoTimestamp("2026-01-01T00:00:00Z")
    return AuditStamp(created_at=ts, updated_at=ts)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Public __all__ manifest and table name wiring smoke checks.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
@pytest.mark.integrity
def test_publications_repositories_dunder_all_and_table_names(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify gda.repository.publications.repository.__all__ and table name bindings."""
    assert pub_repo_mod.__all__ == sorted(pub_repo_mod.__all__)
    assert (
        PublicationRepository(session_manager=seeded_session).table_name == "publications_catalog"
    )
    assert (
        NewspaperClipRepository(session_manager=seeded_session).table_name
        == "publications_newspaper_clips"
    )
    assert (
        PeriodicalArticleRepository(session_manager=seeded_session).table_name
        == "publications_periodical_articles"
    )


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: CRUD and domain filter queries across all 3 Publications repositories.
# ==============================================================================


@pytest.mark.integration
def test_publications_repositories_crud_and_queries(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify PublicationRepository, NewspaperClipRepository, and PeriodicalArticleRepository."""
    pub_repo = PublicationRepository(session_manager=seeded_session)
    clip_repo = NewspaperClipRepository(session_manager=seeded_session)
    art_repo = PeriodicalArticleRepository(session_manager=seeded_session)

    pub = Publication(
        source_id=SourceID("00000000-0000-4000-8000-000000000016"),
        source_urn=SourceURN("URN:SRC:1850:US_PA:PUB_HERALD"),
        description="Carlisle Herald Master Entry",
        repository_id=RepositoryID("REP-000001"),
        audit=_audit(),
        title=NameThing.create("The Carlisle Herald"),
        pub_code="PA-CARL-HERALD",
        frequency=PublicationFrequency.WEEKLY,
        location_id=LocationID("LOC-000001"),
        is_active=False,
    )
    pub_repo.upsert(pub)
    assert pub_repo.get_or_raise(pub.source_id) == pub
    assert pub_repo.get_by_pub_code("PA-CARL-HERALD") == pub
    assert pub_repo.get_by_pub_code("MISSING") is None
    assert len(pub_repo.find_by_location("LOC-000001")) == 1

    clip = NewspaperClipRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000017"),
        source_urn=SourceURN("URN:SRC:1922:US_PA:CLIP_OBIT_017"),
        record_type=SourceRecordType.MISCELLANEOUS,
        description="Obituary of John Lehman",
        repository_id=RepositoryID("REP-000001"),
        audit=_audit(),
        newspaper_name_raw="The Carlisle Herald",
        issue_date=EventDate.from_dict("1922-11-10"),
        news_category="OBITUARY",
        parent_source_id=pub.source_id,
        pub_code="PA-CARL-HERALD",
        publication_location_id=LocationID("LOC-000001"),
        headline_raw="Lifelong Resident Passes",
    )
    clip_repo.upsert(clip)
    assert clip_repo.get_or_raise(clip.source_id) == clip
    assert len(clip_repo.find_by_pub_code("PA-CARL-HERALD")) == 1
    assert len(clip_repo.find_by_parent_source(pub.source_id)) == 1
    assert len(clip_repo.find_by_location("LOC-000001")) == 1
    assert len(clip_repo.find_by_year_range(1920, 1925)) == 1

    article = PeriodicalArticleRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000018"),
        source_urn=SourceURN("URN:SRC:1915:US_PA:ART_ALUMNI_018"),
        record_category=SourceRecordCategory.EDUCATION,
        record_type=SourceRecordType.CLASS_ROSTER,
        description="Dickinson Alumni Quarterly Roster",
        repository_id=RepositoryID("REP-000001"),
        audit=_audit(),
        publication_title_raw="Dickinson Alumni Quarterly",
        date_published=EventDate.from_dict("1915-06-01"),
        publication_kind="Alumni Magazine",
        parent_source_id=pub.source_id,
        pub_code="PA-DICKINSON-Q",
        institution_org_id=OrganizationID("ORG-000001"),
        entries=(
            PublicationEntry(
                line_number=1,
                subject_name_verbatim="John Lehman",
                individual_id=IndividualID("IND-000001"),
                role_or_class_raw="Class of 1874",
            ),
        ),
    )
    art_repo.upsert(article)
    assert art_repo.get_or_raise(article.source_id) == article
    assert len(art_repo.find_by_pub_code("PA-DICKINSON-Q")) == 1
    assert len(art_repo.find_by_parent_source(pub.source_id)) == 1
    assert len(art_repo.find_by_institution_org("ORG-000001")) == 1
    assert len(art_repo.find_by_year_range(1910, 1920)) == 1


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Non-matching pub_code and year range filters return empty lists.
# ==============================================================================


@pytest.mark.integration
@pytest.mark.regression
def test_publications_repositories_empty_query_results(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify Publications repository filters return empty lists for non-matching values."""
    assert NewspaperClipRepository(session_manager=seeded_session).find_by_pub_code("NONE") == []
    assert (
        PeriodicalArticleRepository(session_manager=seeded_session).find_by_year_range(1700, 1710)
        == []
    )


@pytest.mark.integration
@pytest.mark.regression
def test_publications_repositories_match_underscore_pub_codes(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify pub_code lookups keep underscores allowed by the pub_code pattern."""
    pub_repo = PublicationRepository(session_manager=seeded_session)
    clip_repo = NewspaperClipRepository(session_manager=seeded_session)
    art_repo = PeriodicalArticleRepository(session_manager=seeded_session)

    pub = Publication(
        source_id=SourceID("00000000-0000-4000-8000-000000000026"),
        source_urn=SourceURN("URN:SRC:1850:US_NH:PUB_PATRIOT"),
        description="New Hampshire Patriot Master Entry",
        repository_id=RepositoryID("REP-000001"),
        audit=_audit(),
        title=NameThing.create("New Hampshire Patriot"),
        pub_code="NH_PATRIOT",
        frequency=PublicationFrequency.WEEKLY,
    )
    pub_repo.upsert(pub)
    clip = NewspaperClipRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000027"),
        source_urn=SourceURN("URN:SRC:1851:US_NH:CLIP_027"),
        record_type=SourceRecordType.MISCELLANEOUS,
        description="Marriage notice",
        repository_id=RepositoryID("REP-000001"),
        audit=_audit(),
        newspaper_name_raw="New Hampshire Patriot",
        issue_date=EventDate.from_dict("1851-03-04"),
        news_category="MARRIAGE",
        parent_source_id=pub.source_id,
        pub_code="NH_PATRIOT",
    )
    clip_repo.upsert(clip)
    article = PeriodicalArticleRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000028"),
        source_urn=SourceURN("URN:SRC:1890:US_NH:ART_028"),
        record_category=SourceRecordCategory.EDUCATION,
        record_type=SourceRecordType.CLASS_ROSTER,
        description="Concordian class list",
        repository_id=RepositoryID("REP-000001"),
        audit=_audit(),
        publication_title_raw="The Concordian",
        date_published=EventDate.from_dict("1890-06-01"),
        publication_kind="School Annual",
        pub_code="CHS_CONCORDIAN",
    )
    art_repo.upsert(article)

    assert pub_repo.get_by_pub_code("NH_PATRIOT") == pub
    assert pub_repo.get_by_pub_code("  nh_patriot  ") == pub
    assert clip_repo.find_by_pub_code("NH_PATRIOT") == [clip]
    assert art_repo.find_by_pub_code("chs_concordian") == [article]


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Missing SourceID lookups raise RecordNotFoundError.
# ==============================================================================


@pytest.mark.integration
@pytest.mark.regression
def test_publications_repositories_missing_id_raises_record_not_found(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify get_or_raise raises RecordNotFoundError on unknown Publications SourceIDs."""
    with pytest.raises(RecordNotFoundError):
        PublicationRepository(session_manager=seeded_session).get_or_raise(
            "00000000-0000-4000-8000-999999999999"
        )


# ==============================================================================
# GROUP 5: Filesystem, CLI & Integration
# Note: Placeholder group for integration parity.
# ==============================================================================


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Placeholder group for invariant parity.
# ==============================================================================
