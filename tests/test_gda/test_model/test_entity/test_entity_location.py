"""Path: tests/test_gda/test_model/test_entity/test_entity_location.py

Unit and regression test suite verifying Location and jurisdictional primitives.

Operational Role:
    Exercises Location creation, factory coercion, jurisdictional hierarchy and
    self-referential guards, URN formatting, embedded Note container operations,
    copy-on-write mutators, serialization round-trips, and frozen immutability
    with 100% statement and branch coverage.
"""

from __future__ import annotations

from typing import Any

import pytest
from tests.test_gda.test_model.conftest import assert_model_frozen_attr
from tests.test_gda.test_model.test_entity.conftest import assert_frozen_and_dirty_cycle

from gda.core.enums.archival import NoteType
from gda.core.enums.location import JurisdictionCategory
from gda.core.enums.vital import HistoricNameType
from gda.core.errors import ModelFormatError
from gda.model.atom.id import FactID, LocationID, NoteID, SiteID
from gda.model.base.audit import AuditStamp
from gda.model.base.date import TimePeriod
from gda.model.base.geo import Coordinates
from gda.model.base.name import HistoricVariant, NameThing
from gda.model.base.note import Note
from gda.model.base.tombstone import Tombstone
from gda.model.entity.location import Location

__version__ = "1.0.0+build.7"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Single smoke check verifying Location creation and core accessors.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_location_valid_creation_and_properties(
    sample_location: Location, golden_audit: AuditStamp, sample_period: TimePeriod
) -> None:
    """Verify Location instantiates with domain attributes and delegated properties."""
    loc = sample_location
    assert loc.id == LocationID("LOC-000004")
    assert loc.audit == golden_audit
    assert loc.created_at == golden_audit.created_at
    assert loc.updated_at == golden_audit.updated_at
    assert loc.canonical_name == "Bow"
    assert loc.name.canonical == "Bow"
    assert loc.name.raw == "Bow"
    assert loc.category == JurisdictionCategory.CIVIL_TOWNSHIP
    assert loc.canonical_urn == "urn:gda:loc:us:nh:merrimack:bow"
    assert loc.parent_id == LocationID("LOC-000003")
    assert len(loc.historical_names) == 1
    assert loc.historical_names[0].raw == "Bow Mills"
    assert loc.aliases == ["Bow Town"]
    assert loc.alternate_names == ["Bow Town"]
    assert loc.is_primary_local_authority is True
    assert loc.is_unincorporated is False
    assert loc.period == sample_period
    assert loc.coordinates is not None
    assert loc.is_deprecated is False
    assert loc.is_dirty is False
    assert loc.category_rank == 40
    assert loc.sort_key == (40, "bow")
    assert str(loc) == "Bow [CIVIL_TOWNSHIP] (LOC-000004)"
    assert "Location(" in repr(loc)


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Ranks, factory construction, mutators, note operations, and round-trips.
# ==============================================================================


@pytest.mark.unit
def test_jurisdiction_category_administrative_ranks() -> None:
    """Verify JurisdictionCategory enum values and administrative rank ordering."""
    assert JurisdictionCategory.COUNTRY.administrative_rank == 10
    assert JurisdictionCategory.STATOID.administrative_rank == 20
    assert JurisdictionCategory.COUNTY_EQUIVALENT.administrative_rank == 30
    assert JurisdictionCategory.CIVIL_TOWNSHIP.administrative_rank == 40
    assert JurisdictionCategory.MUNICIPALITY.administrative_rank == 50
    assert JurisdictionCategory.UNINCORPORATED_PLACE.administrative_rank == 60
    assert JurisdictionCategory.SPECIAL_DISTRICT.administrative_rank == 70


