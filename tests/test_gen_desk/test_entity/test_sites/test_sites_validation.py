"""Path: tests/test_gen_desk/test_entity/test_sites/test_sites_validation.py

Comprehensive test suite verifying Site validation, URN checks, and collection diagnostics.

Operational Role:
    Exercises valid_urn (with parametrized and Hypothesis property checks),
    valid_site_address, valid_site, valid_collection_locations,
    valid_collection_tombstones, valid_collection_indexes, and
    valid_collection_all on real Sites() instances.
"""

from __future__ import annotations

from collections.abc import Callable
from unittest.mock import MagicMock

import pytest
from hypothesis import given
from hypothesis import strategies as st

from gen_desk.entity.sites.collection import Sites
from gen_desk.entity.sites.errors import SiteValidationError
from gen_desk.entity.sites.validation import (
    valid_collection_all,
    valid_collection_indexes,
    valid_collection_locations,
    valid_collection_tombstones,
    valid_site,
    valid_site_address,
    valid_urn,
)
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import SiteID
from gen_desk.model.base.address import Address
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.entity.site import Site

__version__ = "1.0.1+build.1"

_ST_URN_SEGMENT = st.from_regex(r"[a-z0-9][a-z0-9_-]{0,12}", fullmatch=True)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Conforming Site entity, URN, and full collection validation smoke check.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_valid_site_and_collection_all_smoke(
    make_site: Callable[..., Site],
    mock_locations_collection: MagicMock,
) -> None:
    """Verify valid_urn, valid_site, and valid_collection_all pass on clean state."""
    assert valid_urn("urn:gda:site:us:nh:bow:center_cemetery_s000001") is True
    site = make_site(site_id="SID-000001")
    assert valid_site(site) is True

    coll = Sites([site])
    assert valid_collection_all(coll, mock_locations_collection) is True


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Hypothesis URN generation, address variants, and clean graveyard/indexes.
# ==============================================================================


@pytest.mark.unit
@given(segments=st.lists(_ST_URN_SEGMENT, min_size=1, max_size=4))
def test_valid_urn_accepts_hypothesis_generated_site_urns(segments: list[str]) -> None:
    """Verify valid_urn accepts any valid lowercase colon-delimited site URN."""
    urn = "urn:gda:site:" + ":".join(segments)
    assert valid_urn(urn) is True


@pytest.mark.unit
def test_valid_site_address_and_clean_tombstones_pass(
    make_site: Callable[..., Site],
    mock_locations_collection: MagicMock,
    fixed_utc_timestamp: IsoTimestamp,
) -> None:
    """Verify populated/absent addresses, location checks, and clean tombstones pass."""
    addr = Address.create(address_line_1="10 Branch Londonderry Turnpike")
    assert valid_site_address(make_site(address=addr)) is True
    assert valid_site_address(make_site(address=None)) is True

    s1 = make_site(
        site_id="SID-000001",
        urn="urn:gda:site:us:nh:bow:old_church_s000001",
        tombstone=Tombstone[SiteID]().retire(
            timestamp=fixed_utc_timestamp, superseded_by=SiteID("SID-000002")
        ),
    )
    s2 = make_site(
        site_id="SID-000002",
        urn="urn:gda:site:us:nh:bow:first_parish_s000002",
    ).add_alias("First Parish Church")
    s3 = make_site(
        site_id="SID-000003",
        urn="urn:gda:site:us:nh:bow:retired_hall_s000003",
        tombstone=Tombstone[SiteID]().retire(timestamp=fixed_utc_timestamp, superseded_by=None),
    )
    coll = Sites([s1, s2, s3])
    assert valid_collection_locations(coll, mock_locations_collection) is True
    assert valid_collection_locations(coll, locations_collection=None) is True
    assert valid_collection_tombstones(coll) is True
    assert valid_collection_indexes(coll) is True


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Malformed URNs, invalid Site fields, bad FKs, bad tombstones, and indexes.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("bad_urn", "match_pattern"),
    [
        ("", "Invalid canonical_urn format"),
        ("site:us:nh:bow:center_cemetery", "Invalid canonical_urn format"),
        ("urn:gda:site:us::bow", "Contains empty or adjacent delimiters"),
    ],
    ids=["empty", "missing-prefix", "adjacent-colons"],
)
def test_valid_urn_rejects_malformed_inputs(bad_urn: str, match_pattern: str) -> None:
    """Verify malformed site URN strings raise SiteValidationError."""
    with pytest.raises(SiteValidationError, match=match_pattern):
        valid_urn(bad_urn)


