"""Path: src/gen_desk/entity/_lifecycle.py

Shared graveyard lifecycle (tombstone / undelete) helpers for gen_desk.entity managers.

Operational Role:
    Centralizes common pre-flight guards and atomic retirement/restoration
    routines across all six entity collection managers, emitting structured
    GDALogger audit entries for tombstone reasons without altering model schemas.
"""

from __future__ import annotations

from typing import Any

from gen_desk.core.errors import GenealogyDeskError
from gen_desk.core.logging import GDALogger
from gen_desk.entity._base import BaseEntityCollection, EntityRecordProtocol
from gen_desk.util.text import clean_string

__version__ = "1.1.1+build.1"

__all__ = [
    "can_tombstone_base",
    "can_undelete_base",
    "execute_tombstone",
    "execute_undelete",
]

_logger = GDALogger(__name__)


# ==============================================================================
# 1. TOMBSTONE & UNDELETE PRE-FLIGHT GUARDS
# ==============================================================================


def can_tombstone_base[TEntity: EntityRecordProtocol, TID](
    collection: BaseEntityCollection[TEntity, TID],
    entity_id: TID | str,
    *,
    id_cls: type[TID],
    entity_label: str,
    superseded_by: TID | str | None = None,
) -> tuple[bool, str | None]:
    """Verify baseline tombstone preconditions: existence, active state, and replacement validity."""
    target_id = id_cls(str(entity_id))  # type: ignore[call-arg]
    target = collection._registry.get(target_id)
    if target is None:
        return False, f"{entity_label} '{target_id}' does not exist in collection."

    if target.tombstone.is_deprecated:
        return False, f"{entity_label} '{target_id}' is already tombstoned."

    if superseded_by:
        replacement_id = id_cls(str(superseded_by))  # type: ignore[call-arg]
        if replacement_id == target_id:
            return False, f"Replacement entity '{replacement_id}' cannot be the entity itself."

        replacement = collection._registry.get(replacement_id)
        if replacement is None:
            return False, f"Replacement entity '{replacement_id}' does not exist in collection."

        if replacement.tombstone.is_deprecated:
            return False, f"Replacement entity '{replacement_id}' is itself tombstoned."

    return True, None


def can_undelete_base[TEntity: EntityRecordProtocol, TID](
    collection: BaseEntityCollection[TEntity, TID],
    entity_id: TID | str,
    *,
    id_cls: type[TID],
    entity_label: str,
) -> tuple[bool, str | None, TEntity | None]:
    """Verify baseline undelete preconditions: existence and tombstoned state."""
    target_id = id_cls(str(entity_id))  # type: ignore[call-arg]
    target = collection._registry.get(target_id)
    if target is None:
        return False, f"{entity_label} '{target_id}' does not exist in collection.", None

    if not target.tombstone.is_deprecated:
        return False, f"{entity_label} '{target_id}' is not tombstoned.", None

    return True, None, target


# ==============================================================================
# 2. ATOMIC RETIREMENT & RESTORATION EXECUTORS
# ==============================================================================


def execute_tombstone[TEntity: EntityRecordProtocol, TID](
    collection: BaseEntityCollection[TEntity, TID],
    entity_id: TID | str,
    *,
    id_cls: type[TID],
    reason: str,
    error_cls: type[GenealogyDeskError],
    guard_result: tuple[bool, str | None],
    superseded_by: TID | str | None = None,
    default_error: str = "Cannot tombstone entity.",
) -> TEntity:
    """Atomically retire an entity, log the cleaned reason, and update the registry."""
    ok, error_msg = guard_result
    if not ok:
        raise error_cls(error_msg or default_error)

    target_id = id_cls(str(entity_id))  # type: ignore[call-arg]
    target = collection._registry[target_id]
    replacement_id: Any = id_cls(str(superseded_by)) if superseded_by else None  # type: ignore[call-arg]

    cleaned_reason = clean_string(reason) or "Entity retired"
    retired: TEntity = target.deprecate(superseded_by=replacement_id).mark_dirty()
    collection._registry[retired.id] = retired

    _logger.info(
        f"Tombstoned {target_id}: {cleaned_reason}",
        details={
            "entity_id": str(target_id),
            "reason": cleaned_reason,
            "superseded_by": str(replacement_id) if replacement_id is not None else None,
        },
    )
    return retired


def execute_undelete[TEntity: EntityRecordProtocol, TID](
    collection: BaseEntityCollection[TEntity, TID],
    entity_id: TID | str,
    *,
    id_cls: type[TID],
    error_cls: type[GenealogyDeskError],
    guard_result: tuple[bool, str | None],
    default_error: str = "Cannot undelete entity.",
) -> TEntity:
    """Atomically restore a tombstoned entity to active status and update the registry."""
    ok, error_msg = guard_result
    if not ok:
        raise error_cls(error_msg or default_error)

    target_id = id_cls(str(entity_id))  # type: ignore[call-arg]
    target = collection._registry[target_id]
    restored: TEntity = target.restore().mark_dirty()
    collection._registry[restored.id] = restored
    return restored
