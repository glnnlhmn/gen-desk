"""Path: tests/test_gen_desk/test_entity/test_organizations/test_organizations_validation.py

Comprehensive test suite for gda.entity.organizations.validation.

Operational Role:
    Exercises valid_urn (with parametrized and Hypothesis property checks),
    valid_organization, valid_collection_hierarchy, valid_collection_references,
    valid_collection_tombstones, valid_collection_indexes, and valid_collection_all.
"""

from __future__ import annotations

from collections.abc import Callable
from unittest.mock import MagicMock

import pytest
from hypothesis import given
from hypothesis import strategies as st

from gen_desk.core.enums.orgs import OrganizationCategory
from gen_desk.entity.organizations.collection import Organizations
from gen_desk.entity.organizations.errors import OrganizationValidationError
from gen_desk.entity.organizations.validation import (
    valid_collection_all,
    valid_collection_hierarchy,
    valid_collection_indexes,
    valid_collection_references,
    valid_collection_tombstones,
    valid_organization,
    valid_urn,
)
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import LocationID, OrganizationID, SiteID
from gen_desk.model.base.name import NameThing
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.entity.organization import Organization

__version__ = "1.0.1+build.1"

_ST_URN_SEGMENT = st.from_regex(r"[a-z0-9][a-z0-9_-]{0,12}", fullmatch=True)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Conforming Organization URN, entity, and full collection smoke check.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_valid_organization_and_collection_all_smoke(
    make_organization: Callable[..., Organization],
) -> None:
    """Verify valid_urn, valid_organization, and valid_collection_all pass on clean state."""
    assert valid_urn("urn:gda:org:us:nh:concord:vfw_post_411") is True
    org = make_organization("ORG-000001")
    assert valid_organization(org) is True
    assert valid_collection_all(Organizations([org])) is True


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Hypothesis URN generation, standalone/hierarchical orgs, and place FKs.
# ==============================================================================


@pytest.mark.unit
@given(segments=st.lists(_ST_URN_SEGMENT, min_size=1, max_size=4))
def test_valid_urn_accepts_hypothesis_generated_org_urns(segments: list[str]) -> None:
    """Verify valid_urn accepts any valid lowercase colon-delimited organization URN."""
    urn = "urn:gda:org:" + ":".join(segments)
    assert valid_urn(urn) is True


@pytest.mark.unit
def test_valid_collection_hierarchy_and_references_happy_path(
    make_organization: Callable[..., Organization],
    mock_locations_collection: MagicMock,
    mock_sites_collection: MagicMock,
) -> None:
    """Verify valid_collection_hierarchy and valid_collection_references pass on valid graphs."""
    p = make_organization("ORG-000001", name="State VFW", location_id=None, meeting_site_id=None)
    c = make_organization(
        "ORG-000002",
        name="Post 411",
        parent_org_id="ORG-000001",
        location_id="LOC-000001",
        meeting_site_id="SID-000001",
    )
    standalone = make_organization("ORG-000003", name="Local Choir", parent_org_id=None)
    coll = Organizations([c, p, standalone])

    assert valid_collection_hierarchy(coll) is True
    assert (
        valid_collection_references(
            coll,
            locations_collection=mock_locations_collection,
            sites_collection=mock_sites_collection,
        )
        is True
    )
    assert valid_collection_references(coll) is True


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Malformed URNs, corrupt Org fields, cycles, broken FKs, tombstones, indexes.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("bad_urn", "match_pattern"),
    [
        ("", "Invalid canonical_urn format"),
        ("urn:gda:site:wrong_prefix", "Invalid canonical_urn format"),
        ("urn:gda:org:us::nh", "Contains empty or adjacent delimiters"),
    ],
    ids=["empty", "wrong-prefix", "adjacent-colons"],
)
def test_valid_urn_rejects_malformed_inputs(bad_urn: str, match_pattern: str) -> None:
    """Verify valid_urn raises OrganizationValidationError on invalid URN strings."""
    with pytest.raises(OrganizationValidationError, match=match_pattern):
        valid_urn(bad_urn)


@pytest.mark.unit
@pytest.mark.regression
def test_valid_organization_rejects_blank_name_and_non_enum_category(
    make_organization: Callable[..., Organization],
) -> None:
    """Verify valid_organization enforces non-blank canonical name and OrganizationCategory enum."""
    blank_name_org = make_organization("ORG-000002")
    object.__setattr__(blank_name_org.name, "canonical", " ")
    with pytest.raises(OrganizationValidationError, match="canonical name cannot be blank"):
        valid_organization(blank_name_org)

    bad_cat_org = make_organization("ORG-000003")
    object.__setattr__(bad_cat_org, "category", "NOT_AN_ENUM")
    with pytest.raises(OrganizationValidationError, match="must be an OrganizationCategory enum"):
        valid_organization(bad_cat_org)


