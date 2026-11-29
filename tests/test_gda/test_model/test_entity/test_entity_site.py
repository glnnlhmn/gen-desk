"""Path: tests/test_gda/test_model/test_entity/test_entity_site.py

Unit and regression test suite verifying Site entity contracts and mutators.

Operational Role:
    Exercises Site creation, factory coercion, location/address/coordinate
    composition, embedded Note container operations, copy-on-write mutators,
    serialization round-trips, and frozen immutability with 100% statement
    and branch coverage.
"""

from __future__ import annotations

from typing import Any

import pytest
from tests.test_gda.test_model.conftest import assert_model_frozen_attr
from tests.test_gda.test_model.test_entity.conftest import assert_frozen_and_dirty_cycle

from gda.core.enums.archival import NoteType
from gda.core.enums.site import SiteType
from gda.core.enums.vital import HistoricNameType
from gda.core.errors import ModelFormatError
from gda.model.atom.id import FactID, LocationID, NoteID, SiteID
from gda.model.base.address import Address
from gda.model.base.audit import AuditStamp
from gda.model.base.date import TimePeriod
from gda.model.base.geo import Coordinates
from gda.model.base.name import HistoricVariant, NameThing
from gda.model.base.note import Note
from gda.model.base.tombstone import Tombstone
from gda.model.entity.site import Site, SiteEntityModel

__version__ = "1.0.0+build.7"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Single smoke check verifying Site creation, alias, and properties.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_site_valid_creation_and_alias_equivalence(
    golden_site: Site,
    golden_audit: AuditStamp,
    golden_period: TimePeriod,
    golden_address: Address,
) -> None:
    """Verify Site instantiates with attributes and matches SiteEntityModel alias."""
    site = golden_site
    assert isinstance(site, SiteEntityModel)
    assert site.id == SiteID("SID-000001")
    assert site.audit == golden_audit
    assert site.created_at == golden_audit.created_at
    assert site.updated_at == golden_audit.updated_at
    assert site.name.canonical == "Old Bow Center Cemetery"
    assert site.canonical_name == "Old Bow Center Cemetery"
    assert site.category == SiteType.CEMETERY
    assert site.canonical_urn == "urn:gda:site:us:nh:merrimack:bow:old-bow-center-cemetery"
    assert site.location_id == LocationID("LOC-000004")
    assert site.address == golden_address
    assert site.coordinates is not None
    assert len(site.historical_names) == 1
    assert site.historical_names[0].raw == "Center Burying Ground"
    assert site.aliases == ["Town Hall Graveyard"]
    assert site.alternate_names == ["Town Hall Graveyard"]
    assert site.period == golden_period
    assert site.date_established == golden_period.start_date
    assert site.date_closed == golden_period.end_date
    assert site.is_active is False
    assert site.is_deprecated is False
    assert site.is_dirty is False
    assert str(site) == "Old Bow Center Cemetery [CEMETERY] (SID-000001)"
    assert "Site(" in repr(site)


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Defaults, factory creation, mutators, notes, and round-trips.
# ==============================================================================


@pytest.mark.unit
def test_site_defaults_and_factory_create(golden_audit: AuditStamp) -> None:
    """Verify Site defaults, URN trimming, and Site.create string/enum coercion."""
    site = Site(
        id=SiteID("SID-000002"),
        audit=golden_audit,
        name=NameThing.create(raw="Rural Meetinghouse Marker"),
        category=SiteType.LANDMARK,
        canonical_urn="  urn:gda:site:us:nh:bow:meetinghouse-marker  ",
        location_id=LocationID("LOC-000004"),
    )
    assert site.canonical_urn == "urn:gda:site:us:nh:bow:meetinghouse-marker"
    assert site.address is None
    assert site.coordinates is None
    assert site.historical_names == []
    assert site.aliases == []
    assert site.alternate_names == []
    assert site.period is None
    assert site.date_established is None
    assert site.date_closed is None
    assert site.is_active is True
    assert site.is_dirty is False

    created = Site.create(
        site_id="SID-000010",
        name="Concord Public Library",
        category="REPOSITORY",
        canonical_urn="urn:gda:site:us:nh:concord:library",
        location_id="LOC-000003",
        audit=golden_audit,
    )
    assert created.id == SiteID("SID-000010")
    assert created.canonical_name == "Concord Public Library"
    assert created.category == SiteType.REPOSITORY
    assert created.location_id == LocationID("LOC-000003")
    assert created.is_dirty is False


