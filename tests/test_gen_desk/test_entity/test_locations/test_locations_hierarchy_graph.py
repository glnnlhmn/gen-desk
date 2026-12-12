"""Path: tests/test_gen_desk/test_entity/test_locations/test_locations_hierarchy_graph.py

Relational graph and multi-hop hierarchy validation test suite for locations.

Operational Role:
    Verifies full-collection integrity checks including multi-hop cycle detection,
    root anchoring, pattern compliance, graveyard boundaries, and index sync.
"""

from __future__ import annotations

import pytest

from gen_desk.core.enums.location import JurisdictionCategory
from gen_desk.entity.locations.collection import Locations
from gen_desk.entity.locations.validation import (
    valid_collection_all,
    valid_collection_cycles,
    valid_collection_indexes,
    valid_collection_patterns,
    valid_collection_roots,
    valid_collection_tombstones,
)
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import LocationID
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.name import NameThing
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.entity.location import Location

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Master collection health validation smoke check.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_valid_collection_all_evaluates_master_pass_and_fail(
    valid_hierarchy_collection: Locations,
    cyclic_collection: Locations,
) -> None:
    """Verify master validator evaluates complete collection health."""
    assert valid_collection_all(valid_hierarchy_collection) is True
    assert valid_collection_all(cyclic_collection) is False


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Acyclic trees, root anchoring, Pattern 1-7 trees, clean tombstones/indexes.
# ==============================================================================


@pytest.mark.unit
def test_valid_collection_cycles_roots_and_patterns_pass_on_valid_trees(
    valid_hierarchy_collection: Locations,
    independent_city_collection: Locations,
    consecutive_multi_child_collection: Locations,
    valid_audit: AuditStamp,
) -> None:
    """Verify cycle, root, and pattern validators pass on valid 5-tier and Pattern 7 trees."""
    assert valid_collection_cycles(valid_hierarchy_collection) is True
    assert valid_collection_roots(valid_hierarchy_collection) is True
    assert valid_collection_patterns(valid_hierarchy_collection) is True
    assert valid_collection_patterns(independent_city_collection) is True
    assert valid_collection_patterns(consecutive_multi_child_collection) is True
    assert valid_collection_tombstones(valid_hierarchy_collection) is True
    assert valid_collection_indexes(valid_hierarchy_collection) is True

    col = Locations()
    loc_b = Location(
        id=LocationID("LOC-000002"),
        audit=valid_audit,
        name=NameThing.create(raw="Child", canonical="Child"),
        category=JurisdictionCategory.STATOID,
        canonical_urn="urn:gda:loc:usa:child",
        parent_id=LocationID("LOC-000001"),
        tombstone=Tombstone[LocationID](),
    )
    loc_a = Location(
        id=LocationID("LOC-000001"),
        audit=valid_audit,
        name=NameThing.create(raw="Parent", canonical="Parent"),
        category=JurisdictionCategory.COUNTRY,
        canonical_urn="urn:gda:loc:usa",
        parent_id=None,
        tombstone=Tombstone[LocationID](),
    )
    col._registry[loc_b.id] = loc_b
    col._registry[loc_a.id] = loc_a
    assert valid_collection_cycles(col) is True


@pytest.mark.unit
def test_valid_collection_tombstones_and_indexes_happy_paths(
    valid_audit: AuditStamp,
    fixed_utc_timestamp: IsoTimestamp,
) -> None:
    """Verify valid tombstones (with/without replacement) and populated alias indexes pass."""
    col = Locations()
    c1 = Location(
        id=LocationID("LOC-000001"),
        audit=valid_audit,
        name=NameThing.create(raw="USA", canonical="USA"),
        category=JurisdictionCategory.COUNTRY,
        canonical_urn="urn:gda:loc:usa",
        tombstone=Tombstone[LocationID]().retire(timestamp=fixed_utc_timestamp),
    )
    c2 = Location(
        id=LocationID("LOC-000002"),
        audit=valid_audit,
        name=NameThing.create(raw="United States", canonical="United States")
        .add_alias("United States")
        .add_alias("America"),
        category=JurisdictionCategory.COUNTRY,
        canonical_urn="urn:gda:loc:united_states",
        tombstone=Tombstone[LocationID](),
    )
    c3 = Location(
        id=LocationID("LOC-000003"),
        audit=valid_audit,
        name=NameThing.create(raw="US Old", canonical="US Old"),
        category=JurisdictionCategory.COUNTRY,
        canonical_urn="urn:gda:loc:us_old",
        tombstone=Tombstone[LocationID]().retire(
            timestamp=fixed_utc_timestamp, superseded_by=c2.id
        ),
    )
    col.add(c2)
    col._registry[c1.id] = c1
    col._registry[c3.id] = c3
    assert valid_collection_tombstones(col) is True
    assert valid_collection_indexes(col) is True


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Cycles, orphan subtrees, illegal tier skips, bad tombstones, index drift.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_valid_collection_cycles_and_roots_failures(
    cyclic_collection: Locations,
    floating_island_collection: Locations,
    valid_audit: AuditStamp,
) -> None:
    """Verify cycle and root checks detect cycles, floating islands, and dangling parents."""
    assert valid_collection_cycles(cyclic_collection) is False
    assert valid_collection_roots(floating_island_collection) is False
    assert valid_collection_roots(cyclic_collection) is False

    col = Locations()
    s = Location(
        id=LocationID("LOC-000002"),
        audit=valid_audit,
        name=NameThing.create(raw="NH", canonical="NH"),
        category=JurisdictionCategory.STATOID,
        canonical_urn="urn:gda:loc:nh",
        parent_id=LocationID("LOC-999999"),
        tombstone=Tombstone[LocationID](),
    )
    col.add(s)
    assert valid_collection_roots(col) is False


