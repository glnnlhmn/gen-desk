"""Path: tests/test_gen_desk/test_db/test_mapper/test_organizations.py

Unit, property, and regression verification suite for OrganizationRowMapper.

Operational Role:
    1:1 verification suite for src/gda/db/mapper/organizations.py. Validates
    lossless round-trip mapping for Organization entities (including Hypothesis
    property round-trips and corrupt JSON column error boundaries).
"""

from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

import gen_desk.db.mapper.organizations as org_mod
from gen_desk.core.enums.orgs import OrganizationCategory
from gen_desk.db.exceptions import EntityMappingError
from gen_desk.db.mapper.organizations import OrganizationRowMapper
from gen_desk.model.atom.id import OrganizationID
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate, TimePeriod
from gen_desk.model.base.name import NameThing
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.entity.organization import Organization

__version__ = "1.0.1+build.1"

_ST_ORG_NAME = (
    st.from_regex(r"[A-Za-z][A-Za-z0-9 '\-&]{0,22}", fullmatch=True)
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
def test_organizations_mapper_dunder_all() -> None:
    """Verify gda.db.mapper.organizations.__all__ is sorted."""
    assert org_mod.__all__ == ["OrganizationRowMapper"]


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Full and minimal Organization row mapping round-trips.
# ==============================================================================


@pytest.mark.integration
def test_organization_row_mapper_full_and_minimal_round_trip(
    valid_audit: AuditStamp,
) -> None:
    """Verify OrganizationRowMapper round-trips full and minimal Organization entities."""
    period = TimePeriod(
        start_date=EventDate.create("1920"),
        end_date=EventDate.create("1995"),
    )
    org = Organization.create(
        org_id="ORG-000001",
        canonical_urn="urn:gda:org:nh:vfw_post_411",
        name=NameThing.create(
            raw="VFW Post 411",
            canonical="VFW Post 411",
            aliases=["Bow VFW"],
        ),
        category=OrganizationCategory.VETERANS,
        parent_org_id="ORG-000010",
        predecessor_ids=["ORG-000008"],
        successor_ids=["ORG-000009"],
        location_id="LOC-000001",
        meeting_site_id="SID-000001",
        period=period,
        is_active=True,
        audit=valid_audit,
        tombstone=Tombstone(
            is_deprecated=True,
            deprecated_at=valid_audit.updated_at,
            superseded_by=OrganizationID("ORG-000002"),
        ),
    )

    mapper = OrganizationRowMapper()
    assert mapper.from_row(mapper.to_row(org)) == org

    minimal_org = Organization.create(
        org_id="ORG-000002",
        canonical_urn="urn:gda:org:nh:grange",
        name="Bow Grange",
        category=OrganizationCategory.FRATERNAL,
        audit=valid_audit,
    )
    min_row = mapper.to_row(minimal_org)
    min_row["predecessor_ids_json"] = None
    min_row["successor_ids_json"] = None
    assert mapper.from_row(min_row) == minimal_org


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Hypothesis lossless round-trip property test (GAP-02).
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
@given(
    org_name=_ST_ORG_NAME,
    category=st.sampled_from(list(OrganizationCategory)),
    is_active=st.booleans(),
)
@settings(max_examples=25)
def test_organization_row_mapper_hypothesis_round_trip(
    org_name: str,
    category: OrganizationCategory,
    is_active: bool,
) -> None:
    """Verify OrganizationRowMapper lossless to_row -> from_row round-trip."""
    org = Organization.create(
        org_id="ORG-000001",
        canonical_urn="urn:gda:org:prop_test",
        name=org_name,
        category=category,
        is_active=is_active,
    )
    mapper = OrganizationRowMapper()
    assert mapper.from_row(mapper.to_row(org)) == org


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
def test_organization_row_mapper_corrupt_rows_raise_error(
    valid_audit: AuditStamp,
    corrupt_column: str,
) -> None:
    """Verify OrganizationRowMapper wraps corrupt rows and JSON in EntityMappingError."""
    with pytest.raises(EntityMappingError, match="Failed to map row to Organization"):
        OrganizationRowMapper().from_row({"id": None})

    org = Organization.create(
        org_id="ORG-000001",
        canonical_urn="urn:gda:org:nh:grange",
        name="Bow Grange",
        category=OrganizationCategory.FRATERNAL,
        audit=valid_audit,
    )
    bad_row = OrganizationRowMapper().to_row(org)
    bad_row[corrupt_column] = "{broken-json"
    with pytest.raises(EntityMappingError, match="Failed to map row to Organization"):
        OrganizationRowMapper().from_row(bad_row)
