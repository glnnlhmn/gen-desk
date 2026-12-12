"""Path: src/gen_desk/repository/orgs/repository.py

SQLite repositories for Organization archival source records.

Operational Role:
    Provides concrete CRUD and domain-specialized analytical repositories for
    OrganizationMembershipRecord (lodge/congregation membership records) and
    OrganizationRosterRecord (enumerated organizational rosters).
"""

from __future__ import annotations

from gen_desk.db.mapper.education_manuscripts_orgs_other import (
    OrganizationMembershipRecordMapper,
    OrganizationRosterRecordMapper,
)
from gen_desk.db.session import DatabaseSessionManager
from gen_desk.model.atom.id import IndividualID, LocationID, OrganizationID, SourceID
from gen_desk.model.source.orgs.membership import OrganizationMembershipRecord
from gen_desk.model.source.orgs.roster import OrganizationRosterRecord
from gen_desk.repository.base import BaseSQLiteRepository

__version__ = "1.0.1+build.1"

__all__ = [
    "OrganizationMembershipRepository",
    "OrganizationRosterRepository",
]


class OrganizationMembershipRepository(
    BaseSQLiteRepository[OrganizationMembershipRecord, SourceID]
):
    """SQLite repository for organization membership and lodge ledger records."""

    def __init__(
        self,
        session_manager: DatabaseSessionManager | None = None,
        mapper: OrganizationMembershipRecordMapper | None = None,
    ) -> None:
        """Initialize OrganizationMembershipRepository."""
        super().__init__(
            mapper=mapper or OrganizationMembershipRecordMapper(),
            session_manager=session_manager,
        )

    @property
    def table_name(self) -> str:
        """Return target SQLite table name."""
        return "orgs_memberships"

    def find_by_individual(
        self,
        individual_id: IndividualID | str,
    ) -> list[OrganizationMembershipRecord]:
        """Find organization membership records for an IndividualID."""
        return self.find_by(individual_id=str(individual_id).strip())

    def find_by_organization(
        self,
        org_id: OrganizationID | str,
    ) -> list[OrganizationMembershipRecord]:
        """Find organization membership records linked to an OrganizationID."""
        return self.find_by(org_id=str(org_id).strip())


class OrganizationRosterRepository(BaseSQLiteRepository[OrganizationRosterRecord, SourceID]):
    """SQLite repository for enumerated organizational and fraternal rosters."""

    def __init__(
        self,
        session_manager: DatabaseSessionManager | None = None,
        mapper: OrganizationRosterRecordMapper | None = None,
    ) -> None:
        """Initialize OrganizationRosterRepository."""
        super().__init__(
            mapper=mapper or OrganizationRosterRecordMapper(),
            session_manager=session_manager,
        )

    @property
    def table_name(self) -> str:
        """Return target SQLite table name."""
        return "orgs_rosters"

    def find_by_organization(
        self,
        org_id: OrganizationID | str,
    ) -> list[OrganizationRosterRecord]:
        """Find organization roster records linked to an OrganizationID."""
        return self.find_by(org_id=str(org_id).strip())

    def find_by_jurisdiction(
        self,
        jurisdiction_id: LocationID | str,
    ) -> list[OrganizationRosterRecord]:
        """Find organization roster records linked to a jurisdiction LocationID."""
        return self.find_by(jurisdiction_id=str(jurisdiction_id).strip())

    def find_by_year(
        self,
        enumeration_year: int,
    ) -> list[OrganizationRosterRecord]:
        """Find organization roster records for a specific enumeration year."""
        return self.find_by(enumeration_year=enumeration_year)
