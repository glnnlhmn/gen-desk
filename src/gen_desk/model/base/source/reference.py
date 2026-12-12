"""Path: src/gen_desk/model/base/source/reference.py

Evidentiary source reference citation value object.

Operational Role:
    Defines SourceReference for linking genealogical assertions to backing
    documentary sources with optional page/side locators, GEDCOM Quay
    certainty scores, and normalized confidence scores.
"""

from __future__ import annotations

import json
from dataclasses import replace
from typing import Any

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.errors import ModelFormatError
from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.model.atom.id import SourceID
from gen_desk.model.atom.scalar import ConfidenceScore, QuayScore
from gen_desk.model.base._coerce import coerce_optional_str, parse_json_payload

__version__ = "1.0.1+build.1"

__all__ = ["SourceReference"]


@dataclass(repr=False, config=ConfigDict(frozen=True, extra="forbid", strict=True))
class SourceReference(IntrospectableMixin):
    """Evidentiary citation reference linking assertions to documentary sources."""

    citation_text: str = Field(..., description="Formatted bibliographic or archival citation.")
    source_id: SourceID | None = Field(
        default=None,
        description="Optional UUIDv4 identifier of the backing SourceRecord.",
    )
    page_or_side: str | None = Field(
        default=None,
        description="Optional page, folio, sheet, or image side locator.",
    )
    quay: QuayScore | None = Field(
        default=None,
        description="Optional GEDCOM Quay evidentiary certainty score (0-3).",
    )
    confidence: ConfidenceScore | None = Field(
        default=None,
        description="Optional normalized confidence score (0.0-1.0).",
    )

    def __post_init__(self) -> None:
        """Enforce non-empty citation_text and non-blank page_or_side."""
        if not self.citation_text or not self.citation_text.strip():
            raise ModelFormatError("SourceReference citation_text cannot be empty or whitespace.")
        if self.page_or_side is not None and not self.page_or_side.strip():
            raise ModelFormatError("SourceReference page_or_side cannot be blank if provided.")

    @classmethod
    def create(
        cls,
        citation_text: str,
        *,
        source_id: SourceID | str | None = None,
        page_or_side: str | None = None,
        quay: QuayScore | int | None = None,
        confidence: ConfidenceScore | float | None = None,
    ) -> SourceReference:
        """Factory constructor normalizing strings and wrapping optional atoms."""
        clean_cite = coerce_optional_str(citation_text)
        if clean_cite is None:
            raise ModelFormatError("SourceReference citation_text cannot be empty or whitespace.")

        base = cls(citation_text=clean_cite)
        return (
            base.update_source_id(source_id)
            .update_page_or_side(page_or_side)
            .update_quay(quay)
            .update_confidence(confidence)
        )

    def update_citation(self, citation_text: str) -> SourceReference:
        """Return a copy with updated citation_text."""
        clean = coerce_optional_str(citation_text)
        if clean is None:
            raise ModelFormatError("SourceReference citation_text cannot be empty or whitespace.")
        if clean == self.citation_text:
            return self
        return replace(self, citation_text=clean)

    def update_source_id(self, source_id: SourceID | str | None) -> SourceReference:
        """Return a copy with updated or cleared source_id."""
        resolved = (
            source_id
            if isinstance(source_id, SourceID) or source_id is None
            else SourceID(str(source_id).strip())
        )
        if resolved == self.source_id:
            return self
        return replace(self, source_id=resolved)

    def update_page_or_side(self, page_or_side: str | None) -> SourceReference:
        """Return a copy with updated or cleared page_or_side."""
        clean = coerce_optional_str(page_or_side)
        if clean == self.page_or_side:
            return self
        return replace(self, page_or_side=clean)

    def update_quay(self, quay: QuayScore | int | None) -> SourceReference:
        """Return a copy with updated or cleared QuayScore."""
        resolved = quay if isinstance(quay, QuayScore) or quay is None else QuayScore(int(quay))
        if resolved == self.quay:
            return self
        return replace(self, quay=resolved)

    def update_confidence(self, confidence: ConfidenceScore | float | None) -> SourceReference:
        """Return a copy with updated or cleared ConfidenceScore."""
        resolved = (
            confidence
            if isinstance(confidence, ConfidenceScore) or confidence is None
            else ConfidenceScore(float(confidence))
        )
        if resolved == self.confidence:
            return self
        return replace(self, confidence=resolved)

    def to_dict(self) -> dict[str, Any]:
        """Serialize SourceReference to a dictionary, omitting None fields."""
        data: dict[str, Any] = {"citation_text": self.citation_text}
        if self.source_id is not None:
            data["source_id"] = self.source_id.value
        if self.page_or_side is not None:
            data["page_or_side"] = self.page_or_side
        if self.quay is not None:
            data["quay"] = self.quay.value
        if self.confidence is not None:
            data["confidence"] = self.confidence.value
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SourceReference:
        """Rehydrate SourceReference from a dictionary."""
        if not isinstance(data, dict):
            raise ModelFormatError("SourceReference payload must be a dictionary.")
        if "citation_text" not in data:
            raise ModelFormatError("Missing required field 'citation_text' in SourceReference.")

        return cls.create(
            citation_text=data["citation_text"],
            source_id=data.get("source_id"),
            page_or_side=data.get("page_or_side"),
            quay=data.get("quay"),
            confidence=data.get("confidence"),
        )

    def to_json(self) -> str:
        """Serialize SourceReference to a deterministic JSON string."""
        return json.dumps(self.to_dict(), sort_keys=True, ensure_ascii=False)

    @classmethod
    def from_json(cls, json_str: str) -> SourceReference:
        """Deserialize SourceReference from a JSON string."""
        return cls.from_dict(parse_json_payload(json_str, "SourceReference"))

    def __str__(self) -> str:
        if self.page_or_side:
            return f"{self.citation_text} (p. {self.page_or_side})"
        return self.citation_text

    def __repr__(self) -> str:
        return (
            f"SourceReference(citation_text={self.citation_text!r}, "
            f"source_id={self.source_id!r}, page_or_side={self.page_or_side!r})"
        )
