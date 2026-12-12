"""Path: src/gen_desk/engine/_base_resolver.py

Shared in-memory graph resolver primitives and reverse-index bucket pruning helpers.

Operational Role:
    Provides the foundational 'BaseXRefResolver' mixin and deterministic reverse-index
    cleanup utilities shared across 'IndividualFamilyResolver', 'FactParticipantResolver',
    and 'MediaXRefResolver'. Ensures consistent timestamp tracking, edge exportation,
    and empty-bucket pruning during entity or target eviction.
"""

from __future__ import annotations

from collections.abc import Callable, Hashable

from gen_desk.core.dates import utc_now_iso
from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.model.atom.date import IsoTimestamp

__version__ = "1.0.1+build.1"

__all__ = [
    "BaseXRefResolver",
    "discard_from_set_bucket",
    "prune_list_bucket",
]


def discard_from_set_bucket[KeyT: Hashable, ValT: Hashable](
    mapping: dict[KeyT, set[ValT]],
    bucket_key: KeyT,
    member: ValT,
) -> None:
    """Remove a member from a set bucket and delete the key if the bucket becomes empty."""
    bucket = mapping.get(bucket_key)
    if bucket is None:
        return
    bucket.discard(member)
    if not bucket:
        mapping.pop(bucket_key, None)


def prune_list_bucket[KeyT: Hashable, ItemT](
    mapping: dict[KeyT, list[ItemT]],
    bucket_key: KeyT,
    predicate: Callable[[ItemT], bool],
) -> None:
    """Filter items matching predicate from a list bucket and drop the key if empty."""
    items = mapping.get(bucket_key)
    if items is None:
        return
    retained = [item for item in items if not predicate(item)]
    if retained:
        mapping[bucket_key] = retained
    else:
        mapping.pop(bucket_key, None)


class BaseXRefResolver[EdgeT](IntrospectableMixin):
    """Shared base class for in-memory bidirectional cross-reference resolvers."""

    def __init__(self) -> None:
        """Initialize empty edge registry and compilation timestamp."""
        self._last_compiled: IsoTimestamp = IsoTimestamp(utc_now_iso())
        self._edges: dict[str, EdgeT] = {}

    @property
    def last_compiled(self) -> IsoTimestamp:
        """Return the compilation timestamp of the current index state."""
        return self._last_compiled

    @property
    def edge_count(self) -> int:
        """Return the total count of indexed cross-reference edges."""
        return len(self._edges)

    def _mark_updated(self) -> None:
        """Advance the index compilation timestamp to current UTC time."""
        self._last_compiled = IsoTimestamp(utc_now_iso())

    def _delete_edge_keys(self, keys_to_delete: list[str]) -> bool:
        """Delete matching edge keys from the registry; return True if any were removed."""
        if not keys_to_delete:
            return False
        for key in keys_to_delete:
            del self._edges[key]
        return True

    def export_xrefs(self) -> list[EdgeT]:
        """Export all currently indexed edges as an ordered list."""
        return list(self._edges.values())