@pytest.mark.unit
def test_location_factory_string_and_namething_inputs(golden_audit: AuditStamp) -> None:
    """Verify Location.create accepts plain string names, URN trimming, and NameThing."""
    loc = Location.create(
        location_id="LOC-000010",
        name="Concord",
        category=JurisdictionCategory.MUNICIPALITY,
        canonical_urn="  urn:gda:loc:us:nh:concord  ",
        audit=golden_audit,
    )
    assert loc.id == LocationID("LOC-000010")
    assert isinstance(loc.name, NameThing)
    assert loc.canonical_name == "Concord"
    assert loc.canonical_urn == "urn:gda:loc:us:nh:concord"
    assert loc.aliases == []
    assert loc.historical_names == []
    assert loc.is_dirty is False

    # Direct init with untrimmed URN triggers __post_init__ normalization
    direct = Location(
        id=LocationID("LOC-000012"),
        audit=golden_audit,
        name=NameThing.create(raw="Hooksett"),
        category=JurisdictionCategory.CIVIL_TOWNSHIP,
        canonical_urn="  urn:gda:loc:us:nh:merrimack:hooksett  ",
    )
    assert direct.canonical_urn == "urn:gda:loc:us:nh:merrimack:hooksett"

    custom_name = NameThing.create(
        raw="Penacook",
        canonical="Penacook Village",
        aliases=["Boscawen Intervale"],
    )
    loc_obj = Location.create(
        location_id="LOC-000011",
        name=custom_name,
        category="UNINCORPORATED_PLACE",
        canonical_urn="urn:gda:loc:us:nh:merrimack:penacook",
        parent_id="LOC-000003",
        is_unincorporated=True,
        audit=golden_audit,
    )
    assert loc_obj.name == custom_name
    assert loc_obj.canonical_name == "Penacook Village"
    assert loc_obj.category == JurisdictionCategory.UNINCORPORATED_PLACE
    assert loc_obj.parent_id == LocationID("LOC-000003")
    assert loc_obj.is_unincorporated is True


@pytest.mark.unit
def test_location_name_alias_historic_and_category_mutators(sample_location: Location) -> None:
    """Verify copy-on-write name, alias, historic variant, category, and flag mutators."""
    # mark_clean / mark_dirty idempotence
    assert sample_location.mark_clean() is sample_location
    dirty = sample_location.mark_dirty()
    assert dirty.mark_dirty() is dirty

    hv = HistoricVariant.create(
        raw="Upper Falls",
        name="Upper Falls",
        historic_name_type=HistoricNameType.COLLOQUIAL,
    )
    next_name = NameThing.create(
        raw="Town of Bow",
        canonical="Town of Bow",
        historic=[hv],
    )
    updated_name = assert_frozen_and_dirty_cycle(
        sample_location,
        lambda loc: loc.update_name(next_name),
    )
    assert updated_name.canonical_name == "Town of Bow"
    assert updated_name.historical_names == [hv]
    assert updated_name.update_name(next_name) is updated_name

    # Alias add/remove + no-op
    with_alias = sample_location.add_alias("Bow Landing")
    assert "Bow Landing" in with_alias.aliases
    assert with_alias.add_alias("Bow Landing") is with_alias
    without_alias = with_alias.remove_alias("Bow Landing")
    assert "Bow Landing" not in without_alias.aliases
    assert without_alias.remove_alias("Missing Alias") is without_alias

    # Historic variant add/remove + no-op
    with_hist = sample_location.add_historic_variant(
        raw="Bow Plantation",
        name="Bow Plantation",
        historic_name_type=HistoricNameType.HISTORICAL,
    )
    assert len(with_hist.historical_names) == 2
    without_hist = with_hist.remove_historic_variant("Bow Plantation")
    assert len(without_hist.historical_names) == 1
    assert without_hist.remove_historic_variant("Absent Variant") is without_hist

    # Category, authority, and unincorporated flags + no-ops
    re_cat = sample_location.update_category("MUNICIPALITY")
    assert re_cat.category == JurisdictionCategory.MUNICIPALITY
    assert re_cat.update_category(JurisdictionCategory.MUNICIPALITY) is re_cat

    auth_off = sample_location.update_authority(False)
    assert auth_off.is_primary_local_authority is False
    assert auth_off.update_authority(False) is auth_off

    uninc_on = sample_location.update_unincorporated(True)
    assert uninc_on.is_unincorporated is True
    assert uninc_on.update_unincorporated(True) is uninc_on