@pytest.mark.unit
@pytest.mark.regression
def test_valid_collection_patterns_failures(
    valid_audit: AuditStamp,
) -> None:
    """Verify pattern check rejects tier skips, parented countries, and orphan/invalid parents."""
    c = Location(
        id=LocationID("LOC-000001"),
        audit=valid_audit,
        name=NameThing.create(raw="USA", canonical="USA"),
        category=JurisdictionCategory.COUNTRY,
        canonical_urn="urn:gda:loc:usa",
        tombstone=Tombstone[LocationID](),
    )
    s = Location(
        id=LocationID("LOC-000002"),
        audit=valid_audit,
        name=NameThing.create(raw="NH", canonical="NH"),
        category=JurisdictionCategory.STATOID,
        canonical_urn="urn:gda:loc:usa:nh",
        parent_id=c.id,
        tombstone=Tombstone[LocationID](),
    )
    twp = Location(
        id=LocationID("LOC-000003"),
        audit=valid_audit,
        name=NameThing.create(raw="Bow", canonical="Bow"),
        category=JurisdictionCategory.CIVIL_TOWNSHIP,
        canonical_urn="urn:gda:loc:usa:nh:bow",
        parent_id=s.id,
        tombstone=Tombstone[LocationID](),
    )
    assert valid_collection_patterns(Locations([c, s, twp])) is False

    c_parented = Location(
        id=LocationID("LOC-000001"),
        audit=valid_audit,
        name=NameThing.create(raw="USA", canonical="USA"),
        category=JurisdictionCategory.COUNTRY,
        canonical_urn="urn:gda:loc:usa",
        parent_id=LocationID("LOC-999999"),
        tombstone=Tombstone[LocationID](),
    )
    assert valid_collection_patterns(Locations([c_parented])) is False

    s_no_parent = Location(
        id=LocationID("LOC-000002"),
        audit=valid_audit,
        name=NameThing.create(raw="NH", canonical="NH"),
        category=JurisdictionCategory.STATOID,
        canonical_urn="urn:gda:loc:nh",
        parent_id=None,
        tombstone=Tombstone[LocationID](),
    )
    s_dangling = Location(
        id=LocationID("LOC-000003"),
        audit=valid_audit,
        name=NameThing.create(raw="VT", canonical="VT"),
        category=JurisdictionCategory.STATOID,
        canonical_urn="urn:gda:loc:vt",
        parent_id=LocationID("LOC-999999"),
        tombstone=Tombstone[LocationID](),
    )
    assert valid_collection_patterns(Locations([s_no_parent, s_dangling])) is False

    s2 = Location(
        id=LocationID("LOC-000003"),
        audit=valid_audit,
        name=NameThing.create(raw="S2", canonical="S2"),
        category=JurisdictionCategory.STATOID,
        canonical_urn="urn:gda:loc:usa:s1:s2",
        parent_id=s.id,
        tombstone=Tombstone[LocationID](),
    )
    co = Location(
        id=LocationID("LOC-000004"),
        audit=valid_audit,
        name=NameThing.create(raw="CO", canonical="CO"),
        category=JurisdictionCategory.COUNTY_EQUIVALENT,
        canonical_urn="urn:gda:loc:usa:co",
        parent_id=c.id,
        tombstone=Tombstone[LocationID](),
    )
    local = Location(
        id=LocationID("LOC-000005"),
        audit=valid_audit,
        name=NameThing.create(raw="L", canonical="L"),
        category=JurisdictionCategory.MUNICIPALITY,
        canonical_urn="urn:gda:loc:usa:l",
        parent_id=c.id,
        tombstone=Tombstone[LocationID](),
    )
    assert valid_collection_patterns(Locations([c, s, s2, co, local])) is False


