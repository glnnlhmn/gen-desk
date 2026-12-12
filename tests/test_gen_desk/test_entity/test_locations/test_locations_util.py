"""Path: tests/test_gen_desk/test_entity/test_locations/test_locations_util.py

Unit, regression, and integration test suite for location domain utilities (LU).

Operational Role:
    Verifies jurisdictional hierarchy construction, graveyard lifecycle
    (can_tombstone, tombstone_location, can_undelete, undelete_location),
    atomic child reparenting, file serialization round-trips (including
    Hypothesis property tests and UTF-8 BOM/CRLF JSON), and SQLite persistence.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from gen_desk.core.enums.archival import NoteType
from gen_desk.core.enums.location import JurisdictionCategory
from gen_desk.core.enums.vital import HistoricNameType
from gen_desk.core.errors import ModelFormatError
from gen_desk.entity.locations.collection import Locations
from gen_desk.entity.locations.errors import LocationHierarchyError
from gen_desk.entity.locations.util import (
    build_jurisdiction_hierarchy,
    can_tombstone,
    can_undelete,
    export_file,
    import_file,
    load_from_db,
    save_to_db,
    tombstone_location,
    undelete_location,
)
from gen_desk.io.json import GDAJsonIO
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import LocationID
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.name import NameThing
from gen_desk.model.base.note import Note
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.entity.location import Location

__version__ = "1.0.1+build.1"

_ST_PLACE_NAME = (
    st.from_regex(r"[A-Za-z][A-Za-z0-9 ]{0,20}", fullmatch=True)
    .map(lambda s: " ".join(s.split()))
    .filter(bool)
)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: End-to-end hierarchy creation and leaf retirement smoke checks.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_build_hierarchy_and_leaf_tombstone_smoke(
    empty_collection: Locations,
    populated_collection: Locations,
) -> None:
    """Verify build_jurisdiction_hierarchy and leaf tombstone_location succeed."""
    loc = build_jurisdiction_hierarchy(empty_collection, country="United States")
    assert loc.category == JurisdictionCategory.COUNTRY
    assert loc.canonical_urn == "urn:gda:loc:united_states"
    assert loc.id == LocationID("LOC-000001")
    assert len(empty_collection) == 1

    leaf_id = LocationID("LOC-000005")
    retired = tombstone_location(populated_collection, leaf_id, reason="Boundary dissolved")
    assert retired.tombstone.is_deprecated is True
    assert retired.tombstone.superseded_by is None
    assert retired.is_dirty is True
    assert leaf_id not in populated_collection


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Pattern 1-7 hierarchy building, deduplication, reparenting, and undelete.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.parametrize(
    ("kwargs", "expected_cat", "expected_urn", "expected_len"),
    [
        (
            {
                "country": "United States",
                "state": "New Hampshire",
                "county": "Merrimack",
                "township": "Bow",
                "local": "Bow Center",
            },
            JurisdictionCategory.MUNICIPALITY,
            "urn:gda:loc:united_states:new_hampshire:merrimack:bow:bow_center",
            5,
        ),
        (
            {"country": "USA", "state": "Maine"},
            JurisdictionCategory.STATOID,
            "urn:gda:loc:usa:maine",
            2,
        ),
        (
            {"country": "USA", "state": "Virginia", "local": "Richmond"},
            JurisdictionCategory.MUNICIPALITY,
            "urn:gda:loc:usa:virginia:richmond",
            3,
        ),
        (
            {
                "country": "USA",
                "state": "California",
                "county": "Los Angeles",
                "local": "Los Angeles",
            },
            JurisdictionCategory.MUNICIPALITY,
            "urn:gda:loc:usa:california:los_angeles:los_angeles",
            4,
        ),
        (
            {"country": "USA", "state": "NH", "county": "Merrimack", "township": "Bow"},
            JurisdictionCategory.CIVIL_TOWNSHIP,
            "urn:gda:loc:usa:nh:merrimack:bow",
            4,
        ),
    ],
    ids=[
        "pattern-5-five-tiers",
        "pattern-2-statoid",
        "pattern-7-independent-city",
        "pattern-6-county-municipality",
        "pattern-4-township",
    ],
)
def test_build_jurisdiction_hierarchy_patterns(
    empty_collection: Locations,
    kwargs: dict[str, str],
    expected_cat: JurisdictionCategory,
    expected_urn: str,
    expected_len: int,
) -> None:
    """Verify build_jurisdiction_hierarchy constructs Pattern 1-7 trees accurately."""
    leaf = build_jurisdiction_hierarchy(empty_collection, **kwargs)
    assert leaf.category == expected_cat
    assert leaf.canonical_urn == expected_urn
    assert len(empty_collection) == expected_len


@pytest.mark.unit
def test_build_jurisdiction_hierarchy_deduplication_and_max_id_increment(
    empty_collection: Locations,
    valid_audit: AuditStamp,
) -> None:
    """Verify hierarchy builds reuse existing URNs and increment past max ID."""
    loc1 = build_jurisdiction_hierarchy(
        empty_collection, country="USA", state="NH", county="Merrimack"
    )
    loc2 = build_jurisdiction_hierarchy(
        empty_collection, country="USA", state="NH", county="Merrimack"
    )
    assert loc1.id == loc2.id
    assert len(empty_collection) == 3

    existing = Location.create(
        location_id=LocationID("LOC-000007"),
        audit=valid_audit,
        name=NameThing.create(raw="Existing Top Tier", canonical="Existing Top Tier"),
        category=JurisdictionCategory.COUNTRY,
        canonical_urn="urn:gda:loc:top",
        tombstone=Tombstone[LocationID](),
    )
    empty_collection.add(existing)
    new_loc = build_jurisdiction_hierarchy(empty_collection, country="Canada")
    assert new_loc.id == LocationID("LOC-000008")


@pytest.mark.unit
def test_tombstone_reparenting_and_undelete_lifecycle(
    populated_collection: Locations,
    valid_audit: AuditStamp,
    fixed_utc_timestamp: IsoTimestamp,
) -> None:
    """Verify atomic child reparenting on tombstone and parent-first restoration on undelete."""
    target_bow = LocationID("LOC-000004")
    concord = Location.create(
        location_id=LocationID("LOC-000006"),
        audit=valid_audit,
        name=NameThing.create(raw="Concord", canonical="Concord"),
        category=JurisdictionCategory.CIVIL_TOWNSHIP,
        canonical_urn="urn:gda:loc:united_states:nh:merrimack:concord",
        parent_id=LocationID("LOC-000003"),
        tombstone=Tombstone[LocationID](),
    )
    populated_collection.add(concord)

    retired = tombstone_location(
        populated_collection,
        loc_id=target_bow,
        reason="Annexed by Concord",
        superseded_by=concord.id,
    )
    assert retired.tombstone.superseded_by == concord.id
    assert target_bow not in populated_collection._parent_index
    child_center = populated_collection[LocationID("LOC-000005")]
    assert child_center.parent_id == concord.id

    dead_child = Location.create(
        location_id=LocationID("LOC-000007"),
        audit=valid_audit,
        name=NameThing.create(raw="Old Hamlet", canonical="Old Hamlet"),
        category=JurisdictionCategory.MUNICIPALITY,
        canonical_urn="urn:gda:loc:united_states:nh:merrimack:concord:old_hamlet",
        parent_id=concord.id,
        tombstone=Tombstone[LocationID]().retire(timestamp=fixed_utc_timestamp),
    )
    populated_collection.add(dead_child)
    hopkinton = Location.create(
        location_id=LocationID("LOC-000008"),
        audit=valid_audit,
        name=NameThing.create(raw="Hopkinton", canonical="Hopkinton"),
        category=JurisdictionCategory.CIVIL_TOWNSHIP,
        canonical_urn="urn:gda:loc:united_states:nh:merrimack:hopkinton",
        parent_id=LocationID("LOC-000003"),
        tombstone=Tombstone[LocationID](),
    )
    populated_collection.add(hopkinton)
    tombstone_location(
        populated_collection,
        loc_id=concord.id,
        reason="Merged into Hopkinton",
        superseded_by=hopkinton.id,
    )
    assert concord.id in populated_collection._parent_index

    tombstone_location(populated_collection, "LOC-000005", reason="Leaf retired")
    tombstone_location(populated_collection, "LOC-000008", reason="Parent retired")
    ok, err = can_undelete(populated_collection, "LOC-000005")
    assert ok is False
    assert "parent jurisdiction 'LOC-000008' is missing or tombstoned" in str(err)

    assert undelete_location(populated_collection, "LOC-000008").tombstone.is_deprecated is False
    assert undelete_location(populated_collection, "LOC-000005").tombstone.is_deprecated is False

    col = Locations()
    c = col.create(name="Canada", category=JurisdictionCategory.COUNTRY)
    col.soft_delete(c.id, reason="Test")
    assert col.undelete(c.id).tombstone.is_deprecated is False


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Parametrized hierarchy builder, tombstone, and undelete guard rejections.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("kwargs", "match_pattern"),
    [
        ({"country": " "}, "must contain a country"),
        ({"country": "USA", "state": None, "county": "Merrimack"}, "without state"),
        (
            {"country": "USA", "state": "NH", "county": None, "township": "Bow"},
            "without county",
        ),
    ],
    ids=["blank-country", "county-without-state", "township-without-county"],
)
def test_build_jurisdiction_hierarchy_invalid_inputs_raise_error(
    empty_collection: Locations,
    kwargs: dict[str, Any],
    match_pattern: str,
) -> None:
    """Verify build_jurisdiction_hierarchy rejects missing intermediate tiers."""
    with pytest.raises(ModelFormatError, match=match_pattern):
        build_jurisdiction_hierarchy(empty_collection, **kwargs)


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("target_id", "superseded_by", "extra_children", "expected_msg"),
    [
        ("LOC-999999", None, 0, "does not exist in collection"),
        ("LOC-000005", "LOC-000005", 0, "cannot be the entity itself"),
        ("LOC-000005", "LOC-888888", 0, "does not exist in collection"),
        ("LOC-000004", None, 0, "active child jurisdictions"),
        ("LOC-000004", None, 4, r"total\)"),
        ("LOC-000003", "LOC-000002", 0, "must match the jurisdiction tier"),
    ],
    ids=[
        "missing-target",
        "self-supersession",
        "missing-replacement",
        "active-child-without-replacement",
        "child-overflow-preview",
        "category-tier-mismatch",
    ],
)
def test_can_tombstone_guard_rejections(
    populated_collection: Locations,
    valid_audit: AuditStamp,
    target_id: str,
    superseded_by: str | None,
    extra_children: int,
    expected_msg: str,
) -> None:
    """Verify can_tombstone and tombstone_location reject invalid preconditions."""
    for i in range(10, 10 + extra_children):
        populated_collection.add(
            Location.create(
                location_id=LocationID(f"LOC-0000{i}"),
                audit=valid_audit,
                name=NameThing.create(raw=f"Child {i}", canonical=f"Child {i}"),
                category=JurisdictionCategory.MUNICIPALITY,
                canonical_urn=f"urn:gda:loc:united_states:nh:merrimack:bow:c{i}",
                parent_id=LocationID("LOC-000004"),
                tombstone=Tombstone[LocationID](),
            )
        )

    ok, err = can_tombstone(populated_collection, target_id, superseded_by=superseded_by)
    assert ok is False
    assert "total)" in str(err) if expected_msg == r"total\)" else expected_msg in str(err)

    with pytest.raises(LocationHierarchyError, match=expected_msg):
        tombstone_location(
            populated_collection,
            target_id,
            reason="Invalid",
            superseded_by=superseded_by,
        )


@pytest.mark.unit
@pytest.mark.regression
def test_can_tombstone_and_can_undelete_deprecated_state_guards(
    populated_collection: Locations,
    valid_audit: AuditStamp,
    fixed_utc_timestamp: IsoTimestamp,
) -> None:
    """Verify already-tombstoned targets/replacements and non-tombstoned undelete checks."""
    leaf_id = LocationID("LOC-000005")
    assert can_undelete(populated_collection, "LOC-999999")[0] is False
    assert can_undelete(populated_collection, leaf_id)[0] is False
    with pytest.raises(LocationHierarchyError, match="is not tombstoned"):
        undelete_location(populated_collection, leaf_id)

    dead_leaf = Location.create(
        location_id=LocationID("LOC-000006"),
        audit=valid_audit,
        name=NameThing.create(raw="Old", canonical="Old"),
        category=JurisdictionCategory.MUNICIPALITY,
        canonical_urn="urn:gda:loc:old",
        tombstone=Tombstone[LocationID]().retire(timestamp=fixed_utc_timestamp),
    )
    populated_collection._registry[dead_leaf.id] = dead_leaf
    ok_rep, err_rep = can_tombstone(populated_collection, leaf_id, superseded_by=dead_leaf.id)
    assert ok_rep is False
    assert "itself tombstoned" in str(err_rep)

    tombstone_location(populated_collection, leaf_id, reason="Obsolete")
    ok_dup, err_dup = can_tombstone(populated_collection, leaf_id)
    assert ok_dup is False
    assert "already tombstoned" in str(err_dup)


# ==============================================================================
# GROUP 5: Filesystem, CLI & Integration
# Note: JSON export/import round-trips (Hypothesis + BOM/CRLF) and SQLite persistence.
# ==============================================================================


@pytest.mark.integration
def test_export_and_import_file_round_trip_and_bom_crlf(
    populated_collection: Locations,
    tmp_path: Path,
) -> None:
    """Verify export_file and import_file preserve tombstones, graveyard flag, and BOM/CRLF JSON."""
    assert import_file(Locations(), tmp_path / "missing.json") == 0

    tombstone_location(populated_collection, "LOC-000005", reason="Dissolved")
    out_path = tmp_path / "export" / "locations.json"
    assert export_file(populated_collection, out_path, include_graveyard=True) == 5
    assert export_file(populated_collection, tmp_path / "active.json", include_graveyard=False) == 4

    bom_crlf_path = tmp_path / "export" / "bom_crlf_locations.json"
    raw_text = out_path.read_text(encoding="utf-8").replace("\n", "\r\n")
    bom_crlf_path.write_bytes(b"\xef\xbb\xbf" + raw_text.encode("utf-8"))

    new_collection = Locations()
    assert import_file(new_collection, bom_crlf_path) == 5
    assert len(new_collection) == 4
    assert len(new_collection.find_tombstoned()) == 1

    orig = populated_collection[LocationID("LOC-000004")]
    restored = new_collection[LocationID("LOC-000004")]
    assert orig.canonical_urn == restored.canonical_urn
    assert orig.is_primary_local_authority == restored.is_primary_local_authority


@pytest.mark.integration
def test_export_and_import_historical_names_notes_and_in_memory_objects(
    empty_collection: Locations,
    valid_audit: AuditStamp,
    tmp_path: Path,
) -> None:
    """Verify historical names, notes, and in-memory Note objects round-trip cleanly."""
    loc = Location.create(
        location_id=LocationID("LOC-000001"),
        audit=valid_audit,
        name=NameThing.create(raw="Old Province", canonical="Old Province").add_historic_variant(
            raw="Ancient Province",
            name="Ancient Province",
            historic_name_type=HistoricNameType.HISTORICAL,
        ),
        category=JurisdictionCategory.STATOID,
        canonical_urn="urn:gda:loc:old_prov",
        tombstone=Tombstone[LocationID](),
    )
    empty_collection.add(loc)
    out_path = tmp_path / "historic_export.json"
    assert export_file(empty_collection, out_path) == 1
    payload_out = GDAJsonIO.read(out_path)
    assert payload_out["locations"][0]["historical_names"][0]["raw"] == "Ancient Province"

    payload = {
        "locations": [
            {
                "id": "LOC-000001",
                "name": {"raw": "Old Towne", "canonical": "Old Towne"},
                "category": "MUNICIPALITY",
                "canonical_urn": "urn:gda:loc:old_towne",
                "parent_id": None,
                "is_primary_local_authority": True,
                "is_unincorporated": False,
                "alternate_names": ["Towne", "Old Towne", "Towne"],
                "historical_names": [
                    {
                        "raw": "Ancient Towne",
                        "canonical": "Ancient Towne",
                        "historic_name_type": HistoricNameType.HISTORICAL.value,
                    },
                    {
                        "raw_name": "Olde Towne",
                        "canonical_name": "Olde Towne",
                    },
                    "non_dict_variant_ignored",
                    {
                        "raw": "Ancient Towne",
                        "canonical": "Ancient Towne",
                        "historic_name_type": HistoricNameType.HISTORICAL.value,
                    },
                ],
                "notes": [
                    {
                        "note_id": "NOT-000001",
                        "note_type": NoteType.GENERAL.value,
                        "text": "Imported research memo with explicit audit.",
                        "audit": {
                            "created_at": "2026-10-18T12:00:00Z",
                            "updated_at": "2026-10-18T12:00:00Z",
                        },
                    },
                    {
                        "note_id": "NOT-000002",
                        "note_type": NoteType.RESEARCH.value,
                        "text": "Imported research memo using default audit.",
                    },
                    "non_dict_note_ignored",
                ],
            },
            {
                "id": "LOC-000002",
                "name": "Plain String Name",
                "category": "COUNTRY",
                "canonical_urn": "urn:gda:loc:plain",
            },
        ]
    }
    json_path = tmp_path / "custom_import.json"
    GDAJsonIO.write(json_path, payload)

    col_custom = Locations()
    assert import_file(col_custom, json_path) == 2
    loc1 = col_custom[LocationID("LOC-000001")]
    assert len(loc1.name.historic) == 2
    assert len(loc1.notes) == 2
    assert col_custom[LocationID("LOC-000002")].name.canonical == "Plain String Name"

    mock_note = Note.create(
        note_id="NOT-000001",
        note_type=NoteType.GENERAL,
        text="Direct note object",
        audit=valid_audit,
    )
    in_memory_payload = {
        "locations": [
            {
                "id": "LOC-000001",
                "name": "Township",
                "category": "CIVIL_TOWNSHIP",
                "canonical_urn": "urn:gda:loc:township",
                "notes": [mock_note],
            }
        ]
    }
    dummy_path = tmp_path / "in_memory_notes.json"
    dummy_path.write_text("{}", encoding="utf-8")
    col_mem = Locations()
    with patch("gen_desk.io.json.GDAJsonIO.read", return_value=in_memory_payload):
        assert import_file(col_mem, dummy_path) == 1
    assert col_mem[LocationID("LOC-000001")].notes[0] is mock_note


@pytest.mark.integration
@given(country_name=_ST_PLACE_NAME, state_name=_ST_PLACE_NAME)
@settings(max_examples=25)
def test_export_import_file_hypothesis_round_trip(
    tmp_path_factory: pytest.TempPathFactory,
    country_name: str,
    state_name: str,
) -> None:
    """Verify export_file -> import_file lossless round-trip across generated place names."""
    work_dir = tmp_path_factory.mktemp("loc_prop")
    json_path = work_dir / "prop_locs.json"

    coll = Locations()
    leaf = build_jurisdiction_hierarchy(coll, country=country_name, state=state_name)
    assert export_file(coll, json_path) == 2

    restored = Locations()
    assert import_file(restored, json_path) == 2
    loaded = restored[leaf.id]
    assert loaded.canonical_name == leaf.canonical_name
    assert loaded.canonical_urn == leaf.canonical_urn
    assert loaded.parent_id == leaf.parent_id


@pytest.mark.integration
def test_save_to_db_and_load_from_db_execution(
    populated_collection: Locations,
) -> None:
    """Verify save_to_db commits entities and load_from_db populates collection."""
    mock_cursor = MagicMock()
    mock_cursor.fetchall.return_value = [{"id": "LOC-000001", "name": "USA", "category": "COUNTRY"}]

    mock_conn = MagicMock()
    mock_conn.execute.return_value = mock_cursor
    mock_conn_ctx = MagicMock()
    mock_conn_ctx.__enter__.return_value = mock_conn

    mock_tx = MagicMock()
    mock_tx_ctx = MagicMock()
    mock_tx_ctx.__enter__.return_value = mock_tx

    mock_session = MagicMock()
    mock_session.get_connection.return_value = mock_conn_ctx
    mock_session.transaction.return_value = mock_tx_ctx

    mock_mapper = MagicMock()
    mock_mapper.to_row.return_value = {"id": "LOC-000001", "name": "USA"}
    mock_mapper.from_row.return_value = populated_collection[LocationID("LOC-000001")]

    with (
        patch("gen_desk.db.session.DatabaseSessionManager", return_value=mock_session),
        patch("gen_desk.db.schema.SchemaManager") as mock_schema_cls,
        patch("gen_desk.db.mapper.LocationRowMapper", return_value=mock_mapper),
    ):
        written = save_to_db(populated_collection)
        assert written == 5
        assert mock_tx.execute.call_count == 5

        fresh_collection = Locations()
        loaded = load_from_db(fresh_collection)
        assert loaded == 1
        assert len(fresh_collection) == 1
        mock_schema_cls.return_value.init_db.assert_called()
