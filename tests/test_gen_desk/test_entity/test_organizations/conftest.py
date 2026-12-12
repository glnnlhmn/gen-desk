"""Path: tests/test_gen_desk/test_entity/test_organizations/conftest.py

Shared directory-scoped test fixtures for gda.entity.organizations test suites.

Operational Role:
    Provides synthetic Organization factory and active/tombstoned fixtures.
    Inherits valid_audit and fixed_utc_timestamp from tests/test_gda/conftest.py
    and cross-collection mocks from tests/test_gda/test_entity/conftest.py.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from gen_desk.core.enums.orgs import OrganizationCategory
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import LocationID, OrganizationID, SiteID
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.name import NameThing
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.entity.organization import Organization

__version__ = "1.0.1+build.1"

__all__ = [
    "active_organization",
    "make_organization",
    "tombstoned_organization",
]


@pytest.fixture
def make_organization(valid_audit: AuditStamp) -> Callable[..., Organization]:
    """Factory fixture building validated Organization entities with sensible defaults."""

    def _factory(
        org_id: str = "ORG-000001",
        name: str = "VFW Post 411",
        category: OrganizationCategory = OrganizationCategory.VETERANS,
        canonical_urn: str | None = None,
        parent_org_id: str | None = None,
        predecessor_ids: list[str] | None = None,
        successor_ids: list[str] | None = None,
        location_id: str | None = "LOC-000001",
        meeting_site_id: str | None = "SID-000001",
        tombstone: Tombstone[OrganizationID] | None = None,
        **kwargs: Any,
    ) -> Organization:
        urn = canonical_urn or f"urn:gda:org:us:nh:bow:post_{org_id.lower().replace('-', '_')}"
        return Organization.create(
            org_id=OrganizationID(org_id),
            audit=valid_audit,
            name=NameThing.create(raw=name, canonical=name),
            category=category,
            canonical_urn=urn,
            parent_org_id=OrganizationID(parent_org_id) if parent_org_id else None,
            predecessor_ids=[OrganizationID(p) for p in predecessor_ids] if predecessor_ids else [],
            successor_ids=[OrganizationID(s) for s in successor_ids] if successor_ids else [],
            location_id=LocationID(location_id) if location_id else None,
            meeting_site_id=SiteID(meeting_site_id) if meeting_site_id else None,
            tombstone=tombstone or Tombstone[OrganizationID](),
            **kwargs,
        )

    return _factory


@pytest.fixture
def active_organization(make_organization: Callable[..., Organization]) -> Organization:
    """Return a default active standalone VFW Post Organization."""
    return make_organization("ORG-000001")


@pytest.fixture
def tombstoned_organization(
    make_organization: Callable[..., Organization],
    fixed_utc_timestamp: IsoTimestamp,
) -> Organization:
    """Return a default retired Organization."""
    tomb = Tombstone[OrganizationID]().retire(timestamp=fixed_utc_timestamp)
    return make_organization("ORG-000002", tombstone=tomb)