@pytest.mark.unit
@pytest.mark.regression
def test_valid_site_rejects_corrupt_address_name_and_category() -> None:
    """Verify valid_site_address and valid_site reject whitespace/non-enum attributes."""
    mock_addr = MagicMock()
    mock_addr.address_line_1 = " "
    mock_site_addr = MagicMock()
    mock_site_addr.id = SiteID("SID-000001")
    mock_site_addr.address = mock_addr
    with pytest.raises(SiteValidationError, match="address must contain non-empty address_line_1"):
        valid_site_address(mock_site_addr)

    mock_site_name = MagicMock()
    mock_site_name.id = SiteID("SID-000001")
    mock_site_name.canonical_urn = "urn:gda:site:us:nh:bow:church_s000001"
    mock_site_name.address = None
    mock_site_name.name.canonical = " "
    with pytest.raises(SiteValidationError, match="canonical name cannot be blank or whitespace"):
        valid_site(mock_site_name)

    mock_site_cat = MagicMock()
    mock_site_cat.id = SiteID("SID-000001")
    mock_site_cat.canonical_urn = "urn:gda:site:us:nh:bow:church_s000001"
    mock_site_cat.address = None
    mock_site_cat.name.canonical = "Old First Church"
    mock_site_cat.category = "NOT_A_SITETYPE_ENUM"
    with pytest.raises(SiteValidationError, match="category must be a SiteType enum"):
        valid_site(mock_site_cat)


@pytest.mark.unit
@pytest.mark.regression
def test_valid_collection_locations_and_tombstones_failures(
    make_site: Callable[..., Site],
    fixed_utc_timestamp: IsoTimestamp,
) -> None:
    """Verify location FK and tombstone supersession checks fail on invalid links."""
    missing_loc_site = make_site(location_id="LOC-000099")
    loc_coll = MagicMock()
    loc_coll.__contains__.return_value = False
    assert valid_collection_locations(Sites([missing_loc_site]), loc_coll) is False

    bad_loc_site = make_site(site_id="SID-000002")
    object.__setattr__(bad_loc_site, "location_id", "INVALID-ID")
    assert valid_collection_locations(Sites([bad_loc_site])) is False

    self_site = make_site(site_id="SID-000001")
    self_tomb = Tombstone[SiteID]().retire(timestamp=fixed_utc_timestamp)
    object.__setattr__(self_tomb, "superseded_by", SiteID("SID-000001"))
    object.__setattr__(self_site, "tombstone", self_tomb)
    assert valid_collection_tombstones(Sites([self_site])) is False

    missing_sup = make_site(
        site_id="SID-000002",
        tombstone=Tombstone[SiteID]().retire(
            timestamp=fixed_utc_timestamp, superseded_by=SiteID("SID-000099")
        ),
    )
    assert valid_collection_tombstones(Sites([missing_sup])) is False

    dead_target = make_site(
        site_id="SID-000003",
        tombstone=Tombstone[SiteID]().retire(timestamp=fixed_utc_timestamp),
    )
    dead_to_dead = make_site(
        site_id="SID-000004",
        tombstone=Tombstone[SiteID]().retire(
            timestamp=fixed_utc_timestamp, superseded_by=SiteID("SID-000003")
        ),
    )
    assert valid_collection_tombstones(Sites([dead_target, dead_to_dead])) is False


@pytest.mark.unit
@pytest.mark.regression
def test_valid_collection_indexes_detects_all_desynchronizations(
    make_site: Callable[..., Site],
) -> None:
    """Verify valid_collection_indexes detects missing, mismatched, and dangling index entries."""
    s1 = make_site(site_id="SID-000001").add_alias("Old Church")
    s2 = make_site(site_id="SID-000002", urn="urn:gda:site:us:nh:bow:second_s000002")

    coll1 = Sites([s1, s2])
    del coll1._urn_index[s1.canonical_urn]
    coll1._urn_index[s2.canonical_urn] = s1.id
    coll1._urn_index["urn:gda:site:us:nh:bow:dangling"] = SiteID("SID-000099")
    coll1._alias_index.clear()
    coll1._location_index.clear()
    coll1._category_index.clear()
    assert valid_collection_indexes(coll1) is False

    coll2 = Sites([s1])
    coll2._alias_index["old church"].discard(s1.id)
    coll2._location_index[s1.location_id].discard(s1.id)
    coll2._category_index[s1.category].discard(s1.id)
    assert valid_collection_indexes(coll2) is False
    assert valid_collection_all(coll2) is False
