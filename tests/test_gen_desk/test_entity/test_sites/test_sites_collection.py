"""Path: tests/test_gen_desk/test_entity/test_sites/test_sites_collection.py

Comprehensive test suite verifying the Sites in-memory collection and lookup index.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from gen_desk.core.enums.site import SiteType
from gen_desk.core.errors import ModelFormatError
from gen_desk.entity.sites.collection import Sites
from gen_desk.entity.sites.errors import SiteNotFoundError, SiteValidationError
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import LocationID, SiteID
from gen_desk.model.base.tombstone import Tombstone

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Core Sites collection initialization, containment, and retrieval checks.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_sites_initialization_with_entities_populates_indexes(make_site) -> None:
    """Verify Sites initializes cleanly and populates secondary indexes."""
    site = make_site("SID-000001")
    coll = Sites([site])

    assert len(coll) == 1
    assert site.id in coll
    assert "SID-000001" in coll
    assert site.canonical_urn in coll
    assert coll[site.id] == site
    assert coll[str(site.id)] == site
    assert coll[site.canonical_urn] == site
    assert coll.get("SID-000001") == site
    assert coll.get(site.id) == site
    assert coll.get("SID-999999", default=None) is None


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Evolve-driven updates, index re-indexing, queries, and graveyard checks.
# ==============================================================================


@pytest.mark.unit
def test_sites_evolve_and_update_reindexes_aliases_and_buckets(make_site) -> None:
    """Verify evolve() and update() cleanly swap alias keys and bucket index entries."""
    site = make_site("SID-000001", category=SiteType.CHURCH).add_alias("Old Chapel")
    coll = Sites([site])

    assert coll._alias_index.get("old chapel") == {site.id}
    assert coll.find_by_alias("Old Chapel") == [site]
    assert coll.find_by_alias(" ") == []
    assert site.id in coll._category_index[SiteType.CHURCH]

    evolved = coll.evolve(
        "SID-000001",
        name=site.name.remove_alias("Old Chapel"),
        category=SiteType.CEMETERY,
        location_id="LOC-000002",
        canonical_urn="urn:gda:site:us:nh:bow:new_urn_s000001",
    )
    assert evolved.category is SiteType.CEMETERY
    assert "old chapel" not in coll._alias_index
    assert site.id not in coll._category_index[SiteType.CHURCH]
    assert site.id in coll._category_index[SiteType.CEMETERY]
    assert site.id not in coll._location_index[LocationID("LOC-000001")]
    assert site.id in coll._location_index[LocationID("LOC-000002")]
    assert coll._urn_index["urn:gda:site:us:nh:bow:new_urn_s000001"] == site.id


@pytest.mark.unit
def test_sites_graveyard_and_dirty_helpers(
    make_site,
    fixed_utc_timestamp: IsoTimestamp,
) -> None:
    """Verify get_any, find_tombstoned, resolve_active, dirty_entities, and mark_clean."""
    s1 = make_site("SID-000001").mark_dirty()
    s2 = make_site(
        "SID-000002",
        urn="urn:gda:site:us:nh:bow:old_church_s000002",
        tombstone=Tombstone[SiteID]().retire(
            timestamp=fixed_utc_timestamp,
            superseded_by=SiteID("SID-000001"),
        ),
    )
    s3 = make_site(
        "SID-000003",
        urn="urn:gda:site:us:nh:bow:dead_s000003",
        tombstone=Tombstone[SiteID]().retire(timestamp=fixed_utc_timestamp),
    )
    s4 = make_site(
        "SID-000004",
        urn="urn:gda:site:us:nh:bow:cyc4_s000004",
        tombstone=Tombstone[SiteID]().retire(
            timestamp=fixed_utc_timestamp,
            superseded_by=SiteID("SID-000005"),
        ),
    )
    s5 = make_site(
        "SID-000005",
        urn="urn:gda:site:us:nh:bow:cyc5_s000005",
        tombstone=Tombstone[SiteID]().retire(
            timestamp=fixed_utc_timestamp,
            superseded_by=SiteID("SID-000004"),
        ),
    )

    coll = Sites([s1, s2, s3, s4, s5])
    assert coll.dirty_entities() == [s1]
    coll.mark_clean()
    assert coll.dirty_entities() == []
    assert coll.is_dirty is False

    assert coll.get_any("SID-000002") == s2
    assert coll.get_any("SID-999999") is None
    assert coll.get_any(12345) is None  # type: ignore[arg-type]
    assert len(coll.find_tombstoned()) == 4

    assert coll.resolve_active("SID-000001") == coll["SID-000001"]
    assert coll.resolve_active("SID-000002") == coll["SID-000001"]
    assert coll.resolve_active("SID-000003") is None
    assert coll.resolve_active("SID-000004") is None
    assert coll.resolve_active("SID-999999") is None


@pytest.mark.unit
def test_sites_find_by_location_and_category_returns_active_entities(make_site) -> None:
    """Verify querying by location and category returns active sites."""
    site1 = make_site("SID-000001", location_id="LOC-000001", category=SiteType.CHURCH)
    site2 = make_site("SID-000002", location_id="LOC-000001", category=SiteType.CEMETERY)
    coll = Sites([site1, site2])

    loc_sites = coll.find_by_location("LOC-000001")
    assert len(loc_sites) == 2
    assert {s.id for s in loc_sites} == {site1.id, site2.id}

    assert coll.find_by_location("LOC-000099") == []
    assert coll.find_by_location(LocationID("LOC-000099")) == []

    church_sites = coll.find_by_category(SiteType.CHURCH)
    assert len(church_sites) == 1
    assert church_sites[0].id == site1.id
    assert coll.find_by_category(SiteType.HOSPITAL) == []
    assert coll.find_by_category("CHURCH") == [site1]


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Tombstoned containment, peer bucket retention, and missing alias keys.
# ==============================================================================


@pytest.mark.unit
def test_sites_contains_tombstoned_and_iteration(make_site, tombstoned_site) -> None:
    """Verify tombstoned site is excluded from active len/iter while iter_all includes it."""
    active = make_site("SID-000001")
    coll = Sites([active, tombstoned_site])

    assert len(coll) == 1
    assert tombstoned_site.id not in coll
    assert "SID-000002" not in coll
    assert tombstoned_site.canonical_urn not in coll
    assert coll.get(tombstoned_site.id) is None
    assert coll.get("SID-000002") is None
    assert "SID-999999" not in coll
    assert "urn:gda:site:not:real" not in coll
    assert list(coll) == [active]
    assert len(list(coll.iter_all())) == 2


@pytest.mark.unit
def test_sites_update_retains_bucket_when_peers_exist_and_handles_missing_key(make_site) -> None:
    """Verify bucket pruning preserves active peers and tolerates cleared alias buckets."""
    site1 = make_site("SID-000001", location_id="LOC-000001", category=SiteType.CHURCH).add_alias(
        "Shared"
    )
    site2 = make_site("SID-000002", location_id="LOC-000001", category=SiteType.CHURCH).add_alias(
        "Shared"
    )
    coll = Sites([site1, site2])

    moved_site1 = site1.evolve(
        name=site1.name.remove_alias("Shared"),
        location_id="LOC-000002",
        category=SiteType.CEMETERY,
        is_active=False,
    )
    coll.update(moved_site1)

    assert LocationID("LOC-000001") in coll._location_index
    assert SiteID("SID-000002") in coll._location_index[LocationID("LOC-000001")]
    assert SiteType.CHURCH in coll._category_index
    assert SiteID("SID-000002") in coll._category_index[SiteType.CHURCH]
    assert coll._alias_index["shared"] == {site2.id}
    assert coll["SID-000001"].is_active is False

    site2_with_alias = make_site("SID-000003").add_alias("Solo Alias")
    coll2 = Sites([site2_with_alias])
    coll2._alias_index.clear()
    coll2.update(site2_with_alias.remove_alias("Solo Alias"))
    assert "solo alias" not in coll2._alias_index


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Invalid lookup keys, type checks, missing FKs, and lifecycle transitions.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_sites_lookup_and_mutation_error_paths(make_site, tombstoned_site) -> None:
    """Verify error handling across invalid keys, tombstoned lookups, add/update, and create."""
    site = make_site("SID-000001")
    coll = Sites([site, tombstoned_site])

    assert (12345 in coll) is False  # type: ignore[operator]
    with pytest.raises(SiteNotFoundError, match="Site not found"):
        _ = coll[12345]  # type: ignore[index]
    with pytest.raises(SiteNotFoundError, match="Site not found"):
        _ = coll["SID-000099"]
    with pytest.raises(SiteNotFoundError, match="Site has been tombstoned"):
        _ = coll["SID-000002"]
    with pytest.raises(SiteNotFoundError, match="Site has been tombstoned"):
        _ = coll[tombstoned_site.id]
    with pytest.raises(SiteNotFoundError, match="Site has been tombstoned"):
        _ = coll[tombstoned_site.canonical_urn]

    with pytest.raises(TypeError, match="Expected Site instance"):
        coll.add("not-a-site")  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="Expected Site instance"):
        coll.update("not-a-site")  # type: ignore[arg-type]
    with pytest.raises(SiteNotFoundError, match="not found in registry"):
        Sites().update(site)

    loc_coll = MagicMock()
    loc_coll.__contains__.return_value = False
    with pytest.raises(SiteValidationError, match="does not exist or is tombstoned"):
        Sites().create(
            name="Bow Center Cemetery",
            category=SiteType.CEMETERY,
            location_id="LOC-000001",
            locations_collection=loc_coll,
        )

    with pytest.raises(ModelFormatError, match="cannot be empty"):
        Sites().create(name=" ", category=SiteType.OTHER, location_id="LOC-000001")


# ==============================================================================
# GROUP 5: Filesystem, CLI & Integration
# Note: Creation minting, soft_delete/undelete flow, and persistence delegation.
# ==============================================================================


@pytest.mark.unit
def test_sites_create_soft_delete_undelete_and_persistence_delegation(
    mock_locations_collection: MagicMock,
) -> None:
    """Verify create ID/URN minting, soft_delete/undelete flow, and DB/IO facade delegation."""
    coll = Sites()
    new_site = coll.create(
        name="Bow Center Cemetery",
        category=SiteType.CEMETERY,
        location_id="LOC-000001",
        alternate_names=["Old Center Ground"],
        locations_collection=mock_locations_collection,
    )
    assert new_site.id == SiteID("SID-000001")
    assert new_site.canonical_urn == "urn:gda:site:loc_000001:bow_center_cemetery_s000001"
    assert "Old Center Ground" in new_site.aliases

    explicit_site = coll.create(
        name="Explicit Site",
        category=SiteType.CHURCH,
        location_id="LOC-000001",
        canonical_urn="urn:gda:site:us:nh:bow:explicit_s000002",
    )
    assert explicit_site.canonical_urn == "urn:gda:site:us:nh:bow:explicit_s000002"

    retired = coll.soft_delete("SID-000001", reason="Facility closed")
    assert retired.tombstone.is_deprecated is True
    assert "SID-000001" not in coll

    restored = coll.undelete("SID-000001", locations_collection=mock_locations_collection)
    assert restored.tombstone.is_deprecated is False
    assert "SID-000001" in coll

    with (
        patch("gen_desk.entity.sites.collection.load_from_db", return_value=2) as mock_load,
        patch("gen_desk.entity.sites.collection.save_to_db", return_value=2) as mock_save,
    ):
        db_coll = Sites.from_database()
        assert mock_load.call_count == 1
        assert db_coll.load_from_db() == 2
        assert db_coll.save_to_db() == 2
        mock_save.assert_called_once_with(db_coll)
        assert db_coll.refresh() == 2

    with (
        patch("gen_desk.entity.sites.collection.import_file", return_value=5) as mock_import,
        patch("gen_desk.entity.sites.collection.export_file", return_value=5) as mock_export,
    ):
        assert coll.import_file("dummy.json") == 5
        mock_import.assert_called_once_with(coll, "dummy.json")
        assert coll.export_file("dummy_out.json", include_graveyard=False) == 5
        mock_export.assert_called_once_with(coll, "dummy_out.json", include_graveyard=False)
