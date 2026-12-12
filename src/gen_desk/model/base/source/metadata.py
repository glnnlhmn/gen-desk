"""Path: src/gen_desk/model/base/source/metadata.py

Cataloging metadata header envelope for documentary source records.

Operational Role:
    Defines RecordMetadata capturing SourceID, archival URN, category,
    record type, and optional holding RepositoryID with strict validation
    and deterministic dict/JSON serialization.
"""

from __future__ import annotations

import json
from typing import Any

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.errors import ModelFormatError
from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.model.atom.id import RepositoryID, SourceID
from gen_desk.model.base._coerce import parse_json_payload

__version__ = "1.0.1+build.1"

__all__ = ["RecordMetadata"]


@dataclass(repr=False, config=ConfigDict(frozen=True, extra="forbid", strict=True))
class RecordMetadata(IntrospectableMixin):
    """Cataloging header envelope for documentary source records."""

    source_id: SourceID = Field(..., description="Canonical UUIDv4 SourceID.")
    source_urn: str = Field(..., description="Archival URN string.")
    record_category: str = Field(..., description="Top-level archival category token.")
    record_type: str = Field(..., description="Specific documentary record type token.")
    repository_id: RepositoryID | None = Field(
        default=None,
        description="Optional holding RepositoryID (REP-######).",
    )

    def __post_init__(self) -> None:
        """Enforce non-empty string tokens across URN, category, and type."""
        for label, val in (
            ("source_urn", self.source_urn),
            ("record_category", self.record_category),
            ("record_type", self.record_type),
        ):
            if not val or not val.strip():
                raise ModelFormatError(f"RecordMetadata '{label}' cannot be empty or whitespace.")

    @classmethod
    def create(
        cls,
        source_id: SourceID | str,
        source_urn: str,
        record_category: str,
        record_type: str,
        *,
        repository_id: RepositoryID | str | None = None,
    ) -> RecordMetadata:
        """Factory constructor normalizing tokens and wrapping IDs."""
        resolved_sid = (
            source_id if isinstance(source_id, SourceID) else SourceID(str(source_id).strip())
        )
        resolved_repo = (
            repository_id
            if isinstance(repository_id, RepositoryID) or repository_id is None
            else RepositoryID(str(repository_id).strip())
        )
        return cls(
            source_id=resolved_sid,
            source_urn=source_urn.strip(),
            record_category=record_category.strip(),
            record_type=record_type.strip(),
            repository_id=resolved_repo,
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize RecordMetadata to a dictionary."""
        data: dict[str, Any] = {
            "source_id": self.source_id.value,
            "source_urn": self.source_urn,
            "record_category": self.record_category,
            "record_type": self.record_type,
        }
        if self.repository_id is not None:
            data["repository_id"] = self.repository_id.value
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> RecordMetadata:
        """Rehydrate RecordMetadata from a dictionary."""
        if not isinstance(data, dict):
            raise ModelFormatError("RecordMetadata payload must be a dictionary.")

        required = {"source_id", "source_urn", "record_category", "record_type"}
        if not required.issubset(data.keys()):
            raise ModelFormatError(
                "RecordMetadata payload requires source_id, source_urn, record_category, and record_type."
            )

        return cls.create(
            source_id=data["source_id"],
            source_urn=data["source_urn"],
            record_category=data["record_category"],
            record_type=data["record_type"],
            repository_id=data.get("repository_id"),
        )

    def to_json(self) -> str:
        """Serialize RecordMetadata to a deterministic JSON string."""
        return json.dumps(self.to_dict(), sort_keys=True, ensure_ascii=False)

    @classmethod
    def from_json(cls, json_str: str) -> RecordMetadata:
        """Deserialize RecordMetadata from a JSON string."""
        return cls.from_dict(parse_json_payload(json_str, "RecordMetadata"))

    def __str__(self) -> str:
        return f"RecordMetadata [{self.record_category}/{self.record_type}] {self.source_urn}"

    def __repr__(self) -> str:
        return (
            f"RecordMetadata(source_id={self.source_id!r}, source_urn={self.source_urn!r}, "
            f"record_category={self.record_category!r}, record_type={self.record_type!r})"
        )
