"""Path: tests/test_gen_desk/test_db/test_mapper/test_places.py

Unit, property, and regression verification suite for LocationRowMapper and SiteRowMapper.

Operational Role:
    1:1 verification suite for src/gda/db/mapper/places.py. Validates lossless
    round-trip mapping for Location and Site entities (including Hypothesis
    property round-trips, partial NULL coordinates, and corrupt JSON guards).
"""

from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

import gen_desk.db.mapper.places as places_mod
from gen_desk.core.enums.archival import NoteType
from gen_desk.core.enums.location import JurisdictionCategory
from gen_desk.core.enums.site import SiteType
from gen_desk.db.exceptions import EntityMappingError
from gen_desk.db.mapper.places import LocationRowMapper, SiteRowMapper
from gen_desk.model.atom.date import DateString, IsoTimestamp
from gen_desk.model.atom.geo import Latitude, Longitude
from gen_desk.model.atom.id import LocationID, SiteID
from gen_desk.model.base.address import Address
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate, TimePeriod
from gen_desk.model.base.geo import Coordinates
from gen_desk.model.base.name import HistoricVariant, NameThing
from gen_desk.model.base.note import Note
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.entity.location import Location
from gen_desk.model.entity.site import Site

__version__ = "1.0.1+build.1"

_ST_NAME = (
    st.from_regex(r"[A-Za-z][A-Za-z0-9 '\-]{0,22}", fullmatch=True)
    .map(lambda s: " ".join(s.split()))
    .filter(bool)
)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Public __all__ manifest smoke check.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
@pytest.mark.integrity
def test_places_mapper_dunder_all() -> None:
    """Verify gda.db.mapper.places.__all__ is sorted."""
    assert places_mod.__all__ == ["LocationRowMapper", "SiteRowMapper"]


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Full and sparse Location/Site row mapping round-trips.
# ==============================================================================


@pytest.mark.integration
def test_location_row_mapper_full_and_sparse_round_trip(valid_audit: AuditStamp) -> None:
    """Verify LocationRowMapper round-trips full and minimal Location entities."""
    dep_ts = IsoTimestamp("2026-06-15T10:30:00Z")
    coords = Coordinates(latitude=Latitude(43.13), longitude=Longitude(-71.53))
    period = TimePeriod(
        start_date=EventDate(date=DateString("1727-05-20")),
        end_date=EventDate(date=DateString("1900-01-01")),
    )
    note = Note.create(
        note_id="NOT-000001",
        note_type=NoteType.RESEARCH,
        text="Settlement founded 1727",
        audit=valid_audit,
    )
    name_obj = NameThing.create(
        raw="Bow",
        canonical="Bow",
        aliases=["Bow Mills"],
        alt_spellings=["Bowe"],
        historic=[HistoricVariant.create(raw="Bow Town", name="Bow Town")],
        comment="Historic Merrimack township",
    )
    loc = Location.create(
        location_id="LOC-000001",
        canonical_urn="urn:gda:loc:us:nh:bow",
        name=name_obj,
        category=JurisdictionCategory.MUNICIPALITY,
        parent_id="LOC-000002",
        is_primary_local_authority=True,
        is_unincorporated=False,
        coordinates=coords,
        period=period,
        predecessor_ids=["LOC-000004"],
        successor_ids=["LOC-000005"],
        audit=valid_audit,
        tombstone=Tombstone(
            is_deprecated=True,
            deprecated_at=dep_ts,
            superseded_by=LocationID("LOC-000009"),
        ),
        notes=[note],
    )

    mapper = LocationRowMapper()
    assert mapper.from_row(mapper.to_row(loc)) == loc

    minimal_loc = Location.create(
        location_id="LOC-000002",
        canonical_urn="urn:gda:loc:us",
        name="United States",
        category=JurisdictionCategory.COUNTRY,
        audit=valid_audit,
    )
    min_row = mapper.to_row(minimal_loc)
    min_row["aliases_json"] = None
    min_row["alt_spellings_json"] = None
    min_row["historical_names_json"] = None
    min_row["predecessor_ids_json"] = None
    min_row["successor_ids_json"] = None
    assert mapper.from_row(min_row) == minimal_loc


