"""Path: tests/test_gen_desk/test_entity/test_facts/conftest.py

Shared directory-scoped test fixtures for gda.entity.facts test suites.

Operational Role:
    Provides synthetic Fact factory and active/tombstoned fixtures. Inherits
    valid_audit and fixed_utc_timestamp from tests/test_gda/conftest.py and
    cross-collection mocks from tests/test_gda/test_entity/conftest.py.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from gen_desk.core.enums.core import AssociatedRole, FactType
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import FactID, FamilyID, IndividualID, LocationID, SiteID
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.entity.fact import Fact, FactParticipant

__version__ = "1.0.1+build.1"

__all__ = [
    "active_fact",
    "make_fact",
    "tombstoned_fact",
]


@pytest.fixture
def make_fact(valid_audit: AuditStamp) -> Callable[..., Fact]:
    """Factory fixture building validated Fact entities with sensible defaults."""

    def _factory(
        fact_id: str = "FID-000001",
        fact_type: FactType = FactType.BIRTH,
        title: str = "Birth of John Quincy Adams",
        primary_subject_id: str | IndividualID | FamilyID = "IND-000001",
        canonical_urn: str | None = None,
        date: Any = "1842-05-14",
        location_id: str | None = "LOC-000001",
        site_id: str | None = "SID-000001",
        participants: list[FactParticipant | dict[str, Any]] | None = None,
        tombstone: Tombstone[FactID] | None = None,
        **kwargs: Any,
    ) -> Fact:
        urn = canonical_urn or f"urn:gda:fact:event_{fact_id.lower().replace('-', '_')}"
        default_participants = (
            participants
            if participants is not None
            else [FactParticipant.create("IND-000010", AssociatedRole.WITNESS)]
        )
        return Fact.create(
            fact_id=FactID(fact_id),
            canonical_urn=urn,
            fact_type=fact_type,
            title=title,
            primary_subject_id=primary_subject_id,
            date=date,
            location_id=LocationID(location_id) if location_id else None,
            site_id=SiteID(site_id) if site_id else None,
            participants=default_participants,
            audit=valid_audit,
            tombstone=tombstone or Tombstone[FactID](),
            **kwargs,
        )

    return _factory


@pytest.fixture
def active_fact(make_fact: Callable[..., Fact]) -> Fact:
    """Return a default active Fact entity."""
    return make_fact("FID-000001")


@pytest.fixture
def tombstoned_fact(
    make_fact: Callable[..., Fact],
    fixed_utc_timestamp: IsoTimestamp,
) -> Fact:
    """Return a default retired Fact entity."""
    tomb = Tombstone[FactID]().retire(timestamp=fixed_utc_timestamp)
    return make_fact("FID-000002", tombstone=tomb)
