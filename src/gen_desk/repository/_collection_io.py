"""Path: src/gen_desk/repository/_collection_io.py

Shared JSON export/import and tombstone lifecycle helpers for repository collections.

Operational Role:
    Centralizes standardized GDAJsonIO envelope persistence (using
    EXPORT_SCHEMA_VERSION from gen_desk.core.constants) and graveyard validation /
    supersession chain resolution shared by BaseSourceCollection and
    BaseXRefCollection.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import Any, Protocol

from gen_desk.core.constants import EXPORT_SCHEMA_VERSION
from gen_desk.io.json import GDAJsonIO
from gen_desk.model.atom.id import SourceID
from gen_desk.model.base.source import SourceRecord
from gen_desk.repository.errors import RecordNotFoundError, RepositoryError

__version__ = "1.0.1+build.1"

__all__ = [
    "read_collection_import",
    "resolve_active_chain",
    "to_source_id",
    "validate_tombstone_target",
    "validate_undelete_target",
    "write_collection_export",
]


class _SerializableRecord(Protocol):
    """Structural protocol for records supporting dict serialization."""

    def to_dict(self) -> dict[str, Any]: ...


def to_source_id(identifier: SourceID | str) -> SourceID:
    """Coerce a SourceID or UUID string into a validated SourceID."""
    return identifier if isinstance(identifier, SourceID) else SourceID(str(identifier))


def write_collection_export(
    path: Path | str,
    table_name: str,
    records: Iterable[_SerializableRecord],
    *,
    create_backup: bool = False,
    backup_dir: Path | str | None = None,
) -> int:
    """Write serialized collection records to a versioned JSON envelope via GDAJsonIO."""
    serialized = [rec.to_dict() for rec in records]
    payload = {
        "schema_version": EXPORT_SCHEMA_VERSION,
        "table_name": table_name,
        "total_count": len(serialized),
        "records": serialized,
    }
    GDAJsonIO.write(
        Path(path),
        payload,
        create_backup=create_backup,
        backup_dir=backup_dir,
    )
    return len(serialized)


def read_collection_import(
    path: Path | str,
    *,
    label: str = "source",
) -> list[dict[str, Any]]:
    """Read and validate the 'records' list from a collection JSON export file."""
    raw = GDAJsonIO.read(Path(path))
    if not isinstance(raw, dict) or not isinstance(raw.get("records"), list):
        raise RepositoryError(
            f"Invalid {label} export payload in '{path}': missing 'records' list."
        )
    items: list[dict[str, Any]] = raw["records"]
    return items


def validate_tombstone_target[TModel: SourceRecord](
    registry: Mapping[SourceID, TModel],
    is_deprecated: Callable[[TModel], bool],
    source_id: SourceID | str,
    superseded_by: SourceID | str | None = None,
) -> tuple[bool, str | None]:
    """Validate whether a source record can be safely retired with an optional replacement."""
    sid = to_source_id(source_id)
    target = registry.get(sid)
    if target is None:
        return False, f"Source record '{sid}' does not exist in collection."
    if is_deprecated(target):
        return False, f"Source record '{sid}' is already tombstoned."

    if superseded_by is not None:
        rep_id = to_source_id(superseded_by)
        if rep_id == sid:
            return False, f"Replacement source '{rep_id}' cannot be the record itself."
        rep = registry.get(rep_id)
        if rep is None:
            return False, f"Replacement source '{rep_id}' does not exist in collection."
        if is_deprecated(rep):
            return False, f"Replacement source '{rep_id}' is itself tombstoned."

    return True, None


def validate_undelete_target[TModel: SourceRecord](
    registry: Mapping[SourceID, TModel],
    urn_index: Mapping[str, SourceID],
    is_deprecated: Callable[[TModel], bool],
    source_id: SourceID | str,
) -> tuple[bool, str | None]:
    """Validate whether a tombstoned source record can be restored to active status."""
    sid = to_source_id(source_id)
    target = registry.get(sid)
    if target is None:
        return False, f"Source record '{sid}' does not exist in collection."
    if not is_deprecated(target):
        return False, f"Source record '{sid}' is not tombstoned."
    urn_str = str(target.source_urn.value)
    if urn_str in urn_index:
        return False, f"Active URN '{urn_str}' is already claimed by another record."
    return True, None


def resolve_active_chain[TModel: SourceRecord](
    registry: Mapping[SourceID, TModel],
    table_name: str,
    is_deprecated: Callable[[TModel], bool],
    source_id: SourceID | str,
) -> TModel:
    """Follow superseded_by links to return the current active replacement record."""
    curr_id = to_source_id(source_id)
    visited: set[SourceID] = set()

    while True:
        if curr_id in visited:
            raise RepositoryError(f"Supersession cycle detected while resolving '{curr_id}'.")
        visited.add(curr_id)

        rec = registry.get(curr_id)
        if rec is None:
            raise RecordNotFoundError(table_name, curr_id.value)

        if not is_deprecated(rec):
            return rec

        next_id = rec.tombstone.superseded_by if rec.tombstone else None
        if next_id is None:
            raise RepositoryError(f"Source record '{curr_id}' is tombstoned without a replacement.")
        curr_id = next_id