@pytest.mark.unit
def test_site_name_location_address_and_status_mutators(golden_site: Site) -> None:
    """Verify copy-on-write mutators and no-ops for Site fields."""
    # mark_clean / mark_dirty idempotence
    assert golden_site.mark_clean() is golden_site
    dirty = golden_site.mark_dirty()
    assert dirty.mark_dirty() is dirty

    hv = HistoricVariant.create(
        raw="First Parish Yard",
        name="First Parish Yard",
        historic_name_type=HistoricNameType.COLLOQUIAL,
    )
    next_name = NameThing.create(
        raw="Bow Center Cemetery",
        canonical="Bow Center Cemetery",
        historic=[hv],
    )
    updated_name = assert_frozen_and_dirty_cycle(
        golden_site,
        lambda s: s.update_name(next_name),
    )
    assert updated_name.canonical_name == "Bow Center Cemetery"
    assert updated_name.historical_names == [hv]
    assert updated_name.update_name(next_name) is updated_name

    # Alias add/remove + no-op
    with_alias = golden_site.add_alias("Old Cemetery")
    assert "Old Cemetery" in with_alias.aliases
    assert with_alias.add_alias("Old Cemetery") is with_alias
    without_alias = with_alias.remove_alias("Old Cemetery")
    assert "Old Cemetery" not in without_alias.aliases
    assert without_alias.remove_alias("Missing Alias") is without_alias

    # Historic variant add/remove + no-op
    with_hist = golden_site.add_historic_variant(
        raw="Old Burying Ground",
        name="Old Burying Ground",
        historic_name_type=HistoricNameType.HISTORICAL,
    )
    assert len(with_hist.historical_names) == 2
    without_hist = with_hist.remove_historic_variant("Old Burying Ground")
    assert len(without_hist.historical_names) == 1
    assert without_hist.remove_historic_variant("Absent Variant") is without_hist

    # Category, location, address, coordinates, and active status + no-ops
    re_cat = golden_site.update_category("CHURCH")
    assert re_cat.category == SiteType.CHURCH
    assert re_cat.update_category(SiteType.CHURCH) is re_cat

    moved = golden_site.update_location(LocationID("LOC-000003"))
    assert moved.location_id == LocationID("LOC-000003")
    assert moved.update_location("LOC-000003") is moved

    new_addr = Address.create(address_line_1="10 Main St", city="Concord", state="NH")
    with_addr = golden_site.update_address(new_addr)
    assert with_addr.address == new_addr
    assert with_addr.update_address(new_addr) is with_addr
    assert with_addr.update_address(None).address is None

    new_coords = Coordinates.create(43.205, -71.535)
    with_coords = golden_site.update_coordinates(new_coords)
    assert with_coords.coordinates == new_coords
    assert with_coords.update_coordinates(new_coords) is with_coords
    assert with_coords.update_coordinates(None).coordinates is None

    toggled = golden_site.update_active(True)
    assert toggled.is_active is True
    assert toggled.update_active(True) is toggled


