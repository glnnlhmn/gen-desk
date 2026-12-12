"""Path: tests/test_gen_desk/test_entity/test_sites/test_sites_util.py

Comprehensive test suite verifying Site lifecycle, JSON I/O, and SQLite persistence.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from gen_desk.core.enums.archival import NoteType
from gen_desk.entity.sites.collection import Sites
from gen_desk.entity.sites.errors import SiteValidationError
from gen_desk.entity.sites.util import (
    _parse_coordinates,
    _parse_event_date,
    _parse_time_period,
    can_tombstone,
    can_undelete,
    export_file,
    import_file,
    load_from_db,
    save_to_db,
    tombstone_site,
    undelete_site,
)
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.geo import Latitude, Longitude
from gen_desk.model.atom.id import NoteID, SiteID
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate, TimePeriod
from gen_desk.model.base.geo import Coordinates
from gen_desk.model.base.note import Note
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.entity.site import Site

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Real Sites() collection lifecycle and serialization smoke checks.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_sites_util_tombstone_and_undelete_smoke(
    make_site,
    mock_locations_collection: MagicMock,
) -> None:
    """Verify tombstone_site and undelete_site on real Sites() instances."""
    s1 = make_site("SID-000001")
    s2 = make_site("SID-000002")
    coll = Sites([s1, s2])

    ok, err = can_tombstone(coll, "SID-000001", superseded_by="SID-000002")
    assert ok is True and err is None

    retired = tombstone_site(
        collection=coll,
        site_id="SID-000001",
        reason="Facility merged",
        superseded_by="SID-000002",
    )
    assert retired.tombstone.is_deprecated is True
    assert retired.tombstone.superseded_by == SiteID("SID-000002")
    assert coll.get_any("SID-000001") is retired

    can_ok, can_err = can_undelete(
        coll, "SID-000001", locations_collection=mock_locations_collection
    )
    assert can_ok is True and can_err is None

    restored = undelete_site(coll, "SID-000001", locations_collection=mock_locations_collection)
    assert restored.tombstone.is_deprecated is False
    assert restored.is_dirty is True


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Temporal/coordinate parsers, JSON import/export, and DB persistence.
# ==============================================================================


@pytest.mark.unit
def test_parse_helpers_and_coordinates() -> None:
    """Verify _parse_event_date, _parse_time_period, and _parse_coordinates branches."""
    d_start = EventDate.create("1800")
    period = TimePeriod(start_date=d_start)
    assert _parse_event_date(None) is None
    assert _parse_event_date(d_start) is d_start
    assert _parse_event_date({"date": "1820", "modifier": "EXACT"}) is not None
    assert _parse_event_date("1850") is not None

    assert _parse_time_period(period) is period
    assert _parse_time_period(None) is None
    assert _parse_time_period("invalid") is None
    assert _parse_time_period({}) is None
    assert (
        _parse_time_period(
            {
                "start_date": {"date": "1800", "modifier": "EXACT"},
                "end_date": {"date": "1900", "modifier": "EXACT"},
            }
        )
        is not None
    )
    assert _parse_time_period({"start_date": "1840", "end_date": "1910"}) is not None

    coords = Coordinates(latitude=Latitude(43.12345), longitude=Longitude(-71.54321))
    assert _parse_coordinates(None) is None
    assert _parse_coordinates(coords) is coords
    assert _parse_coordinates("invalid-non-dict") is None
    assert _parse_coordinates({"latitude": 43.12345}) is None
    assert _parse_coordinates({"longitude": -71.54321}) is None
    assert _parse_coordinates({"latitude": 43.12345, "longitude": -71.54321}) == coords
    assert _parse_coordinates({"latitude": 999.0, "longitude": -71.54321}) is None


@pytest.mark.unit
@patch("gen_desk.db.session.DatabaseSessionManager")
@patch("gen_desk.db.schema.SchemaManager")
@patch("gen_desk.db.mapper.SiteRowMapper")
def test_load_and_save_to_db_with_real_collection(
    mock_mapper_cls: MagicMock,
    mock_schema_cls: MagicMock,
    mock_session_cls: MagicMock,
    make_site,
) -> None:
    """Verify load_from_db and save_to_db populate and persist real Sites() instances."""
    mock_session = MagicMock()
    mock_session_cls.return_value = mock_session
    mock_conn = MagicMock()
    mock_session.get_connection.return_value.__enter__.return_value = mock_conn
    mock_cursor = MagicMock()
    mock_cursor.fetchall.return_value = [{"id": "SID-000001"}]
    mock_conn.execute.return_value = mock_cursor

    site = make_site("SID-000001")
    mock_mapper = MagicMock()
    mock_mapper_cls.return_value = mock_mapper
    mock_mapper.from_row.return_value = site
    mock_mapper.to_row.return_value = {"id": "SID-000001", "name": "Old First Church"}

    mock_tx = MagicMock()
    mock_session.transaction.return_value.__enter__.return_value = mock_tx

    coll = Sites()
    assert load_from_db(coll) == 1
    assert "SID-000001" in coll
    assert coll.is_dirty is False

    assert save_to_db(coll) == 1
    assert mock_tx.execute.call_count == 1
    assert coll.is_dirty is False


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Tombstone and undelete guard rejections on real Sites() instances.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_sites_lifecycle_guards_on_real_collection(
    make_site,
    tombstoned_site,
    fixed_utc_timestamp: IsoTimestamp,
) -> None:
    """Verify can_tombstone, tombstone_site, can_undelete, and undelete_site guards."""
    active = make_site("SID-000001")
    dead_replacement = make_site(
        "SID-000003",
        urn="urn:gda:site:us:nh:bow:dead_s000003",
        tombstone=Tombstone[SiteID]().retire(timestamp=fixed_utc_timestamp),
    )
    bad_loc_dead = make_site(
        "SID-000004",
        urn="urn:gda:site:us:nh:bow:badloc_s000004",
        location_id="LOC-000099",
        tombstone=Tombstone[SiteID]().retire(timestamp=fixed_utc_timestamp),
    )
    coll = Sites([active, tombstoned_site, dead_replacement, bad_loc_dead])

    assert can_tombstone(coll, "SID-000099")[0] is False
    assert can_tombstone(coll, "SID-000002")[0] is False
    assert can_tombstone(coll, "SID-000001", superseded_by="SID-000001")[0] is False
    assert can_tombstone(coll, "SID-000001", superseded_by="SID-000099")[0] is False
    assert can_tombstone(coll, "SID-000001", superseded_by="SID-000003")[0] is False

    with pytest.raises(SiteValidationError, match="does not exist in collection"):
        tombstone_site(coll, "SID-000099", reason="Test")

    assert can_undelete(coll, "SID-000099")[0] is False
    assert can_undelete(coll, "SID-000001")[0] is False

    loc_coll = MagicMock()
    loc_coll.__contains__.return_value = False
    ok_bad_loc, err_bad_loc = can_undelete(coll, "SID-000004", locations_collection=loc_coll)
    assert ok_bad_loc is False
    assert err_bad_loc is not None and "governing location 'LOC-000099'" in err_bad_loc

    with pytest.raises(SiteValidationError, match="is not tombstoned"):
        undelete_site(coll, "SID-000001")


# ==============================================================================
# GROUP 5: Filesystem, CLI & Integration
# Note: JSON import/export round-trip and edge handling on real Sites() instances.
# ==============================================================================


@pytest.mark.unit
@patch("gen_desk.io.json.GDAJsonIO.read")
@patch("pathlib.Path.exists")
def test_import_file_reads_and_adds_sites(
    mock_exists: MagicMock,
    mock_read: MagicMock,
    fixed_utc_timestamp: IsoTimestamp,
) -> None:
    """Verify import_file deserializes JSON (including audit, tombstone, notes, and coordinates)."""
    mock_exists.return_value = True
    existing_note = Note.create(
        note_id=NoteID("NOT-000002"),
        note_type=NoteType.RESEARCH,
        text="Existing Note Instance",
        audit=AuditStamp(created_at=fixed_utc_timestamp, updated_at=fixed_utc_timestamp),
    )
    now_str = "2026-11-03T00:00:00Z"
    mock_read.return_value = {
        "sites": [
            {
                "id": "SID-000001",
                "name": {"raw": "Old First Church", "canonical": "Old First Church"},
                "category": "CHURCH",
                "canonical_urn": "urn:gda:site:us:nh:bow:church_s000001",
                "location_id": "LOC-000001",
                "historical_names": [
                    "invalid-non-dict-entry",
                    {
                        "raw": "Historic First Church",
                        "canonical": "Historic First Church",
                        "status": "HISTORICAL",
                    },
                ],
                "alternate_names": ["The Meetinghouse", "The Meetinghouse"],
                "notes": [
                    {
                        "note_id": "NOT-000001",
                        "note_type": "GENERAL",
                        "text": "Foundation laid 1800",
                        "audit": {"created_at": now_str, "updated_at": now_str},
                    },
                    {
                        "note_id": "NOT-000003",
                        "note_type": "RESEARCH",
                        "text": "Note without explicit audit dict",
                    },
                    existing_note,
                    "ignored-non-dict-note",
                ],
                "address": {
                    "address_line_1": "10 Main St",
                    "city": "Bow",
                    "state": "NH",
                    "postal_code": "03304",
                },
                "coordinates": {"latitude": 43.12345, "longitude": -71.54321},
                "period": {"start_date": "1800", "end_date": "1900"},
                "is_active": True,
                "audit": {"created_at": now_str, "updated_at": now_str},
                "tombstone": {
                    "is_deprecated": True,
                    "deprecated_at": now_str,
                    "superseded_by": "SID-000002",
                },
            },
            {
                "id": "SID-000002",
                "name": "Second Parish Church",
                "category": "CHURCH",
                "canonical_urn": "urn:gda:site:us:nh:bow:second_church_s000002",
                "location_id": "LOC-000001",
                "period": TimePeriod(start_date=EventDate.create("1850")),
            },
        ]
    }

    coll = Sites()
    count = import_file(coll, "dummy.json")
    assert count == 2
    added_site = coll.get_any("SID-000001")
    assert isinstance(added_site, Site)
    assert added_site.tombstone.is_deprecated is True
    assert added_site.tombstone.superseded_by == SiteID("SID-000002")
    assert "The Meetinghouse" in added_site.aliases
    assert added_site.period is not None
    assert added_site.coordinates is not None
    assert len(added_site.notes) == 3

    mock_exists.return_value = False
    assert import_file(Sites(), "missing.json") == 0


@pytest.mark.unit
@patch("gen_desk.io.json.GDAJsonIO.write")
@patch("pathlib.Path.mkdir")
def test_export_file_with_real_collection(
    mock_mkdir: MagicMock,
    mock_write: MagicMock,
    make_site,
    valid_audit: AuditStamp,
    fixed_utc_timestamp: IsoTimestamp,
) -> None:
    """Verify export_file serializes real Sites() entities with notes, coordinates, and graveyard filter."""
    coords = Coordinates(latitude=Latitude(43.12345), longitude=Longitude(-71.54321))
    note = Note.create(
        note_id=NoteID("NOT-000001"),
        note_type=NoteType.RESEARCH,
        text="Sample note",
        audit=valid_audit,
    )
    active = make_site("SID-000001").add_alias("Old Chapel").add_historic_variant("Old Log")
    active = active.evolve(coordinates=coords, notes=[note])
    dead = make_site(
        "SID-000002",
        tombstone=Tombstone[SiteID]().retire(timestamp=fixed_utc_timestamp),
    )

    coll = Sites([active, dead])
    assert export_file(coll, "dummy_out.json", include_graveyard=True) == 2
    payload_all = mock_write.call_args[0][1]
    assert payload_all["total_count"] == 2
    assert payload_all["sites"][0]["coordinates"] == {"latitude": 43.12345, "longitude": -71.54321}

    assert export_file(coll, "dummy_out.json", include_graveyard=False) == 1
    payload_active = mock_write.call_args[0][1]
    assert payload_active["total_count"] == 1
    assert payload_active["sites"][0]["id"] == "SID-000001"
