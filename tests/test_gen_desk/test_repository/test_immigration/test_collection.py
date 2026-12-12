"""Path: tests/test_gen_desk/test_repository/test_immigration/test_collection.py

Unit and integration tests for Immigration domain collections.

Operational Role:
    1:1 verification suite for src/gda/repository/immigration/collection.py.
    Validates secondary index buckets, in-memory edit re-indexing, and
    GDAJsonIO export/import round-trips across ImmigrationManifestCollection
    and NaturalizationCollection.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest

import gen_desk.repository.immigration.collection as imm_coll_mod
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
from gen_desk.model.source.immigration.manifest import (
    ImmigrationManifestRecord,
    ManifestPassenger,
)
from gen_desk.model.source.immigration.naturalization import NaturalizationRecord
from gen_desk.repository.immigration.collection import (
    ImmigrationManifestCollection,
    NaturalizationCollection,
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
def test_immigration_collections_dunder_all_and_init(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify gda.repository.immigration.collection.__all__ and empty collection init."""
    assert imm_coll_mod.__all__ == sorted(imm_coll_mod.__all__)
    assert len(ImmigrationManifestCollection.from_database(seeded_session)) == 0
    assert len(NaturalizationCollection.from_database(seeded_session)) == 0


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Secondary index buckets and edit re-indexing for Immigration collections.
# ==============================================================================


@pytest.mark.unit
def test_immigration_collections_indexing_and_edit(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify secondary index buckets and edit() re-indexing for Immigration collections."""
    # 1. ImmigrationManifestCollection
    man_coll = ImmigrationManifestCollection(
        repository=ImmigrationManifestCollection.from_database(seeded_session).repository
    )
    manifest = ImmigrationManifestRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000131"),
        source_urn=SourceURN("URN:SRC:1882:US_PA:MAN_131"),
        record_type=SourceRecordType.PASSENGER_MANIFEST,
        description="Manifest",
        repository_id=RepositoryID("REP-000001"),
        audit=_audit(),
        port_of_arrival_raw="Philadelphia",
        arrival_date=EventDate.from_dict("1882-05-14"),
        manifest_locator="M425-102",
        port_of_arrival_id=LocationID("LOC-000001"),
        passengers=(
            ManifestPassenger(
                full_name="Johann Lehman",
                individual_id=IndividualID("IND-000001"),
            ),
        ),
    )
    man_coll.add(manifest)
    assert len(man_coll.find_by_passenger("IND-000001")) == 1
    assert len(man_coll.find_by_port_of_arrival("LOC-000001")) == 1

    man_coll.edit(
        manifest.source_id,
        port_of_arrival_id=None,
        passengers=(ManifestPassenger(full_name="Johann Lehman", individual_id=None),),
    )
    assert len(man_coll.find_by_passenger("IND-000001")) == 0
    assert len(man_coll.find_by_port_of_arrival("LOC-000001")) == 0
    man_coll.edit(manifest.source_id, description="Manifest None Branch")
    man_coll.add(
        dataclasses.replace(
            manifest,
            source_id=SourceID("00000000-0000-4000-8000-000000000331"),
            source_urn=SourceURN("URN:SRC:1882:US_PA:MAN_331"),
            port_of_arrival_id=None,
            passengers=(ManifestPassenger(full_name="Johann Lehman", individual_id=None),),
        )
    )
    assert len(man_coll) == 2

    # 2. NaturalizationCollection
    nat_coll = NaturalizationCollection(
        repository=NaturalizationCollection.from_database(seeded_session).repository
    )
    nat = NaturalizationRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000132"),
        source_urn=SourceURN("URN:SRC:1888:US_PA:NAT_132"),
        record_type=SourceRecordType.PETITION_FOR_NATURALIZATION,
        description="Naturalization",
        repository_id=RepositoryID("REP-000001"),
        audit=_audit(),
        court_name="Common Pleas",
        docket_locator="Docket B, p. 44",
        applicant_name_raw="John Lehman",
        event_date=EventDate.from_dict("1888-09-10"),
        applicant_id=IndividualID("IND-000001"),
        court_location_id=LocationID("LOC-000001"),
    )
    nat_coll.add(nat)
    assert len(nat_coll.find_by_applicant("IND-000001")) == 1
    assert len(nat_coll.find_by_court_location("LOC-000001")) == 1

    nat_coll.edit(nat.source_id, applicant_id=None, court_location_id=None)
    assert len(nat_coll.find_by_applicant("IND-000001")) == 0
    assert len(nat_coll.find_by_court_location("LOC-000001")) == 0
    nat_coll.edit(nat.source_id, description="Nat None Branch")
    nat_coll.add(
        dataclasses.replace(
            nat,
            source_id=SourceID("00000000-0000-4000-8000-000000000332"),
            source_urn=SourceURN("URN:SRC:1888:US_PA:NAT_332"),
            applicant_id=None,
            court_location_id=None,
        )
    )
    assert len(nat_coll) == 2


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
# Note: JSON export/import round-trips for Immigration collections.
# ==============================================================================


@pytest.mark.integration
def test_immigration_collections_json_export_import_roundtrip(
    seeded_session: DatabaseSessionManager,
    tmp_path: Path,
) -> None:
    """Verify GDAJsonIO export and import round-trips for Immigration collections."""
    man_coll = ImmigrationManifestCollection.from_database(seeded_session)
    man_coll.add(
        ImmigrationManifestRecord(
            source_id=SourceID("00000000-0000-4000-8000-000000000131"),
            source_urn=SourceURN("URN:SRC:1882:US_PA:MAN_131"),
            record_type=SourceRecordType.PASSENGER_MANIFEST,
            description="Manifest",
            repository_id=RepositoryID("REP-000001"),
            audit=_audit(),
            port_of_arrival_raw="Philadelphia",
            arrival_date=EventDate.from_dict("1882-05-14"),
            manifest_locator="M425-102",
            passengers=(
                ManifestPassenger(
                    full_name="Johann Lehman",
                    individual_id=IndividualID("IND-000001"),
                ),
            ),
        )
    )
    p_man = tmp_path / "man.json"
    assert man_coll.export_file(p_man) == 1
    assert ImmigrationManifestCollection().import_file(p_man) == 1

    nat_coll = NaturalizationCollection.from_database(seeded_session)
    nat_coll.add(
        NaturalizationRecord(
            source_id=SourceID("00000000-0000-4000-8000-000000000132"),
            source_urn=SourceURN("URN:SRC:1888:US_PA:NAT_132"),
            record_type=SourceRecordType.PETITION_FOR_NATURALIZATION,
            description="Naturalization",
            repository_id=RepositoryID("REP-000001"),
            audit=_audit(),
            court_name="Common Pleas",
            docket_locator="Docket B, p. 44",
            applicant_name_raw="John Lehman",
            event_date=EventDate.from_dict("1888-09-10"),
        )
    )
    p_nat = tmp_path / "nat.json"
    assert nat_coll.export_file(p_nat) == 1
    assert NaturalizationCollection().import_file(p_nat) == 1


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Placeholder group for invariant parity.
# ==============================================================================