@pytest.mark.unit
def test_site_period_urn_lifecycle_and_notes(
    golden_site: Site,
    six_note_bundle: list[Note],
    sample_note_id: NoteID,
    sample_timestamp: Any,
) -> None:
    """Verify Site period/URN updates, tombstone/audit lifecycle, and note operations."""
    new_period = TimePeriod.create("1730", "2026")
    with_period = golden_site.update_period(new_period)
    assert with_period.period == new_period
    assert with_period.update_period(new_period) is with_period
    assert with_period.update_period(None).period is None

    with_urn = golden_site.update_urn("urn:gda:site:us:nh:merrimack:bow:cemetery_v2")
    assert with_urn.canonical_urn == "urn:gda:site:us:nh:merrimack:bow:cemetery_v2"
    assert with_urn.update_urn("urn:gda:site:us:nh:merrimack:bow:cemetery_v2") is with_urn

    deprecated = golden_site.deprecate(
        superseded_by=SiteID("SID-000099"),
        timestamp=sample_timestamp,
    )
    assert deprecated.is_deprecated is True
    assert deprecated.superseded_by == SiteID("SID-000099")

    restored = deprecated.restore(timestamp=sample_timestamp)
    assert restored.is_deprecated is False
    assert restored.superseded_by is None

    touched = golden_site.touch(sample_timestamp)
    assert touched.updated_at == sample_timestamp

    site = golden_site
    for note in six_note_bundle:
        site = site.add_note(
            text=note.text,
            note_type=note.note_type,
            title=note.title,
            tags=list(note.tags),
        )

    assert site.has_notes is True
    assert site.note_count == 6
    assert site.get_note(sample_note_id) is not None
    assert site.get_note(NoteID("NOT-000999")) is None

    updated_note = site.update_note(sample_note_id, text="Updated site note")
    fetched_note = updated_note.get_note(sample_note_id)
    assert fetched_note is not None
    assert fetched_note.text == "Updated site note"
    assert site.update_note(NoteID("NOT-000999"), text="No-op") is site

    assert len(site.find_notes(note_type=NoteType.DISCREPANCY)) == 2

    deleted = site.delete_note(sample_note_id)
    assert deleted.note_count == 5
    assert deleted.delete_note(NoteID("NOT-000999")) is deleted


