"""Path: tests/test_gen_desk/test_repository/test_orgs/test_repository.py

Unit, integration, and regression tests for Orgs domain SQLite repositories.

Operational Role:
    1:1 verification suite for src/gda/repository/orgs/repository.py.
    Validates CRUD and specialized analytical queries across
    OrganizationMembershipRepository and OrganizationRosterRepository.
"""

from __future__ import annotations

import pytest

import gen_desk.repository.orgs.repository as orgs_repo_mod
from gen_desk.core.enums.orgs import (
    AffiliationType,
    MembershipStatus,
    OrganizationCategory,
)
from gen_desk.core.enums.sources import SourceRecordType
from gen_desk.db.session import DatabaseSessionManager
from gen_desk.model.atom.id import (
    IndividualID,
    LocationID,
    OrganizationID,
    RepositoryID,
    SourceID,
)
from gen_desk.model.atom.urn import SourceURN
from gen_desk.model.atom.year import HistoricalYear
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.source.orgs.membership import OrganizationMembershipRecord
from gen_desk.model.source.orgs.roster import (
    OrganizationRosterEntry,
    OrganizationRosterRecord,
)
from gen_desk.repository.errors import RecordNotFoundError
from gen_desk.repository.orgs.repository import (
    OrganizationMembershipRepository,
    OrganizationRosterRepository,
)

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Public __all__ manifest and table name wiring smoke checks.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
@pytest.mark.integrity
def test_orgs_repositories_dunder_all_and_table_names(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify gda.repository.orgs.repository.__all__ and table name bindings."""
    assert orgs_repo_mod.__all__ == sorted(orgs_repo_mod.__all__)
    assert (
        OrganizationMembershipRepository(session_manager=seeded_session).table_name
        == "orgs_memberships"
    )
    assert OrganizationRosterRepository(session_manager=seeded_session).table_name == "orgs_rosters"


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: CRUD and specialized analytical queries across Orgs repositories.
# ==============================================================================


@pytest.mark.integration
def test_orgs_membership_and_roster_repositories(
    seeded_session: DatabaseSessionManager,
    golden_audit: AuditStamp,
    valid_repo_id: RepositoryID,
    sample_individual_id: IndividualID,
    sample_location_id: LocationID,
    sample_organization_id: OrganizationID,
) -> None:
    """Verify OrganizationMembershipRepository and OrganizationRosterRepository CRUD and queries."""
    mem_repo = OrganizationMembershipRepository(session_manager=seeded_session)
    ros_repo = OrganizationRosterRepository(session_manager=seeded_session)

    membership = OrganizationMembershipRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000044"),
        source_urn=SourceURN("URN:SRC:1880:US_PA:MEM_044"),
        record_type=SourceRecordType.LODGE_RECORD,
        description="Lodge Membership",
        repository_id=valid_repo_id,
        audit=golden_audit,
        individual_id=sample_individual_id,
        organization_name_raw="Zion Lutheran Church",
        org_id=sample_organization_id,
        org_category=OrganizationCategory.RELIGIOUS,
        affiliation_type=AffiliationType.MEMBER,
        membership_status=MembershipStatus.ACTIVE,
    )
    mem_repo.upsert(membership)
    assert mem_repo.get_or_raise(membership.source_id) == membership
    assert len(mem_repo.find_by_individual("IND-000001")) == 1
    assert len(mem_repo.find_by_organization("ORG-000001")) == 1

    roster = OrganizationRosterRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000045"),
        source_urn=SourceURN("URN:SRC:1885:US_PA:ROS_045"),
        record_type=SourceRecordType.MEMBERSHIP_ROSTER,
        description="Roll of Communicants",
        repository_id=valid_repo_id,
        audit=golden_audit,
        enumeration_year=HistoricalYear(1885),
        jurisdiction_raw="Carlisle, PA",
        jurisdiction_id=sample_location_id,
        organization_name_raw="Zion Lutheran Church",
        org_id=sample_organization_id,
        org_category=OrganizationCategory.RELIGIOUS,
        entries=(
            OrganizationRosterEntry(
                entry_urn=SourceURN("URN:SRC:1885:US_PA:ROS_045_L1"),
                line_number=1,
                member_name_verbatim="John Lehman",
                individual_id=sample_individual_id,
            ),
        ),
    )
    ros_repo.upsert(roster)
    assert ros_repo.get_or_raise(roster.source_id) == roster
    assert len(ros_repo.find_by_organization("ORG-000001")) == 1
    assert len(ros_repo.find_by_jurisdiction("LOC-000001")) == 1
    assert len(ros_repo.find_by_year(1885)) == 1


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Non-matching year and individual filters return empty lists.
# ==============================================================================


@pytest.mark.integration
@pytest.mark.regression
def test_orgs_repositories_empty_query_results(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify Orgs repository filters return empty lists for non-matching values."""
    assert (
        OrganizationMembershipRepository(session_manager=seeded_session).find_by_individual(
            "IND-999999"
        )
        == []
    )
    assert OrganizationRosterRepository(session_manager=seeded_session).find_by_year(1650) == []


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Missing SourceID lookups raise RecordNotFoundError.
# ==============================================================================


@pytest.mark.integration
@pytest.mark.regression
def test_orgs_repositories_missing_id_raises_record_not_found(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify get_or_raise raises RecordNotFoundError on unknown Orgs SourceIDs."""
    with pytest.raises(RecordNotFoundError):
        OrganizationMembershipRepository(session_manager=seeded_session).get_or_raise(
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
