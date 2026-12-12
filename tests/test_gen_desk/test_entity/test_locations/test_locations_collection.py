"""Path: tests/test_gen_desk/test_entity/test_locations/test_locations_collection.py

Unit, regression, and integration test suite for the Locations collection class.

Operational Role:
    Verifies collection-level initialization, CRUD operations, URN, alias,
    category, and parent indexing, atomic evolve() updates, relational
    containment, cascading soft-delete/undelete propagation, graveyard
    inspection helpers, database persistence synchronization, and refresh
    behaviors for Locations collections.
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from gen_desk.core.enums.location import JurisdictionCategory
from gen_desk.core.errors import ModelFormatError
from gen_desk.entity.locations.collection import Locations
from gen_desk.entity.locations.errors import LocationHierarchyError, LocationNotFoundError
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import LocationID
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.name import NameThing
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.entity.location import Location

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Empty/populated initialization, containment, and subscript lookup smoke checks.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_locations_init_and_containment_smoke(
    empty_collection: Locations,
    populated_collection: Locations,
    valid_audit: AuditStamp,
) -> None:
    """Verify empty and populated initialization, containment, and subscript lookup."""
    assert len(empty_collection) == 0
    assert empty_collection.is_dirty is False
    assert list(empty_collection) == []
    assert list(empty_collection.iter_all()) == []

    loc = Location.create(
        location_id=LocationID("LOC-000001"),
        audit=valid_audit,
        name="Canada",
        category=JurisdictionCategory.COUNTRY,
        canonical_urn="urn:gda:loc:canada",
        tombstone=Tombstone[LocationID](),
    )
    col = Locations([loc])
    assert len(col) == 1
    assert col.is_dirty is True
    assert col[LocationID("LOC-000001")] is loc

    loc_id = LocationID("LOC-000001")
    urn = "urn:gda:loc:united_states"
    assert loc_id in populated_collection
    assert "LOC-000001" in populated_collection
    assert urn in populated_collection
    assert "urn:gda:loc:non_existent" not in populated_collection
    assert LocationID("LOC-999999") not in populated_collection
    assert populated_collection[loc_id].id == loc_id
    assert populated_collection["LOC-000001"].id == loc_id
    assert populated_collection[urn].canonical_urn == urn


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Atomic evolve()/update() index synchronization, multi-entity aliases, and create().
# ==============================================================================


@pytest.mark.unit
def test_locations_evolve_and_update_replaces_and_reindexes(
    populated_collection: Locations,
) -> None:
    """Verify evolve() and update() replace records and clean stale secondary indexes."""
    loc = populated_collection["LOC-000004"]
    updated = populated_collection.evolve(
        "LOC-000004",
        name=loc.name.add_alias("Bow Village"),
        canonical_urn="urn:gda:loc:united_states:nh:merrimack:bow_new",
        category=JurisdictionCategory.MUNICIPALITY,
        parent_id=LocationID("LOC-000002"),
    )

    assert "urn:gda:loc:united_states:nh:merrimack:bow_new" in populated_collection
    assert "urn:gda:loc:united_states:nh:merrimack:bow" not in populated_collection
    assert populated_collection.find_by_category("CIVIL_TOWNSHIP") == []
    assert populated_collection.find_children("LOC-000003") == []
    assert updated in populated_collection.find_children(LocationID("LOC-000002"))

    c2 = populated_collection.create(
        name="Peer Municipality",
        category=JurisdictionCategory.MUNICIPALITY,
        parent_id="LOC-000002",
    )
    c2_moved = c2.evolve(
        category=JurisdictionCategory.COUNTY_EQUIVALENT,
        parent_id=LocationID("LOC-000001"),
    )
    populated_collection.update(c2_moved)
    assert JurisdictionCategory.MUNICIPALITY in populated_collection._category_index
    assert LocationID("LOC-000002") in populated_collection._parent_index


@pytest.mark.unit
def test_locations_multi_entity_aliases_and_alias_pruning(
    empty_collection: Locations,
    populated_collection: Locations,
    valid_audit: AuditStamp,
) -> None:
    """Verify multi-entity alias buckets retain peers and prune empty alias keys on removal."""
    loc1 = Location.create(
        location_id=LocationID("LOC-000001"),
        audit=valid_audit,
        name=NameThing.create(raw="Node 1", canonical="Node 1"),
        category=JurisdictionCategory.COUNTRY,
        canonical_urn="urn:gda:loc:node1",
        tombstone=Tombstone[LocationID](),
    ).add_alias("Shared Alias")

    loc2 = Location.create(
        location_id=LocationID("LOC-000002"),
        audit=valid_audit,
        name=NameThing.create(raw="Node 2", canonical="Node 2"),
        category=JurisdictionCategory.COUNTRY,
        canonical_urn="urn:gda:loc:node2",
        tombstone=Tombstone[LocationID](),
    ).add_alias("Shared Alias")

    empty_collection.add(loc1)
    empty_collection.add(loc2)

    assert empty_collection._alias_index["shared alias"] == {loc1.id, loc2.id}
    assert len(empty_collection.find_by_alias("Shared Alias")) == 2
    assert empty_collection.find_by_alias(" ") == []

    empty_collection.update(loc1.remove_alias("Shared Alias"))
    assert empty_collection._alias_index["shared alias"] == {loc2.id}

    loc = populated_collection["LOC-000004"].add_alias("Temporary Alias")
    populated_collection.update(loc)
    assert "temporary alias" in populated_collection._alias_index
    populated_collection.update(loc.remove_alias("Temporary Alias"))
    assert "temporary alias" not in populated_collection._alias_index

    loc_unindexed = populated_collection["LOC-000004"].add_alias("Unindexed Alias")
    populated_collection.update(loc_unindexed)
    populated_collection._alias_index.clear()
    populated_collection.update(
        loc_unindexed.remove_alias("Unindexed Alias").add_alias("Clean Alias")
    )
    assert "clean alias" in populated_collection._alias_index


@pytest.mark.unit
def test_locations_create_and_hierarchy_builder(
    empty_collection: Locations,
) -> None:
    """Verify create() and create_hierarchy() mint sequential IDs and register tiers."""
    loc1 = empty_collection.create(name="United States", category=JurisdictionCategory.COUNTRY)
    assert loc1.id == LocationID("LOC-000001")
    assert loc1.canonical_urn == "urn:gda:loc:united_states"

    loc2 = empty_collection.create(
        name="New Hampshire",
        category=JurisdictionCategory.STATOID,
        parent_id=loc1.id,
        alternate_names=["Granite State", " "],
    )
    assert loc2.id == LocationID("LOC-000002")
    assert loc2.parent_id == loc1.id
    assert empty_collection.find_by_alias("Granite State") == [loc2]
    assert empty_collection.find_by_category(JurisdictionCategory.STATOID) == [loc2]
    assert empty_collection.find_children("LOC-000001") == [loc2]

    col_hier = Locations()
    leaf = col_hier.create_hierarchy(
        country="United States",
        state="New Hampshire",
        county="Merrimack",
        township="Bow",
        local="Bow Center",
    )
    assert leaf.category == JurisdictionCategory.MUNICIPALITY
    assert leaf.canonical_urn == "urn:gda:loc:united_states:new_hampshire:merrimack:bow:bow_center"
    assert len(col_hier) == 5


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Tombstoned containment, cascading reparenting, multi-hop chains, and cycles.
# ==============================================================================


@pytest.mark.unit
def test_locations_contains_and_get_fallback_branches(
    populated_collection: Locations,
    valid_audit: AuditStamp,
) -> None:
    """Verify __contains__ and get() handle invalid types, missing URNs, and tombstoned IDs."""
    assert ("non_urn_missing_string" in populated_collection) is False
    assert (12345 in populated_collection) is False  # type: ignore[operator]

    populated_collection.soft_delete("LOC-000005")
    assert (LocationID("LOC-000005") in populated_collection) is False
    assert ("LOC-000005" in populated_collection) is False
    assert ("urn:gda:loc:united_states:nh:merrimack:bow:center" in populated_collection) is False

    default_loc = Location.create(
        location_id=LocationID("LOC-000099"),
        audit=valid_audit,
        name="Fallback",
        category=JurisdictionCategory.COUNTRY,
        canonical_urn="urn:gda:loc:fallback",
    )
    assert populated_collection.get("LOC-999999", default=default_loc) is default_loc
    assert populated_collection.get("LOC-999999") is None


@pytest.mark.unit
def test_locations_soft_delete_reparent_and_resolve_active_chains(
    populated_collection: Locations,
    valid_audit: AuditStamp,
    fixed_utc_timestamp: IsoTimestamp,
) -> None:
    """Verify soft_delete reparenting, graveyard helpers, multi-hop chains, and cycle guards."""
    bow_id = LocationID("LOC-000004")
    center_id = LocationID("LOC-000005")

    replacement_bow = Location.create(
        location_id=LocationID("LOC-000006"),
        audit=valid_audit,
        name=NameThing.create(raw="New Bow", canonical="New Bow"),
        category=JurisdictionCategory.CIVIL_TOWNSHIP,
        canonical_urn="urn:gda:loc:united_states:nh:merrimack:new_bow",
        parent_id=LocationID("LOC-000003"),
        tombstone=Tombstone[LocationID](),
    )
    populated_collection.add(replacement_bow)
    populated_collection.mark_clean()
    assert populated_collection.dirty_entities() == []

    retired = populated_collection.soft_delete(
        bow_id, reason="Annexation", superseded_by=replacement_bow.id
    )
    assert retired.tombstone.is_deprecated is True
    assert retired.tombstone.superseded_by == replacement_bow.id
    assert len(populated_collection.dirty_entities()) == 2
    assert populated_collection.get_any(bow_id) is retired
    assert populated_collection.get_any("LOC-000004") is retired
    assert populated_collection.get_any("urn:gda:loc:united_states:nh:merrimack:bow") is retired
    assert populated_collection.get_any("LOC-999999") is None
    assert populated_collection.get_any(99999, default=None) is None  # type: ignore[arg-type]
    assert populated_collection.find_tombstoned() == [retired]
    assert populated_collection.resolve_active(bow_id) is replacement_bow
    assert populated_collection.resolve_active(replacement_bow.id) is replacement_bow
    assert populated_collection.resolve_active("LOC-999999") is None

    retired_center = populated_collection.soft_delete(center_id, reason="Dissolved")
    assert populated_collection.resolve_active(center_id) is None

    # Multi-hop chain with missing intermediate node (LOC-000010 -> LOC-000098 -> replacement_bow)
    broken_hop = Location.create(
        location_id=LocationID("LOC-000010"),
        audit=valid_audit,
        name=NameThing.create(raw="Broken Hop", canonical="Broken Hop"),
        category=JurisdictionCategory.CIVIL_TOWNSHIP,
        canonical_urn="urn:gda:loc:united_states:nh:merrimack:broken_hop",
        parent_id=LocationID("LOC-000003"),
        tombstone=Tombstone[LocationID]().retire(
            timestamp=fixed_utc_timestamp, superseded_by=LocationID("LOC-000098")
        ),
    )
    populated_collection.add(broken_hop)
    assert populated_collection.resolve_active("LOC-000010") is None

    # 2-node cyclic superseded_by guard in resolve_active
    object.__setattr__(retired.tombstone, "superseded_by", center_id)
    object.__setattr__(retired_center.tombstone, "superseded_by", bow_id)
    assert populated_collection.resolve_active(bow_id) is None

    populated_collection.mark_clean()
    assert populated_collection.dirty_entities() == []


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Lookup errors, type guards, blank names, and invalid soft_delete preconditions.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_locations_error_and_hierarchy_guards(
    empty_collection: Locations,
    populated_collection: Locations,
    valid_audit: AuditStamp,
) -> None:
    """Verify error handling across lookup, add/update, create, and soft_delete."""
    with pytest.raises(LocationNotFoundError, match="Location not found"):
        _ = populated_collection["LOC-999999"]
    with pytest.raises(LocationNotFoundError, match="Location not found"):
        _ = populated_collection["urn:gda:loc:missing"]
    with pytest.raises(LocationNotFoundError, match="Location not found"):
        _ = populated_collection[999999]  # type: ignore[index]

    with pytest.raises(TypeError, match="Expected Location instance"):
        empty_collection.add("not_a_location")  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="Expected Location instance"):
        empty_collection.update("not_a_loc")  # type: ignore[arg-type]

    orphan = Location.create(
        location_id=LocationID("LOC-000001"),
        audit=valid_audit,
        name="Orphan",
        category=JurisdictionCategory.COUNTRY,
        canonical_urn="urn:gda:loc:orphan",
        tombstone=Tombstone[LocationID](),
    )
    with pytest.raises(LocationNotFoundError, match="Cannot update location"):
        empty_collection.update(orphan)

    with pytest.raises(ModelFormatError, match="Location name cannot be blank"):
        empty_collection.create(name=" ", category=JurisdictionCategory.COUNTRY)

    with pytest.raises(LocationHierarchyError, match="active child jurisdictions"):
        populated_collection.soft_delete("LOC-000004")

    with pytest.raises(LocationHierarchyError, match="cannot be the entity itself"):
        populated_collection.soft_delete("LOC-000005", superseded_by="LOC-000005")

    populated_collection.soft_delete("LOC-000005")
    with pytest.raises(LocationNotFoundError, match="Location has been tombstoned"):
        _ = populated_collection["LOC-000005"]


# ==============================================================================
# GROUP 5: Filesystem, CLI & Integration
# Note: Database/file facade delegation and dirty-state refresh index clearing.
# ==============================================================================


@pytest.mark.unit
def test_locations_persistence_refresh_and_file_facades(
    populated_collection: Locations,
    tmp_path: Path,
) -> None:
    """Verify from_database, load_from_db, save_to_db, refresh, import_file, and export_file."""
    with (
        patch("gen_desk.entity.locations.collection.load_from_db", return_value=5) as mock_load,
        patch("gen_desk.entity.locations.collection.save_to_db", return_value=5) as mock_save,
    ):
        db_col = Locations.from_database()
        mock_load.assert_called_once_with(db_col)

        assert populated_collection.save_to_db() == 5
        assert populated_collection.is_dirty is False
        mock_save.assert_called_once_with(populated_collection)

        assert populated_collection.load_from_db() == 5
        populated_collection.create(name="Dirty Country", category=JurisdictionCategory.COUNTRY)
        assert populated_collection.refresh() == 5
        assert len(populated_collection) == 0
        assert populated_collection.is_dirty is False
        assert populated_collection._category_index == {}

    out_path = tmp_path / "locs.json"
    col = Locations()
    col.create(name="United States", category=JurisdictionCategory.COUNTRY)
    assert col.export_file(out_path) == 1
    fresh = Locations()
    assert fresh.import_file(out_path) == 1
    assert len(fresh) == 1
