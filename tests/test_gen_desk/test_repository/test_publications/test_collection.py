"""Path: tests/test_gen_desk/test_repository/test_publications/test_collection.py

Unit and integration tests for Publications domain collections.

Operational Role:
    1:1 verification suite for src/gda/repository/publications/collection.py.
    Validates secondary index buckets, in-memory edit re-indexing, and
    GDAJsonIO export/import round-trips across PublicationCollection,
    NewspaperClipCollection, and PeriodicalArticleCollection.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest

import gen_desk.repository.publications.collection as pub_coll_mod
from gen_desk.core.enums.archival import PublicationFrequency
from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.db.session import DatabaseSessionManager
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import LocationID, OrganizationID, RepositoryID, SourceID
from gen_desk.model.atom.urn import SourceURN
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.base.name import NameThing
from gen_desk.model.source.publications import (
    NewspaperClipRecord,
    PeriodicalArticleRecord,
    Publication,
)
from gen_desk.repository.publications.collection import (
    NewspaperClipCollection,
    PeriodicalArticleCollection,
    PublicationCollection,
)

__version__ = "1.1.1+build.2"


def _audit() -> AuditStamp:
    ts = IsoTimestamp("2026-01-01T00:00:00Z")
    return AuditStamp(created_at=ts, updated_at=ts)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Public __all__ manifest and empty collection initialization smoke checks.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
@pytest.mark.integrity
def test_publications_collections_dunder_all_and_init(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify gda.repository.publications.collection.__all__ and empty collection init."""
    assert pub_coll_mod.__all__ == sorted(pub_coll_mod.__all__)
    assert len(PublicationCollection.from_database(seeded_session)) == 0
    assert len(NewspaperClipCollection.from_database(seeded_session)) == 0
    assert len(PeriodicalArticleCollection.from_database(seeded_session)) == 0


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Secondary index buckets and edit re-indexing across all 3 Publications collections.
# ==============================================================================


@pytest.mark.unit
def test_publications_collections_indexing_and_edit(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify secondary index buckets and edit() re-indexing for Publications collections."""
    # 1. PublicationCollection
    pub_coll = PublicationCollection(
        repository=PublicationCollection.from_database(seeded_session).repository
    )
    pub = Publication(
        source_id=SourceID("00000000-0000-4000-8000-000000000211"),
        source_urn=SourceURN("URN:SRC:1850:US_PA:PUB211"),
        description="Herald",
        repository_id=RepositoryID("REP-000001"),
        audit=_audit(),
        title=NameThing.create("The Carlisle Herald"),
        pub_code="PA-HERALD",
        frequency=PublicationFrequency.WEEKLY,
        location_id=LocationID("LOC-000001"),
    )
    pub_coll.add(pub)
    assert pub_coll.get_by_pub_code("PA-HERALD") == pub
    assert pub_coll.get_by_pub_code("NONE") is None
    assert len(pub_coll.find_by_location("LOC-000001")) == 1
    pub_coll.edit(pub.source_id, location_id=None)
    assert len(pub_coll.find_by_location("LOC-000001")) == 0
    pub_coll.edit(pub.source_id, description="Pub None Branch")
    pub_coll.add(
        dataclasses.replace(
            pub,
            source_id=SourceID("00000000-0000-4000-8000-000000000311"),
            source_urn=SourceURN("URN:SRC:1850:US_PA:PUB311"),
            pub_code="PA-HERALD-2",
            location_id=None,
        )
    )
    assert len(pub_coll) == 2

    # 2. NewspaperClipCollection
    clip_coll = NewspaperClipCollection(
        repository=NewspaperClipCollection.from_database(seeded_session).repository
    )
    clip = NewspaperClipRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000212"),
        source_urn=SourceURN("URN:SRC:1922:US_PA:CLIP212"),
        record_type=SourceRecordType.MISCELLANEOUS,
        description="Clip",
        repository_id=RepositoryID("REP-000001"),
        audit=_audit(),
        newspaper_name_raw="Herald",
        issue_date=EventDate.from_dict("1922-11-10"),
        news_category="OBITUARY",
        parent_source_id=pub.source_id,
        pub_code="PA-HERALD",
    )
    clip_coll.add(clip)
    assert len(clip_coll.find_by_pub_code("PA-HERALD")) == 1
    assert len(clip_coll.find_by_parent_source(pub.source_id)) == 1
    clip_coll.edit(clip.source_id, pub_code=None, parent_source_id=None)
    assert len(clip_coll.find_by_pub_code("PA-HERALD")) == 0
    clip_coll.edit(clip.source_id, description="Clip None Branch")
    clip_coll.add(
        dataclasses.replace(
            clip,
            source_id=SourceID("00000000-0000-4000-8000-000000000312"),
            source_urn=SourceURN("URN:SRC:1922:US_PA:CLIP312"),
            pub_code=None,
            parent_source_id=None,
        )
    )
    assert len(clip_coll) == 2

    # 3. PeriodicalArticleCollection
    art_coll = PeriodicalArticleCollection(
        repository=PeriodicalArticleCollection.from_database(seeded_session).repository
    )
    art = PeriodicalArticleRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000213"),
        source_urn=SourceURN("URN:SRC:1915:US_PA:ART213"),
        record_category=SourceRecordCategory.EDUCATION,
        record_type=SourceRecordType.CLASS_ROSTER,
        description="Roster",
        repository_id=RepositoryID("REP-000001"),
        audit=_audit(),
        publication_title_raw="Alumni",
        date_published=EventDate.from_dict("1915-06-01"),
        publication_kind="Alumni",
        pub_code="PA-DICKINSON",
        institution_org_id=OrganizationID("ORG-000001"),
    )
    art_coll.add(art)
    assert len(art_coll.find_by_pub_code("PA-DICKINSON")) == 1
    assert len(art_coll.find_by_institution_org("ORG-000001")) == 1
    art_coll.edit(art.source_id, pub_code=None, institution_org_id=None)
    assert len(art_coll.find_by_pub_code("PA-DICKINSON")) == 0
    art_coll.edit(art.source_id, description="Art None Branch")
    art_coll.add(
        dataclasses.replace(
            art,
            source_id=SourceID("00000000-0000-4000-8000-000000000313"),
            source_urn=SourceURN("URN:SRC:1915:US_PA:ART313"),
            pub_code=None,
            institution_org_id=None,
        )
    )
    assert len(art_coll) == 2


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: pub_code lookups that contain underscores allowed by the pub_code pattern.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_publications_collections_match_underscore_pub_codes(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify pub_code bucket lookups keep underscores instead of turning them into spaces."""
    pub_coll = PublicationCollection(
        repository=PublicationCollection.from_database(seeded_session).repository
    )
    pub = Publication(
        source_id=SourceID("00000000-0000-4000-8000-000000000221"),
        source_urn=SourceURN("URN:SRC:1850:US_NH:PUB221"),
        description="Patriot",
        repository_id=RepositoryID("REP-000001"),
        audit=_audit(),
        title=NameThing.create("New Hampshire Patriot"),
        pub_code="NH_PATRIOT",
        frequency=PublicationFrequency.WEEKLY,
    )
    pub_coll.add(pub)
    assert pub_coll.get_by_pub_code("NH_PATRIOT") == pub
    assert pub_coll.get_by_pub_code(" nh_patriot ") == pub

    clip_coll = NewspaperClipCollection(
        repository=NewspaperClipCollection.from_database(seeded_session).repository
    )
    clip = NewspaperClipRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000222"),
        source_urn=SourceURN("URN:SRC:1851:US_NH:CLIP222"),
        record_type=SourceRecordType.MISCELLANEOUS,
        description="Clip",
        repository_id=RepositoryID("REP-000001"),
        audit=_audit(),
        newspaper_name_raw="Patriot",
        issue_date=EventDate.from_dict("1851-03-04"),
        news_category="MARRIAGE",
        pub_code="NH_PATRIOT",
    )
    clip_coll.add(clip)
    assert clip_coll.find_by_pub_code("NH_PATRIOT") == [clip]


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Placeholder group for negative parity.
# ==============================================================================