@pytest.mark.unit
def test_location_hierarchy_and_lineage_mutators(sample_location: Location) -> None:
    """Verify parent, predecessor, and successor mutators and no-ops."""
    reparented = sample_location.update_parent(LocationID("LOC-000002"))
    assert reparented.parent_id == LocationID("LOC-000002")
    assert reparented.update_parent("LOC-000002") is reparented
    assert reparented.update_parent(None).parent_id is None

    with_pred = sample_location.add_predecessor("LOC-000020")
    assert with_pred.predecessor_ids == [LocationID("LOC-000020")]
    assert with_pred.add_predecessor(LocationID("LOC-000020")) is with_pred
    without_pred = with_pred.remove_predecessor("LOC-000020")
    assert without_pred.predecessor_ids == []
    assert without_pred.remove_predecessor("LOC-000099") is without_pred

    with_succ = sample_location.add_successor("LOC-000030")
    assert with_succ.successor_ids == [LocationID("LOC-000030")]
    assert with_succ.add_successor(LocationID("LOC-000030")) is with_succ
    without_succ = with_succ.remove_successor("LOC-000030")
    assert without_succ.successor_ids == []
    assert without_succ.remove_successor("LOC-000099") is without_succ


@pytest.mark.unit
def test_location_period_coordinates_urn_and_lifecycle_mutators(
    sample_location: Location,
    sample_timestamp: Any,
) -> None:
    """Verify period, coordinates, URN, and tombstone/audit lifecycle mutators."""
    new_period = TimePeriod.create("1727", "2026")
    with_period = sample_location.update_period(new_period)
    assert with_period.period == new_period
    assert with_period.update_period(new_period) is with_period
    assert with_period.update_period(None).period is None

    new_coords = Coordinates.create(43.2000, -71.5000)
    with_coords = sample_location.update_coordinates(new_coords)
    assert with_coords.coordinates == new_coords
    assert with_coords.update_coordinates(new_coords) is with_coords
    assert with_coords.update_coordinates(None).coordinates is None

    with_urn = sample_location.update_urn("urn:gda:loc:us:nh:merrimack:bow_updated")
    assert with_urn.canonical_urn == "urn:gda:loc:us:nh:merrimack:bow_updated"
    assert with_urn.update_urn("urn:gda:loc:us:nh:merrimack:bow_updated") is with_urn

    deprecated = sample_location.deprecate(
        superseded_by=LocationID("LOC-000099"),
        timestamp=sample_timestamp,
    )
    assert deprecated.is_deprecated is True
    assert deprecated.superseded_by == LocationID("LOC-000099")

    restored = deprecated.restore(timestamp=sample_timestamp)
    assert restored.is_deprecated is False
    assert restored.superseded_by is None

    touched = sample_location.touch(sample_timestamp)
    assert touched.updated_at == sample_timestamp


@pytest.mark.unit
def test_location_embedded_notes_crud_and_search(
    sample_location: Location,
    six_note_bundle: list[Note],
    sample_note_id: NoteID,
) -> None:
    """Verify add_note, update_note, delete_note, get_note, and find_notes on Location."""
    loc = sample_location
    for note in six_note_bundle:
        loc = loc.add_note(
            text=note.text,
            note_type=note.note_type,
            title=note.title,
            tags=list(note.tags),
        )

    assert loc.has_notes is True
    assert loc.note_count == 6
    assert loc.get_note(sample_note_id) is not None
    assert loc.get_note(NoteID("NOT-000999")) is None

    updated = loc.update_note(sample_note_id, text="Updated town note", tags=["updated"])
    assert updated.get_note(sample_note_id) is not None
    assert updated.get_note(sample_note_id).text == "Updated town note"  # type: ignore[union-attr]
    assert loc.update_note(NoteID("NOT-000999"), text="No-op") is loc

    matches = loc.find_notes(note_type=NoteType.RESEARCH, tag="census", sort_by="title")
    assert len(matches) == 2

    deleted = loc.delete_note(sample_note_id)
    assert deleted.note_count == 5
    assert deleted.delete_note(NoteID("NOT-000999")) is deleted


