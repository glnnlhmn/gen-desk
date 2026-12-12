"""Path: src/gen_desk/repository/xref/_base.py

Abstract in-memory collection base class for compound-keyed Cross-Reference models.

Operational Role:
    Provides BaseXRefCollection with O(1) xref_key lookup, secondary index
    hooks, dirty tracking, SQLite persistence synchronization, and versioned
    GDAJsonIO export/import.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any, Protocol, Self

from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.db.session import DatabaseSessionManager
from gen_desk.repository._collection_io import (
    read_collection_import,
    write_collection_export,
)
from gen_desk.repository.base import BaseSQLiteRepository
from gen_desk.repository.errors import (
    DuplicateRecordError,
    RecordNotFoundError,
)

__version__ = "1.0.1+build.1"

__all__ = [
    "BaseXRefCollection",
]


class _XRefProtocol(Protocol):
    """Structural protocol satisfied by all 9 GDA Cross-Reference models."""

    @property
    def xref_key(self) -> str: ...

    def to_dict(self) -> dict[str, Any]: ...


class BaseXRefCollection[
    TXRef: _XRefProtocol,
    TRepo: BaseSQLiteRepository[Any, str],
](IntrospectableMixin, ABC):
    """Abstract in-memory collection manager for a compound-keyed XRef domain."""

    def __init__(self, repository: TRepo | None = None) -> None:
        """Initialize an empty XRef collection and its backing SQLite repository."""
        self._repo: TRepo = repository or self._create_default_repository()
        self._registry: dict[str, TXRef] = {}
        self._dirty_keys: set[str] = set()

    @abstractmethod
    def _create_default_repository(
        self,
        session_manager: DatabaseSessionManager | None = None,
    ) -> TRepo:
        """Instantiate the default SQLite repository for this XRef collection."""

    @abstractmethod
    def _deserialize_record(self, data: dict[str, Any]) -> TXRef:
        """Hydrate an XRef model instance from a serialized dictionary."""

    @abstractmethod
    def _index_domain_fields(self, record: TXRef) -> None:
        """Index an XRef record into secondary lookup buckets."""

    @abstractmethod
    def _unindex_domain_fields(self, record: TXRef) -> None:
        """Remove an XRef record from secondary lookup buckets."""

    def _records_for_keys(self, keys: Iterable[str]) -> list[TXRef]:
        """Return XRef records for a set of xref_keys sorted deterministically."""
        return [self._registry[k] for k in sorted(keys) if k in self._registry]

    @property
    def repository(self) -> TRepo:
        """Return the bound SQLite repository."""
        return self._repo

    @property
    def table_name(self) -> str:
        """Return the underlying SQLite table name."""
        return self._repo.table_name

    @property
    def is_dirty(self) -> bool:
        """Return True if any XRef records have uncommitted in-memory changes."""
        return bool(self._dirty_keys)

    def dirty_records(self) -> list[TXRef]:
        """Return all modified or newly added XRef records awaiting persistence."""
        return self._records_for_keys(self._dirty_keys)

    def dirty_entities(self) -> list[TXRef]:
        """Return all modified or newly added XRef records (gda.entity parity)."""
        return self.dirty_records()

    def mark_clean(self) -> None:
        """Clear all dirty-tracking flags after synchronization."""
        self._dirty_keys.clear()

    def __len__(self) -> int:
        """Return the count of XRef records in the collection."""
        return len(self._registry)

    def __iter__(self) -> Iterator[TXRef]:
        """Iterate over all XRef records in the collection."""
        yield from self._registry.values()

    def iter_all(self) -> Iterator[TXRef]:
        """Iterate over all XRef records in the collection."""
        yield from self._registry.values()

    def __contains__(self, key: object) -> bool:
        """Return True if an XRef record with the given xref_key exists."""
        if not isinstance(key, str):
            return False
        return key in self._registry

    def __getitem__(self, key: str) -> TXRef:
        """Retrieve an XRef record by xref_key, or raise RecordNotFoundError."""
        rec = self._registry.get(key)
        if rec is None:
            raise RecordNotFoundError(self.table_name, key)
        return rec

    def get(self, key: str, default: TXRef | None = None) -> TXRef | None:
        """Retrieve an XRef record by xref_key, or return default."""
        return self._registry.get(key, default)

    def add(self, record: TXRef, *, mark_dirty: bool = True) -> TXRef:
        """Register a new XRef record into the collection."""
        key = str(record.xref_key)
        if key in self._registry:
            raise DuplicateRecordError(self.table_name, key)
        self._registry[key] = record
        self._index_domain_fields(record)
        if mark_dirty:
            self._dirty_keys.add(key)
        return record

    def update(self, record: TXRef) -> TXRef:
        """Replace an existing XRef record and re-index secondary buckets."""
        key = str(record.xref_key)
        existing = self._registry.get(key)
        if existing is None:
            raise RecordNotFoundError(self.table_name, key)
        self._unindex_domain_fields(existing)
        self._registry[key] = record
        self._index_domain_fields(record)
        self._dirty_keys.add(key)
        return record

    def remove(self, key: str) -> bool:
        """Remove an XRef record from in-memory state by xref_key."""
        existing = self._registry.pop(key, None)
        if existing is None:
            return False
        self._unindex_domain_fields(existing)
        self._dirty_keys.discard(key)
        return True

    def clear(self) -> None:
        """Remove all XRef records and reset secondary indexes."""
        for existing in list(self._registry.values()):
            self._unindex_domain_fields(existing)
        self._registry.clear()
        self._dirty_keys.clear()

    def load_from_db(
        self,
        session_manager: DatabaseSessionManager | None = None,
    ) -> int:
        """Load all XRef records from the SQLite table into this collection."""
        repo = (
            self._create_default_repository(session_manager=session_manager)
            if session_manager is not None
            else self._repo
        )
        self.clear()
        records = repo.list_all()
        for rec in records:
            self.add(rec, mark_dirty=False)
        self.mark_clean()
        return len(records)

    def refresh(
        self,
        session_manager: DatabaseSessionManager | None = None,
    ) -> int:
        """Clear in-memory state and reload all XRef records from SQLite."""
        return self.load_from_db(session_manager=session_manager)

    def save_to_db(
        self,
        session_manager: DatabaseSessionManager | None = None,
        *,
        dirty_only: bool = False,
    ) -> int:
        """Persist XRef records to the SQLite table and mark clean."""
        repo = (
            self._create_default_repository(session_manager=session_manager)
            if session_manager is not None
            else self._repo
        )
        targets = self.dirty_records() if dirty_only else list(self._registry.values())
        written = repo.upsert_many(targets)
        self.mark_clean()
        return written

    @classmethod
    def from_database(
        cls,
        session_manager: DatabaseSessionManager | None = None,
    ) -> Self:
        """Create and populate an XRef collection directly from SQLite."""
        instance = cls()
        if session_manager is not None:
            instance._repo = instance._create_default_repository(session_manager=session_manager)
        instance.load_from_db(session_manager=session_manager)
        return instance

    def export_file(
        self,
        path: Path | str,
        *,
        create_backup: bool = False,
        backup_dir: Path | str | None = None,
    ) -> int:
        """Export XRef collection records to a formatted JSON file via GDAJsonIO."""
        records = self._records_for_keys(self._registry.keys())
        return write_collection_export(
            path,
            self.table_name,
            records,
            create_backup=create_backup,
            backup_dir=backup_dir,
        )

    def import_file(self, path: Path | str, *, mark_dirty: bool = True) -> int:
        """Import XRef records from a formatted JSON file into the collection."""
        items = read_collection_import(path, label="XRef")
        for item_dict in items:
            rec = self._deserialize_record(item_dict)
            key = str(rec.xref_key)
            if key in self._registry:
                self.update(rec)
                if not mark_dirty:
                    self._dirty_keys.discard(key)
            else:
                self.add(rec, mark_dirty=mark_dirty)
        return len(items)
