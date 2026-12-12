"""Path: tests/test_gen_desk/test_repository/test_orgs/test_collection.py

Unit and integration tests for Orgs domain collections.

Operational Role:
    1:1 verification suite for src/gda/repository/orgs/collection.py.
    Validates secondary index buckets, in-memory edit re-indexing, and
    GDAJsonIO export/import round-trips across OrganizationMembershipCollection
    and OrganizationRosterCollection.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest

import gen_desk.repository.orgs.collection as orgs_coll_mod
from gen_desk.core.enums.orgs import OrganizationCategory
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
from gen_desk.repository.orgs.collection import (
    OrganizationMembershipCollection,
    OrganizationRosterCollection,
)

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Public __all__ manifest and empty collection initialization smoke checks.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
@pytest.mark.integrity
def test_orgs_collections_dunder_all_and_init(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify gda.repository.orgs.collection.__all__ and empty collection init."""
    assert orgs_coll_mod.__all__ == sorted(orgs_coll_mod.__all__)
    assert len(OrganizationMembershipCollection.from_database(seeded_session)) == 0
    assert len(OrganizationRosterCollection.from_database(seeded_session)) == 0


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Secondary index buckets and edit re-indexing for Orgs collections.
# ==============================================================================


@pytest.mark.unit
def test_orgs_collections_indexing_and_edit(
    seeded_session: DatabaseSessionManager,
    golden_audit: AuditStamp,
    valid_repo_id: RepositoryID,
    sample_individual_id: IndividualID,
    sample_location_id: LocationID,
    sample_organization_id: OrganizationID,
) -> None:
    """Verify secondary index buckets and edit() re-indexing for Orgs collections."""
    # 1. OrganizationMembershipCollection
    mem_coll = OrganizationMembershipCollection(
        repository=OrganizationMembershipCollection.from_database(seeded_session).repository
    )
    membership = OrganizationMembershipRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000144"),
        source_urn=SourceURN("URN:SRC:1880:US_PA:MEM_144"),
        record_type=SourceRecordType.LODGE_RECORD,
        description="Membership",
        repository_id=valid_repo_id,
        audit=golden_audit,
        individual_id=sample_individual_id,
        organization_name_raw="Zion",
        org_id=sample_organization_id,
    )
    mem_coll.add(membership)
    assert len(mem_coll.find_by_individual("IND-000001")) == 1
    assert len(mem_coll.find_by_organization("ORG-000001")) == 1
    mem_coll.edit(membership.source_id, org_id=None)
    assert len(mem_coll.find_by_organization("ORG-000001")) == 0
    mem_coll.edit(membership.source_id, description="Mem None Branch")
    mem_coll.add(
        dataclasses.replace(
            membership,
            source_id=SourceID("00000000-0000-4000-8000-000000000344"),
            source_urn=SourceURN("URN:SRC:1880:US_PA:MEM_344"),
            org_id=None,
        )
    )
    assert len(mem_coll) == 2

    # 2. OrganizationRosterCollection
    ros_coll = OrganizationRosterCollection(
        repository=OrganizationRosterCollection.from_database(seeded_session).repository
    )
    roster = OrganizationRosterRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000145"),
        source_urn=SourceURN("URN:SRC:1885:US_PA:ROS_145"),
        record_type=SourceRecordType.MEMBERSHIP_ROSTER,
        description="Roster",
        repository_id=valid_repo_id,
        audit=golden_audit,
        enumeration_year=HistoricalYear(1885),
        jurisdiction_raw="Carlisle",
        jurisdiction_id=sample_location_id,
        organization_name_raw="Zion",
        org_id=sample_organization_id,
        org_category=OrganizationCategory.RELIGIOUS,
        entries=(
            OrganizationRosterEntry(
                entry_urn=SourceURN("URN:SRC:1885:US_PA:ROS_145_L1"),
                line_number=1,
                member_name_verbatim="John Lehman",
            ),
        ),
    )
    ros_coll.add(roster)
    assert len(ros_coll.find_by_organization("ORG-000001")) == 1
    assert len(ros_coll.find_by_jurisdiction("LOC-000001")) == 1
    ros_coll.edit(roster.source_id, org_id=None, jurisdiction_id=None)
    assert len(ros_coll.find_by_organization("ORG-000001")) == 0
    assert len(ros_coll.find_by_jurisdiction("LOC-000001")) == 0
    ros_coll.edit(roster.source_id, description="Roster None Branch")
    ros_coll.add(
        dataclasses.replace(
            roster,
            source_id=SourceID("00000000-0000-4000-8000-000000000345"),
            source_urn=SourceURN("URN:SRC:1885:US_PA:ROS_345"),
            org_id=None,
            jurisdiction_id=None,
        )
    )
    assert len(ros_coll) == 2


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
# Note: JSON export/import round-trips for Orgs collections.
# ==============================================================================


@pytest.mark.integration
def test_orgs_collections_json_export_import_roundtrip(
    seeded_session: DatabaseSessionManager,
    golden_audit: AuditStamp,
    valid_repo_id: RepositoryID,
    sample_individual_id: IndividualID,
    sample_location_id: LocationID,
    sample_organization_id: OrganizationID,
    tmp_path: Path,
) -> None:
    """Verify GDAJsonIO export and import round-trips for Orgs collections."""
    mem_coll = OrganizationMembershipCollection.from_database(seeded_session)
    mem_coll.add(
        OrganizationMembershipRecord(
            source_id=SourceID("00000000-0000-4000-8000-000000000144"),
            source_urn=SourceURN("URN:SRC:1880:US_PA:MEM_144"),
            record_type=SourceRecordType.LODGE_RECORD,
            description="Membership",
            repository_id=valid_repo_id,
            audit=golden_audit,
            individual_id=sample_individual_id,
            organization_name_raw="Zion",
            org_id=sample_organization_id,
        )
    )
    p_mem = tmp_path / "mem.json"
    assert mem_coll.export_file(p_mem) == 1
    assert OrganizationMembershipCollection().import_file(p_mem) == 1

    ros_coll = OrganizationRosterCollection.from_database(seeded_session)
    ros_coll.add(
        OrganizationRosterRecord(
            source_id=SourceID("00000000-0000-4000-8000-000000000145"),
            source_urn=SourceURN("URN:SRC:1885:US_PA:ROS_145"),
            record_type=SourceRecordType.MEMBERSHIP_ROSTER,
            description="Roster",
            repository_id=valid_repo_id,
            audit=golden_audit,
            enumeration_year=HistoricalYear(1885),
            jurisdiction_raw="Carlisle",
            jurisdiction_id=sample_location_id,
            organization_name_raw="Zion",
            org_id=sample_organization_id,
            org_category=OrganizationCategory.RELIGIOUS,
            entries=(
                OrganizationRosterEntry(
                    entry_urn=SourceURN("URN:SRC:1885:US_PA:ROS_145_L1"),
                    line_number=1,
                    member_name_verbatim="John Lehman",
                ),
            ),
        )
    )
    p_ros = tmp_path / "ros.json"
    assert ros_coll.export_file(p_ros) == 1
    assert OrganizationRosterCollection().import_file(p_ros) == 1


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Placeholder group for invariant parity.
# ==============================================================================