@pytest.mark.integration
def test_site_row_mapper_full_and_sparse_round_trip(valid_audit: AuditStamp) -> None:
    """Verify SiteRowMapper round-trips Site entities with and without Address/Coordinates."""
    coords = Coordinates(latitude=Latitude(43.2081), longitude=Longitude(-71.5376))
    addr_with_coords = Address(
        address_line_1="10 Woodhill Hook Rd",
        address_line_2="Plot Section B",
        city="Bow",
        state="NH",
        postal_code="03304",
        coordinates=coords,
    )
    period = TimePeriod(start_date=EventDate.create("1800"))
    site = Site.create(
        site_id="SID-000001",
        canonical_urn="urn:gda:site:us:nh:bow:cemetery",
        name="Old Bow Cemetery",
        category=SiteType.CEMETERY,
        location_id="LOC-000001",
        is_active=False,
        address=addr_with_coords,
        coordinates=coords,
        period=period,
        audit=valid_audit,
        tombstone=Tombstone(
            is_deprecated=True,
            deprecated_at=valid_audit.updated_at,
            superseded_by=SiteID("SID-000002"),
        ),
    )

    mapper = SiteRowMapper()
    assert mapper.from_row(mapper.to_row(site)) == site

    addr_no_coords = Address(address_line_1="1 Main St", city="Bow", state="NH")
    site_no_addr_coords = Site.create(
        site_id="SID-000002",
        canonical_urn="urn:gda:site:us:nh:bow:hall",
        name="Bow Hall",
        category=SiteType.GOVERNMENT,
        location_id="LOC-000001",
        address=addr_no_coords,
        audit=valid_audit,
    )
    assert mapper.from_row(mapper.to_row(site_no_addr_coords)) == site_no_addr_coords

    site_minimal = Site.create(
        site_id="SID-000003",
        canonical_urn="urn:gda:site:us:nh:bow:field",
        name="Town Field",
        category=SiteType.OTHER,
        location_id="LOC-000001",
        audit=valid_audit,
    )
    assert mapper.from_row(mapper.to_row(site_minimal)) == site_minimal


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Partial NULL coordinates (RARE-03) and Hypothesis round-trips (GAP-02).
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_places_mappers_partial_coordinates_resolve_to_none(valid_audit: AuditStamp) -> None:
    """Verify partial lat/lon NULL columns hydrate cleanly to coordinates=None."""
    loc = Location.create(
        location_id="LOC-000010",
        canonical_urn="urn:gda:loc:us:nh",
        name="New Hampshire",
        category=JurisdictionCategory.STATOID,
        audit=valid_audit,
    )
    loc_row = LocationRowMapper().to_row(loc)
    loc_row["latitude"] = 43.2
    loc_row["longitude"] = None
    assert LocationRowMapper().from_row(loc_row).coordinates is None

    site = Site.create(
        site_id="SID-000010",
        canonical_urn="urn:gda:site:us:nh:marker",
        name="Boundary Marker",
        category=SiteType.LANDMARK,
        location_id="LOC-000010",
        audit=valid_audit,
    )
    site_row = SiteRowMapper().to_row(site)
    site_row["latitude"] = None
    site_row["longitude"] = -71.5
    assert SiteRowMapper().from_row(site_row).coordinates is None


@pytest.mark.unit
@pytest.mark.integrity
@given(
    place_name=_ST_NAME,
    category=st.sampled_from(list(JurisdictionCategory)),
    is_unincorporated=st.booleans(),
)
@settings(max_examples=25)
def test_location_row_mapper_hypothesis_round_trip(
    place_name: str,
    category: JurisdictionCategory,
    is_unincorporated: bool,
) -> None:
    """Verify LocationRowMapper lossless to_row -> from_row round-trip."""
    loc = Location.create(
        location_id="LOC-000001",
        canonical_urn="urn:gda:loc:prop_test",
        name=place_name,
        category=category,
        is_unincorporated=is_unincorporated,
    )
    mapper = LocationRowMapper()
    assert mapper.from_row(mapper.to_row(loc)) == loc


@pytest.mark.unit
@pytest.mark.integrity
@given(
    site_name=_ST_NAME,
    category=st.sampled_from(list(SiteType)),
    is_active=st.booleans(),
)
@settings(max_examples=25)
def test_site_row_mapper_hypothesis_round_trip(
    site_name: str,
    category: SiteType,
    is_active: bool,
) -> None:
    """Verify SiteRowMapper lossless to_row -> from_row round-trip."""
    site = Site.create(
        site_id="SID-000001",
        canonical_urn="urn:gda:site:prop_test",
        name=site_name,
        category=category,
        location_id="LOC-000001",
        is_active=is_active,
    )
    mapper = SiteRowMapper()
    assert mapper.from_row(mapper.to_row(site)) == site


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Corrupt rows and malformed JSON columns wrapped in EntityMappingError (GAP-03).
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    "corrupt_column",
    ["aliases_json", "period_json", "notes_json"],
)
def test_places_mappers_corrupt_json_and_rows_raise_entity_mapping_error(
    valid_audit: AuditStamp,
    corrupt_column: str,
) -> None:
    """Verify LocationRowMapper and SiteRowMapper wrap corrupt rows/JSON in EntityMappingError."""
    with pytest.raises(EntityMappingError, match="Failed to map row to Location"):
        LocationRowMapper().from_row({"id": None})

    with pytest.raises(EntityMappingError, match="Failed to map row to Site"):
        SiteRowMapper().from_row({"id": None})

    loc = Location.create(
        location_id="LOC-000001",
        canonical_urn="urn:gda:loc:us",
        name="United States",
        category=JurisdictionCategory.COUNTRY,
        audit=valid_audit,
    )
    bad_loc_row = LocationRowMapper().to_row(loc)
    bad_loc_row[corrupt_column] = "{broken-json"
    with pytest.raises(EntityMappingError, match="Failed to map row to Location"):
        LocationRowMapper().from_row(bad_loc_row)

    site = Site.create(
        site_id="SID-000001",
        canonical_urn="urn:gda:site:us:hall",
        name="Town Hall",
        category=SiteType.GOVERNMENT,
        location_id="LOC-000001",
        audit=valid_audit,
    )
    bad_site_row = SiteRowMapper().to_row(site)
    bad_site_row[corrupt_column] = "{broken-json"
    with pytest.raises(EntityMappingError, match="Failed to map row to Site"):
        SiteRowMapper().from_row(bad_site_row)
