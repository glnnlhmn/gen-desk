"""Path: src/gen_desk/entity/_base.py

Shared generic base collection and secondary-index helpers for gen_desk.entity managers.

Operational Role:
    Provides BaseEntityCollection[TEntity, TID] encapsulating the canonical
    in-memory registry, URN lookup index, graveyard isolation (__len__,
    __iter__, __contains__, __getitem__), supersession resolution
    (resolve_active), atomic evolve() updates, dirty-state tracking, and
    secondary-index bucket synchronization helpers shared across Facts,
    Families, Individuals, Locations, Organizations, and Sites.

Classes:
    BaseEntityCollection: Generic base class for in-memory entity collections.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from typing import Any, ClassVar, Protocol, cast

from gen_desk.core.enums.core import SmartIDPrefix
from gen_desk.core.errors import GenealogyDeskError
from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.util.id import smart

__version__ = "1.1.1+build.1"

__all__ = [
    "BaseEntityCollection",
    "EntityRecordProtocol",
    "active_entities_for_ids",
    "discard_from_bucket",
    "sync_multi_bucket",
    "sync_single_bucket",
]


class EntityRecordProtocol(Protocol):
    """Structural protocol satisfied by all Tier-2 GDA domain entity models."""

    @property
    def id(self) -> Any: ...

    @property
    def canonical_urn(self) -> str: ...

    @property
    def tombstone(self) -> Any: ...

    @property
    def is_dirty(self) -> bool: ...

    def mark_clean(self) -> Any: ...

    def mark_dirty(self) -> Any: ...

    def deprecate(self, *, superseded_by: Any = None) -> Any: ...

    def restore(self) -> Any: ...

    def evolve(self, **changes: Any) -> Any: ...


# ==============================================================================
# 1. SECONDARY-INDEX BUCKET HELPERS
# ==============================================================================


def discard_from_bucket[TKey, TID](
    index: dict[TKey, set[TID]],
    key: TKey,
    entity_id: TID,
) -> None:
    """Remove entity_id from index[key] and prune the bucket if it becomes empty."""
    bucket = index.get(key)
    if bucket is None:
        return
    bucket.discard(entity_id)
    if not bucket:
        del index[key]


def sync_single_bucket[TKey, TID](
    index: dict[TKey, set[TID]],
    old_key: TKey | None,
    new_key: TKey | None,
    entity_id: TID,
) -> None:
    """Prune stale single-valued secondary index key when an entity attribute changes."""
    if old_key is not None and old_key != new_key:
        discard_from_bucket(index, old_key, entity_id)


def sync_multi_bucket[TKey, TID](
    index: dict[TKey, set[TID]],
    old_keys: Iterable[TKey],
    new_keys: Iterable[TKey],
    entity_id: TID,
) -> None:
    """Prune all stale multi-valued secondary index keys removed during an update."""
    new_set = set(new_keys)
    for old_key in set(old_keys) - new_set:
        discard_from_bucket(index, old_key, entity_id)


def active_entities_for_ids[TEntity: EntityRecordProtocol, TID](
    registry: dict[TID, TEntity],
    entity_ids: Iterable[TID],
) -> list[TEntity]:
    """Return all active (non-tombstoned) entities from registry matching entity_ids."""
    return [
        registry[eid]
        for eid in entity_ids
        if eid in registry and not registry[eid].tombstone.is_deprecated
    ]


# ==============================================================================
# 2. GENERIC BASE ENTITY COLLECTION
# ==============================================================================


class BaseEntityCollection[TEntity: EntityRecordProtocol, TID](IntrospectableMixin):
    """Generic in-memory collection facade with URN lookup, graveyard isolation, and evolve()."""

    _ID_CLS: ClassVar[type[Any]]
    _ID_PREFIX: ClassVar[SmartIDPrefix]
    _NOT_FOUND_ERROR: ClassVar[type[GenealogyDeskError]]
    _ENTITY_LABEL: ClassVar[str]

    def __init__(self) -> None:
        """Initialize core entity registry, URN index, and dirty-tracking state."""
        self._registry: dict[TID, TEntity] = {}
        self._urn_index: dict[str, TID] = {}
        self._is_dirty: bool = False

    @property
    def is_dirty(self) -> bool:
        """Indicate whether the in-memory collection contains unpersisted changes."""
        return self._is_dirty

    def mark_clean(self) -> None:
        """Reset dirty state flag on collection and all registered entities."""
        self._is_dirty = False
        for entity_id, entity in list(self._registry.items()):
            if entity.is_dirty:
                self._registry[entity_id] = entity.mark_clean()

    def dirty_entities(self) -> list[TEntity]:
        """Return all registered entities currently marked dirty in memory."""
        return [entity for entity in self._registry.values() if entity.is_dirty]

    def __len__(self) -> int:
        """Return the count of active (non-tombstoned) entities in the collection."""
        return sum(1 for entity in self._registry.values() if not entity.tombstone.is_deprecated)

    def __iter__(self) -> Iterator[TEntity]:
        """Iterate over active (non-tombstoned) entities in the collection."""
        for entity in self._registry.values():
            if not entity.tombstone.is_deprecated:
                yield entity

    def iter_all(self) -> Iterator[TEntity]:
        """Iterate over all registered entities, including tombstoned records."""
        yield from self._registry.values()

    def _resolve_id(self, item: TID | str) -> TID | None:
        """Resolve a typed ID, string ID, or canonical URN into a registered entity ID."""
        if isinstance(item, self._ID_CLS):
            return item if item in self._registry else None
        if isinstance(item, str):
            token = item.strip()
            if smart.verify(token, prefix=self._ID_PREFIX):
                cand = cast(TID, self._ID_CLS(token))
                return cand if cand in self._registry else None
            urn_cand = self._urn_index.get(token)
            return urn_cand if urn_cand is not None and urn_cand in self._registry else None
        return None

    def __contains__(self, item: TID | str) -> bool:
        """Check if an active entity exists by typed ID, string ID, or canonical URN."""
        entity_id = self._resolve_id(item)
        return entity_id is not None and not self._registry[entity_id].tombstone.is_deprecated

    def __getitem__(self, item: TID | str) -> TEntity:
        """Retrieve an active entity by typed ID, string ID, or canonical URN."""
        entity_id = self._resolve_id(item)
        if entity_id is None:
            raise self._NOT_FOUND_ERROR(f"{self._ENTITY_LABEL} not found: {item}")

        entity = self._registry[entity_id]
        if entity.tombstone.is_deprecated:
            raise self._NOT_FOUND_ERROR(f"{self._ENTITY_LABEL} has been tombstoned: {item}")
        return entity

    def get(self, item: TID | str, default: TEntity | None = None) -> TEntity | None:
        """Retrieve an active entity by identifier, returning default if absent or tombstoned."""
        try:
            return self[item]
        except GenealogyDeskError:
            return default

    def get_any(self, item: TID | str, default: TEntity | None = None) -> TEntity | None:
        """Retrieve an entity by ID or URN regardless of active or tombstoned status."""
        entity_id = self._resolve_id(item)
        return self._registry[entity_id] if entity_id is not None else default

    def find_tombstoned(self) -> list[TEntity]:
        """Return all retired (tombstoned) entities in the graveyard."""
        return [entity for entity in self._registry.values() if entity.tombstone.is_deprecated]

    def resolve_active(self, item: TID | str) -> TEntity | None:
        """Follow superseded_by chains from an identifier to its current active entity."""
        curr = self.get_any(item)
        seen: set[TID] = set()
        while curr is not None and curr.tombstone.is_deprecated:
            if curr.id in seen or curr.tombstone.superseded_by is None:
                return None
            seen.add(curr.id)
            curr = self._registry.get(curr.tombstone.superseded_by)
        return curr

    def next_smart_id(self) -> TID:
        """Mint the next sequential SmartID for this collection's prefix."""
        next_num = smart.max(str(k) for k in self._registry) + 1
        return cast(TID, self._ID_CLS(smart.format(self._ID_PREFIX, next_num)))

    def add(self, entity: TEntity) -> None:
        """Register an entity and synchronize secondary indexes (implemented by subclasses)."""
        raise NotImplementedError("Subclasses must implement add().")

    def update(self, entity: TEntity) -> None:
        """Replace an existing entity and synchronize secondary indexes (implemented by subclasses)."""
        raise NotImplementedError("Subclasses must implement update().")

    def evolve(self, item: TID | str, **changes: Any) -> TEntity:
        """Fetch an active entity, apply entity.evolve(**changes), re-index, and return it.

        Note:
            Validates domain model invariants and updates secondary indexes;
            cross-collection foreign key checks remain the caller's responsibility.
        """
        current = self[item]
        updated: TEntity = current.evolve(**changes)
        self.update(updated)
        return updated
