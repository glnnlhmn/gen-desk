"""Path: src/gen_desk/entity/_validation.py

Shared URN, tombstone, cycle-detection, and secondary-index validators for gen_desk.entity.

Operational Role:
    Centralizes repetitive validation routines across all six entity subpackages
    to eliminate CC 15-20 hotspots in valid_urn(), valid_collection_tombstones(),
    valid_collection_indexes(), and parent-hierarchy cycle checks.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from typing import Any

from gen_desk.core.errors import GenealogyDeskError
from gen_desk.core.logging import GDALogger
from gen_desk.entity._base import BaseEntityCollection, EntityRecordProtocol

__version__ = "1.1.1+build.1"

__all__ = [
    "detect_parent_cycles",
    "validate_bucket_index",
    "validate_collection_tombstones_base",
    "validate_urn_index",
    "validate_urn_pattern",
]


# ==============================================================================
# 1. URN & GRAPH CYCLE VALIDATORS
# ==============================================================================


def validate_urn_pattern(
    urn: str,
    *,
    pattern: re.Pattern[str],
    prefix: str,
    error_cls: type[GenealogyDeskError],
) -> bool:
    """Validate that a canonical URN matches its regex pattern and has no empty segments."""
    clean_urn = urn.strip() if isinstance(urn, str) else ""
    if not clean_urn or not pattern.match(clean_urn):
        raise error_cls(
            f"Invalid canonical_urn format: '{clean_urn}'. "
            f"Must match '{prefix}<namespace>' with lowercase alphanumeric, underscore, "
            "hyphen, and colon tokens.",
            details={"urn": clean_urn},
        )

    raw_tokens = clean_urn.removeprefix(prefix).split(":")
    if any(not tok for tok in raw_tokens):
        raise error_cls(
            f"Invalid canonical_urn format: '{clean_urn}'. Contains empty or adjacent delimiters.",
            details={"urn": clean_urn},
        )
    return True


def detect_parent_cycles[TID](
    all_nodes: dict[TID, Any],
    get_parent_id: Callable[[Any], TID | None],
    *,
    entity_label: str,
) -> list[str]:
    """Run DFS cycle detection across a parent-linked entity graph and return error strings."""
    errors: list[str] = []
    visited: set[TID] = set()
    rec_stack: set[TID] = set()

    def _traverse(curr_id: TID, path: list[str]) -> bool:
        visited.add(curr_id)
        rec_stack.add(curr_id)
        try:
            node = all_nodes.get(curr_id)
            parent_id = get_parent_id(node) if node is not None else None
            if parent_id is not None:
                if parent_id in rec_stack:
                    cycle_str = " -> ".join([*path, str(parent_id)])
                    errors.append(f"Cycle detected in {entity_label} hierarchy: {cycle_str}")
                    return False
                if parent_id not in visited and parent_id in all_nodes:
                    if not _traverse(parent_id, [*path, str(parent_id)]):
                        return False
            return True
        finally:
            rec_stack.remove(curr_id)

    for node_id in all_nodes:
        if node_id not in visited:
            _traverse(node_id, [str(node_id)])
    return errors


# ==============================================================================
# 2. TOMBSTONE & SECONDARY-INDEX VALIDATORS
# ==============================================================================


def validate_collection_tombstones_base[TEntity: EntityRecordProtocol, TID](
    collection: BaseEntityCollection[TEntity, TID],
    *,
    entity_label: str,
    logger: GDALogger,
    log_prefix: str,
) -> bool:
    """Validate self, missing, and deprecated supersession links across all tombstoned entities."""
    errors: list[str] = []
    all_entities = {entity.id: entity for entity in collection.iter_all()}

    for entity in collection.iter_all():
        if not entity.tombstone.is_deprecated:
            continue
        sup_id = entity.tombstone.superseded_by
        if sup_id is None:
            continue
        if sup_id == entity.id:
            errors.append(f"Tombstoned {entity_label} '{entity.id}' cannot supersede itself.")
        elif sup_id not in all_entities:
            errors.append(
                f"Tombstoned {entity_label} '{entity.id}' superseded by missing "
                f"{entity_label} '{sup_id}'."
            )
        elif all_entities[sup_id].tombstone.is_deprecated:
            errors.append(
                f"Tombstoned {entity_label} '{entity.id}' superseded by another "
                f"tombstoned {entity_label} '{sup_id}'."
            )

    if errors:
        for err in errors:
            logger.error(f"{log_prefix}: {err}")
        return False
    return True


def validate_urn_index[TEntity: EntityRecordProtocol, TID](
    collection: BaseEntityCollection[TEntity, TID],
    errors: list[str],
) -> None:
    """Verify URN index parity for active entities and flag dangling URN references."""
    for entity in collection:
        if entity.canonical_urn not in collection._urn_index:
            errors.append(f"Canonical URN '{entity.canonical_urn}' missing from URN index")
        elif collection._urn_index[entity.canonical_urn] != entity.id:
            errors.append(f"URN index mismatch for '{entity.canonical_urn}'")

    for _urn, entity_id in collection._urn_index.items():
        if entity_id not in collection._registry:
            errors.append(f"URN index contains dangling reference to '{entity_id}'")


def validate_bucket_index[TEntity: EntityRecordProtocol, TKey, TID](
    collection: BaseEntityCollection[TEntity, TID],
    index: dict[TKey, set[TID]],
    extract_keys: Callable[[TEntity], Iterable[TKey]],
    *,
    index_label: str,
    entity_label: str,
    errors: list[str],
) -> None:
    """Verify every active entity's keys appear in index[key] and flag dangling bucket IDs."""
    for entity in collection:
        for key in extract_keys(entity):
            if key not in index or entity.id not in index[key]:
                errors.append(
                    f"{entity_label} '{entity.id}' missing from {index_label} index for '{key}'"
                )

    for key, bucket in index.items():
        for entity_id in bucket:
            if entity_id not in collection._registry:
                errors.append(
                    f"{index_label} index '{key}' contains dangling reference to '{entity_id}'"
                )
