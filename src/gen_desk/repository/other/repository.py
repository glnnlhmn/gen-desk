"""Path: src/gen_desk/repository/other/repository.py

SQLite repository for Other Miscellaneous archival source records.

Operational Role:
    Provides concrete CRUD and domain-specialized analytical queries for
    OtherMiscellaneousRecord (receipts, ephemera, unclassified archival items).
"""

from __future__ import annotations

from gen_desk.db.mapper.education_manuscripts_orgs_other import (
    OtherMiscellaneousRecordMapper,
)
from gen_desk.db.session import DatabaseSessionManager
from gen_desk.model.atom.id import LocationID, SourceID
from gen_desk.model.source.other.miscellaneous import OtherMiscellaneousRecord
from gen_desk.repository.base import BaseSQLiteRepository

__version__ = "1.0.1+build.1"

__all__ = [
    "OtherMiscellaneousRepository",
]


class OtherMiscellaneousRepository(BaseSQLiteRepository[OtherMiscellaneousRecord, SourceID]):
    """SQLite repository for miscellaneous archival records and ephemera."""

    def __init__(
        self,
        session_manager: DatabaseSessionManager | None = None,
        mapper: OtherMiscellaneousRecordMapper | None = None,
    ) -> None:
        """Initialize OtherMiscellaneousRepository."""
        super().__init__(
            mapper=mapper or OtherMiscellaneousRecordMapper(),
            session_manager=session_manager,
        )

    @property
    def table_name(self) -> str:
        """Return target SQLite table name."""
        return "other_miscellaneous_records"

    def find_by_organization_location(
        self,
        location_id: LocationID | str,
    ) -> list[OtherMiscellaneousRecord]:
        """Find miscellaneous records linked to an organization/origin LocationID."""
        return self.find_by(organization_location_id=str(location_id).strip())

    def find_by_item_year_range(
        self,
        start_year: int,
        end_year: int,
    ) -> list[OtherMiscellaneousRecord]:
        """Find miscellaneous records dated within an inclusive year range."""
        return self._find_by_year_range(
            "item_year",
            "item_date_sort",
            start_year,
            end_year,
        )
