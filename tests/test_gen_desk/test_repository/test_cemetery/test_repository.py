"""Path: tests/test_gen_desk/test_repository/test_cemetery/test_repository.py

Unit, integration, and regression tests for Cemetery domain SQLite repositories.

Operational Role:
    1:1 verification suite for src/gda/repository/cemetery/repository.py.
    Validates CRUD and specialized analytical queries across
    CemeteryMarkerRepository and CemeteryRegistryRepository.
"""

from __future__ import annotations

import pytest

import gen_desk.repository.cemetery.repository as cem_repo_mod
from gen_desk.core.enums.site import MarkerCondition, MarkerMaterial, MarkerType
from gen_desk.core.enums.sources import SourceRecordType
from gen_desk.db.session import DatabaseSessionManager
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import (
    IndividualID,
    LocationID,
    RepositoryID,
    SiteID,
    SourceID,
)
from gen_desk.model.atom.urn import SourceURN
from gen_desk.model.atom.year import HistoricalYear
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.source.cemetery.marker import CemeteryMarkerRecord, MarkerInterment
from gen_desk.model.source.cemetery.registry import (
    CemeteryPlotEntry,
    CemeteryRegistryRecord,
    RegistryInterment,
)
from gen_desk.repository.cemetery.repository import (
    CemeteryMarkerRepository,
    CemeteryRegistryRepository,
)
from gen_desk.repository.errors import RecordNotFoundError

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
def test_cemetery_repositories_dunder_all_and_table_names(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify gda.repository.cemetery.repository.__all__ and table name bindings."""
    assert cem_repo_mod.__all__ == sorted(cem_repo_mod.__all__)
    assert CemeteryMarkerRepository(session_manager=seeded_session).table_name == "cemetery_markers"
    assert (
        CemeteryRegistryRepository(session_manager=seeded_session).table_name
        == "cemetery_registries"
    )


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: CRUD and specialized analytical queries for Marker and Registry repositories.
# ==============================================================================


@pytest.mark.integration
def test_cemetery_marker_and_registry_repositories_crud_and_queries(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify CemeteryMarkerRepository and CemeteryRegistryRepository CRUD and queries."""
    marker_repo = CemeteryMarkerRepository(session_manager=seeded_session)
    reg_repo = CemeteryRegistryRepository(session_manager=seeded_session)

    marker = CemeteryMarkerRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000006"),
        source_urn=SourceURN("URN:SRC:2020:US_PA:MRK006"),
        record_type=SourceRecordType.CEMETERY_MARKER,
        description="Headstone of John Lehman",
        repository_id=RepositoryID("REP-000001"),
        audit=_audit(),
        cemetery_name_raw="Zion Lutheran Cemetery",
        cemetery_site_id=SiteID("SID-000001"),
        location_id=LocationID("LOC-000001"),
        plot_location="Sec A Lot 12",
        findagrave_id="FAG-123456",
        marker_type=MarkerType.UPRIGHT_HEADSTONE,
        material=MarkerMaterial.GRANITE,
        physical_condition=MarkerCondition.SOUND,
        survey_date=EventDate.from_dict("2020"),
        interments=(
            MarkerInterment(
                inscribed_name="John Lehman",
                individual_id=IndividualID("IND-000001"),
            ),
        ),
    )
    marker_repo.upsert(marker)
    assert marker_repo.get_or_raise(marker.source_id) == marker
    assert len(marker_repo.find_by_cemetery_site("SID-000001")) == 1
    assert len(marker_repo.find_by_location("LOC-000001")) == 1
    assert len(marker_repo.find_by_findagrave_id("FAG-123456")) == 1

    registry = CemeteryRegistryRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000007"),
        source_urn=SourceURN("URN:SRC:1930:US_PA:REG007"),
        record_type=SourceRecordType.REGISTER_ENTRY,
        description="Zion Lutheran Sexton Plot Ledger",
        repository_id=RepositoryID("REP-000001"),
        audit=_audit(),
        cemetery_site_id=SiteID("SID-000001"),
        cemetery_name_raw="Zion Lutheran Cemetery",
        location_id=LocationID("LOC-000001"),
        sexton_or_custodian="H. Schmidt",
        survey_date=EventDate.from_dict("1930-05"),
        plots=(
            CemeteryPlotEntry(
                plot_locator="Sec A Lot 12",
                marker_source_id=SourceID("00000000-0000-4000-8000-000000000006"),
                condition=MarkerCondition.SOUND,
                interments=(
                    RegistryInterment(
                        inscribed_name="John Lehman",
                        individual_id=IndividualID("IND-000001"),
                        birth_year=HistoricalYear(1852),
                        death_year=HistoricalYear(1922),
                    ),
                ),
            ),
        ),
    )
    reg_repo.upsert(registry)
    assert reg_repo.get_or_raise(registry.source_id) == registry
    assert len(reg_repo.find_by_cemetery_site("SID-000001")) == 1
    assert len(reg_repo.find_by_location("LOC-000001")) == 1


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Non-matching Find-A-Grave and site filters return empty lists.
# ==============================================================================


@pytest.mark.integration
@pytest.mark.regression
def test_cemetery_repositories_empty_query_results(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify cemetery repository filters return empty lists for non-matching values."""
    assert (
        CemeteryMarkerRepository(session_manager=seeded_session).find_by_findagrave_id("FAG-000")
        == []
    )
    assert (
        CemeteryRegistryRepository(session_manager=seeded_session).find_by_location("LOC-999999")
        == []
    )


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Missing SourceID lookups raise RecordNotFoundError.
# ==============================================================================


@pytest.mark.integration
@pytest.mark.regression
def test_cemetery_repositories_missing_id_raises_record_not_found(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify get_or_raise raises RecordNotFoundError on unknown SourceIDs."""
    with pytest.raises(RecordNotFoundError):
        CemeteryMarkerRepository(session_manager=seeded_session).get_or_raise(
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
