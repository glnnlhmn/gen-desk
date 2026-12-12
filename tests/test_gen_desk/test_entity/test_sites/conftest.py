"""Path: tests/test_gen_desk/test_entity/test_sites/conftest.py

Shared pytest fixtures and test doubles for the sites entity subsystem test suite.

Operational Role:
    Provides synthetic Site factory and tombstoned fixtures. Inherits
    valid_audit and fixed_utc_timestamp from tests/test_gda/conftest.py and
    mock_locations_collection from tests/test_gda/test_entity/conftest.py.
"""

from __future__ import annotations

from collections.abc import Callable

import pytest

from gen_desk.core.enums.site import SiteType
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import LocationID, SiteID
from gen_desk.model.base.address import Address
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.name import NameThing
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.entity.site import Site

__version__ = "1.0.1+build.1"

__all__ = [
    "make_site",
    "tombstoned_site",
]


@pytest.fixture
def make_site(valid_audit: AuditStamp) -> Callable[..., Site]:
    """Factory fixture generating deterministic synthetic Site entities."""

    def _factory(
        site_id: str = "SID-000001",
        name: str = "Old First Church",
        category: SiteType = SiteType.CHURCH,
        urn: str = "urn:gda:site:us:nh:bow:church_s000001",
        location_id: str = "LOC-000001",
        address: Address | None = None,
        tombstone: Tombstone[SiteID] | None = None,
    ) -> Site:
        return Site.create(
            site_id=SiteID(site_id),
            audit=valid_audit,
            name=NameThing.create(raw=name, canonical=name),
            category=category,
            canonical_urn=urn,
            location_id=LocationID(location_id),
            address=address,
            tombstone=tombstone,
        )

    return _factory


@pytest.fixture
def tombstoned_site(
    make_site: Callable[..., Site],
    fixed_utc_timestamp: IsoTimestamp,
) -> Site:
    """Fixture providing a soft-deprecated Site domain entity."""
    tomb = Tombstone[SiteID]().retire(timestamp=fixed_utc_timestamp)
    return make_site(site_id="SID-000002", tombstone=tomb)
