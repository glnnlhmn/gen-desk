"""Path: src/gen_desk/model/base/media.py

Digital media asset metadata representation using Pydantic dataclasses.

Operational Role:
    Defines the digital media asset record ('Media') for digitized scans,
    microfilm frames, photographs, and audio recordings. Composes MediaID,
    filename, MIME type, physical orientation (DocumentSide), optional
    description, and AuditStamp using shared coercion and serialization helpers.
"""

from __future__ import annotations

import json
from dataclasses import replace
from typing import Any

from pydantic import ConfigDict
from pydantic.dataclasses import dataclass

from gen_desk.core.enums.archival import DocumentSide
from gen_desk.core.errors import ModelFormatError
from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.core.logging import GDALogger
from gen_desk.model.atom.id import MediaID
from gen_desk.model.base._coerce import coerce_model_enum, coerce_optional_str, parse_json_payload
from gen_desk.model.base.audit import AuditStamp

__version__ = "1.0.1+build.1"

__all__ = ["DocumentSide", "Media"]

_logger = GDALogger(__name__)


@dataclass(repr=False, config=ConfigDict(frozen=True, extra="forbid", strict=True))
class Media(IntrospectableMixin):
    """Digital media file attachment metadata envelope with direct audit composition."""

    media_id: MediaID
    file_name: str
    mime_type: str
    audit: AuditStamp
    side: DocumentSide = DocumentSide.FRONT
    description: str | None = None

    def __post_init__(self) -> None:
        """Enforce non-empty file_name, slash-delimited mime_type, and non-blank description."""
        if not self.file_name.strip():
            _logger.debug("Media file_name validation failed")
            raise ModelFormatError(
                "Media file_name cannot be empty.", details={"field": "file_name"}
            )

        if not self.mime_type.strip() or "/" not in self.mime_type:
            _logger.debug(
                "Media mime_type validation failed", details={"mime_type": self.mime_type}
            )
            raise ModelFormatError(
                f"Invalid Media mime_type: '{self.mime_type}'. Must contain '/'.",
                details={"field": "mime_type", "value": self.mime_type},
            )

        if self.description is not None and not self.description.strip():
            raise ModelFormatError(
                "Media description cannot be blank if provided.",
                details={"field": "description"},
            )

    @classmethod
    def create(
        cls,
        media_id: MediaID | str,
        file_name: str,
        mime_type: str,
        audit: AuditStamp | None = None,
        side: DocumentSide | str = DocumentSide.FRONT,
        description: str | None = None,
    ) -> Media:
        """Factory constructor instantiating a validated Media asset."""
        resolved_id = media_id if isinstance(media_id, MediaID) else MediaID(media_id)
        resolved_side = coerce_model_enum(DocumentSide, side, field_name="side")
        resolved_audit = audit if audit is not None else AuditStamp.now()

        return cls(
            media_id=resolved_id,
            file_name=file_name.strip() if isinstance(file_name, str) else file_name,
            mime_type=mime_type.strip().lower() if isinstance(mime_type, str) else mime_type,
            audit=resolved_audit,
            side=resolved_side,
            description=coerce_optional_str(description),
        )

    def update_description(self, description: str | None, audit: AuditStamp | None = None) -> Media:
        """Return a new immutable copy with updated description and refreshed audit."""
        clean = coerce_optional_str(description)
        if clean == self.description:
            return self
        next_audit = audit if audit is not None else self.audit.touch()
        return replace(self, description=clean, audit=next_audit)

    def update_side(self, side: DocumentSide | str, audit: AuditStamp | None = None) -> Media:
        """Return a new immutable copy with updated document side and refreshed audit."""
        resolved_side = coerce_model_enum(DocumentSide, side, field_name="side")
        if resolved_side == self.side:
            return self
        next_audit = audit if audit is not None else self.audit.touch()
        return replace(self, side=resolved_side, audit=next_audit)

    def to_dict(self) -> dict[str, Any]:
        """Serialize Media instance to a dictionary."""
        data: dict[str, Any] = {
            "media_id": str(self.media_id),
            "file_name": self.file_name,
            "mime_type": self.mime_type,
            "side": self.side.value,
            "audit": self.audit.to_dict(),
        }
        if self.description is not None:
            data["description"] = self.description
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Media:
        """Deserialize a dictionary payload into an immutable Media instance."""
        if not isinstance(data, dict):
            raise ModelFormatError("Media payload must be a dictionary.")

        required_keys = {"media_id", "file_name", "mime_type", "audit"}
        missing_keys = required_keys - set(data.keys())
        if missing_keys:
            raise ModelFormatError(
                f"Missing required fields for Media: {sorted(missing_keys)}",
                details={"missing": sorted(missing_keys)},
            )

        audit_stamp = AuditStamp.from_dict(data["audit"])
        return cls.create(
            media_id=data["media_id"],
            file_name=data["file_name"],
            mime_type=data["mime_type"],
            audit=audit_stamp,
            side=data.get("side", DocumentSide.FRONT),
            description=data.get("description"),
        )

    def to_json(self) -> str:
        """Serialize Media instance to a deterministic JSON string."""
        return json.dumps(self.to_dict(), sort_keys=True, ensure_ascii=False)

    @classmethod
    def from_json(cls, payload: str) -> Media:
        """Deserialize a JSON string directly into a Media instance."""
        return cls.from_dict(parse_json_payload(payload, "Media"))

    def __str__(self) -> str:
        return f"{self.file_name} [{self.side.value}]"

    def __repr__(self) -> str:
        return (
            f"{self.__class__.__name__}(media_id={self.media_id!r}, "
            f"file_name='{self.file_name}', mime_type='{self.mime_type}', "
            f"side={self.side}, description={self.description!r}, audit={self.audit!r})"
        )