# ==============================================================================
# GROUP 5: Filesystem, CLI & Integration
# Note: JSON export/import round-trips across all 3 Publications domain collections.
# ==============================================================================


@pytest.mark.integration
def test_publications_collections_json_export_import_roundtrip(
    seeded_session: DatabaseSessionManager,
    tmp_path: Path,
) -> None:
    """Verify GDAJsonIO export and import round-trips for all 3 Publications collections."""
    pub_coll = PublicationCollection.from_database(seeded_session)
    pub = Publication(
        source_id=SourceID("00000000-0000-4000-8000-000000000211"),
        source_urn=SourceURN("URN:SRC:1850:US_PA:PUB211"),
        description="Herald",
        repository_id=RepositoryID("REP-000001"),
        audit=_audit(),
        title=NameThing.create("The Carlisle Herald"),
        pub_code="PA-HERALD",
        frequency=PublicationFrequency.WEEKLY,
        location_id=LocationID("LOC-000001"),
    )
    pub_coll.add(pub)
    p_pub = tmp_path / "pub.json"
    assert pub_coll.export_file(p_pub) == 1
    assert PublicationCollection().import_file(p_pub) == 1

    clip_coll = NewspaperClipCollection.from_database(seeded_session)
    clip_coll.add(
        NewspaperClipRecord(
            source_id=SourceID("00000000-0000-4000-8000-000000000212"),
            source_urn=SourceURN("URN:SRC:1922:US_PA:CLIP212"),
            record_type=SourceRecordType.MISCELLANEOUS,
            description="Clip",
            repository_id=RepositoryID("REP-000001"),
            audit=_audit(),
            newspaper_name_raw="Herald",
            issue_date=EventDate.from_dict("1922-11-10"),
            news_category="OBITUARY",
            parent_source_id=pub.source_id,
            pub_code="PA-HERALD",
        )
    )
    p_clip = tmp_path / "clip.json"
    assert clip_coll.export_file(p_clip) == 1
    assert NewspaperClipCollection().import_file(p_clip) == 1

    art_coll = PeriodicalArticleCollection.from_database(seeded_session)
    art_coll.add(
        PeriodicalArticleRecord(
            source_id=SourceID("00000000-0000-4000-8000-000000000213"),
            source_urn=SourceURN("URN:SRC:1915:US_PA:ART213"),
            record_category=SourceRecordCategory.EDUCATION,
            record_type=SourceRecordType.CLASS_ROSTER,
            description="Roster",
            repository_id=RepositoryID("REP-000001"),
            audit=_audit(),
            publication_title_raw="Alumni",
            date_published=EventDate.from_dict("1915-06-01"),
            publication_kind="Alumni",
            pub_code="PA-DICKINSON",
            institution_org_id=OrganizationID("ORG-000001"),
        )
    )
    p_art = tmp_path / "art.json"
    assert art_coll.export_file(p_art) == 1
    assert PeriodicalArticleCollection().import_file(p_art) == 1


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Placeholder group for invariant parity.
# ==============================================================================