@pytest.mark.unit
def test_location_dict_and_json_serialization_round_trip(
    sample_location: Location,
    golden_audit: AuditStamp,
    sample_period: TimePeriod,
    sample_coords: Coordinates,
) -> None:
    """Verify full, minimal, and pre-typed dict/JSON serialization round-trips."""
    payload = sample_location.to_dict()
    assert Location.from_dict(payload) == sample_location

    json_str = sample_location.to_json()
    assert Location.from_json(json_str) == sample_location

    # Minimal Location without optional parent_id, period, or coordinates
    minimal = Location.create(
        location_id="LOC-000001",
        name="United States",
        category=JurisdictionCategory.COUNTRY,
        canonical_urn="urn:gda:loc:us",
        audit=golden_audit,
    )
    min_dict = minimal.to_dict()
    assert "parent_id" not in min_dict
    assert "period" not in min_dict
    assert "coordinates" not in min_dict
    assert Location.from_dict(min_dict) == minimal

    # Pre-typed TimePeriod / Coordinates and empty period dict in from_dict
    pretyped_payload: dict[str, Any] = {
        **min_dict,
        "period": sample_period,
        "coordinates": sample_coords,
    }
    restored_pretyped = Location.from_dict(pretyped_payload)
    assert restored_pretyped.period == sample_period
    assert restored_pretyped.coordinates == sample_coords

    empty_period_payload: dict[str, Any] = {**min_dict, "period": {}}
    assert Location.from_dict(empty_period_payload).period is None


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Self-references, duplicate IDs, invalid IDs/URNs, and bad payloads.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_location_validation_and_relational_errors(
    sample_location: Location, golden_audit: AuditStamp
) -> None:
    """Verify Location rejects self-references, duplicates, bad IDs, and bad URNs."""
    with pytest.raises(ModelFormatError, match="own parent"):
        Location(
            id=LocationID("LOC-000004"),
            audit=golden_audit,
            name=NameThing.create(raw="Bow"),
            category=JurisdictionCategory.CIVIL_TOWNSHIP,
            canonical_urn="urn:gda:loc:us:nh:merrimack:bow",
            parent_id=LocationID("LOC-000004"),
            tombstone=Tombstone[LocationID](),
        )

    with pytest.raises(ModelFormatError, match="predecessor_ids"):
        Location(
            id=LocationID("LOC-000004"),
            audit=golden_audit,
            name=NameThing.create(raw="Bow"),
            category=JurisdictionCategory.CIVIL_TOWNSHIP,
            canonical_urn="urn:gda:loc:us:nh:merrimack:bow",
            predecessor_ids=[LocationID("LOC-000004")],
        )

    with pytest.raises(ModelFormatError, match="successor_ids"):
        Location(
            id=LocationID("LOC-000004"),
            audit=golden_audit,
            name=NameThing.create(raw="Bow"),
            category=JurisdictionCategory.CIVIL_TOWNSHIP,
            canonical_urn="urn:gda:loc:us:nh:merrimack:bow",
            successor_ids=[LocationID("LOC-000004")],
        )

    with pytest.raises(ModelFormatError, match="Duplicate entries found in predecessor_ids"):
        Location(
            id=LocationID("LOC-000004"),
            audit=golden_audit,
            name=NameThing.create(raw="Bow"),
            category=JurisdictionCategory.CIVIL_TOWNSHIP,
            canonical_urn="urn:gda:loc:us:nh:merrimack:bow",
            predecessor_ids=[LocationID("LOC-000002"), LocationID("LOC-000002")],
        )

    with pytest.raises(ModelFormatError, match="Duplicate entries found in successor_ids"):
        Location(
            id=LocationID("LOC-000004"),
            audit=golden_audit,
            name=NameThing.create(raw="Bow"),
            category=JurisdictionCategory.CIVIL_TOWNSHIP,
            canonical_urn="urn:gda:loc:us:nh:merrimack:bow",
            successor_ids=[LocationID("LOC-000005"), LocationID("LOC-000005")],
        )

    with pytest.raises(ModelFormatError, match="superseded by itself"):
        Location(
            id=LocationID("LOC-000004"),
            audit=golden_audit,
            name=NameThing.create(raw="Bow"),
            category=JurisdictionCategory.CIVIL_TOWNSHIP,
            canonical_urn="urn:gda:loc:us:nh:merrimack:bow",
            tombstone=Tombstone[LocationID](
                is_deprecated=True,
                superseded_by=LocationID("LOC-000004"),
            ),
        )

    with pytest.raises(ModelFormatError, match="canonical_urn"):
        Location.create(
            location_id="LOC-000004",
            name="Bow",
            category=JurisdictionCategory.CIVIL_TOWNSHIP,
            canonical_urn="invalid-urn",
            audit=golden_audit,
        )

    with pytest.raises(ModelFormatError, match="empty or whitespace"):
        Location.create(
            location_id="LOC-000004",
            name="   ",
            category=JurisdictionCategory.CIVIL_TOWNSHIP,
            canonical_urn="urn:gda:loc:us:nh:merrimack:bow",
            audit=golden_audit,
        )

    with pytest.raises(TypeError, match="NameThing or str"):
        Location.create(
            location_id="LOC-000004",
            name=123,  # type: ignore[arg-type]
            category=JurisdictionCategory.CIVIL_TOWNSHIP,
            canonical_urn="urn:gda:loc:us:nh:merrimack:bow",
            audit=golden_audit,
        )

    with pytest.raises(TypeError, match="LocationID"):
        Location(
            id=FactID("FID-000001"),  # type: ignore[arg-type]
            audit=golden_audit,
            name=NameThing.create(raw="Bow"),
            category=JurisdictionCategory.CIVIL_TOWNSHIP,
            canonical_urn="urn:gda:loc:us:nh:merrimack:bow",
            tombstone=Tombstone[LocationID](),
        )

    # Bypassed 7-digit ID guard
    bypassed_id = LocationID("LOC-000004")
    object.__setattr__(bypassed_id, "value", "LOC-1234567")
    with pytest.raises(ModelFormatError, match="Invalid LocationID format"):
        Location(
            id=bypassed_id,
            audit=golden_audit,
            name=NameThing.create(raw="Bow"),
            category=JurisdictionCategory.CIVIL_TOWNSHIP,
            canonical_urn="urn:gda:loc:us:nh:merrimack:bow",
        )

    # Mutator self-reference guards
    with pytest.raises(ModelFormatError, match="own parent"):
        sample_location.update_parent(sample_location.id)
    with pytest.raises(ModelFormatError, match="predecessor_ids"):
        sample_location.add_predecessor(sample_location.id)
    with pytest.raises(ModelFormatError, match="successor_ids"):
        sample_location.add_successor(sample_location.id)


