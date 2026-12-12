"""Path: tests/test_gen_desk/test_db/test_mapper/test_base.py

Unit verification suite for BaseRowMapper and shared serialization helpers.

Operational Role:
    1:1 verification suite for src/gda/db/mapper/base.py. Validates
    BaseRowMapper.model_cls, IntrospectableMixin help(), _extract_id_str,
    _extract_year_from_text, _opt_val, _opt_year, _opt_bool_int, _opt_json_dump,
    _load_json_list, _date_year, _date_sort, _serialize_entity_envelope,
    _serialize_coordinates, _deserialize_coordinates, _base_source_columns,
    _hydrate_from_payload, _serialize_name_thing, _deserialize_name_thing,
    _deserialize_notes, and _deserialize_tombstone.
"""

from __future__ import annotations

import json

import pytest

from gen_desk.core.enums.location import JurisdictionCategory
from gen_desk.core.enums.sources import SourceRecordCategory
from gen_desk.db.exceptions import EntityMappingError
from gen_desk.db.mapper import base as base_mod
from gen_desk.db.mapper.base import (
    _base_source_columns,
    _date_sort,
    _date_year,
    _deserialize_coordinates,
    _deserialize_name_thing,
    _deserialize_notes,
    _deserialize_tombstone,
    _extract_id_str,
    _extract_year_from_text,
    _hydrate_from_payload,
    _load_json_list,
    _opt_bool_int,
    _opt_json_dump,
    _opt_val,
    _opt_year,
    _serialize_coordinates,
    _serialize_entity_envelope,
    _serialize_name_thing,
)
from gen_desk.db.mapper.places import LocationRowMapper
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.geo import Latitude, Longitude
from gen_desk.model.atom.id import LocationID, RepositoryID, SourceID
from gen_desk.model.atom.urn import SourceURN
from gen_desk.model.atom.year import HistoricalYear
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.base.geo import Coordinates
from gen_desk.model.base.name import HistoricVariant, NameThing
from gen_desk.model.base.source import SourceRecord
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.entity.location import Location
from gen_desk.model.source.vital.birth import BirthRecord

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Public __all__ sorting and BaseRowMapper contract smoke check.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
@pytest.mark.integrity
def test_mapper_base_dunder_all_and_model_cls_contract() -> None:
    """Verify gda.db.mapper.base.__all__ is sorted and BaseRowMapper exposes model_cls."""
    assert base_mod.__all__ == sorted(base_mod.__all__)
    mapper = LocationRowMapper()
    assert mapper.model_cls is Location

    help_doc = mapper.help(as_str=True)
    assert help_doc is not None
    assert "LocationRowMapper" in help_doc


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Scalar, temporal, coordinate, envelope, NameThing, and source helpers.
# ==============================================================================


@pytest.mark.unit
def test_extract_id_str_and_extract_year_from_text() -> None:
    """Verify all branches of _extract_id_str and _extract_year_from_text."""
    assert _extract_id_str(None) is None
    assert _extract_id_str("LOC-000001") == "LOC-000001"
    assert _extract_id_str({"value": "LOC-000002"}) == "LOC-000002"
    assert _extract_id_str(LocationID("LOC-000003")) == "LOC-000003"
    assert _extract_id_str(12345) == "12345"

    assert _extract_year_from_text(None) is None
    assert _extract_year_from_text("") is None
    assert _extract_year_from_text("1880-05-12") == 1880
    assert _extract_year_from_text("Born in 1865 in NH") == 1865
    assert _extract_year_from_text("Circa 1905") == 1905
    assert _extract_year_from_text("Undated") is None


