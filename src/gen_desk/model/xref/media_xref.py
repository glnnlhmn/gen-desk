"""Path: src/gen_desk/model/xref/media_xref.py

Cross-reference bridge and index model linking digital media assets to entities and sources.

Operational Role:
    Defines MediaXRef (frozen Pydantic dataclass) as a derived relational index
    row linking a MediaID (UUIDv4) to a polymorphic target identifier (canonical
    SmartIDPrefix AtomID subclass or SourceID UUIDv4), exposing IDType and
    SmartIDPrefix classification properties.
"""

from __future__ import annotations

import json
from functools import total_ordering
from typing import Any

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.enums.core import IDType, SmartIDPrefix
from gen_desk.core.errors import ModelFormatError
from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.model.atom.id import (
    AtomID,
    MediaID,
    SourceID,
)
from gen_desk.model.xref.location_xref import _coerce_atom_subclass, _resolve_target_id

__version__ = "1.0.1+build.1"

__all__ = [
    "MediaTargetID",
    "MediaXRef",
]

type MediaTargetID = AtomID | SourceID


@total_ordering
@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class MediaXRef(IntrospectableMixin):
    """Immutable derived index row linking a MediaID to a canonical AtomID or SourceID."""

    media_id: MediaID = Field(
        ...,
        description="Canonical MediaID (UUIDv4) of the digital media asset.",
    )
    target_id: AtomID | SourceID = Field(
        ...,
        description="Canonical AtomID ('AAA-######') or SourceID (UUIDv4) linked to the media asset.",
    )

    def __post_init__(self) -> None:
        """Enforce canonical SmartIDPrefix membership when target_id is an AtomID."""
        if isinstance(self.target_id, AtomID):
            coerced = _coerce_atom_subclass(self.target_id)
            if coerced is not self.target_id:
                object.__setattr__(self, "target_id", coerced)

    @property
    def is_source_target(self) -> bool:
        """Return True when target_id is a SourceID rather than an AtomID."""
        return isinstance(self.target_id, SourceID)

    @property
    def target_id_type(self) -> IDType:
        """Return IDType.UUID for SourceID targets or IDType.SMART_ID for AtomID targets."""
        return IDType.UUID if isinstance(self.target_id, SourceID) else IDType.SMART_ID

    @property
    def target_prefix(self) -> SmartIDPrefix | None:
        """Return SmartIDPrefix for AtomID targets or None for UUID SourceID targets."""
        if isinstance(self.target_id, SourceID):
            return None
        return SmartIDPrefix(self.target_id.prefix)

    @property
    def xref_key(self) -> str:
        """Return dynamic compound index key '<target_id>::<media_id>'."""
        return f"{self.target_id.value}::{self.media_id.value}"

    @property
    def sort_key(self) -> tuple[str, str]:
        """Return deterministic ordering tuple (target_id, media_id)."""
        return (self.target_id.value, self.media_id.value)

    @classmethod
    def create(
        cls,
        media_id: MediaID | str,
        target_id: MediaTargetID | str,
    ) -> MediaXRef:
        """Factory constructor instantiating a validated MediaXRef."""
        res_media = (
            media_id if isinstance(media_id, MediaID) else MediaID(str(media_id).strip().lower())
        )
        res_target = _resolve_target_id(target_id, owner_name="MediaXRef")
        return cls(media_id=res_media, target_id=res_target)

    def to_dict(self) -> dict[str, Any]:
        """Serialize MediaXRef to a dictionary."""
        return {
            "media_id": self.media_id.value,
            "target_id": self.target_id.value,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> MediaXRef:
        """Deserialize a dictionary payload into a MediaXRef."""
        if not isinstance(data, dict):
            raise ModelFormatError("MediaXRef payload must be a dictionary.")

        mid = data.get("media_id")
        tid = data.get("target_id")

        if not mid or not tid:
            raise ModelFormatError("MediaXRef requires 'media_id' and 'target_id'.")

        return cls.create(media_id=str(mid), target_id=str(tid))

    def to_json(self) -> str:
        """Serialize MediaXRef to a JSON formatted string."""
        return json.dumps(self.to_dict(), ensure_ascii=False)

    @classmethod
    def from_json(cls, payload: str) -> MediaXRef:
        """Deserialize a JSON string directly into a MediaXRef instance."""
        try:
            data = json.loads(payload)
        except Exception as exc:
            raise ModelFormatError(f"Failed to parse MediaXRef JSON string: {exc}") from exc
        return cls.from_dict(data)

    def __lt__(self, other: Any) -> bool:
        """Support deterministic target and media sorting."""
        if isinstance(other, MediaXRef):
            return self.sort_key < other.sort_key
        return NotImplemented

    def __str__(self) -> str:
        label = (
            self.target_prefix.value
            if self.target_prefix is not None
            else self.target_id_type.value
        )
        return f"MediaXRef [{self.xref_key}] ({label})"

    def __repr__(self) -> str:
        return f"MediaXRef(media_id={self.media_id!r}, target_id={self.target_id!r})"
