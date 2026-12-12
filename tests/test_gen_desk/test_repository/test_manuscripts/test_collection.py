"""Path: tests/test_gen_desk/test_repository/test_manuscripts/test_collection.py

Unit and integration tests for Manuscripts domain collections.

Operational Role:
    1:1 verification suite for src/gda/repository/manuscripts/collection.py.
    Validates secondary index buckets, in-memory edit re-indexing, and
    GDAJsonIO export/import round-trips across FamilyBibleCollection and
    NarrativeManuscriptCollection.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest

import gen_desk.repository.manuscripts.collection as ms_coll_mod
from gen_desk.core.enums.sources import SourceRecordType
from gen_desk.db.session import DatabaseSessionManager
from gen_desk.model.atom.id import IndividualID, LocationID, RepositoryID, SourceID
from gen_desk.model.atom.urn import SourceURN
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.source.manuscripts.bible import FamilyBibleRecord
from gen_desk.model.source.manuscripts.narrative import NarrativeManuscriptRecord
from gen_desk.repository.manuscripts.collection import (
    FamilyBibleCollection,
    NarrativeManuscriptCollection,
)

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Public __all__ manifest and empty collection initialization smoke checks.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
@pytest.mark.integrity
def test_manuscripts_collections_dunder_all_and_init(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify gda.repository.manuscripts.collection.__all__ and empty collection init."""
    assert ms_coll_mod.__all__ == sorted(ms_coll_mod.__all__)
    assert len(FamilyBibleCollection.from_database(seeded_session)) == 0
    assert len(NarrativeManuscriptCollection.from_database(seeded_session)) == 0


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Secondary index buckets and edit re-indexing for Manuscripts collections.
# ==============================================================================


@pytest.mark.unit
def test_manuscripts_collections_indexing_and_edit(
    seeded_session: DatabaseSessionManager,
    golden_audit: AuditStamp,
    valid_repo_id: RepositoryID,
    sample_individual_id: IndividualID,
    sample_location_id: LocationID,
) -> None:
    """Verify secondary index buckets and edit() re-indexing for Manuscripts collections."""
    # 1. FamilyBibleCollection
    bible_coll = FamilyBibleCollection(
        repository=FamilyBibleCollection.from_database(seeded_session).repository
    )
    bible = FamilyBibleRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000142"),
        source_urn=SourceURN("URN:SRC:1850:US_PA:BIB_142"),
        record_type=SourceRecordType.BIBLE_RECORD,
        description="Bible",
        repository_id=valid_repo_id,
        audit=golden_audit,
        family_surname="Lehman",
        original_owner_id=sample_individual_id,
    )
    bible_coll.add(bible)
    assert len(bible_coll.find_by_family_surname("Lehman")) == 1
    assert len(bible_coll.find_by_original_owner("IND-000001")) == 1
    bible_coll.edit(bible.source_id, original_owner_id=None)
    assert len(bible_coll.find_by_original_owner("IND-000001")) == 0
    bible_coll.edit(bible.source_id, description="Bible None Branch")
    bible_coll.add(
        dataclasses.replace(
            bible,
            source_id=SourceID("00000000-0000-4000-8000-000000000342"),
            source_urn=SourceURN("URN:SRC:1850:US_PA:BIB_342"),
            original_owner_id=None,
        )
    )
    assert len(bible_coll) == 2

    # 2. NarrativeManuscriptCollection
    narr_coll = NarrativeManuscriptCollection(
        repository=NarrativeManuscriptCollection.from_database(seeded_session).repository
    )
    narr = NarrativeManuscriptRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000143"),
        source_urn=SourceURN("URN:SRC:1863:US_PA:NAR_143"),
        record_type=SourceRecordType.PERSONAL_LETTER,
        description="Letter",
        repository_id=valid_repo_id,
        audit=golden_audit,
        title_or_subject="Letter",
        author_or_sender_id=sample_individual_id,
        origin_place_id=sample_location_id,
    )
    narr_coll.add(narr)
    assert len(narr_coll.find_by_author("IND-000001")) == 1
    assert len(narr_coll.find_by_origin_place("LOC-000001")) == 1
    narr_coll.edit(
        narr.source_id,
        author_or_sender_id=None,
        origin_place_id=None,
    )
    assert len(narr_coll.find_by_author("IND-000001")) == 0
    assert len(narr_coll.find_by_origin_place("LOC-000001")) == 0
    narr_coll.edit(narr.source_id, description="Narr None Branch")
    narr_coll.add(
        dataclasses.replace(
            narr,
            source_id=SourceID("00000000-0000-4000-8000-000000000343"),
            source_urn=SourceURN("URN:SRC:1863:US_PA:NAR_343"),
            author_or_sender_id=None,
            origin_place_id=None,
        )
    )
    assert len(narr_coll) == 2


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Placeholder group for boundary parity.
# ==============================================================================


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Placeholder group for negative parity.
# ==============================================================================


# ==============================================================================
# GROUP 5: Filesystem, CLI & Integration
# Note: JSON export/import round-trips for Manuscripts collections.
# ==============================================================================


@pytest.mark.integration
def test_manuscripts_collections_json_export_import_roundtrip(
    seeded_session: DatabaseSessionManager,
    golden_audit: AuditStamp,
    valid_repo_id: RepositoryID,
    sample_individual_id: IndividualID,
    sample_location_id: LocationID,
    tmp_path: Path,
) -> None:
    """Verify GDAJsonIO export and import round-trips for Manuscripts collections."""
    bible_coll = FamilyBibleCollection.from_database(seeded_session)
    bible_coll.add(
        FamilyBibleRecord(
            source_id=SourceID("00000000-0000-4000-8000-000000000142"),
            source_urn=SourceURN("URN:SRC:1850:US_PA:BIB_142"),
            record_type=SourceRecordType.BIBLE_RECORD,
            description="Bible",
            repository_id=valid_repo_id,
            audit=golden_audit,
            family_surname="Lehman",
            original_owner_id=sample_individual_id,
        )
    )
    p_bib = tmp_path / "bible.json"
    assert bible_coll.export_file(p_bib) == 1
    assert FamilyBibleCollection().import_file(p_bib) == 1

    narr_coll = NarrativeManuscriptCollection.from_database(seeded_session)
    narr_coll.add(
        NarrativeManuscriptRecord(
            source_id=SourceID("00000000-0000-4000-8000-000000000143"),
            source_urn=SourceURN("URN:SRC:1863:US_PA:NAR_143"),
            record_type=SourceRecordType.PERSONAL_LETTER,
            description="Letter",
            repository_id=valid_repo_id,
            audit=golden_audit,
            title_or_subject="Letter",
            author_or_sender_id=sample_individual_id,
            origin_place_id=sample_location_id,
        )
    )
    p_nar = tmp_path / "narr.json"
    assert narr_coll.export_file(p_nar) == 1
    assert NarrativeManuscriptCollection().import_file(p_nar) == 1


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Placeholder group for invariant parity.
# ==============================================================================
