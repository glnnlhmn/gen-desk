"""Path: tests/test_gen_desk/test_entity/test_organizations/test_organizations_util.py

Comprehensive test suite verifying Organization lifecycle, JSON I/O, and SQLite persistence.

Operational Role:
    Exercises can_tombstone, tombstone_organization (with child reparenting),
    can_undelete, undelete_organization, temporal parsers, JSON export/import
    round-trips (including Hypothesis property tests and UTF-8 BOM/CRLF files),
    and SQLite database persistence routines.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from gen_desk.core.enums.archival import NoteType
from gen_desk.core.enums.orgs import OrganizationCategory
from gen_desk.core.enums.vital import HistoricNameType
from gen_desk.entity.organizations.collection import Organizations
from gen_desk.entity.organizations.errors import (
    OrganizationHierarchyError,
    OrganizationValidationError,
)
from gen_desk.entity.organizations.util import (
    _parse_event_date,
    _parse_time_period,
    can_tombstone,
    can_undelete,
    export_file,
    import_file,
    load_from_db,
    save_to_db,
    tombstone_organization,
    undelete_organization,
)
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import NoteID, OrganizationID
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate, TimePeriod
from gen_desk.model.base.note import Note
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.entity.organization import Organization

__version__ = "1.0.1+build.1"

_ST_ORG_NAME = (
    st.text(
        alphabet=st.characters(
            whitelist_categories=("L", "N", "Zs"),
            blacklist_characters="\r\n\x00",
        ),
        min_size=1,
        max_size=24,
    )
    .map(lambda s: s.strip())
    .filter(bool)
)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Happy-path organization retirement with reparenting and restoration.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_tombstone_and_undelete_organization_smoke(
    make_organization: Callable[..., Organization],
    mock_locations_collection: MagicMock,
    mock_sites_collection: MagicMock,
) -> None:
    """Verify tombstone_organization reparents active children and undelete_organization restores."""
    parent1 = make_organization(
        "ORG-000001", name="State Lodge", category=OrganizationCategory.FRATERNAL
    )
    parent2 = make_organization(
        "ORG-000002", name="New State Lodge", category=OrganizationCategory.FRATERNAL
    )
    child = make_organization(
        "ORG-000010",
        name="Chapter 10",
        category=OrganizationCategory.FRATERNAL,
        parent_org_id=str(parent1.id),
    )
    coll = Organizations([parent1, parent2, child])

    retired = tombstone_organization(
        coll,
        org_id=parent1.id,
        reason="Merged into New State Lodge",
        superseded_by=parent2.id,
    )
    assert retired.tombstone.is_deprecated is True
    assert retired.tombstone.superseded_by == parent2.id
    assert len(coll.find_children(parent2.id)) == 1
    assert parent1.id not in coll._parent_index

    restored = undelete_organization(
        coll,
        org_id=parent1.id,
        locations_collection=mock_locations_collection,
        sites_collection=mock_sites_collection,
    )
    assert restored.tombstone.is_deprecated is False
    assert restored.is_dirty is True


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Child reparenting with mixed dead/active children, standalone undelete, parsers.
# ==============================================================================


@pytest.mark.unit
def test_tombstone_reparenting_retains_dead_child_bucket_and_standalone_undelete(
    make_organization: Callable[..., Organization],
    fixed_utc_timestamp: IsoTimestamp,
) -> None:
    """Verify _parent_index retains tombstoned children during reparenting and standalone undelete."""
    parent1 = make_organization(
        "ORG-000001", name="State Lodge", category=OrganizationCategory.FRATERNAL
    )
    parent2 = make_organization(
        "ORG-000002", name="New State Lodge", category=OrganizationCategory.FRATERNAL
    )
    dead_child = make_organization(
        "ORG-000019",
        name="Retired Chapter",
        category=OrganizationCategory.FRATERNAL,
        parent_org_id=str(parent1.id),
        tombstone=Tombstone[OrganizationID]().retire(timestamp=fixed_utc_timestamp),
    )
    active_child = make_organization(
        "ORG-000020",
        name="Active Chapter",
        category=OrganizationCategory.FRATERNAL,
        parent_org_id=str(parent1.id),
    )
    coll = Organizations([parent1, parent2, dead_child, active_child])

    tombstone_organization(
        coll,
        org_id=parent1.id,
        reason="Merged",
        superseded_by=parent2.id,
    )
    assert parent1.id in coll._parent_index
    assert len(coll.find_children(parent2.id)) == 1

    standalone_dead = make_organization(
        "ORG-000006",
        parent_org_id=None,
        location_id=None,
        meeting_site_id=None,
        tombstone=Tombstone[OrganizationID]().retire(timestamp=fixed_utc_timestamp),
    )
    coll.add(standalone_dead)
    restored_standalone = undelete_organization(coll, standalone_dead.id)
    assert restored_standalone.tombstone.is_deprecated is False


@pytest.mark.unit
def test_parse_event_date_and_time_period_branches() -> None:
    """Verify _parse_event_date and _parse_time_period handle all input variations."""
    ev = EventDate.create("1890")
    assert _parse_event_date(None) is None
    assert _parse_event_date(ev) is ev
    assert str(_parse_event_date({"date": "1900", "modifier": "EXACT"}).date) == "1900"  # type: ignore[union-attr]
    assert str(_parse_event_date("1910").date) == "1910"  # type: ignore[union-attr]

    tp = TimePeriod(start_date=ev)
    assert _parse_time_period(tp) is tp
    assert _parse_time_period(None) is None
    assert _parse_time_period("bad") is None
    assert _parse_time_period({}) is None
    parsed = _parse_time_period({"start_date": "1890", "end_date": "1950"})
    assert parsed is not None
    assert str(parsed.start_date.date) == "1890"  # type: ignore[union-attr]


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Parametrized tombstone and undelete guard rejections.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("target_id", "superseded_by", "child_count", "expected_msg", "unexpected_msg"),
    [
        ("ORG-999999", None, 0, "does not exist", None),
        ("ORG-000004", None, 0, "already tombstoned", None),
        ("ORG-000001", "ORG-000001", 0, "cannot be the entity itself", None),
        ("ORG-000001", "ORG-888888", 0, "does not exist", None),
        ("ORG-000001", "ORG-000004", 0, "itself tombstoned", None),
        ("ORG-000001", "ORG-000003", 0, "must match the organization category", None),
        ("ORG-000001", None, 1, "active child organizations", "total)"),
        ("ORG-000001", None, 4, r"total\)", None),
    ],
    ids=[
        "missing-target",
        "already-tombstoned",
        "self-supersession",
        "missing-replacement",
        "tombstoned-replacement",
        "category-mismatch",
        "single-active-child",
        "four-active-children-overflow",
    ],
)
def test_can_tombstone_guard_rejections(
    make_organization: Callable[..., Organization],
    fixed_utc_timestamp: IsoTimestamp,
    target_id: str,
    superseded_by: str | None,
    child_count: int,
    expected_msg: str,
    unexpected_msg: str | None,
) -> None:
    """Verify can_tombstone rejects all invalid retirement preconditions."""
    parent1 = make_organization(
        "ORG-000001", name="State Lodge", category=OrganizationCategory.FRATERNAL
    )
    wrong_cat = make_organization(
        "ORG-000003", name="Civic Body", category=OrganizationCategory.CIVIC_SERVICE
    )
    dead_org = make_organization(
        "ORG-000004",
        name="Dead Lodge",
        category=OrganizationCategory.FRATERNAL,
        tombstone=Tombstone[OrganizationID]().retire(timestamp=fixed_utc_timestamp),
    )
    coll = Organizations([parent1, wrong_cat, dead_org])
    for idx in range(10, 10 + child_count):
        coll.add(
            make_organization(
                f"ORG-0000{idx}",
                name=f"Chapter {idx}",
                category=OrganizationCategory.FRATERNAL,
                parent_org_id=str(parent1.id),
            )
        )

    ok, err = can_tombstone(coll, target_id, superseded_by=superseded_by)
    assert ok is False
    assert "total)" in str(err) if expected_msg == r"total\)" else expected_msg in str(err)
    if unexpected_msg is not None:
        assert unexpected_msg not in str(err)

    with pytest.raises(OrganizationHierarchyError, match=expected_msg):
        tombstone_organization(coll, target_id, reason="Invalid", superseded_by=superseded_by)


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("target_id", "expected_msg"),
    [
        ("ORG-999999", "does not exist"),
        ("ORG-000001", "is not tombstoned"),
        ("ORG-000002", "parent organization 'ORG-000099' is missing"),
        ("ORG-000003", "governing location 'LOC-999999' is missing"),
        ("ORG-000004", "meeting site 'SID-999999' is missing"),
    ],
    ids=[
        "missing-target",
        "not-tombstoned",
        "missing-parent",
        "missing-location",
        "missing-site",
    ],
)
def test_can_undelete_guard_rejections(
    make_organization: Callable[..., Organization],
    mock_locations_collection: MagicMock,
    mock_sites_collection: MagicMock,
    fixed_utc_timestamp: IsoTimestamp,
    target_id: str,
    expected_msg: str,
) -> None:
    """Verify can_undelete rejects missing, active, and FK-broken organizations."""
    active = make_organization("ORG-000001")
    dead_bad_parent = make_organization(
        "ORG-000002",
        parent_org_id="ORG-000099",
        tombstone=Tombstone[OrganizationID]().retire(timestamp=fixed_utc_timestamp),
    )
    dead_bad_loc = make_organization(
        "ORG-000003",
        parent_org_id="ORG-000001",
        location_id="LOC-999999",
        tombstone=Tombstone[OrganizationID]().retire(timestamp=fixed_utc_timestamp),
    )
    dead_bad_site = make_organization(
        "ORG-000004",
        parent_org_id="ORG-000001",
        location_id="LOC-000001",
        meeting_site_id="SID-999999",
        tombstone=Tombstone[OrganizationID]().retire(timestamp=fixed_utc_timestamp),
    )
    coll = Organizations([active, dead_bad_parent, dead_bad_loc, dead_bad_site])

    ok, err = can_undelete(
        coll,
        target_id,
        locations_collection=mock_locations_collection,
        sites_collection=mock_sites_collection,
    )
    assert ok is False
    assert expected_msg in str(err)

    with pytest.raises(OrganizationValidationError, match=expected_msg):
        undelete_organization(
            coll,
            target_id,
            locations_collection=mock_locations_collection,
            sites_collection=mock_sites_collection,
        )


# ==============================================================================
# GROUP 5: Filesystem, CLI & Integration
# Note: JSON export/import round-trips (including Hypothesis & BOM/CRLF) and SQLite I/O.
# ==============================================================================


@pytest.mark.integration
def test_import_and_export_file_round_trip_and_bom_crlf(
    valid_audit: AuditStamp,
    tmp_path: Path,
) -> None:
    """Verify import_file and export_file preserve audit, tombstone, notes, and BOM/CRLF JSON."""
    assert import_file(Organizations(), tmp_path / "nonexistent.json") == 0

    direct_note = Note.create(
        note_id=NoteID("NOT-000001"),
        note_type=NoteType.GENERAL,
        text="Direct note",
        audit=valid_audit,
    )
    now_str = str(valid_audit.created_at)
    payload = {
        "organizations": [
            {
                "id": "ORG-000001",
                "name": {"raw": "Grand Lodge", "canonical": "Grand Lodge"},
                "category": "FRATERNAL",
                "canonical_urn": "urn:gda:org:nh:grand_lodge",
                "parent_org_id": None,
                "predecessor_ids": ["ORG-000010"],
                "successor_ids": ["ORG-000011"],
                "location_id": "LOC-000001",
                "meeting_site_id": "SID-000001",
                "period": {"start_date": "1850", "end_date": "1950"},
                "alternate_names": ["NH Grand Lodge", "NH Grand Lodge"],
                "historical_names": [
                    {
                        "raw": "Provincial Grand Lodge",
                        "canonical": "Provincial Grand Lodge",
                        "historic_name_type": HistoricNameType.HISTORICAL,
                    },
                    {
                        "raw_name": "Old Grand Lodge",
                        "canonical_name": "Old Grand Lodge",
                        "status": "COLONIAL",
                    },
                    "ignored-non-dict",
                ],
                "notes": [
                    {
                        "note_id": "NOT-000002",
                        "note_type": "RESEARCH",
                        "text": "With explicit audit",
                        "audit": {"created_at": now_str, "updated_at": now_str},
                    },
                    {
                        "note_id": "NOT-000003",
                        "note_type": "GENERAL",
                        "text": "Without explicit audit",
                    },
                    direct_note,
                    "ignored-non-dict-note",
                ],
                "audit": {"created_at": now_str, "updated_at": now_str},
                "tombstone": {
                    "is_deprecated": False,
                    "deprecated_at": None,
                    "superseded_by": None,
                },
            },
            {
                "id": "ORG-000002",
                "name": "Local Lodge No. 5",
                "category": "FRATERNAL",
                "canonical_urn": "urn:gda:org:nh:grand_lodge:lodge_5",
                "parent_org_id": "ORG-000001",
            },
        ]
    }
    in_path = tmp_path / "in_orgs.json"
    in_path.write_text("{}", encoding="utf-8")

    coll = Organizations()
    with patch("gen_desk.io.json.GDAJsonIO.read", return_value=payload):
        assert import_file(coll, in_path) == 2

    org1 = coll["ORG-000001"]
    assert len(org1.historical_names) == 2
    assert len(org1.notes) == 3
    assert org1.predecessor_ids == [OrganizationID("ORG-000010")]
    assert org1.successor_ids == [OrganizationID("ORG-000011")]

    coll.soft_delete("ORG-000002", reason="Dissolved", superseded_by="ORG-000001")
    out_all = tmp_path / "export" / "all_orgs.json"
    out_active = tmp_path / "export" / "active_orgs.json"
    assert export_file(coll, out_all, include_graveyard=True) == 2
    assert export_file(coll, out_active, include_graveyard=False) == 1

    # Write UTF-8 BOM + CRLF line endings to verify lossless import_file handling
    bom_crlf_path = tmp_path / "export" / "bom_crlf_orgs.json"
    raw_text = out_all.read_text(encoding="utf-8").replace("\n", "\r\n")
    bom_crlf_path.write_bytes(b"\xef\xbb\xbf" + raw_text.encode("utf-8"))

    reimported = Organizations()
    assert import_file(reimported, bom_crlf_path) == 2
    assert len(reimported) == 1
    assert len(reimported.find_tombstoned()) == 1


@pytest.mark.integration
@given(org_name=_ST_ORG_NAME, category=st.sampled_from(list(OrganizationCategory)))
@settings(max_examples=25)
def test_export_import_file_hypothesis_round_trip(
    tmp_path_factory: pytest.TempPathFactory,
    org_name: str,
    category: OrganizationCategory,
) -> None:
    """Verify export_file -> import_file lossless round-trip across generated names/categories."""
    work_dir = tmp_path_factory.mktemp("org_prop")
    json_path = work_dir / "prop_orgs.json"

    coll = Organizations()
    created = coll.create(name=org_name, category=category)
    assert export_file(coll, json_path) == 1

    restored = Organizations()
    assert import_file(restored, json_path) == 1
    loaded = restored[created.id]
    assert loaded.canonical_name == created.canonical_name
    assert loaded.category == created.category
    assert loaded.canonical_urn == created.canonical_urn


@pytest.mark.unit
def test_load_from_db_and_save_to_db_with_mocked_mapper(
    active_organization: Organization,
) -> None:
    """Verify load_from_db and save_to_db execute queries via OrganizationRowMapper."""
    mock_cursor = MagicMock()
    mock_cursor.fetchall.return_value = [{"id": "ORG-000001"}]
    mock_conn = MagicMock()
    mock_conn.execute.return_value = mock_cursor
    mock_tx = MagicMock()

    mock_session = MagicMock()
    mock_session.get_connection.return_value.__enter__.return_value = mock_conn
    mock_session.transaction.return_value.__enter__.return_value = mock_tx

    mock_mapper = MagicMock()
    mock_mapper.from_row.return_value = active_organization
    mock_mapper.to_row.return_value = {"id": "ORG-000001", "name": "VFW Post 411"}

    with (
        patch("gen_desk.db.session.DatabaseSessionManager", return_value=mock_session),
        patch("gen_desk.db.schema.SchemaManager") as mock_schema_cls,
        patch(
            "gen_desk.db.mapper.OrganizationRowMapper",
            create=True,
            return_value=mock_mapper,
        ),
    ):
        coll = Organizations([active_organization])
        assert save_to_db(coll) == 1
        assert mock_tx.execute.call_count == 1

        fresh = Organizations()
        assert load_from_db(fresh) == 1
        assert len(fresh) == 1
        mock_schema_cls.return_value.init_db.assert_called()