@pytest.mark.unit
@pytest.mark.regression
def test_valid_collection_hierarchy_and_references_detect_corruption(
    make_organization: Callable[..., Organization],
    mock_locations_collection: MagicMock,
    mock_sites_collection: MagicMock,
    fixed_utc_timestamp: IsoTimestamp,
) -> None:
    """Verify hierarchy cycles/missing/tombstoned parents and bad place FKs are rejected."""
    a = make_organization("ORG-000010", parent_org_id="ORG-000011")
    b = make_organization("ORG-000011", parent_org_id="ORG-000010")
    c_into_cycle = make_organization("ORG-000012", parent_org_id="ORG-000010")
    assert valid_collection_hierarchy(Organizations([c_into_cycle, a, b])) is False

    dead_parent = make_organization(
        "ORG-000020",
        tombstone=Tombstone[OrganizationID]().retire(timestamp=fixed_utc_timestamp),
    )
    child_of_dead = make_organization("ORG-000021", parent_org_id="ORG-000020")
    child_of_missing = make_organization("ORG-000022", parent_org_id="ORG-000099")
    assert (
        valid_collection_hierarchy(Organizations([dead_parent, child_of_dead, child_of_missing]))
        is False
    )

    org_bad_missing = make_organization(
        "ORG-000003",
        location_id="LOC-000099",
        meeting_site_id="SID-000099",
    )
    org_bad_prefix = make_organization("ORG-000004")
    object.__setattr__(org_bad_prefix, "location_id", "BAD-1")
    object.__setattr__(org_bad_prefix, "meeting_site_id", "BAD-2")
    assert (
        valid_collection_references(
            Organizations([org_bad_missing, org_bad_prefix]),
            locations_collection=mock_locations_collection,
            sites_collection=mock_sites_collection,
        )
        is False
    )


@pytest.mark.unit
@pytest.mark.regression
def test_valid_collection_tombstones_checks_all_supersession_branches(
    make_organization: Callable[..., Organization],
    fixed_utc_timestamp: IsoTimestamp,
) -> None:
    """Verify valid_collection_tombstones validates self, missing, deprecated, and category parity."""
    active_vet = make_organization("ORG-000001", category=OrganizationCategory.VETERANS)
    active_civic = make_organization("ORG-000002", category=OrganizationCategory.CIVIC_SERVICE)
    dead_no_sup = make_organization(
        "ORG-000003",
        tombstone=Tombstone[OrganizationID]().retire(timestamp=fixed_utc_timestamp),
    )
    dead_valid_sup = make_organization(
        "ORG-000004",
        category=OrganizationCategory.VETERANS,
        tombstone=Tombstone[OrganizationID]().retire(
            timestamp=fixed_utc_timestamp, superseded_by=OrganizationID("ORG-000001")
        ),
    )
    assert (
        valid_collection_tombstones(
            Organizations([active_vet, active_civic, dead_no_sup, dead_valid_sup])
        )
        is True
    )

    dead_self = make_organization(
        "ORG-000005",
        tombstone=Tombstone[OrganizationID]().retire(timestamp=fixed_utc_timestamp),
    )
    object.__setattr__(dead_self.tombstone, "superseded_by", OrganizationID("ORG-000005"))

    dead_missing = make_organization(
        "ORG-000006",
        tombstone=Tombstone[OrganizationID]().retire(
            timestamp=fixed_utc_timestamp, superseded_by=OrganizationID("ORG-000099")
        ),
    )
    dead_to_dead = make_organization(
        "ORG-000007",
        tombstone=Tombstone[OrganizationID]().retire(
            timestamp=fixed_utc_timestamp, superseded_by=OrganizationID("ORG-000003")
        ),
    )
    dead_mismatch = make_organization(
        "ORG-000008",
        category=OrganizationCategory.VETERANS,
        tombstone=Tombstone[OrganizationID]().retire(
            timestamp=fixed_utc_timestamp, superseded_by=OrganizationID("ORG-000002")
        ),
    )
    bad_coll = Organizations(
        [
            active_vet,
            active_civic,
            dead_no_sup,
            dead_self,
            dead_missing,
            dead_to_dead,
            dead_mismatch,
        ]
    )
    assert valid_collection_tombstones(bad_coll) is False


@pytest.mark.unit
@pytest.mark.regression
def test_valid_collection_indexes_and_valid_collection_all_detect_corruption(
    make_organization: Callable[..., Organization],
) -> None:
    """Verify valid_collection_indexes detects desynchronization across all 6 secondary indexes."""
    parent = make_organization("ORG-000001", location_id=None, meeting_site_id=None)
    name = NameThing.create(raw="Post 411", canonical="Post 411").add_alias("Concord VFW")
    child = Organization.create(
        org_id="ORG-000002",
        name=name,
        category=OrganizationCategory.VETERANS,
        canonical_urn="urn:gda:org:post_411",
        parent_org_id=parent.id,
        location_id=LocationID("LOC-000001"),
        meeting_site_id=SiteID("SID-000001"),
    )
    coll = Organizations([parent, child])
    assert valid_collection_indexes(coll) is True

    coll._urn_index["urn:gda:org:post_411"] = parent.id
    coll._urn_index.pop(parent.canonical_urn, None)
    coll._urn_index["urn:gda:org:dangling"] = OrganizationID("ORG-999999")
    coll._alias_index.clear()
    coll._category_index.clear()
    coll._location_index.clear()
    coll._site_index.clear()
    coll._parent_index.clear()
    assert valid_collection_indexes(coll) is False

    coll2 = Organizations([parent, child])
    coll2._alias_index["concord vfw"].discard(child.id)
    coll2._category_index[child.category].discard(child.id)
    coll2._location_index[LocationID("LOC-000001")].discard(child.id)
    coll2._site_index[SiteID("SID-000001")].discard(child.id)
    coll2._parent_index[parent.id].discard(child.id)
    assert valid_collection_indexes(coll2) is False
    assert valid_collection_all(coll2) is False
