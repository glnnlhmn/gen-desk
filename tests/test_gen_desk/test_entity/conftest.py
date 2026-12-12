"""Path: tests/test_gen_desk/test_entity/conftest.py

Shared directory-scoped test fixtures and test doubles for all gda.entity suites.

Operational Role:
    Provides cross-collection mock fixtures (Locations, Sites, Organizations,
    Individuals, Families, Facts) alongside lightweight in-memory test doubles
    (DummyEntity, DummyEntityCollection) for direct 1:1 unit testing of
    src/gda/entity/_base.py, _lifecycle.py, and _validation.py.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Any
from unittest.mock import MagicMock

import pytest

from gen_desk.core.enums.core import SmartIDPrefix
from gen_desk.core.errors import GenealogyDeskError
from gen_desk.entity._base import BaseEntityCollection, sync_single_bucket
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import LocationID
from gen_desk.model.base.tombstone import Tombstone

__version__ = "1.0.1+build.1"

__all__ = [
    "DummyEntity",
    "DummyEntityCollection",
    "DummyEntityError",
    "DummyNotFoundError",
    "dummy_collection",
    "make_dummy_entity",
    "mock_facts_collection",
    "mock_families_collection",
    "mock_individuals_collection",
    "mock_locations_collection",
    "mock_organizations_collection",
    "mock_sites_collection",
]


# ==============================================================================
# SECTION 1: INTERNAL BASE / LIFECYCLE / VALIDATION TEST DOUBLES
# Note: Lightweight frozen entity and collection doubles for B5-BASE tests.
# ==============================================================================


class DummyEntityError(GenealogyDeskError):
    """Test-only domain error for B5-BASE unit tests."""


class DummyNotFoundError(DummyEntityError):
    """Test-only not-found error for B5-BASE unit tests."""


@dataclass(frozen=True)
class DummyEntity:
    """Minimal frozen entity satisfying EntityRecordProtocol for base tests."""

    id: LocationID
    canonical_urn: str
    tombstone: Tombstone[LocationID]
    is_dirty: bool = False
    tag: str = "default"
    parent_id: LocationID | None = None

    def mark_clean(self) -> DummyEntity:
        """Return a clean copy."""
        return replace(self, is_dirty=False)

    def mark_dirty(self) -> DummyEntity:
        """Return a dirty copy."""
        return replace(self, is_dirty=True)

    def deprecate(self, *, superseded_by: LocationID | None = None) -> DummyEntity:
        """Return a retired copy with a deprecated Tombstone."""
        retired = Tombstone[LocationID]().retire(
            timestamp=IsoTimestamp("2026-11-15T12:00:00Z"),
            superseded_by=superseded_by,
        )
        return replace(self, tombstone=retired)

    def restore(self) -> DummyEntity:
        """Return an active copy with a fresh Tombstone."""
        return replace(self, tombstone=Tombstone[LocationID]())

    def evolve(self, **changes: Any) -> DummyEntity:
        """Return a dirty copy with updated fields."""
        return replace(self, **changes, is_dirty=True)


class DummyEntityCollection(BaseEntityCollection[DummyEntity, LocationID]):
    """Concrete BaseEntityCollection subclass with a secondary tag index."""

    _ID_CLS = LocationID
    _ID_PREFIX = SmartIDPrefix.LOC
    _NOT_FOUND_ERROR = DummyNotFoundError
    _ENTITY_LABEL = "Dummy"

    def __init__(self, items: list[DummyEntity] | None = None) -> None:
        super().__init__()
        self._tag_index: dict[str, set[LocationID]] = defaultdict(set)
        if items:
            for item in items:
                self.add(item)

    def add(self, entity: DummyEntity) -> None:
        """Register entity and update URN and tag indexes."""
        self._registry[entity.id] = entity
        self._urn_index[entity.canonical_urn] = entity.id
        self._tag_index[entity.tag].add(entity.id)
        self._is_dirty = True

    def update(self, entity: DummyEntity) -> None:
        """Replace existing entity and re-sync URN and tag indexes."""
        if entity.id not in self._registry:
            raise DummyNotFoundError(f"Dummy not found: {entity.id}")
        old = self._registry[entity.id]
        if old.canonical_urn != entity.canonical_urn:
            self._urn_index.pop(old.canonical_urn, None)
        sync_single_bucket(self._tag_index, old.tag, entity.tag, entity.id)
        self.add(entity)


@pytest.fixture
def make_dummy_entity(
    fixed_utc_timestamp: IsoTimestamp,
) -> Callable[..., DummyEntity]:
    """Factory fixture building deterministic DummyEntity instances."""

    def _factory(
        entity_id: str = "LOC-000001",
        canonical_urn: str | None = None,
        tag: str = "default",
        parent_id: str | None = None,
        is_deprecated: bool = False,
        superseded_by: str | None = None,
        is_dirty: bool = False,
    ) -> DummyEntity:
        eid = LocationID(entity_id)
        urn = canonical_urn or f"urn:gda:loc:{entity_id.lower().replace('-', '_')}"
        tomb = (
            Tombstone[LocationID]().retire(
                timestamp=fixed_utc_timestamp,
                superseded_by=LocationID(superseded_by) if superseded_by else None,
            )
            if is_deprecated
            else Tombstone[LocationID]()
        )
        return DummyEntity(
            id=eid,
            canonical_urn=urn,
            tombstone=tomb,
            is_dirty=is_dirty,
            tag=tag,
            parent_id=LocationID(parent_id) if parent_id else None,
        )

    return _factory


@pytest.fixture
def dummy_collection() -> DummyEntityCollection:
    """Return a fresh, empty DummyEntityCollection."""
    return DummyEntityCollection()


# ==============================================================================
# SECTION 2: CROSS-COLLECTION MOCK FIXTURES
# Note: Shared lightweight membership mocks inherited by all 6 domain suites.
# ==============================================================================


@pytest.fixture
def mock_locations_collection() -> MagicMock:
    """Return a mock Locations collection accepting LOC-000001 and LOC-000004."""
    mock_coll = MagicMock()
    mock_coll.__contains__.side_effect = lambda item: (
        str(item)
        in {
            "LOC-000001",
            "LOC-000004",
        }
    )
    return mock_coll


@pytest.fixture
def mock_sites_collection() -> MagicMock:
    """Return a mock Sites collection accepting SID-000001 and SID-000002."""
    mock_coll = MagicMock()
    mock_coll.__contains__.side_effect = lambda item: (
        str(item)
        in {
            "SID-000001",
            "SID-000002",
        }
    )
    return mock_coll


@pytest.fixture
def mock_organizations_collection() -> MagicMock:
    """Return a mock Organizations collection accepting ORG-000001 and ORG-000002."""
    mock_coll = MagicMock()
    mock_coll.__contains__.side_effect = lambda item: (
        str(item)
        in {
            "ORG-000001",
            "ORG-000002",
        }
    )
    return mock_coll


@pytest.fixture
def mock_individuals_collection() -> MagicMock:
    """Return a mock Individuals collection accepting IND-000001, 000002, 000003, and 000010."""
    mock_coll = MagicMock()
    mock_coll.__contains__.side_effect = lambda item: (
        str(item)
        in {
            "IND-000001",
            "IND-000002",
            "IND-000003",
            "IND-000010",
        }
    )
    return mock_coll


@pytest.fixture
def mock_families_collection() -> MagicMock:
    """Return a mock Families collection accepting FAM-000001 and FAM-000002."""
    mock_coll = MagicMock()
    mock_coll.__contains__.side_effect = lambda item: (
        str(item)
        in {
            "FAM-000001",
            "FAM-000002",
        }
    )
    return mock_coll


@pytest.fixture
def mock_facts_collection() -> MagicMock:
    """Return a mock Facts collection accepting FID-000001 and FID-000002."""
    mock_coll = MagicMock()
    mock_coll.__contains__.side_effect = lambda item: (
        str(item)
        in {
            "FID-000001",
            "FID-000002",
        }
    )
    return mock_coll