@pytest.mark.unit
@pytest.mark.regression
def test_location_mutator_and_deserializer_errors(
    sample_location: Location, failure_note_blank_text: str
) -> None:
    """Verify blank alias/URN mutations and malformed dict/JSON payloads raise ModelFormatError."""
    with pytest.raises(ModelFormatError):
        sample_location.add_alias(failure_note_blank_text)

    with pytest.raises(ModelFormatError):
        sample_location.update_urn(" ")

    with pytest.raises(ModelFormatError):
        Location.from_dict("not-a-dict")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="id"):
        Location.from_dict({})

    with pytest.raises(ModelFormatError, match="name"):
        Location.from_dict({"id": "LOC-000004"})

    with pytest.raises(ModelFormatError, match="category"):
        Location.from_dict({"id": "LOC-000004", "name": "Bow"})

    with pytest.raises(ModelFormatError):
        Location.from_json("{corrupt-json")

    with pytest.raises(ModelFormatError, match="must be a dictionary"):
        Location.from_json("[]")


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Frozen immutability and SiteID cross-type guard.
# ==============================================================================


@pytest.mark.integrity
@pytest.mark.unit
def test_location_immutability_and_tombstone_type_guard(
    sample_location: Location, golden_audit: AuditStamp
) -> None:
    """Verify Location is frozen and rejects mismatched tombstone superseded_by types."""
    assert_model_frozen_attr(sample_location, "canonical_urn", "urn:gda:loc:mutated")
    assert_model_frozen_attr(sample_location, "name", NameThing.create(raw="New Bow"))

    bad_tombstone = Tombstone[SiteID](
        is_deprecated=True,
        superseded_by=SiteID("SID-000001"),
    )
    with pytest.raises(TypeError):
        Location(
            id=LocationID("LOC-000004"),
            audit=golden_audit,
            name=NameThing.create(raw="Bow"),
            category=JurisdictionCategory.CIVIL_TOWNSHIP,
            canonical_urn="urn:gda:loc:us:nh:merrimack:bow",
            tombstone=bad_tombstone,  # type: ignore[arg-type]
        )
