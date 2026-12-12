"""Path: src/gen_desk/model/source/immigration/naturalization.py

Historical naturalization declarations of intention, petitions, oaths, and certificates.

Operational Role:
    Defines NaturalizationWitness (subscribing witness on a petition or oath) and
    NaturalizationRecord (extending SourceRecord) to capture primary documentary
    evidence from Declarations of Intention ('First Papers'), Petitions for
    Naturalization ('Second/Final Papers'), Certificates of Citizenship, Oaths of
    Allegiance, and Court Naturalization Orders with guarded evolve() coercion.

Classes:
    NaturalizationWitness: Subscribing witness on a naturalization petition or oath.
    NaturalizationRecord: Primary archival record for naturalization instruments.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterable
from typing import Any, ClassVar

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.enums.immigration import NaturalizationStage
from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.errors import ModelFormatError
from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.core.types import URN_REGEXES
from gen_desk.model.atom.id import IndividualID, LocationID, MediaID, RepositoryID, SourceID
from gen_desk.model.atom.urn import ArchivalURN
from gen_desk.model.base._coerce import (
    coerce_model_enum,
    coerce_optional_enum,
    coerce_optional_id,
    parse_json_payload,
)
from gen_desk.model.base.association import AssociatedIndividual
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.base.source import SourceRecord
from gen_desk.model.base.source._helpers import (
    build_source_kwargs,
    coerce_event_date,
    coerce_optional_event_date,
)
from gen_desk.model.base.tombstone import Tombstone

__version__ = "1.0.1+build.1"

__all__ = [
    "NaturalizationRecord",
    "NaturalizationWitness",
]

_NATURALIZATION_CATEGORIES: frozenset[SourceRecordCategory] = frozenset(
    {
        SourceRecordCategory.LEGAL,
        SourceRecordCategory.CITIZENSHIP,
        SourceRecordCategory.IMMIGRATION,
    }
)

_NATURALIZATION_RECORD_TYPES: frozenset[SourceRecordType] = frozenset(
    {
        SourceRecordType.DECLARATION_OF_INTENTION,
        SourceRecordType.PETITION_FOR_NATURALIZATION,
        SourceRecordType.CERTIFICATE_OF_CITIZENSHIP,
        SourceRecordType.OATH_OF_ALLEGIANCE,
        SourceRecordType.ORDER_OF_COURT,
    }
)

_NATURALIZATION_URN_PATTERN: re.Pattern[str] = URN_REGEXES["NATURALIZATION"]


# ==============================================================================
# 1. COERCION & VALIDATION HELPERS
# ==============================================================================


def _resolve_naturalization_urn(raw: ArchivalURN | str) -> ArchivalURN:
    """Coerce a raw URN string into ArchivalURN (URN:NATURALIZATION:...) or SourceURN."""
    if isinstance(raw, ArchivalURN):
        return raw
    token = str(raw).strip()
    if token.startswith("URN:NATURALIZATION:"):
        if not _NATURALIZATION_URN_PATTERN.match(token):
            raise ModelFormatError(
                f"Invalid Naturalization URN syntax: '{token}'. "
                "Must match 'URN:NATURALIZATION:<YEAR>:<JURISDICTION>:<LOCATOR>'."
            )
        return ArchivalURN(token)
    return ArchivalURN.parse(token)


def _coerce_witnesses_tuple(
    witnesses: Iterable[NaturalizationWitness | dict[str, Any]] | None,
) -> tuple[NaturalizationWitness, ...]:
    """Hydrate an optional sequence of NaturalizationWitness objects or dicts into a tuple."""
    if not witnesses:
        return ()
    return tuple(
        w if isinstance(w, NaturalizationWitness) else NaturalizationWitness.from_dict(w)
        for w in witnesses
    )


def _validate_naturalization_fields(record: NaturalizationRecord) -> None:
    """Enforce category, record_type, and required string hygiene."""
    cls_name = record.__class__.__name__
    if record.record_category not in record.ALLOWED_CATEGORIES:
        raise ModelFormatError(
            f"{cls_name} requires record_category in "
            f"{sorted(c.value for c in record.ALLOWED_CATEGORIES)}, "
            f"got '{record.record_category.value}'."
        )
    if record.record_type not in record.ALLOWED_RECORD_TYPES:
        raise ModelFormatError(
            f"{cls_name} requires record_type in "
            f"{sorted(t.value for t in record.ALLOWED_RECORD_TYPES)}, "
            f"got '{record.record_type.value}'."
        )
    for field_name in ("court_name", "docket_locator", "applicant_name_raw"):
        raw_val: str = getattr(record, field_name)
        cleaned = raw_val.strip()
        if not cleaned:
            raise ModelFormatError(f"{cls_name} '{field_name}' cannot be empty or whitespace.")
        if cleaned != raw_val:
            object.__setattr__(record, field_name, cleaned)


def _validate_naturalization_dict_payload(data: dict[str, Any]) -> None:
    """Validate required keys, audit structure, and witnesses container on raw dicts."""
    required = (
        "source_id",
        "source_urn",
        "description",
        "repository_id",
        "audit",
        "court_name",
        "docket_locator",
        "applicant_name_raw",
        "event_date",
    )
    if not all(data.get(key) for key in required):
        raise ModelFormatError(
            "NaturalizationRecord requires source_id, source_urn, description, repository_id, "
            "audit, court_name, docket_locator, applicant_name_raw, and event_date."
        )
    if not isinstance(data.get("audit"), (AuditStamp, dict)):
        raise ModelFormatError("NaturalizationRecord audit must be an AuditStamp or dictionary.")
    if not isinstance(data.get("witnesses", []), (list, tuple)):
        raise ModelFormatError("NaturalizationRecord 'witnesses' must be a list or tuple.")


_NATURALIZATION_EVOLVE_COERCERS: dict[str, Callable[[Any], Any]] = {
    "source_urn": _resolve_naturalization_urn,
    "record_type": lambda v: coerce_model_enum(SourceRecordType, v, field_name="record_type"),
    "event_date": lambda v: coerce_event_date(v, "event_date"),
    "court_location_id": lambda v: coerce_optional_id(v, LocationID),
    "stage": lambda v: coerce_optional_enum(NaturalizationStage, v, field_name="stage"),
    "applicant_id": lambda v: coerce_optional_id(v, IndividualID),
    "current_residence_id": lambda v: coerce_optional_id(v, LocationID),
    "date_of_birth": lambda v: coerce_optional_event_date(v, "date_of_birth"),
    "place_of_birth_id": lambda v: coerce_optional_id(v, LocationID),
    "arrival_date": lambda v: coerce_optional_event_date(v, "arrival_date"),
    "witnesses": _coerce_witnesses_tuple,
}


# ==============================================================================
# 2. NATURALIZATION WITNESS VALUE OBJECT
# ==============================================================================


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class NaturalizationWitness(IntrospectableMixin):
    """Subscribing witness attesting to an applicant's residence and character."""

    name: str = Field(
        ...,
        description="Verbatim full name of the subscribing witness.",
    )
    individual_id: IndividualID | None = Field(
        default=None,
        description="Resolved canonical IndividualID of the witness if linked.",
    )
    occupation: str | None = Field(
        default=None,
        description="Verbatim occupation of the witness stated on the petition.",
    )
    residence: str | None = Field(
        default=None,
        description="Verbatim street or town residence of the witness.",
    )

    def __post_init__(self) -> None:
        """Enforce non-empty witness name hygiene."""
        clean_name = self.name.strip()
        if not clean_name:
            raise ModelFormatError("NaturalizationWitness 'name' cannot be empty or whitespace.")
        if clean_name != self.name:
            object.__setattr__(self, "name", clean_name)

    @classmethod
    def create(
        cls,
        name: str,
        individual_id: IndividualID | str | None = None,
        occupation: str | None = None,
        residence: str | None = None,
    ) -> NaturalizationWitness:
        """Factory constructor instantiating a validated NaturalizationWitness."""
        return cls(
            name=name,
            individual_id=coerce_optional_id(individual_id, IndividualID),
            occupation=occupation,
            residence=residence,
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize NaturalizationWitness to a dictionary."""
        data: dict[str, Any] = {"name": self.name}
        if self.individual_id is not None:
            data["individual_id"] = str(self.individual_id)
        if self.occupation is not None:
            data["occupation"] = self.occupation
        if self.residence is not None:
            data["residence"] = self.residence
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> NaturalizationWitness:
        """Deserialize a dictionary payload into a NaturalizationWitness."""
        if not isinstance(data, dict):
            raise ModelFormatError("NaturalizationWitness payload must be a dictionary.")
        name = data.get("name")
        if name is None:
            raise ModelFormatError("NaturalizationWitness requires 'name'.")
        return cls.create(
            name=str(name),
            individual_id=data.get("individual_id"),
            occupation=data.get("occupation"),
            residence=data.get("residence"),
        )

    def to_json(self) -> str:
        """Serialize NaturalizationWitness to a JSON formatted string."""
        return json.dumps(self.to_dict(), ensure_ascii=False)

    @classmethod
    def from_json(cls, payload: str) -> NaturalizationWitness:
        """Deserialize a JSON string directly into a NaturalizationWitness."""
        return cls.from_dict(parse_json_payload(payload, cls.__name__))

    def __str__(self) -> str:
        return self.name


# ==============================================================================
# 3. NATURALIZATION RECORD DOMAIN MODEL
# ==============================================================================


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class NaturalizationRecord(SourceRecord):
    """Primary archival record documenting a naturalization declaration, petition, or certificate."""

    record_category: SourceRecordCategory = Field(
        default=SourceRecordCategory.LEGAL,
        description="High-level archival domain category (LEGAL, CITIZENSHIP, IMMIGRATION).",
    )
    record_type: SourceRecordType = Field(
        default=SourceRecordType.DECLARATION_OF_INTENTION,
        description="Specific naturalization instrument classification.",
    )
    court_name: str = Field(
        ...,
        description="Verbatim name of the Federal, District, Circuit, or County Court.",
    )
    docket_locator: str = Field(
        ...,
        description="Primary petition number, declaration number, or archival call locator.",
    )
    applicant_name_raw: str = Field(
        ...,
        description="Verbatim name of the declarant, petitioner, or newly naturalized citizen.",
    )
    event_date: EventDate = Field(
        ...,
        description="Date the declaration, petition, oath, or court order was executed.",
    )
    court_location_id: LocationID | None = Field(
        default=None,
        description="Resolved canonical LocationID for the naturalizing court.",
    )
    presiding_judge_or_clerk: str | None = Field(
        default=None,
        description="Name of the presiding judge, clerk, or prothonotary.",
    )
    volume_page: str | None = Field(
        default=None,
        description="Volume, book, and page/folio number in the naturalization docket.",
    )
    certificate_stub_number: str | None = Field(
        default=None,
        description="Certificate of Naturalization or stub number.",
    )
    stage: NaturalizationStage | None = Field(
        default=None,
        description="Procedural stage (FIRST_PAPERS, FINAL_PAPERS, DERIVATIVE, MILITARY, OTHER).",
    )
    applicant_id: IndividualID | None = Field(
        default=None,
        description="Resolved canonical IndividualID of the applicant.",
    )
    current_residence_raw: str | None = Field(
        default=None,
        description="Verbatim street, town, or county residence of the applicant.",
    )
    current_residence_id: LocationID | None = Field(
        default=None,
        description="Resolved canonical LocationID for the applicant's residence.",
    )
    date_of_birth: EventDate | None = Field(
        default=None,
        description="Applicant's date of birth or age-derived birth date stated on the instrument.",
    )
    place_of_birth_raw: str | None = Field(
        default=None,
        description="Verbatim town, province, and country of birth.",
    )
    place_of_birth_id: LocationID | None = Field(
        default=None,
        description="Resolved canonical LocationID for the applicant's birthplace.",
    )
    country_of_prior_allegiance: str | None = Field(
        default=None,
        description="Foreign sovereign or state whose allegiance is renounced.",
    )
    port_of_entry_raw: str | None = Field(
        default=None,
        description="Verbatim port of arrival stated on the declaration or petition.",
    )
    arrival_date: EventDate | None = Field(
        default=None,
        description="Date of arrival in the United States stated on the instrument.",
    )
    vessel_name: str | None = Field(
        default=None,
        description="Vessel or carrier of arrival stated on the declaration or petition.",
    )
    witnesses: tuple[NaturalizationWitness, ...] = Field(
        default=(),
        description="Ordered tuple of subscribing witnesses on the petition or oath.",
    )

    ALLOWED_CATEGORIES: ClassVar[frozenset[SourceRecordCategory]] = _NATURALIZATION_CATEGORIES
    ALLOWED_RECORD_TYPES: ClassVar[frozenset[SourceRecordType]] = _NATURALIZATION_RECORD_TYPES

    def __post_init__(self) -> None:
        """Enforce category, record_type, and required string hygiene."""
        super().__post_init__()
        _validate_naturalization_fields(self)

    @property
    def witness_count(self) -> int:
        """Return count of supporting witnesses on this instrument."""
        return len(self.witnesses)

    def _coerce_evolve_changes(self, changes: dict[str, Any]) -> dict[str, Any]:
        """Coerce NaturalizationRecord-specific fields prior to SourceRecord.evolve()."""
        resolved = super()._coerce_evolve_changes(changes)
        for key, val in list(resolved.items()):
            coercer = _NATURALIZATION_EVOLVE_COERCERS.get(key)
            if coercer is not None:
                resolved[key] = coercer(val)
        return resolved

    @classmethod
    def create(  # type: ignore[override]
        cls,
        source_id: SourceID | str,
        source_urn: ArchivalURN | str,
        description: str,
        repository_id: RepositoryID | str,
        court_name: str,
        docket_locator: str,
        applicant_name_raw: str,
        event_date: EventDate | dict[str, Any] | str,
        record_category: SourceRecordCategory | str = SourceRecordCategory.LEGAL,
        record_type: SourceRecordType | str = SourceRecordType.DECLARATION_OF_INTENTION,
        court_location_id: LocationID | str | None = None,
        presiding_judge_or_clerk: str | None = None,
        volume_page: str | None = None,
        certificate_stub_number: str | None = None,
        stage: NaturalizationStage | str | None = None,
        applicant_id: IndividualID | str | None = None,
        current_residence_raw: str | None = None,
        current_residence_id: LocationID | str | None = None,
        date_of_birth: EventDate | dict[str, Any] | str | None = None,
        place_of_birth_raw: str | None = None,
        place_of_birth_id: LocationID | str | None = None,
        country_of_prior_allegiance: str | None = None,
        port_of_entry_raw: str | None = None,
        arrival_date: EventDate | dict[str, Any] | str | None = None,
        vessel_name: str | None = None,
        witnesses: Iterable[NaturalizationWitness | dict[str, Any]] | None = None,
        audit: AuditStamp | None = None,
        media_ids: Iterable[MediaID | str] | None = None,
        associated_people: Iterable[AssociatedIndividual | dict[str, Any]] | None = None,
        tombstone: Tombstone[SourceID] | dict[str, Any] | None = None,
    ) -> NaturalizationRecord:
        """Factory constructor instantiating a validated NaturalizationRecord."""
        base_kwargs = build_source_kwargs(
            source_id=source_id,
            source_urn=_resolve_naturalization_urn(source_urn),
            record_category=record_category,
            description=description,
            repository_id=repository_id,
            audit=audit,
            media_ids=media_ids,
            associated_people=associated_people,
            tombstone=tombstone,
        )
        return cls(
            **base_kwargs,
            record_type=coerce_model_enum(SourceRecordType, record_type, field_name="record_type"),
            court_name=court_name,
            docket_locator=docket_locator,
            applicant_name_raw=applicant_name_raw,
            event_date=coerce_event_date(event_date, "event_date"),
            court_location_id=coerce_optional_id(court_location_id, LocationID),
            presiding_judge_or_clerk=presiding_judge_or_clerk,
            volume_page=volume_page,
            certificate_stub_number=certificate_stub_number,
            stage=coerce_optional_enum(NaturalizationStage, stage, field_name="stage"),
            applicant_id=coerce_optional_id(applicant_id, IndividualID),
            current_residence_raw=current_residence_raw,
            current_residence_id=coerce_optional_id(current_residence_id, LocationID),
            date_of_birth=coerce_optional_event_date(date_of_birth, "date_of_birth"),
            place_of_birth_raw=place_of_birth_raw,
            place_of_birth_id=coerce_optional_id(place_of_birth_id, LocationID),
            country_of_prior_allegiance=country_of_prior_allegiance,
            port_of_entry_raw=port_of_entry_raw,
            arrival_date=coerce_optional_event_date(arrival_date, "arrival_date"),
            vessel_name=vessel_name,
            witnesses=_coerce_witnesses_tuple(witnesses),
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize NaturalizationRecord to a dictionary."""
        data = super().to_dict()
        data["witnesses"] = [w.to_dict() for w in self.witnesses]
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> NaturalizationRecord:
        """Deserialize a dictionary payload into a NaturalizationRecord."""
        if not isinstance(data, dict):
            raise ModelFormatError("NaturalizationRecord payload must be a dictionary.")
        _validate_naturalization_dict_payload(data)

        return cls.create(
            source_id=str(data["source_id"]),
            source_urn=str(data["source_urn"]),
            description=str(data["description"]),
            repository_id=str(data["repository_id"]),
            court_name=str(data["court_name"]),
            docket_locator=str(data["docket_locator"]),
            applicant_name_raw=str(data["applicant_name_raw"]),
            event_date=data["event_date"],
            record_category=data.get("record_category", SourceRecordCategory.LEGAL),
            record_type=data.get("record_type", SourceRecordType.DECLARATION_OF_INTENTION),
            court_location_id=data.get("court_location_id"),
            presiding_judge_or_clerk=data.get("presiding_judge_or_clerk"),
            volume_page=data.get("volume_page"),
            certificate_stub_number=data.get("certificate_stub_number"),
            stage=data.get("stage"),
            applicant_id=data.get("applicant_id"),
            current_residence_raw=data.get("current_residence_raw"),
            current_residence_id=data.get("current_residence_id"),
            date_of_birth=data.get("date_of_birth"),
            place_of_birth_raw=data.get("place_of_birth_raw"),
            place_of_birth_id=data.get("place_of_birth_id"),
            country_of_prior_allegiance=data.get("country_of_prior_allegiance"),
            port_of_entry_raw=data.get("port_of_entry_raw"),
            arrival_date=data.get("arrival_date"),
            vessel_name=data.get("vessel_name"),
            witnesses=list(data.get("witnesses", [])),
            audit=AuditStamp.from_dict(data["audit"]),
            media_ids=data.get("media_ids", []),
            associated_people=data.get("associated_people", []),
            tombstone=data.get("tombstone"),
        )

    def __str__(self) -> str:
        return (
            f"NaturalizationRecord [{self.record_type.value}] {self.applicant_name_raw} "
            f"({self.docket_locator})"
        )
