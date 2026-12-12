"""Path: src/gen_desk/repository/manuscripts/collection.py

In-memory collections for Manuscripts archival source records.

Operational Role:
    Provides indexed in-memory collection managers for FamilyBibleRecord and
    NarrativeManuscriptRecord with editing, graveyard lifecycle, and SQLite/JSON
    synchronization.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from gen_desk.db.session import DatabaseSessionManager
from gen_desk.model.atom.id import IndividualID, LocationID, SourceID
from gen_desk.model.source.manuscripts.bible import FamilyBibleRecord
from gen_desk.model.source.manuscripts.narrative import NarrativeManuscriptRecord
from gen_desk.repository.collection import BaseSourceCollection
from gen_desk.repository.manuscripts.repository import (
    FamilyBibleRepository,
    NarrativeManuscriptRepository,
)
from gen_desk.util.text import clean_string

__version__ = "1.0.1+build.1"

__all__ = [
    "FamilyBibleCollection",
    "NarrativeManuscriptCollection",
]


class FamilyBibleCollection(BaseSourceCollection[FamilyBibleRecord, FamilyBibleRepository]):
    """In-memory collection for FamilyBibleRecord sources."""

    def __init__(
        self,
        repository: FamilyBibleRepository | None = None,
    ) -> None:
        """Initialize FamilyBibleCollection with surname and owner buckets."""
        self._by_surname: dict[str, set[SourceID]] = defaultdict(set)
        self._by_owner: dict[str, set[SourceID]] = defaultdict(set)
        super().__init__(repository=repository)

    def _create_default_repository(
        self,
        session_manager: DatabaseSessionManager | None = None,
    ) -> FamilyBibleRepository:
        return FamilyBibleRepository(session_manager=session_manager)

    def _deserialize_record(self, data: dict[str, Any]) -> FamilyBibleRecord:
        return FamilyBibleRecord.from_dict(data)

    def _index_domain_fields(self, record: FamilyBibleRecord) -> None:
        self._by_surname[record.family_surname].add(record.source_id)
        if record.original_owner_id is not None:
            self._by_owner[record.original_owner_id.value].add(record.source_id)

    def _unindex_domain_fields(self, record: FamilyBibleRecord) -> None:
        self._by_surname[record.family_surname].discard(record.source_id)
        if record.original_owner_id is not None:
            self._by_owner[record.original_owner_id.value].discard(record.source_id)

    def find_by_family_surname(
        self,
        family_surname: str,
    ) -> list[FamilyBibleRecord]:
        """Return active family Bible records for a surname."""
        key = clean_string(family_surname) or family_surname
        return self._records_for_ids(self._by_surname.get(key, set()))

    def find_by_original_owner(
        self,
        original_owner_id: IndividualID | str,
    ) -> list[FamilyBibleRecord]:
        """Return active family Bible records for an original owner IndividualID."""
        return self._records_for_ids(self._by_owner.get(str(original_owner_id).strip(), set()))


class NarrativeManuscriptCollection(
    BaseSourceCollection[
        NarrativeManuscriptRecord,
        NarrativeManuscriptRepository,
    ]
):
    """In-memory collection for NarrativeManuscriptRecord sources."""

    def __init__(
        self,
        repository: NarrativeManuscriptRepository | None = None,
    ) -> None:
        """Initialize NarrativeManuscriptCollection with author and origin buckets."""
        self._by_author: dict[str, set[SourceID]] = defaultdict(set)
        self._by_origin: dict[str, set[SourceID]] = defaultdict(set)
        super().__init__(repository=repository)

    def _create_default_repository(
        self,
        session_manager: DatabaseSessionManager | None = None,
    ) -> NarrativeManuscriptRepository:
        return NarrativeManuscriptRepository(session_manager=session_manager)

    def _deserialize_record(
        self,
        data: dict[str, Any],
    ) -> NarrativeManuscriptRecord:
        return NarrativeManuscriptRecord.from_dict(data)

    def _index_domain_fields(self, record: NarrativeManuscriptRecord) -> None:
        if record.author_or_sender_id is not None:
            self._by_author[record.author_or_sender_id.value].add(record.source_id)
        if record.origin_place_id is not None:
            self._by_origin[record.origin_place_id.value].add(record.source_id)

    def _unindex_domain_fields(self, record: NarrativeManuscriptRecord) -> None:
        if record.author_or_sender_id is not None:
            self._by_author[record.author_or_sender_id.value].discard(record.source_id)
        if record.origin_place_id is not None:
            self._by_origin[record.origin_place_id.value].discard(record.source_id)

    def find_by_author(
        self,
        author_id: IndividualID | str,
    ) -> list[NarrativeManuscriptRecord]:
        """Return active narrative manuscripts for an author IndividualID."""
        return self._records_for_ids(self._by_author.get(str(author_id).strip(), set()))

    def find_by_origin_place(
        self,
        location_id: LocationID | str,
    ) -> list[NarrativeManuscriptRecord]:
        """Return active narrative manuscripts for an origin LocationID."""
        return self._records_for_ids(self._by_origin.get(str(location_id).strip(), set()))