@pytest.mark.unit
def test_source_and_entity_envelope_shared_helpers(
    valid_audit: AuditStamp,
    fixed_utc_timestamp: IsoTimestamp,
) -> None:
    """Verify scalar, JSON, coordinate, entity envelope, and source hydration helpers."""
    assert _opt_val(None) is None
    assert _opt_val("raw") == "raw"
    assert _opt_val(LocationID("LOC-000001")) == "LOC-000001"

    assert _opt_year(None) is None
    assert _opt_year(HistoricalYear(1900)) == 1900

    assert _opt_bool_int(None) is None
    assert _opt_bool_int(True) == 1
    assert _opt_bool_int(False) == 0

    assert _opt_json_dump(None) is None
    assert _opt_json_dump({"a": 1}) == '{"a": 1}'
    assert _opt_json_dump(EventDate.from_dict("1880")) == '{"date": "1880", "modifier": "EXACT"}'

    assert _load_json_list(None) == []
    assert _load_json_list("") == []
    assert _load_json_list('["x", "y"]') == ["x", "y"]

    assert _date_year(None) is None
    assert _date_year(EventDate.from_dict("1880-05-12")) == 1880

    assert _date_sort(None) is None
    assert _date_sort(EventDate.from_dict("1880")) == "1880"

    coords = Coordinates(latitude=Latitude(43.13), longitude=Longitude(-71.53))
    flat_coords = _serialize_coordinates(coords, prefix="address_")
    assert flat_coords == {"address_latitude": 43.13, "address_longitude": -71.53}
    assert _deserialize_coordinates(flat_coords, prefix="address_") == coords
    assert _serialize_coordinates(None) == {"latitude": None, "longitude": None}

    loc = Location.create(
        location_id="LOC-000001",
        canonical_urn="urn:gda:loc:us",
        name="United States",
        category=JurisdictionCategory.COUNTRY,
        audit=valid_audit,
    )
    env = _serialize_entity_envelope(loc)
    assert env["is_deprecated"] == 0
    assert env["created_at"] == fixed_utc_timestamp.value

    src = SourceRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000001"),
        source_urn=SourceURN("URN:SRC:1880:US_PA:DOC_001"),
        record_category=SourceRecordCategory.OTHER,
        description="Base Source",
        repository_id=RepositoryID("REP-000001"),
        audit=valid_audit,
        tombstone=Tombstone[SourceID](
            is_deprecated=True,
            deprecated_at=fixed_utc_timestamp,
        ),
    )
    cols = _base_source_columns(src)
    assert cols["record_type"] == "OTHER"
    assert cols["deprecated_at"] == fixed_utc_timestamp.value
    assert _hydrate_from_payload(cols, SourceRecord) == src

    active_src = SourceRecord(
        source_id=SourceID("00000000-0000-4000-8000-000000000002"),
        source_urn=SourceURN("URN:SRC:1880:US_PA:DOC_002"),
        record_category=SourceRecordCategory.OTHER,
        description="Active Source",
        repository_id=RepositoryID("REP-000001"),
        audit=valid_audit,
    )
    assert _base_source_columns(active_src)["deprecated_at"] is None


@pytest.mark.unit
def test_name_thing_notes_and_tombstone_helpers() -> None:
    """Verify _serialize_name_thing, _deserialize_name_thing, _deserialize_notes, and _deserialize_tombstone."""
    variant = HistoricVariant.create(raw="Old Town", name="Old Town")
    nt = NameThing(
        raw="New Town",
        canonical="New Town",
        aliases=["Townie"],
        alt_spellings=["Newtowne"],
        historic=[variant],
        comment="Historic parish",
    )
    flat = _serialize_name_thing(nt)
    assert _deserialize_name_thing(flat) == nt

    empty_nt = _deserialize_name_thing({"raw_name": "Simple", "canonical_name": "Simple"})
    assert empty_nt.aliases == []
    assert empty_nt.alt_spellings == []
    assert empty_nt.historic == []

    assert _deserialize_notes(None) == []
    assert _deserialize_notes("") == []

    active_tomb = _deserialize_tombstone({"is_deprecated": 0}, LocationID)
    assert active_tomb.is_deprecated is False

    dep_tomb = _deserialize_tombstone(
        {
            "is_deprecated": 1,
            "deprecated_at": None,
            "updated_at": "2026-02-01T00:00:00Z",
            "superseded_by": "LOC-000099",
        },
        LocationID,
    )
    assert dep_tomb.is_deprecated is True
    assert dep_tomb.deprecated_at == IsoTimestamp("2026-02-01T00:00:00Z")
    assert dep_tomb.superseded_by == LocationID("LOC-000099")

    dep_no_ts = _deserialize_tombstone({"is_deprecated": 1}, LocationID)
    assert dep_no_ts.is_deprecated is True
    assert dep_no_ts.deprecated_at is None
    assert dep_no_ts.superseded_by is None


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Partial coordinate rows (RARE-03).
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    "row_data",
    [
        {"latitude": 43.13, "longitude": None},
        {"latitude": None, "longitude": -71.53},
        {"latitude": None, "longitude": None},
    ],
    ids=["lat-only", "lon-only", "both-none"],
)
def test_deserialize_coordinates_partial_nulls_return_none(
    row_data: dict[str, float | None],
) -> None:
    """Verify _deserialize_coordinates safely returns None when either coordinate is NULL."""
    assert _deserialize_coordinates(row_data) is None


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Corrupt JSON payloads and missing payload_json guards (GAP-03).
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("row", "match_pattern"),
    [
        ({"payload_json": ""}, "Missing or invalid 'payload_json'"),
        ({"payload_json": None}, "Missing or invalid 'payload_json'"),
        ({"payload_json": "{bad-json"}, "Failed to hydrate BirthRecord"),
    ],
    ids=["empty-payload", "none-payload", "corrupt-json"],
)
def test_hydrate_from_payload_invalid_inputs_raise_entity_mapping_error(
    row: dict[str, object],
    match_pattern: str,
) -> None:
    """Verify _hydrate_from_payload wraps missing or corrupt JSON in EntityMappingError."""
    with pytest.raises(EntityMappingError, match=match_pattern):
        _hydrate_from_payload(row, BirthRecord)


@pytest.mark.unit
@pytest.mark.regression
def test_deserialize_notes_and_load_json_list_reject_corrupt_json() -> None:
    """Verify corrupt JSON strings raise JSONDecodeError for caller mappers to wrap."""
    with pytest.raises(json.JSONDecodeError):
        _deserialize_notes("{not-valid-json")
    with pytest.raises(json.JSONDecodeError):
        _load_json_list("[broken")
