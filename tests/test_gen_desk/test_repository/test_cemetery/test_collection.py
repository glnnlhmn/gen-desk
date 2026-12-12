"""Path: tests/test_gen_desk/test_repository/test_cemetery/test_collection.py

Unit and integration tests for Cemetery domain collections.

Operational Role:
    1:1 verification suite for src/gda/repository/cemetery/collection.py.
    Validates secondary index buckets, in-memory edit re-indexing, and
    GDAJsonIO export/import round-trips across CemeteryMarkerCollection and
    CemeteryRegistryCollection.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest

import gen_desk.repository.cemetery.collection as cem_coll_mod
from gen_desk.core.enums.site import MarkerCondition, MarkerMaterial, MarkerType
from gen_desk.core.enums.sources import SourceRecordType
from gen_desk.db.session import DatabaseSessionManager
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import LocationID, RepositoryID, SiteID, SourceID
from gen_desk.model.atom.urn import SourceURN
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.source.cemetery.marker import CemeteryMarkerRecord, MarkerInterment
from gen_desk.model.source.cemetery.registry import (
    CemeteryPlotEntry,
    CemeteryRegistryRecord,
    RegistryInterment,
)
from gen_desk.repository.cemetery.collection import (
    CemeteryMarkerCollection,
    CemeteryRegistryCollection,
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
def test_cemetery_collections_dunder_all_and_init(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify gda.repository.cemetery.collection.__all__ and empty collection init."""
    assert cem_coll_mod.__all__ == sorted(cem_coll_mod.__all__)
    assert len(CemeteryMarkerCollection.from_database(seeded_session)) == 0
    assert len(CemeteryRegistryCollection.from_database(seeded_session)) == 0


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Secondary index buckets and edit re-indexing for Marker and Registry collections.
# ==============================================================================


@pytest.mark.unit
def test_cemetery_marker_and_registry_collections_indexing_and_edit(
    seeded_session: DatabaseSessionManager,
) -> None:
    """Verify secondary index buckets and edit() re-indexing for Cemetery collections."""
    mrk_coll = CemeteryMarkerCollection(
        repository=CemeteryMarkerCollection.from_database(seeded_session).repository
    )
    mrk = CemeteryMarkerRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000105"),
        source_urn=SourceURN("URN:SRC:2020:US_PA:MRK105"),
        record_type=SourceRecordType.CEMETERY_MARKER,
        description="Marker",
        repository_id=RepositoryID("REP-000001"),
        audit=_audit(),
        cemetery_name_raw="Zion",
        cemetery_site_id=SiteID("SID-000001"),
        location_id=LocationID("LOC-000001"),
        marker_type=MarkerType.UPRIGHT_HEADSTONE,
        material=MarkerMaterial.GRANITE,
        physical_condition=MarkerCondition.SOUND,
        interments=(MarkerInterment.create(inscribed_name="John Lehman"),),
    )
    mrk_coll.add(mrk)
    assert len(mrk_coll.find_by_cemetery_site("SID-000001")) == 1
    assert len(mrk_coll.find_by_location("LOC-000001")) == 1
    mrk_coll.edit(mrk.source_id, cemetery_site_id=None, location_id=None)
    assert len(mrk_coll.find_by_cemetery_site("SID-000001")) == 0
    mrk_coll.edit(mrk.source_id, description="Marker None Branch")
    mrk_coll.add(
        dataclasses.replace(
            mrk,
            source_id=SourceID("00000000-0000-4000-8000-000000000305"),
            source_urn=SourceURN("URN:SRC:2020:US_PA:MRK305"),
            cemetery_site_id=None,
            location_id=None,
        )
    )
    assert len(mrk_coll) == 2

    reg_coll = CemeteryRegistryCollection(
        repository=CemeteryRegistryCollection.from_database(seeded_session).repository
    )
    reg = CemeteryRegistryRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000106"),
        source_urn=SourceURN("URN:SRC:1930:US_PA:REG106"),
        record_type=SourceRecordType.REGISTER_ENTRY,
        description="Registry",
        repository_id=RepositoryID("REP-000001"),
        audit=_audit(),
        cemetery_site_id=SiteID("SID-000001"),
        cemetery_name_raw="Zion",
        location_id=LocationID("LOC-000001"),
        plots=(
            CemeteryPlotEntry(
                plot_locator="Lot 1",
                interments=(RegistryInterment(inscribed_name="John Lehman"),),
            ),
        ),
    )
    reg_coll.add(reg)
    assert len(reg_coll.find_by_cemetery_site("SID-000001")) == 1
    assert len(reg_coll.find_by_location("LOC-000001")) == 1
    reg_coll.edit(reg.source_id, location_id=None)
    assert len(reg_coll.find_by_location("LOC-000001")) == 0
    reg_coll.edit(reg.source_id, description="Registry None Branch")
    reg_coll.add(
        dataclasses.replace(
            reg,
            source_id=SourceID("00000000-0000-4000-8000-000000000306"),
            source_urn=SourceURN("URN:SRC:1930:US_PA:REG306"),
            location_id=None,
        )
    )
    assert len(reg_coll) == 2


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
# Note: JSON export/import round-trips for Cemetery collections.
# ==============================================================================


@pytest.mark.integration
def test_cemetery_collections_json_export_import_roundtrip(
    seeded_session: DatabaseSessionManager,
    tmp_path: Path,
) -> None:
    """Verify GDAJsonIO export and import round-trips for Cemetery collections."""
    mrk_coll = CemeteryMarkerCollection.from_database(seeded_session)
    mrk = CemeteryMarkerRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000105"),
        source_urn=SourceURN("URN:SRC:2020:US_PA:MRK105"),
        record_type=SourceRecordType.CEMETERY_MARKER,
        description="Marker",
        repository_id=RepositoryID("REP-000001"),
        audit=_audit(),
        cemetery_name_raw="Zion",
        cemetery_site_id=SiteID("SID-000001"),
        location_id=LocationID("LOC-000001"),
        marker_type=MarkerType.UPRIGHT_HEADSTONE,
        material=MarkerMaterial.GRANITE,
        physical_condition=MarkerCondition.SOUND,
        interments=(MarkerInterment.create(inscribed_name="John Lehman"),),
    )
    mrk_coll.add(mrk)
    p_mrk = tmp_path / "mrk.json"
    assert mrk_coll.export_file(p_mrk) == 1
    assert CemeteryMarkerCollection().import_file(p_mrk) == 1

    reg_coll = CemeteryRegistryCollection.from_database(seeded_session)
    reg = CemeteryRegistryRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000106"),
        source_urn=SourceURN("URN:SRC:1930:US_PA:REG106"),
        record_type=SourceRecordType.REGISTER_ENTRY,
        description="Registry",
        repository_id=RepositoryID("REP-000001"),
        audit=_audit(),
        cemetery_site_id=SiteID("SID-000001"),
        cemetery_name_raw="Zion",
        location_id=LocationID("LOC-000001"),
        plots=(
            CemeteryPlotEntry(
                plot_locator="Lot 1",
                interments=(RegistryInterment(inscribed_name="John Lehman"),),
            ),
        ),
    )
    reg_coll.add(reg)
    p_reg = tmp_path / "reg.json"
    assert reg_coll.export_file(p_reg) == 1
    assert CemeteryRegistryCollection().import_file(p_reg) == 1


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Placeholder group for invariant parity.
# ==============================================================================
