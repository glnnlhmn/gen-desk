"""Path: tests/test_gen_desk/test_entity/test_organizations/test_organizations_collection.py

Comprehensive unit and regression test suite for Organizations collection manager.

Operational Role:
    Verifies Organizations initialization, containment, graveyard isolation,
    resolve_active, atomic evolve() and update() index synchronization,
    standalone and hierarchical creation, refresh index clearing, and
    persistence facade delegation.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from gen_desk.core.enums.orgs import OrganizationCategory
from gen_desk.core.errors import ModelFormatError
from gen_desk.entity.organizations.collection import Organizations
from gen_desk.entity.organizations.errors import (
    OrganizationNotFoundError,
    OrganizationValidationError,
)
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import LocationID, OrganizationID, SiteID
from gen_desk.model.base.name import NameThing
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.entity.organization import Organization

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Initialization, dirty tracking, and active/graveyard iteration smoke checks.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_organizations_init_and_dirty_tracking_smoke(
    make_organization: Callable[..., Organization],
) -> None:
    """Verify Organizations initialization with empty state and pre-populated list."""
    empty = Organizations()
    assert len(empty) == 0
    assert empty.is_dirty is False

    org1 = make_organization("ORG-000001").mark_dirty()
    org2 = make_organization(
        "ORG-000002",
        name="Bow Men's Choir",
        category=OrganizationCategory.CULTURAL_ARTS,
    )
    populated = Organizations([org1, org2])
    assert len(populated) == 2
    assert populated.is_dirty is True
    assert populated.dirty_entities() == [org1]
    populated.mark_clean()
    assert populated.is_dirty is False
    assert populated.dirty_entities() == []


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Evolve/update index synchronization, queries, and creation modes.
# ==============================================================================


@pytest.mark.unit
def test_organizations_evolve_and_update_reindex_all_buckets(
    make_organization: Callable[..., Organization],
) -> None:
    """Verify evolve() and update() synchronize URN, alias, category, place, and parent indexes."""
    coll = Organizations()
    parent1 = make_organization("ORG-000001", name="State VFW")
    parent2 = make_organization("ORG-000002", name="National VFW")
    coll.add(parent1)
    coll.add(parent2)

    name_with_aliases = NameThing.create(raw="Post 411", canonical="Post 411").add_alias(
        "Concord Post"
    )
    child = Organization.create(
        org_id="ORG-000003",
        name=name_with_aliases,
        category=OrganizationCategory.VETERANS,
        canonical_urn="urn:gda:org:post_411",
        parent_org_id=parent1.id,
        location_id=LocationID("LOC-000001"),
        meeting_site_id=SiteID("SID-000001"),
    )
    coll.add(child)
    assert coll.find_by_alias("Concord Post") == [child]
    assert coll.find_by_alias(" ") == []

    coll._category_index[OrganizationCategory.VETERANS].discard(parent1.id)
    coll._category_index[OrganizationCategory.VETERANS].discard(parent2.id)
    coll._location_index[LocationID("LOC-000001")].discard(parent1.id)
    coll._location_index[LocationID("LOC-000001")].discard(parent2.id)
    coll._site_index[SiteID("SID-000001")].discard(parent1.id)
    coll._site_index[SiteID("SID-000001")].discard(parent2.id)

    updated_name = NameThing.create(raw="Civic Club 411", canonical="Civic Club 411").add_alias(
        "Bow Civic"
    )
    updated_child = coll.evolve(
        "ORG-000003",
        name=updated_name,
        category=OrganizationCategory.CIVIC_SERVICE,
        canonical_urn="urn:gda:org:civic_411",
        parent_org_id=parent2.id,
        location_id=LocationID("LOC-000002"),
        meeting_site_id=SiteID("SID-000002"),
    )

    assert "concord post" not in coll._alias_index
    assert coll._alias_index["bow civic"] == {child.id}
    assert "urn:gda:org:post_411" not in coll._urn_index
    assert coll["urn:gda:org:civic_411"] is updated_child
    assert coll.find_by_category("CIVIC_SERVICE") == [updated_child]
    assert coll.find_by_location("LOC-000002") == [updated_child]
    assert coll.find_by_location(LocationID("LOC-000002")) == [updated_child]
    assert coll.find_by_site("SID-000002") == [updated_child]
    assert coll.find_by_site(SiteID("SID-000002")) == [updated_child]
    assert coll.find_children(parent1.id) == []
    assert coll.find_children(str(parent2.id)) == [updated_child]


@pytest.mark.unit
def test_organizations_create_variants_and_lifecycle_facades(
    mock_locations_collection: MagicMock,
    mock_sites_collection: MagicMock,
) -> None:
    """Verify Organizations.create supports standalone, location-anchored, parented, and URN modes."""
    coll = Organizations()

    standalone = coll.create(
        name="Independent Choir",
        category="CULTURAL_ARTS",
        alternate_names=["Bow Singers", " "],
    )
    assert standalone.id == OrganizationID("ORG-000001")
    assert standalone.canonical_urn == "urn:gda:org:independent_choir_o000001"
    assert standalone.parent_org_id is None
    assert standalone.location_id is None

    with_loc = coll.create(
        name="Bow Historical Society",
        category=OrganizationCategory.EDUCATIONAL,
        location_id=LocationID("LOC-000001"),
        meeting_site_id=SiteID("SID-000001"),
        locations_collection=mock_locations_collection,
        sites_collection=mock_sites_collection,
    )
    assert with_loc.canonical_urn == "urn:gda:org:loc_000001:bow_historical_society_o000002"

    child = coll.create(
        name="Youth Chapter",
        category=OrganizationCategory.EDUCATIONAL,
        parent_org_id=with_loc.id,
    )
    assert child.parent_org_id == with_loc.id
    assert child.canonical_urn == f"{with_loc.canonical_urn}:youth_chapter"

    explicit = coll.create(
        name="Custom Guild",
        category=OrganizationCategory.LABOR_GUILD,
        canonical_urn="urn:gda:org:custom:guild_1",
    )
    assert explicit.canonical_urn == "urn:gda:org:custom:guild_1"

    retired = coll.soft_delete(explicit.id, reason="Merged guild")
    assert retired.tombstone.is_deprecated is True
    assert explicit.id not in coll

    restored = coll.undelete(explicit.id)
    assert restored.tombstone.is_deprecated is False
    assert explicit.id in coll


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Graveyard isolation, resolve_active chains/cycles, and shared bucket retention.
# ==============================================================================


@pytest.mark.unit
def test_organizations_containment_graveyard_and_resolve_active(
    make_organization: Callable[..., Organization],
    active_organization: Organization,
    tombstoned_organization: Organization,
    fixed_utc_timestamp: IsoTimestamp,
) -> None:
    """Verify containment, lookup, graveyard isolation, and resolve_active chains/cycles."""
    sup_org = make_organization(
        "ORG-000003",
        tombstone=Tombstone[OrganizationID]().retire(
            timestamp=fixed_utc_timestamp, superseded_by=active_organization.id
        ),
    )
    cyc1 = make_organization(
        "ORG-000004",
        tombstone=Tombstone[OrganizationID]().retire(
            timestamp=fixed_utc_timestamp, superseded_by=OrganizationID("ORG-000005")
        ),
    )
    cyc2 = make_organization(
        "ORG-000005",
        tombstone=Tombstone[OrganizationID]().retire(
            timestamp=fixed_utc_timestamp, superseded_by=OrganizationID("ORG-000004")
        ),
    )
    coll = Organizations([active_organization, tombstoned_organization, sup_org, cyc1, cyc2])

    assert active_organization.id in coll
    assert "ORG-000001" in coll
    assert active_organization.canonical_urn in coll
    assert tombstoned_organization.id not in coll
    assert "ORG-000002" not in coll
    assert tombstoned_organization.canonical_urn not in coll
    assert "ORG-999999" not in coll
    assert "urn:gda:org:missing" not in coll
    assert 12345 not in coll  # type: ignore[operator]

    assert coll[active_organization.id] is active_organization
    assert coll["ORG-000001"] is active_organization
    assert coll[active_organization.canonical_urn] is active_organization
    assert coll.get("ORG-000001") is active_organization
    assert coll.get("ORG-999999") is None

    assert coll.get_any("ORG-000002") is tombstoned_organization
    assert coll.get_any("ORG-999999") is None
    assert coll.get_any(12345) is None  # type: ignore[arg-type]
    assert len(coll.find_tombstoned()) == 4
    assert coll.resolve_active("ORG-000001") is active_organization
    assert coll.resolve_active("ORG-000003") is active_organization
    assert coll.resolve_active("ORG-000002") is None
    assert coll.resolve_active("ORG-000004") is None
    assert coll.resolve_active("ORG-999999") is None

    active_only = Organizations([active_organization, tombstoned_organization])
    assert list(active_only) == [active_organization]
    assert list(active_only.iter_all()) == [active_organization, tombstoned_organization]


@pytest.mark.unit
def test_organizations_update_retains_shared_buckets_and_handles_cleared_alias(
    make_organization: Callable[..., Organization],
) -> None:
    """Verify update retains shared buckets when peers remain and handles cleared alias buckets."""
    coll = Organizations()
    p1 = make_organization("ORG-000001", category=OrganizationCategory.FRATERNAL)
    name_c1 = NameThing.create(raw="Lodge 1", canonical="Lodge 1").add_alias("Shared Alias")
    c1 = Organization.create(
        org_id="ORG-000002",
        name=name_c1,
        category=OrganizationCategory.FRATERNAL,
        canonical_urn="urn:gda:org:lodge_1",
        parent_org_id="ORG-000001",
        location_id="LOC-000001",
        meeting_site_id="SID-000001",
    )
    name_c2 = NameThing.create(raw="Lodge 2", canonical="Lodge 2").add_alias("Shared Alias")
    c2 = Organization.create(
        org_id="ORG-000003",
        name=name_c2,
        category=OrganizationCategory.FRATERNAL,
        canonical_urn="urn:gda:org:lodge_2",
        parent_org_id="ORG-000001",
        location_id="LOC-000001",
        meeting_site_id="SID-000001",
    )
    coll.add(p1)
    coll.add(c1)
    coll.add(c2)
    assert coll._alias_index["shared alias"] == {c1.id, c2.id}

    c2_same = c2.evolve(
        name="Lodge 2 Updated",
        category=OrganizationCategory.RELIGIOUS,
        parent_org_id=None,
        location_id=None,
        meeting_site_id=None,
    )
    coll.update(c2_same)
    assert coll._alias_index["shared alias"] == {c1.id}
    assert OrganizationCategory.FRATERNAL in coll._category_index
    assert LocationID("LOC-000001") in coll._location_index
    assert SiteID("SID-000001") in coll._site_index
    assert OrganizationID("ORG-000001") in coll._parent_index

    coll._alias_index.clear()
    coll.update(c1.evolve(name="Lodge 1 Final"))
    coll.update(c2_same.evolve(name="Lodge 2 Final"))
    assert coll["ORG-000003"].canonical_name == "Lodge 2 Final"


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Lookup errors, type guards, and invalid FK rejections in create().
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_organizations_lookup_type_and_create_error_guards(
    make_organization: Callable[..., Organization],
    tombstoned_organization: Organization,
    mock_locations_collection: MagicMock,
    mock_sites_collection: MagicMock,
) -> None:
    """Verify error handling for missing/tombstoned keys, bad types, and invalid FKs."""
    coll = Organizations([tombstoned_organization])

    with pytest.raises(OrganizationNotFoundError, match="not found"):
        _ = coll["ORG-999999"]
    with pytest.raises(OrganizationNotFoundError, match="not found"):
        _ = coll[12345]  # type: ignore[index]
    with pytest.raises(OrganizationNotFoundError, match="tombstoned"):
        _ = coll[tombstoned_organization.id]

    with pytest.raises(TypeError, match="Expected Organization instance"):
        coll.add("not-an-org")  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="Expected Organization instance"):
        coll.update("not-an-org")  # type: ignore[arg-type]
    with pytest.raises(OrganizationNotFoundError, match="not found in registry"):
        coll.update(make_organization("ORG-000099"))

    with pytest.raises(ModelFormatError, match="cannot be blank"):
        coll.create(name=" ", category=OrganizationCategory.VETERANS)

    with pytest.raises(OrganizationValidationError, match="Governing location"):
        coll.create(
            name="Post 1",
            category=OrganizationCategory.VETERANS,
            location_id="LOC-999999",
            locations_collection=mock_locations_collection,
        )

    with pytest.raises(OrganizationValidationError, match="Meeting site"):
        coll.create(
            name="Post 1",
            category=OrganizationCategory.VETERANS,
            meeting_site_id="SID-999999",
            sites_collection=mock_sites_collection,
        )


# ==============================================================================
# GROUP 5: Filesystem, CLI & Integration
# Note: Database/file facade delegation and dirty-state refresh clearing.
# ==============================================================================


@pytest.mark.unit
def test_organizations_persistence_refresh_and_file_facades(
    active_organization: Organization,
    tmp_path: Path,
) -> None:
    """Verify from_database, load_from_db, save_to_db, refresh, import_file, and export_file."""
    with (
        patch("gen_desk.entity.organizations.collection.load_from_db", return_value=1) as mock_load,
        patch("gen_desk.entity.organizations.collection.save_to_db", return_value=1) as mock_save,
    ):
        db_coll = Organizations.from_database()
        mock_load.assert_called_once_with(db_coll)

        db_coll.add(active_organization)
        assert db_coll.save_to_db() == 1
        assert db_coll.is_dirty is False
        mock_save.assert_called_once_with(db_coll)

        assert db_coll.load_from_db() == 1
        db_coll.add(active_organization.mark_dirty())
        assert db_coll.refresh() == 1
        assert len(db_coll) == 0
        assert db_coll.is_dirty is False
        assert db_coll._category_index == {}

    out_file = tmp_path / "orgs.json"
    coll = Organizations([active_organization])
    assert coll.export_file(out_file) == 1
    fresh = Organizations()
    assert fresh.import_file(out_file) == 1
    assert len(fresh) == 1
