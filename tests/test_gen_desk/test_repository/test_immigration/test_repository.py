"""Path: tests/test_gen_desk/test_repository/test_immigration/test_repository.py

Unit, integration, and regression tests for Immigration domain SQLite repositories.

Operational Role:
    1:1 verification suite for src/gda/repository/immigration/repository.py.
    Validates CRUD and specialized analytical queries across
    ImmigrationManifestRepository and NaturalizationRepository.
"""

from __future__ import annotations

import pytest

import gen_desk.repository.immigration.repository as imm_repo_mod
from gen_desk.core.enums.core import Sex
from gen_desk.core.enums.immigration import ArrivalPassageClass, NaturalizationStage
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
from gen_desk.model.source.immigration.naturalization import (
    NaturalizationRecord,
    NaturalizationWitness,
)
from gen_desk.repository.errors import RecordNotFoundError
from gen_desk.repository.immigration.repository import (
    ImmigrationManifestRepository,
    NaturalizationRepository,
)

__version__ = "1.0.1+build.1"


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
def test_immigration_repositories_dunder_all_and_table_names(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify gda.repository.immigration.repository.__all__ and table name bindings."""
    assert imm_repo_mod.__all__ == sorted(imm_repo_mod.__all__)
    assert (
        ImmigrationManifestRepository(session_manager=seeded_session).table_name
        == "immigration_manifests"
    )
    assert (
        NaturalizationRepository(session_manager=seeded_session).table_name
        == "immigration_naturalizations"
    )


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: CRUD and specialized lookup queries for Manifest and Naturalization repos.
# ==============================================================================


@pytest.mark.integration
def test_immigration_manifest_and_naturalization_repositories(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify ImmigrationManifestRepository and NaturalizationRepository CRUD and queries."""
    man_repo = ImmigrationManifestRepository(session_manager=seeded_session)
    nat_repo = NaturalizationRepository(session_manager=seeded_session)

    manifest = ImmigrationManifestRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000031"),
        source_urn=SourceURN("URN:SRC:1882:US_PA:MAN_031"),
        record_type=SourceRecordType.PASSENGER_MANIFEST,
        description="Passenger Manifest of SS Vaderland",
        repository_id=RepositoryID("REP-000001"),
        audit=_audit(),
        port_of_arrival_raw="Philadelphia, PA",
        arrival_date=EventDate.from_dict("1882-05-14"),
        manifest_locator="NARA M425 Roll 102",
        port_of_arrival_id=LocationID("LOC-000001"),
        ship_name="SS Vaderland",
        passengers=(
            ManifestPassenger(
                full_name="Johann Lehman",
                line_number=4,
                individual_id=IndividualID("IND-000001"),
                sex=Sex.MALE,
                passage_class=ArrivalPassageClass.STEERAGE,
            ),
        ),
    )

    man_repo.upsert(manifest)
    assert man_repo.get_or_raise(manifest.source_id) == manifest
    assert len(man_repo.find_by_port_of_arrival("LOC-000001")) == 1
    assert len(man_repo.find_by_ship_name("SS Vaderland")) == 1
    assert len(man_repo.find_by_arrival_year_range(1880, 1885)) == 1
    assert len(man_repo.find_by_arrival_year_range(1890, 1895)) == 0

    nat = NaturalizationRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000032"),
        source_urn=SourceURN("URN:SRC:1888:US_PA:NAT_032"),
        record_type=SourceRecordType.PETITION_FOR_NATURALIZATION,
        description="Petition for Naturalization of John Lehman",
        repository_id=RepositoryID("REP-000001"),
        audit=_audit(),
        court_name="Court of Common Pleas of Cumberland County",
        docket_locator="Nat Docket B, p. 44",
        applicant_name_raw="John Lehman",
        event_date=EventDate.from_dict("1888-09-10"),
        court_location_id=LocationID("LOC-000001"),
        applicant_id=IndividualID("IND-000001"),
        stage=NaturalizationStage.PETITION,
        witnesses=(
            NaturalizationWitness(
                name="Mary Miller",
                individual_id=IndividualID("IND-000002"),
            ),
        ),
    )

    nat_repo.upsert(nat)
    assert nat_repo.get_or_raise(nat.source_id) == nat
    assert len(nat_repo.find_by_applicant("IND-000001")) == 1
    assert len(nat_repo.find_by_court_location("LOC-000001")) == 1
    assert len(nat_repo.find_by_event_year_range(1885, 1890)) == 1


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Non-matching ship name and year range queries return empty lists.
# ==============================================================================


@pytest.mark.integration
@pytest.mark.regression
def test_immigration_repositories_empty_query_results(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify Immigration repository filters return empty lists for non-matching values."""
    assert (
        ImmigrationManifestRepository(session_manager=seeded_session).find_by_ship_name("SS None")
        == []
    )
    assert (
        NaturalizationRepository(session_manager=seeded_session).find_by_event_year_range(
            1700, 1710
        )
        == []
    )


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Missing SourceID lookups raise RecordNotFoundError.
# ==============================================================================


@pytest.mark.integration
@pytest.mark.regression
def test_immigration_repositories_missing_id_raises_record_not_found(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify get_or_raise raises RecordNotFoundError on unknown Immigration SourceIDs."""
    with pytest.raises(RecordNotFoundError):
        ImmigrationManifestRepository(session_manager=seeded_session).get_or_raise(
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
