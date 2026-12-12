"""Path: tests/test_gen_desk/test_repository/test_land/test_collection.py

Unit and integration tests for Land domain collections.

Operational Role:
    1:1 verification suite for src/gda/repository/land/collection.py.
    Validates secondary index buckets, in-memory edit re-indexing, and
    GDAJsonIO export/import round-trips across LandDeedCollection and
    LandGrantCollection.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest

import gen_desk.repository.land.collection as land_coll_mod
from gen_desk.core.enums.land import DeedPartyRole
from gen_desk.core.enums.sources import SourceRecordType
from gen_desk.db.session import DatabaseSessionManager
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import (
    IndividualID,
    LocationID,
    RepositoryID,
    SourceID,
)
from gen_desk.model.atom.urn import SourceURN
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.source.land.deed import DeedParty, LandDeedRecord, LandParcel
from gen_desk.model.source.land.grant import LandGrantRecord
from gen_desk.repository.land.collection import (
    LandDeedCollection,
    LandGrantCollection,
)

__version__ = "1.0.1+build.1"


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
def test_land_collections_dunder_all_and_init(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify gda.repository.land.collection.__all__ and empty collection init."""
    assert land_coll_mod.__all__ == sorted(land_coll_mod.__all__)
    assert len(LandDeedCollection.from_database(seeded_session)) == 0
    assert len(LandGrantCollection.from_database(seeded_session)) == 0


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Secondary index buckets and edit re-indexing for Land collections.
# ==============================================================================


