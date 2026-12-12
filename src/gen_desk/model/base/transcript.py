"""Path: src/gen_desk/model/base/transcript.py

Archival text transcription and abstract composite value object.

Operational Role:
    Defines the immutable Transcript dataclass capturing verbatim documentary
    transcriptions, optional research abstracts, searchable keywords, text
    completeness quality, and handwriting/print legibility assessments.
"""

from __future__ import annotations

import json
from dataclasses import replace
from typing import Any

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.dates import utc_now_iso
from gen_desk.core.enums.archival import Legibility, TextQuality
from gen_desk.core.errors import ModelFormatError
from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import TranscriptID
from gen_desk.model.base._coerce import coerce_model_enum, coerce_optional_str, parse_json_payload
from gen_desk.model.base.audit import AuditStamp
from gen_desk.util.text import clean_unique_strings

__version__ = "1.0.1+build.1"

__all__ = [
    "Legibility",
    "TextQuality",
    "Transcript",
]


@dataclass(repr=False, config=ConfigDict(frozen=True, extra="forbid", strict=True))
class Transcript(IntrospectableMixin):
    """Immutable archival transcription and abstract value object."""

    transcript_id: TranscriptID = Field(..., description="Canonical UUIDv4 TranscriptID.")
    verbatim_text: str = Field(..., description="Exact verbatim transcription text.")
    audit: AuditStamp = Field(..., description="Creation and modification timestamps.")
    abstract: str | None = Field(default=None, description="Optional concise research abstract.")
    keywords: list[str] = Field(
        default_factory=list,
        description="Searchable subject or surname keywords.",
    )
    text_quality: TextQuality = Field(
        default=TextQuality.VERBATIM,
        description="Completeness tier of the transcription.",
    )
    legibility: Legibility = Field(
        default=Legibility.CLEAR,
        description="Physical legibility of the underlying source script.",
    )

    def __post_init__(self) -> None:
        """Enforce non-empty verbatim_text, non-blank abstract, and unique keywords."""
        if not self.verbatim_text or not self.verbatim_text.strip():
            raise ModelFormatError("Transcript verbatim_text cannot be empty or whitespace.")
        if self.abstract is not None and not self.abstract.strip():
            raise ModelFormatError("Transcript abstract cannot be blank if provided.")

        seen_kw: set[str] = set()
        for kw in self.keywords:
            if not kw or not kw.strip():
                raise ModelFormatError("Transcript keywords cannot contain empty strings.")
            if kw in seen_kw:
                raise ModelFormatError(f"Duplicate keyword entries detected: '{kw}'.")
            seen_kw.add(kw)

    @property
    def word_count(self) -> int:
        """Return total whitespace-delimited word count of verbatim_text."""
        return len(self.verbatim_text.split())

    @classmethod
    def create(
        cls,
        transcript_id: TranscriptID | str,
        verbatim_text: str,
        *,
        audit: AuditStamp | None = None,
        abstract: str | None = None,
        keywords: list[str] | None = None,
        text_quality: TextQuality | str = TextQuality.VERBATIM,
        legibility: Legibility | str = Legibility.CLEAR,
    ) -> Transcript:
        """Factory constructor normalizing strings, deduplicating keywords, and coercing enums."""
        resolved_id = (
            transcript_id
            if isinstance(transcript_id, TranscriptID)
            else TranscriptID(str(transcript_id).strip())
        )
        clean_text = verbatim_text.strip() if isinstance(verbatim_text, str) else ""
        resolved_audit = audit if audit is not None else AuditStamp.now()

        return cls(
            transcript_id=resolved_id,
            verbatim_text=clean_text,
            audit=resolved_audit,
            abstract=coerce_optional_str(abstract),
            keywords=clean_unique_strings(keywords),
            text_quality=coerce_model_enum(TextQuality, text_quality, field_name="text_quality"),
            legibility=coerce_model_enum(Legibility, legibility, field_name="legibility"),
        )

    def update_text(self, verbatim_text: str) -> Transcript:
        """Return a copy with updated verbatim_text and touched audit."""
        return replace(
            self,
            verbatim_text=verbatim_text.strip(),
            audit=self.audit.touch(IsoTimestamp(utc_now_iso())),
        )

    def update_abstract(self, abstract: str | None) -> Transcript:
        """Return a copy with updated or cleared abstract and touched audit."""
        clean = coerce_optional_str(abstract)
        if clean == self.abstract:
            return self
        return replace(
            self,
            abstract=clean,
            audit=self.audit.touch(IsoTimestamp(utc_now_iso())),
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize Transcript to a dictionary."""
        data: dict[str, Any] = {
            "transcript_id": self.transcript_id.value,
            "verbatim_text": self.verbatim_text,
            "keywords": list(self.keywords),
            "text_quality": self.text_quality.value,
            "legibility": self.legibility.value,
            "audit": self.audit.to_dict(),
        }
        if self.abstract is not None:
            data["abstract"] = self.abstract
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Transcript:
        """Rehydrate Transcript from a dictionary."""
        if not isinstance(data, dict):
            raise ModelFormatError("Transcript payload must be a dictionary.")

        required = {"transcript_id", "verbatim_text", "audit"}
        missing = required - set(data.keys())
        if missing:
            raise ModelFormatError(f"Missing required fields for Transcript: {sorted(missing)}")

        resolved_audit = AuditStamp.from_dict(data["audit"])
        return cls.create(
            transcript_id=data["transcript_id"],
            verbatim_text=data["verbatim_text"],
            audit=resolved_audit,
            abstract=data.get("abstract"),
            keywords=data.get("keywords"),
            text_quality=data.get("text_quality", TextQuality.VERBATIM),
            legibility=data.get("legibility", Legibility.CLEAR),
        )

    def to_json(self) -> str:
        """Serialize Transcript to a deterministic JSON string."""
        return json.dumps(self.to_dict(), sort_keys=True, ensure_ascii=False)

    @classmethod
    def from_json(cls, json_str: str) -> Transcript:
        """Deserialize Transcript from a JSON string."""
        return cls.from_dict(parse_json_payload(json_str, "Transcript"))

    def __str__(self) -> str:
        if len(self.verbatim_text) > 60:
            return f"{self.verbatim_text[:57]}..."
        return self.verbatim_text

    def __repr__(self) -> str:
        return (
            f"Transcript(transcript_id={self.transcript_id!r}, "
            f"text_quality={self.text_quality!r}, legibility={self.legibility!r}, "
            f"word_count={self.word_count})"
        )