@pytest.mark.unit
@pytest.mark.regression
def test_valid_collection_tombstones_failures(
    tombstone_violation_collection: Locations,
    cyclic_collection: Locations,
    valid_audit: AuditStamp,
    fixed_utc_timestamp: IsoTimestamp,
) -> None:
    """Verify tombstone check catches deprecated ancestors, missing replacements, and tier mismatches."""
    assert valid_collection_tombstones(tombstone_violation_collection) is False
    assert valid_collection_tombstones(cyclic_collection) is True

    col_dangling_parent = Locations()
    col_dangling_parent.add(
        Location(
            id=LocationID("LOC-000001"),
            audit=valid_audit,
            name=NameThing.create(raw="Node", canonical="Node"),
            category=JurisdictionCategory.STATOID,
            canonical_urn="urn:gda:loc:node",
            parent_id=LocationID("LOC-999999"),
            tombstone=Tombstone[LocationID](),
        )
    )
    assert valid_collection_tombstones(col_dangling_parent) is True

    col = Locations()
    c = Location(
        id=LocationID("LOC-000001"),
        audit=valid_audit,
        name=NameThing.create(raw="USA", canonical="USA"),
        category=JurisdictionCategory.COUNTRY,
        canonical_urn="urn:gda:loc:usa",
        tombstone=Tombstone[LocationID](),
    )
    s = Location(
        id=LocationID("LOC-000002"),
        audit=valid_audit,
        name=NameThing.create(raw="NH", canonical="NH"),
        category=JurisdictionCategory.STATOID,
        canonical_urn="urn:gda:loc:usa:nh",
        parent_id=c.id,
        tombstone=Tombstone[LocationID](),
    )
    t1 = Location(
        id=LocationID("LOC-000003"),
        audit=valid_audit,
        name=NameThing.create(raw="Old State", canonical="Old State"),
        category=JurisdictionCategory.STATOID,
        canonical_urn="urn:gda:loc:usa:old_state",
        parent_id=c.id,
        tombstone=Tombstone[LocationID]().retire(
            timestamp=fixed_utc_timestamp, superseded_by=LocationID("LOC-999999")
        ),
    )
    col.add(c)
    col.add(s)
    col._registry[t1.id] = t1
    assert valid_collection_tombstones(col) is False

    t2 = Location(
        id=LocationID("LOC-000004"),
        audit=valid_audit,
        name=NameThing.create(raw="Old State 2", canonical="Old State 2"),
        category=JurisdictionCategory.STATOID,
        canonical_urn="urn:gda:loc:usa:old_state_2",
        parent_id=c.id,
        tombstone=Tombstone[LocationID]().retire(timestamp=fixed_utc_timestamp, superseded_by=c.id),
    )
    col._registry[t2.id] = t2
    assert valid_collection_tombstones(col) is False


@pytest.mark.unit
@pytest.mark.regression
def test_valid_collection_indexes_failures(
    desynchronized_index_collection: Locations,
    valid_audit: AuditStamp,
) -> None:
    """Verify index check detects missing, mismatched, dangling, and pruned bucket entries."""
    assert valid_collection_indexes(desynchronized_index_collection) is False

    col = Locations()
    name = NameThing.create(raw="USA", canonical="USA").add_alias("United States")
    c = Location(
        id=LocationID("LOC-000001"),
        audit=valid_audit,
        name=name,
        category=JurisdictionCategory.COUNTRY,
        canonical_urn="urn:gda:loc:usa",
        tombstone=Tombstone[LocationID](),
    )
    col._registry[c.id] = c
    assert valid_collection_indexes(col) is False

    col._urn_index["urn:gda:loc:usa"] = c.id
    col._urn_index["urn:gda:loc:dangling"] = LocationID("LOC-999999")
    assert valid_collection_indexes(col) is False

    s = Location(
        id=LocationID("LOC-000002"),
        audit=valid_audit,
        name=NameThing.create(raw="NH", canonical="NH"),
        category=JurisdictionCategory.STATOID,
        canonical_urn="urn:gda:loc:usa:nh",
        parent_id=c.id,
        tombstone=Tombstone[LocationID](),
    )
    col_cleared = Locations([c, s])
    col_cleared._alias_index.clear()
    col_cleared._category_index.clear()
    col_cleared._parent_index.clear()
    assert valid_collection_indexes(col_cleared) is False

    col2 = Locations([c, s])
    col2._alias_index["united states"].discard(c.id)
    col2._category_index[JurisdictionCategory.COUNTRY].discard(c.id)
    col2._parent_index[c.id].discard(s.id)
    assert valid_collection_indexes(col2) is False