@pytest.mark.unit
def test_land_collections_indexing_and_edit(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify secondary index buckets and edit() re-indexing for Land collections."""
    # 1. LandDeedCollection
    deed_coll = LandDeedCollection(
        repository=LandDeedCollection.from_database(seeded_session).repository
    )
    deed = LandDeedRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000123"),
        source_urn=SourceURN("URN:SRC:1860:US_PA:DEED_123"),
        record_type=SourceRecordType.DEED_INDENTURE,
        description="Deed",
        repository_id=RepositoryID("REP-000001"),
        audit=_audit(),
        office_title="Recorder of Deeds",
        recording_locator="Book 2Z, p. 410",
        date_written=EventDate.from_dict("1860-04-01"),
        grantors=(
            DeedParty(
                full_name="John Lehman",
                party_role=DeedPartyRole.GRANTOR,
                individual_id=IndividualID("IND-000001"),
            ),
        ),
        grantees=(
            DeedParty(
                full_name="Mary Miller",
                party_role=DeedPartyRole.GRANTEE,
                individual_id=IndividualID("IND-000002"),
            ),
        ),
        parcel=LandParcel(
            location_raw="South Middleton Township",
            location_id=LocationID("LOC-000001"),
        ),
    )
    deed_coll.add(deed)
    assert len(deed_coll.find_by_party("IND-000001")) == 1
    assert len(deed_coll.find_by_party("IND-000002")) == 1
    assert len(deed_coll.find_by_parcel_location("LOC-000001")) == 1

    deed_coll.edit(
        deed.source_id,
        grantors=(DeedParty(full_name="John Lehman", party_role=DeedPartyRole.GRANTOR),),
        grantees=(DeedParty(full_name="Mary Miller", party_role=DeedPartyRole.GRANTEE),),
        parcel=LandParcel(location_raw="South Middleton Township", location_id=None),
    )
    assert len(deed_coll.find_by_party("IND-000001")) == 0
    assert len(deed_coll.find_by_parcel_location("LOC-000001")) == 0
    deed_coll.edit(deed.source_id, description="Deed None Branch")
    deed_coll.add(
        dataclasses.replace(
            deed,
            source_id=SourceID("00000000-0000-4000-8000-000000000323"),
            source_urn=SourceURN("URN:SRC:1860:US_PA:DEED_323"),
            grantors=(DeedParty(full_name="John Lehman", party_role=DeedPartyRole.GRANTOR),),
            grantees=(DeedParty(full_name="Mary Miller", party_role=DeedPartyRole.GRANTEE),),
            parcel=LandParcel(location_raw="South Middleton Township", location_id=None),
        )
    )
    assert len(deed_coll) == 2

    # 2. LandGrantCollection
    grant_coll = LandGrantCollection(
        repository=LandGrantCollection.from_database(seeded_session).repository
    )
    grant = LandGrantRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000124"),
        source_urn=SourceURN("URN:SRC:1795:US_PA:PAT_124"),
        record_type=SourceRecordType.PATENT,
        description="Patent",
        repository_id=RepositoryID("REP-000001"),
        audit=_audit(),
        issuing_authority="Commonwealth of Pennsylvania",
        instrument_locator="Patent Book P-26, p. 88",
        patentee_name_raw="John Lehman",
        patentee_id=IndividualID("IND-000001"),
        parcel=LandParcel(
            location_raw="Cumberland County",
            location_id=LocationID("LOC-000001"),
        ),
    )
    grant_coll.add(grant)
    assert len(grant_coll.find_by_patentee("IND-000001")) == 1
    assert len(grant_coll.find_by_parcel_location("LOC-000001")) == 1

    grant_coll.edit(
        grant.source_id,
        patentee_id=None,
        parcel=LandParcel(location_raw="Cumberland County", location_id=None),
    )
    assert len(grant_coll.find_by_patentee("IND-000001")) == 0
    assert len(grant_coll.find_by_parcel_location("LOC-000001")) == 0
    grant_coll.edit(grant.source_id, description="Grant None Branch")
    grant_coll.add(
        dataclasses.replace(
            grant,
            source_id=SourceID("00000000-0000-4000-8000-000000000324"),
            source_urn=SourceURN("URN:SRC:1795:US_PA:PAT_324"),
            patentee_id=None,
            parcel=LandParcel(location_raw="Cumberland County", location_id=None),
        )
    )
    assert len(grant_coll) == 2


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
# Note: JSON export/import round-trips for Land collections.
# ==============================================================================


@pytest.mark.integration
def test_land_collections_json_export_import_roundtrip(
    seeded_session: DatabaseSessionManager,
    tmp_path: Path,
) -> None:
    """Verify GDAJsonIO export and import round-trips for Land collections."""
    deed_coll = LandDeedCollection.from_database(seeded_session)
    deed_coll.add(
        LandDeedRecord(
            source_id=SourceID("00000000-0000-4000-8000-000000000123"),
            source_urn=SourceURN("URN:SRC:1860:US_PA:DEED_123"),
            record_type=SourceRecordType.DEED_INDENTURE,
            description="Deed",
            repository_id=RepositoryID("REP-000001"),
            audit=_audit(),
            office_title="Recorder of Deeds",
            recording_locator="Book 2Z, p. 410",
            date_written=EventDate.from_dict("1860-04-01"),
            grantors=(
                DeedParty(
                    full_name="John Lehman",
                    party_role=DeedPartyRole.GRANTOR,
                    individual_id=IndividualID("IND-000001"),
                ),
            ),
            grantees=(
                DeedParty(
                    full_name="Mary Miller",
                    party_role=DeedPartyRole.GRANTEE,
                    individual_id=IndividualID("IND-000002"),
                ),
            ),
            parcel=LandParcel(
                location_raw="South Middleton Township",
                location_id=LocationID("LOC-000001"),
            ),
        )
    )
    p_deed = tmp_path / "deed.json"
    assert deed_coll.export_file(p_deed) == 1
    assert LandDeedCollection().import_file(p_deed) == 1

    grant_coll = LandGrantCollection.from_database(seeded_session)
    grant_coll.add(
        LandGrantRecord(
            source_id=SourceID("00000000-0000-4000-8000-000000000124"),
            source_urn=SourceURN("URN:SRC:1795:US_PA:PAT_124"),
            record_type=SourceRecordType.PATENT,
            description="Patent",
            repository_id=RepositoryID("REP-000001"),
            audit=_audit(),
            issuing_authority="Commonwealth of Pennsylvania",
            instrument_locator="Patent Book P-26, p. 88",
            patentee_name_raw="John Lehman",
            patentee_id=IndividualID("IND-000001"),
            parcel=LandParcel(
                location_raw="Cumberland County",
                location_id=LocationID("LOC-000001"),
            ),
        )
    )
    p_grant = tmp_path / "grant.json"
    assert grant_coll.export_file(p_grant) == 1
    assert LandGrantCollection().import_file(p_grant) == 1


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Placeholder group for invariant parity.
# ==============================================================================
