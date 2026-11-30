"""Path: src/gda/model/entity/fact.py

Genealogical fact and life event entity model representing historical assertions.

Operational Role:
    Defines the Fact domain entity representing evidentiary assertions anchoring
    personas and families to temporal events, micro/macro geographic sites,
    documentary citations, and secondary participants. Inherits BaseEntity[FactID]
    lifecycle management, dirty tracking, guarded evolve(), audit stamping,
    soft-deprecation tombstones, and embedded Note collections, while temporarily
    mixing in FactLegacyMutatorsMixin for backward-compatible scalar update_*
    methods through Batch 5.

Classes:
    Fact: Evidentiary event assertion entity model.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Sequence
from typing import Any, ClassVar, Self

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gda.core.dates import parse_iso_date_parts
from gda.core.enums import coerce_enum
from gda.core.enums.core import AssociatedRole, FactType
from gda.core.errors import ModelFormatError
from gda.core.types import ENTITY_ID_REGEXES, ENTITY_URN_REGEXES
from gda.model.atom.id import FactID, FamilyID, IndividualID, LocationID, SiteID
from gda.model.base._coerce import coerce_id, coerce_optional_id
from gda.model.base.audit import AuditStamp
from gda.model.base.date import EventDate, TimePeriod
from gda.model.base.entity import (
    BaseEntity,
    deserialize_entity_envelope,
    parse_json_object,
    validate_entity_identity_and_urn,
)
from gda.model.base.note import Note
from gda.model.base.source import SourceReference
from gda.model.base.tombstone import Tombstone
from gda.model.entity._compat.fact import FactLegacyMutatorsMixin
from gda.model.entity.fact_participant import (
    FactParticipant,
    _normalize_role,
    _opt_clean_str,
)

__version__ = "1.0.0+build.11"

__all__ = ["Fact", "FactParticipant"]

_FACT_ID_PATTERN: re.Pattern[str] = ENTITY_ID_REGEXES["FID"]
_FACT_URN_PATTERN: re.Pattern[str] = ENTITY_URN_REGEXES["FID"]


# ==============================================================================
# 1. NORMALIZATION & COERCION HELPERS
# ==============================================================================


def _normalize_fact_type(fact_type: FactType | str) -> FactType:
    """Resolve enum member or raw string token to canonical FactType."""
    try:
        return coerce_enum(FactType, fact_type, field_name="fact_type")
    except ModelFormatError as exc:
        raise ModelFormatError(f"Cannot normalize '{fact_type}' to a valid FactType.") from exc


def _resolve_fact_date(
    date: EventDate | TimePeriod | str | dict[str, Any] | None,
) -> EventDate | TimePeriod | None:
    """Resolve raw date payload into canonical EventDate or TimePeriod."""
    if date is None or isinstance(date, (EventDate, TimePeriod)):
        return date
    if isinstance(date, str):
        return EventDate.create(date)
    if isinstance(date, dict):
        if "start_date" in date or "end_date" in date:
            return TimePeriod.from_dict(date)
        return EventDate.from_dict(date)
    raise TypeError(f"Unsupported date payload type: {type(date).__name__}.")


def _resolve_primary_subject(
    primary_subject_id: IndividualID | FamilyID | str,
) -> IndividualID | FamilyID:
    """Resolve IndividualID, FamilyID, or prefixed string token."""
    if isinstance(primary_subject_id, (IndividualID, FamilyID)):
        return primary_subject_id
    subj_str = str(primary_subject_id).strip()
    return FamilyID(subj_str) if subj_str.startswith("FAM-") else IndividualID(subj_str)


def _resolve_participants_payload(
    participants: Sequence[FactParticipant | dict[str, Any]] | None,
) -> list[FactParticipant]:
    """Resolve sequence of FactParticipant instances or dict payloads."""
    if participants is None:
        return []
    resolved: list[FactParticipant] = []
    for p in participants:
        if isinstance(p, FactParticipant):
            resolved.append(p)
        elif isinstance(p, dict):
            resolved.append(FactParticipant.from_dict(p))
        else:
            raise TypeError(f"Cannot resolve participant from payload: {p!r}")
    return resolved


def _resolve_citations_payload(
    citations: Sequence[SourceReference | dict[str, Any]] | None,
) -> list[SourceReference]:
    """Resolve sequence of SourceReference instances or dict payloads."""
    if citations is None:
        return []
    resolved: list[SourceReference] = []
    for c in citations:
        if isinstance(c, SourceReference):
            resolved.append(c)
        elif isinstance(c, dict):
            resolved.append(SourceReference.from_dict(c))
        else:
            raise TypeError(f"Cannot resolve citation from payload: {c!r}")
    return resolved


def _parse_dict_participants(raw_list: Sequence[Any]) -> list[FactParticipant]:
    """Hydrate participant list from serialized dictionary or string entries."""
    return [
        FactParticipant.from_dict(p) if isinstance(p, dict) else FactParticipant.create(str(p))
        for p in raw_list
    ]


def _parse_dict_citations(raw_list: Sequence[Any]) -> list[SourceReference]:
    """Hydrate citation list from serialized dictionary or string entries."""
    return [
        SourceReference.from_dict(c) if isinstance(c, dict) else SourceReference.create(str(c))
        for c in raw_list
    ]


# ==============================================================================
# 2. FACT ENTITY INVARIANT VALIDATORS
# ==============================================================================


def _validate_fact_title(fact: Fact) -> None:
    """Validate and normalize non-empty Fact title text."""
    clean_title = fact.title.strip() if fact.title else ""
    if not clean_title:
        raise ModelFormatError("Fact 'title' cannot be empty or whitespace.")
    if clean_title != fact.title:
        object.__setattr__(fact, "title", clean_title)


def _validate_fact_relationships(fact: Fact) -> None:
    """Validate primary subject type and secondary participant uniqueness."""
    if not isinstance(fact.primary_subject_id, (IndividualID, FamilyID)):
        raise TypeError(
            f"Fact 'primary_subject_id' must be IndividualID or FamilyID, "
            f"got {type(fact.primary_subject_id).__name__}."
        )

    participant_ids = [p.individual_id for p in fact.participants]
    if len(participant_ids) != len(set(participant_ids)):
        raise ModelFormatError("Duplicate individual entries found in participants.")

    if (
        isinstance(fact.primary_subject_id, IndividualID)
        and fact.primary_subject_id in participant_ids
    ):
        raise ModelFormatError("Primary subject cannot also be listed as a secondary participant.")


_FACT_EVOLVE_COERCERS: dict[str, Callable[[Any], Any]] = {
    "title": lambda v: _opt_clean_str(v) or "",
    "fact_type": _normalize_fact_type,
    "date": _resolve_fact_date,
    "location_id": lambda v: coerce_optional_id(v, LocationID),
    "site_id": lambda v: coerce_optional_id(v, SiteID),
    "value": _opt_clean_str,
    "description": _opt_clean_str,
    "narrative": _opt_clean_str,
    "participants": _resolve_participants_payload,
    "citations": _resolve_citations_payload,
}


# ==============================================================================
# 3. FACT DOMAIN ENTITY
# ==============================================================================


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class Fact(BaseEntity[FactID], FactLegacyMutatorsMixin):
    """Evidentiary event assertion anchoring entities to time, place, and citations."""

    canonical_urn: str = Field(
        ...,
        description="Deterministic lookup URN (e.g., 'urn:gda:fact:smith_birth_1842').",
    )
    fact_type: FactType = Field(
        ...,
        description="Standard event classification (BIRTH, DEATH, CENSUS, RESIDENCE, etc.).",
    )
    title: str = Field(
        ...,
        description="Concise summary or headline for timeline displays.",
    )
    primary_subject_id: IndividualID | FamilyID = Field(
        ...,
        description="Primary entity (IndividualID or FamilyID) about whom the fact is asserted.",
    )
    date: EventDate | TimePeriod | None = Field(
        default=None,
        description="Point-in-time EventDate or bounded TimePeriod duration.",
    )
    location_id: LocationID | None = Field(
        default=None,
        description="Macro-jurisdictional geographic anchor (Town, County, State, Country).",
    )
    site_id: SiteID | None = Field(
        default=None,
        description="Micro-physical place anchor (Cemetery, Church, Homestead, Hospital).",
    )
    value: str | None = Field(
        default=None,
        description="Specific assertion attribute (e.g., 'Blacksmith', 'Pneumonia').",
    )
    description: str | None = Field(
        default=None,
        description="Structured transcription extract or itemized factual details.",
    )
    narrative: str | None = Field(
        default=None,
        description="Free-form biographical or life-story prose narrative.",
    )
    participants: list[FactParticipant] = Field(
        default_factory=list,
        description="Secondary individuals involved in the assertion with contextual roles.",
    )
    citations: list[SourceReference] = Field(
        default_factory=list,
        description="Documentary evidentiary citations linking the fact to supporting sources.",
    )

    _ID_PATTERN: ClassVar[re.Pattern[str]] = _FACT_ID_PATTERN
    _URN_PATTERN: ClassVar[re.Pattern[str]] = _FACT_URN_PATTERN
    _URN_FORMAT_HINT: ClassVar[str] = "urn:gda:fact:<slug>"

    def __post_init__(self) -> None:
        """Enforce domain invariants, participant uniqueness, and relational integrity."""
        super().__post_init__()
        validate_entity_identity_and_urn(
            self,
            expected_id_cls=FactID,
            id_pattern=self._ID_PATTERN,
            urn_pattern=self._URN_PATTERN,
            entity_name="Fact",
            id_format_hint="FID-######",
            urn_format_hint=self._URN_FORMAT_HINT,
        )
        _validate_fact_title(self)
        _validate_fact_relationships(self)

    # ==========================================================================
    # PROPERTIES
    # ==========================================================================

    @property
    def participant_ids(self) -> list[IndividualID]:
        """Convenience accessor returning ordered list of participant IndividualIDs."""
        return [p.individual_id for p in self.participants]

    @property
    def citation_count(self) -> int:
        """Total number of evidentiary source citations attached to this fact."""
        return len(self.citations)

    @property
    def participant_count(self) -> int:
        """Total number of secondary participants recorded."""
        return len(self.participants)

    @property
    def is_family_fact(self) -> bool:
        """Return True if fact subject is a FamilyID."""
        return isinstance(self.primary_subject_id, FamilyID)

    @property
    def is_individual_fact(self) -> bool:
        """Return True if fact subject is an IndividualID."""
        return isinstance(self.primary_subject_id, IndividualID)

    @property
    def year_lower_bound(self) -> int | None:
        """Extract earliest calendar year from date atom or time period bounds."""
        if isinstance(self.date, EventDate):
            return parse_iso_date_parts(self.date.date.value)[0]
        if isinstance(self.date, TimePeriod) and self.date.start_date is not None:
            return parse_iso_date_parts(self.date.start_date.date.value)[0]
        return None

    @property
    def sort_key(self) -> tuple[str, int, str, str]:
        """Deterministic ordering: subject ID, year lower bound, fact type, fact ID."""
        yr = self.year_lower_bound if self.year_lower_bound is not None else 9999
        return (self.primary_subject_id.value, yr, self.fact_type.value, self.id.value)

    # ==========================================================================
    # FACTORY
    # ==========================================================================

    @classmethod
    def create(
        cls,
        fact_id: FactID | str,
        canonical_urn: str,
        fact_type: FactType | str,
        title: str,
        primary_subject_id: IndividualID | FamilyID | str,
        date: EventDate | TimePeriod | str | dict[str, Any] | None = None,
        location_id: LocationID | str | None = None,
        site_id: SiteID | str | None = None,
        value: str | None = None,
        description: str | None = None,
        narrative: str | None = None,
        participants: Sequence[FactParticipant | dict[str, Any]] | None = None,
        citations: Sequence[SourceReference | dict[str, Any]] | None = None,
        audit: AuditStamp | None = None,
        tombstone: Tombstone[FactID] | None = None,
        notes: Sequence[Note] | None = None,
    ) -> Fact:
        """Factory constructor instantiating a validated Fact entity."""
        return cls(
            id=coerce_id(fact_id, FactID),
            canonical_urn=_opt_clean_str(canonical_urn) or "",
            fact_type=_normalize_fact_type(fact_type),
            title=_opt_clean_str(title) or "",
            primary_subject_id=_resolve_primary_subject(primary_subject_id),
            date=_resolve_fact_date(date),
            location_id=coerce_optional_id(location_id, LocationID),
            site_id=coerce_optional_id(site_id, SiteID),
            value=_opt_clean_str(value),
            description=_opt_clean_str(description),
            narrative=_opt_clean_str(narrative),
            participants=_resolve_participants_payload(participants),
            citations=_resolve_citations_payload(citations),
            audit=audit or AuditStamp.now(),
            tombstone=tombstone or Tombstone[FactID](),
            notes=list(notes) if notes is not None else [],
        )

    # ==========================================================================
    # EVOLUTION COERCION & DOMAIN VERBS
    # ==========================================================================

    def _coerce_evolve_changes(self, changes: dict[str, Any]) -> dict[str, Any]:
        """Coerce Fact-specific fields prior to BaseEntity.evolve() replacement."""
        resolved = super()._coerce_evolve_changes(changes)
        for key, val in list(resolved.items()):
            coercer = _FACT_EVOLVE_COERCERS.get(key)
            if coercer is not None:
                resolved[key] = coercer(val)
        return resolved

    def add_participant(
        self,
        individual_id: IndividualID | str,
        role: AssociatedRole | str = AssociatedRole.WITNESS,
        notes: str | None = None,
    ) -> Self:
        """Return a new immutable copy appending a secondary participant."""
        new_part = FactParticipant.create(individual_id, role, notes)

        for p in self.participants:
            if p.individual_id == new_part.individual_id:
                if p.role == new_part.role and p.notes == new_part.notes:
                    return self
                raise ModelFormatError(
                    f"Participant '{new_part.individual_id.value}' is already recorded. "
                    "Use update_participant_role instead."
                )

        return self.evolve(participants=[*self.participants, new_part])

    def remove_participant(self, individual_id: IndividualID | str) -> Self:
        """Return a new immutable copy with targeted secondary participant removed."""
        target_str = str(individual_id)
        filtered = [p for p in self.participants if p.individual_id.value != target_str]
        return self.evolve(participants=filtered)

    def update_participant_role(
        self,
        individual_id: IndividualID | str,
        role: AssociatedRole | str,
        notes: str | None = None,
    ) -> Self:
        """Return a new immutable copy updating the role or notes of an existing participant."""
        target_str = str(individual_id)
        resolved_role = _normalize_role(role)
        found = False
        new_participants: list[FactParticipant] = []

        for p in self.participants:
            if p.individual_id.value == target_str:
                found = True
                new_p = p.update_role(resolved_role)
                if notes is not None:
                    new_p = new_p.update_notes(notes)
                new_participants.append(new_p)
            else:
                new_participants.append(p)

        if not found:
            raise ModelFormatError(f"Participant '{target_str}' not found in fact participants.")

        return self.evolve(participants=new_participants)

    def add_citation(self, citation: SourceReference | dict[str, Any]) -> Self:
        """Return a new immutable copy appending a SourceReference citation."""
        resolved = (
            citation
            if isinstance(citation, SourceReference)
            else SourceReference.from_dict(citation)
        )
        if resolved in self.citations:
            return self
        return self.evolve(citations=[*self.citations, resolved])

    def remove_citation(self, citation_text: str) -> Self:
        """Return a new immutable copy with targeted citation removed by text."""
        clean = citation_text.strip()
        filtered = [c for c in self.citations if c.citation_text != clean]
        return self.evolve(citations=filtered)

    # ==========================================================================
    # SERIALIZATION & DESERIALIZATION
    # ==========================================================================

    def to_dict(self) -> dict[str, Any]:
        """Serialize Fact entity to a dictionary payload."""
        data: dict[str, Any] = {
            "id": self.id.value,
            "canonical_urn": self.canonical_urn,
            "fact_type": self.fact_type.value,
            "title": self.title,
            "primary_subject_id": self.primary_subject_id.value,
            "participants": [p.to_dict() for p in self.participants],
            "citations": [c.to_dict() for c in self.citations],
            "audit": self.audit.to_dict(),
            "tombstone": self.tombstone.to_dict(),
            "notes": [n.to_dict() for n in self.notes],
        }

        if self.date is not None:
            data["date"] = self.date.to_dict()
        if self.location_id is not None:
            data["location_id"] = self.location_id.value
        if self.site_id is not None:
            data["site_id"] = self.site_id.value
        for opt_key in ("value", "description", "narrative"):
            opt_val = getattr(self, opt_key)
            if opt_val is not None:
                data[opt_key] = opt_val

        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Fact:
        """Deserialize a dictionary payload into an immutable Fact entity."""
        if not isinstance(data, dict):
            raise ModelFormatError("Fact payload must be a dictionary.")

        raw_id = data.get("id")
        if not raw_id:
            raise ModelFormatError("Missing required field 'id' for Fact.")

        fact_type = data.get("fact_type")
        title = data.get("title")
        subject = data.get("primary_subject_id")
        if not all((fact_type, title, subject)):
            raise ModelFormatError("Fact requires 'fact_type', 'title', and 'primary_subject_id'.")

        audit_obj, tombstone_obj, notes_list = deserialize_entity_envelope(data, id_cls=FactID)

        return cls.create(
            fact_id=str(raw_id),
            canonical_urn=str(data.get("canonical_urn", "")),
            fact_type=str(fact_type),
            title=str(title),
            primary_subject_id=str(subject),
            date=data.get("date"),
            location_id=data.get("location_id"),
            site_id=data.get("site_id"),
            value=data.get("value"),
            description=data.get("description"),
            narrative=data.get("narrative"),
            participants=_parse_dict_participants(data.get("participants", [])),
            citations=_parse_dict_citations(data.get("citations", [])),
            audit=audit_obj,
            tombstone=tombstone_obj,
            notes=notes_list,
        )

    def to_json(self) -> str:
        """Serialize Fact entity to a JSON formatted string."""
        return json.dumps(self.to_dict(), ensure_ascii=False)

    @classmethod
    def from_json(cls, payload: str) -> Fact:
        """Deserialize a JSON string directly into a Fact instance."""
        return cls.from_dict(parse_json_object(payload, entity_name="Fact"))

    def __str__(self) -> str:
        date_str = f" on {self.date}" if self.date else ""
        return (
            f"Fact [{self.fact_type.value}] '{self.title}' for "
            f"{self.primary_subject_id.value}{date_str} ({self.id.value})"
        )

    def __repr__(self) -> str:
        return (
            f"Fact(id={self.id!r}, fact_type={self.fact_type!r}, "
            f"title={self.title!r}, primary_subject_id={self.primary_subject_id!r})"
        )