@pytest.mark.unit
def test_site_dict_and_json_serialization_round_trip(
    golden_site: Site,
    golden_audit: AuditStamp,
    golden_address: Address,
    golden_period: TimePeriod,
    sample_coords: Coordinates,
) -> None:
    """Verify full, minimal, and pre-typed dict/JSON serialization round-trips."""
    payload = golden_site.to_dict()
    assert Site.from_dict(payload) == golden_site

    json_str = golden_site.to_json()
    assert Site.from_json(json_str) == golden_site

    # Minimal Site without optional address, coordinates, or period
    minimal = Site.create(
        site_id="SID-000002",
        name="Town Hall",
        category=SiteType.GOVERNMENT,
        canonical_urn="urn:gda:site:us:nh:bow:town-hall",
        location_id="LOC-000004",
        audit=golden_audit,
    )
    min_dict = minimal.to_dict()
    assert "address" not in min_dict
    assert "coordinates" not in min_dict
    assert "period" not in min_dict
    assert Site.from_dict(min_dict) == minimal

    # Pre-typed Address / Coordinates / TimePeriod and empty period dict in from_dict
    pretyped_payload: dict[str, Any] = {
        **min_dict,
        "address": golden_address,
        "coordinates": sample_coords,
        "period": golden_period,
    }
    restored_pretyped = Site.from_dict(pretyped_payload)
    assert restored_pretyped.address == golden_address
    assert restored_pretyped.coordinates == sample_coords
    assert restored_pretyped.period == golden_period

    empty_period_payload: dict[str, Any] = {**min_dict, "period": {}}
    assert Site.from_dict(empty_period_payload).period is None


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Invalid IDs/URNs, mutator errors, and bad payloads.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_site_validation_mutator_and_deserializer_errors(
    golden_site: Site, golden_audit: AuditStamp, failure_note_blank_text: str
) -> None:
    """Verify Site rejects invalid URN/IDs, blank mutator inputs, and bad payloads."""
    with pytest.raises(ModelFormatError):
        Site.create(
            site_id="SID-000001",
            name="Bad URN Site",
            category=SiteType.CHURCH,
            canonical_urn="not-a-urn",
            location_id="LOC-000004",
            audit=golden_audit,
        )

    with pytest.raises(ModelFormatError, match="empty or whitespace"):
        Site.create(
            site_id="SID-000001",
            name="   ",
            category=SiteType.CHURCH,
            canonical_urn="urn:gda:site:us:nh:bow:church",
            location_id="LOC-000004",
            audit=golden_audit,
        )

    with pytest.raises(TypeError, match="NameThing or str"):
        Site.create(
            site_id="SID-000001",
            name=123,  # type: ignore[arg-type]
            category=SiteType.CHURCH,
            canonical_urn="urn:gda:site:us:nh:bow:church",
            location_id="LOC-000004",
            audit=golden_audit,
        )

    with pytest.raises(TypeError, match="SiteID"):
        Site(
            id=FactID("FID-000001"),  # type: ignore[arg-type]
            audit=golden_audit,
            name=NameThing.create(raw="Site"),
            category=SiteType.CHURCH,
            canonical_urn="urn:gda:site:us:nh:bow:church",
            location_id=LocationID("LOC-000004"),
        )

    bypassed_id = SiteID("SID-000001")
    object.__setattr__(bypassed_id, "value", "SID-1234567")
    with pytest.raises(ModelFormatError, match="Invalid SiteID format"):
        Site(
            id=bypassed_id,
            audit=golden_audit,
            name=NameThing.create(raw="Site"),
            category=SiteType.CHURCH,
            canonical_urn="urn:gda:site:us:nh:bow:church",
            location_id=LocationID("LOC-000004"),
        )

    with pytest.raises(ModelFormatError, match="superseded by itself"):
        Site(
            id=SiteID("SID-000001"),
            audit=golden_audit,
            name=NameThing.create(raw="Site"),
            category=SiteType.CHURCH,
            canonical_urn="urn:gda:site:us:nh:bow:church",
            location_id=LocationID("LOC-000004"),
            tombstone=Tombstone[SiteID](
                is_deprecated=True,
                superseded_by=SiteID("SID-000001"),
            ),
        )

    with pytest.raises(ModelFormatError):
        golden_site.add_alias(failure_note_blank_text)

    with pytest.raises(ModelFormatError):
        golden_site.update_urn(" ")

    with pytest.raises(ModelFormatError):
        Site.from_dict("not-a-dict")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="id"):
        Site.from_dict({})

    with pytest.raises(ModelFormatError, match="name"):
        Site.from_dict({"id": "SID-000001"})

    with pytest.raises(ModelFormatError, match="category"):
        Site.from_dict({"id": "SID-000001", "name": "Site"})

    with pytest.raises(ModelFormatError, match="location_id"):
        Site.from_dict({"id": "SID-000001", "name": "Site", "category": "CHURCH"})

    with pytest.raises(ModelFormatError):
        Site.from_json("{corrupt-json")


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Frozen immutability and tombstone superseded_by type guard.
# ==============================================================================


@pytest.mark.integrity
@pytest.mark.unit
def test_site_immutability_and_tombstone_type_guard(
    golden_site: Site, golden_audit: AuditStamp
) -> None:
    """Verify Site is frozen and rejects mismatched tombstone superseded_by types."""
    assert_model_frozen_attr(golden_site, "name", NameThing.create(raw="Renamed Landmark"))
    assert_model_frozen_attr(golden_site, "canonical_urn", "urn:gda:site:us:nh:bow:mutated")

    bad_tombstone = Tombstone[LocationID](
        is_deprecated=True,
        superseded_by=LocationID("LOC-000001"),
    )
    with pytest.raises(TypeError):
        Site(
            id=SiteID("SID-000001"),
            audit=golden_audit,
            name=NameThing.create(raw="Site"),
            category=SiteType.CHURCH,
            canonical_urn="urn:gda:site:us:nh:bow:church",
            location_id=LocationID("LOC-000004"),
            tombstone=bad_tombstone,  # type: ignore[arg-type]
        )
