"""Path: src/gen_desk/model/source/cemetery/registry.py

Cemetery plot ledger, sexton book, and grave survey registry domain models.

Operational Role:
    Defines RegistryInterment (single burial row within a plot),
    CemeteryPlotEntry (a lot/section/row entry grouping one or more interments
    with optional marker URN and condition), and CemeteryRegistryRecord
    (extending SourceRecord) for collection-wide plot ledgers and cemetery
    surveys with flatten_interments() tabular projection.

Classes:
    RegistryInterment: Single burial entry recorded inside a cemetery plot ledger.
    CemeteryPlotEntry: Plot, lot, or section entry grouping plot interments.
    CemeteryRegistryRecord: Collection-wide cemetery plot ledger or survey record.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable, Sequence
from typing import Any, ClassVar

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.enums.site import MarkerCondition
from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.errors import ModelFormatError
from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.model.atom.id import IndividualID, LocationID, MediaID, RepositoryID, SiteID, SourceID
from gen_desk.model.atom.urn import ArchivalURN
from gen_desk.model.atom.year import HistoricalYear
from gen_desk.model.base._coerce import (
    coerce_id,
    coerce_model_enum,
    coerce_optional_enum,
    coerce_optional_id,
    parse_json_payload,
)
from gen_desk.model.base.association import AssociatedIndividual
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.base.source import SourceRecord
from gen_desk.model.base.source._helpers import build_source_kwargs, coerce_optional_event_date
from gen_desk.model.base.tombstone import Tombstone

__version__ = "1.0.1+build.1"

__all__ = [
    "CemeteryPlotEntry",
    "CemeteryRegistryRecord",
    "RegistryInterment",
]

_REGISTRY_RECORD_TYPES: frozenset[SourceRecordType] = frozenset(
    {
        SourceRecordType.REGISTER_ENTRY,
        SourceRecordType.CEMETERY_MARKER,
        SourceRecordType.MISCELLANEOUS,
    }
)


# ==============================================================================
# 1. COERCION & VALIDATION HELPERS
# ==============================================================================


def _coerce_optional_year(raw: HistoricalYear | int | None) -> HistoricalYear | None:
    """Coerce an optional HistoricalYear instance or non-boolean integer year."""
    if raw is None or isinstance(raw, HistoricalYear):
        return raw
    if isinstance(raw, bool) or not isinstance(raw, int):
        raise ModelFormatError(f"Invalid HistoricalYear payload: '{raw!r}'.")
    return HistoricalYear(raw)


def _coerce_registry_interments(
    interments: Iterable[RegistryInterment | dict[str, Any]],
) -> tuple[RegistryInterment, ...]:
    """Coerce an iterable of RegistryInterment instances or dicts into a tuple."""
    return tuple(
        item if isinstance(item, RegistryInterment) else RegistryInterment.from_dict(item)
        for item in interments
    )


def _coerce_plot_entries(
    plots: Iterable[CemeteryPlotEntry | dict[str, Any]],
) -> tuple[CemeteryPlotEntry, ...]:
    """Coerce an iterable of CemeteryPlotEntry instances or dicts into a tuple."""
    return tuple(
        item if isinstance(item, CemeteryPlotEntry) else CemeteryPlotEntry.from_dict(item)
        for item in plots
    )


def _validate_registry_record_fields(record: CemeteryRegistryRecord) -> None:
    """Enforce category, record_type, cemetery name, and unique plot_locator values."""
    cls_name = record.__class__.__name__
    if record.record_category is not SourceRecordCategory.CEMETERY:
        raise ModelFormatError(
            f"{cls_name} requires record_category CEMETERY, got '{record.record_category.value}'."
        )
    if record.record_type not in record.ALLOWED_RECORD_TYPES:
        raise ModelFormatError(
            f"{cls_name} requires record_type in "
            f"{sorted(t.value for t in record.ALLOWED_RECORD_TYPES)}, "
            f"got '{record.record_type.value}'."
        )
    clean_cem = record.cemetery_name_raw.strip()
    if not clean_cem:
        raise ModelFormatError(f"{cls_name} 'cemetery_name_raw' cannot be empty or whitespace.")
    if clean_cem != record.cemetery_name_raw:
        object.__setattr__(record, "cemetery_name_raw", clean_cem)
    if not record.plots:
        raise ModelFormatError(f"{cls_name} requires at least one CemeteryPlotEntry.")

    seen_plots: set[str] = set()
    for plot in record.plots:
        if plot.plot_locator in seen_plots:
            raise ModelFormatError(
                f"Duplicate CemeteryPlotEntry plot_locator '{plot.plot_locator}' within registry."
            )
        seen_plots.add(plot.plot_locator)


def _validate_registry_dict_payload(data: dict[str, Any]) -> None:
    """Validate required keys, category, audit, and plots container on raw dicts."""
    required = (
        "source_id",
        "source_urn",
        "description",
        "repository_id",
        "audit",
        "cemetery_site_id",
        "cemetery_name_raw",
        "plots",
    )
    if not all(data.get(key) for key in required):
        raise ModelFormatError(
            "CemeteryRegistryRecord requires source_id, source_urn, description, repository_id, "
            "audit, cemetery_site_id, cemetery_name_raw, and plots."
        )
    raw_cat = data.get("record_category", SourceRecordCategory.CEMETERY.value)
    if str(raw_cat).strip().upper() != SourceRecordCategory.CEMETERY.value:
        raise ModelFormatError(
            f"CemeteryRegistryRecord requires record_category CEMETERY, got '{raw_cat}'."
        )
    if not isinstance(data.get("plots"), (list, tuple)):
        raise ModelFormatError("CemeteryRegistryRecord 'plots' must be a list or tuple.")
    if not isinstance(data.get("audit"), (AuditStamp, dict)):
        raise ModelFormatError("CemeteryRegistryRecord audit must be an AuditStamp or dictionary.")


_REGISTRY_EVOLVE_COERCERS: dict[str, Callable[[Any], Any]] = {
    "record_type": lambda v: coerce_model_enum(SourceRecordType, v, field_name="record_type"),
    "cemetery_site_id": lambda v: coerce_id(v, SiteID),
    "plots": _coerce_plot_entries,
    "location_id": lambda v: coerce_optional_id(v, LocationID),
    "survey_date": lambda v: coerce_optional_event_date(v, "survey_date"),
}


# ==============================================================================
# 2. REGISTRY INTERMENT & PLOT VALUE OBJECTS
# ==============================================================================


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class RegistryInterment(IntrospectableMixin):
    """Single burial entry recorded inside a cemetery plot ledger or survey."""

    inscribed_name: str = Field(
        ...,
        description="Verbatim or standardized full name recorded in the plot ledger.",
    )
    individual_id: IndividualID | None = Field(
        default=None,
        description="Resolved canonical IndividualID if linked to a person entity.",
    )
    birth_year: HistoricalYear | None = Field(
        default=None,
        description="Four-digit birth year recorded in the sexton book or survey.",
    )
    death_year: HistoricalYear | None = Field(
        default=None,
        description="Four-digit death or burial year recorded in the sexton book or survey.",
    )
    age_inscribed: str | None = Field(
        default=None,
        description="Verbatim age notation recorded in the ledger (e.g., '64y 3m 12d').",
    )
    relationship_text: str | None = Field(
        default=None,
        description="Verbatim relationship or lot-owner note (e.g., 'Son of George W. Abbott').",
    )

    def __post_init__(self) -> None:
        """Enforce non-empty inscribed_name hygiene."""
        cleaned = self.inscribed_name.strip()
        if not cleaned:
            raise ModelFormatError(
                "RegistryInterment 'inscribed_name' cannot be empty or whitespace."
            )
        if cleaned != self.inscribed_name:
            object.__setattr__(self, "inscribed_name", cleaned)

    @classmethod
    def create(
        cls,
        inscribed_name: str,
        individual_id: IndividualID | str | None = None,
        birth_year: HistoricalYear | int | None = None,
        death_year: HistoricalYear | int | None = None,
        age_inscribed: str | None = None,
        relationship_text: str | None = None,
    ) -> RegistryInterment:
        """Factory constructor instantiating a validated RegistryInterment."""
        return cls(
            inscribed_name=inscribed_name,
            individual_id=coerce_optional_id(individual_id, IndividualID),
            birth_year=_coerce_optional_year(birth_year),
            death_year=_coerce_optional_year(death_year),
            age_inscribed=age_inscribed,
            relationship_text=relationship_text,
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize RegistryInterment to a dictionary."""
        data: dict[str, Any] = {"inscribed_name": self.inscribed_name}
        if self.individual_id is not None:
            data["individual_id"] = str(self.individual_id)
        if self.birth_year is not None:
            data["birth_year"] = self.birth_year.value
        if self.death_year is not None:
            data["death_year"] = self.death_year.value
        if self.age_inscribed is not None:
            data["age_inscribed"] = self.age_inscribed
        if self.relationship_text is not None:
            data["relationship_text"] = self.relationship_text
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> RegistryInterment:
        """Deserialize a dictionary payload into a RegistryInterment."""
        if not isinstance(data, dict):
            raise ModelFormatError("RegistryInterment payload must be a dictionary.")
        name = data.get("inscribed_name")
        if name is None:
            raise ModelFormatError("RegistryInterment requires 'inscribed_name'.")
        return cls.create(
            inscribed_name=str(name),
            individual_id=data.get("individual_id"),
            birth_year=data.get("birth_year"),
            death_year=data.get("death_year"),
            age_inscribed=data.get("age_inscribed"),
            relationship_text=data.get("relationship_text"),
        )

    def to_json(self) -> str:
        """Serialize RegistryInterment to a JSON formatted string."""
        return json.dumps(self.to_dict(), ensure_ascii=False)

    @classmethod
    def from_json(cls, payload: str) -> RegistryInterment:
        """Deserialize a JSON string directly into a RegistryInterment."""
        return cls.from_dict(parse_json_payload(payload, "RegistryInterment"))

    def __str__(self) -> str:
        return self.inscribed_name


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class CemeteryPlotEntry(IntrospectableMixin):
    """Single plot, lot, section, or tomb row in a cemetery registry or grave survey."""

    plot_locator: str = Field(
        ...,
        description="Lot, Section, Row, or Tomb coordinate within the cemetery.",
    )
    interments: tuple[RegistryInterment, ...] = Field(
        ...,
        description="Ordered tuple of one or more burials recorded in this plot.",
    )
    marker_urn: ArchivalURN | None = Field(
        default=None,
        description="Optional URN linking to a detailed CemeteryMarkerRecord.",
    )
    marker_source_id: SourceID | None = Field(
        default=None,
        description="Optional surrogate SourceID linking to a CemeteryMarkerRecord.",
    )
    condition: MarkerCondition | None = Field(
        default=None,
        description="Physical condition of the plot or monument recorded during survey.",
    )

    def __post_init__(self) -> None:
        """Enforce non-empty plot_locator and non-empty interments."""
        clean_loc = self.plot_locator.strip()
        if not clean_loc:
            raise ModelFormatError(
                "CemeteryPlotEntry 'plot_locator' cannot be empty or whitespace."
            )
        if clean_loc != self.plot_locator:
            object.__setattr__(self, "plot_locator", clean_loc)
        if not self.interments:
            raise ModelFormatError(
                f"CemeteryPlotEntry '{self.plot_locator}' requires at least one RegistryInterment."
            )

    @classmethod
    def create(
        cls,
        plot_locator: str,
        interments: Sequence[RegistryInterment | dict[str, Any]],
        marker_urn: ArchivalURN | str | None = None,
        marker_source_id: SourceID | str | None = None,
        condition: MarkerCondition | str | None = None,
    ) -> CemeteryPlotEntry:
        """Factory constructor instantiating a validated CemeteryPlotEntry."""
        return cls(
            plot_locator=plot_locator,
            interments=_coerce_registry_interments(interments),
            marker_urn=ArchivalURN.parse(marker_urn) if marker_urn is not None else None,
            marker_source_id=coerce_optional_id(marker_source_id, SourceID),
            condition=coerce_optional_enum(MarkerCondition, condition, field_name="condition"),
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize CemeteryPlotEntry to a dictionary."""
        data: dict[str, Any] = {
            "plot_locator": self.plot_locator,
            "interments": [i.to_dict() for i in self.interments],
        }
        if self.marker_urn is not None:
            data["marker_urn"] = str(self.marker_urn)
        if self.marker_source_id is not None:
            data["marker_source_id"] = str(self.marker_source_id)
        if self.condition is not None:
            data["condition"] = self.condition.value
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CemeteryPlotEntry:
        """Deserialize a dictionary payload into a CemeteryPlotEntry."""
        if not isinstance(data, dict):
            raise ModelFormatError("CemeteryPlotEntry payload must be a dictionary.")
        loc = data.get("plot_locator")
        raw_interments = data.get("interments")
        if loc is None or raw_interments is None:
            raise ModelFormatError("CemeteryPlotEntry requires 'plot_locator' and 'interments'.")
        if not isinstance(raw_interments, (list, tuple)):
            raise ModelFormatError("CemeteryPlotEntry 'interments' must be a list or tuple.")
        return cls.create(
            plot_locator=str(loc),
            interments=list(raw_interments),
            marker_urn=data.get("marker_urn"),
            marker_source_id=data.get("marker_source_id"),
            condition=data.get("condition"),
        )

    def to_json(self) -> str:
        """Serialize CemeteryPlotEntry to a JSON formatted string."""
        return json.dumps(self.to_dict(), ensure_ascii=False)

    @classmethod
    def from_json(cls, payload: str) -> CemeteryPlotEntry:
        """Deserialize a JSON string directly into a CemeteryPlotEntry."""
        return cls.from_dict(parse_json_payload(payload, "CemeteryPlotEntry"))

    def __str__(self) -> str:
        return f"Plot {self.plot_locator} ({len(self.interments)} interments)"


# ==============================================================================
# 3. CEMETERY REGISTRY SOURCE RECORD
# ==============================================================================


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class CemeteryRegistryRecord(SourceRecord):
    """Collection-wide cemetery plot ledger, sexton book, or grave survey container."""

    record_category: SourceRecordCategory = Field(
        default=SourceRecordCategory.CEMETERY,
        description="High-level archival domain category (restricted to CEMETERY).",
    )
    record_type: SourceRecordType = Field(
        default=SourceRecordType.REGISTER_ENTRY,
        description="Specific cemetery registry classification.",
    )
    cemetery_site_id: SiteID = Field(
        ...,
        description="Mandatory foreign key reference to the physical cemetery SiteID.",
    )
    cemetery_name_raw: str = Field(
        ...,
        description="Verbatim name of the cemetery, churchyard, or burial ground.",
    )
    plots: tuple[CemeteryPlotEntry, ...] = Field(
        ...,
        description="Ordered tuple of unique cemetery plot entries in this ledger or survey.",
    )
    location_id: LocationID | None = Field(
        default=None,
        description="Resolved canonical LocationID for the cemetery's civil jurisdiction.",
    )
    sexton_or_custodian: str | None = Field(
        default=None,
        description="Name of the sexton, superintendent, or historical society compiler.",
    )
    survey_date: EventDate | None = Field(
        default=None,
        description="Date the sexton book was compiled or the grave survey was conducted.",
    )

    ALLOWED_RECORD_TYPES: ClassVar[frozenset[SourceRecordType]] = _REGISTRY_RECORD_TYPES

    def __post_init__(self) -> None:
        """Enforce category, record_type, cemetery name, and unique plot_locator values."""
        super().__post_init__()
        _validate_registry_record_fields(self)

    @property
    def plot_count(self) -> int:
        """Return total number of plots in this cemetery registry."""
        return len(self.plots)

    @property
    def total_interment_count(self) -> int:
        """Return total number of interments across all plots in this registry."""
        return sum(len(plot.interments) for plot in self.plots)

    def _coerce_evolve_changes(self, changes: dict[str, Any]) -> dict[str, Any]:
        """Coerce CemeteryRegistryRecord-specific fields prior to SourceRecord.evolve()."""
        resolved = super()._coerce_evolve_changes(changes)
        for key, val in list(resolved.items()):
            coercer = _REGISTRY_EVOLVE_COERCERS.get(key)
            if coercer is not None:
                resolved[key] = coercer(val)
        return resolved

    def get_plot(self, plot_locator: str) -> CemeteryPlotEntry | None:
        """Retrieve a plot entry by its plot_locator coordinate."""
        target = plot_locator.strip()
        for plot in self.plots:
            if plot.plot_locator == target:
                return plot
        return None

    def flatten_interments(self) -> tuple[dict[str, Any], ...]:
        """Flatten registry and plot context with every interment for collection-wide indexing."""
        rows: list[dict[str, Any]] = []
        base_header: dict[str, Any] = {
            "source_id": str(self.source_id),
            "source_urn": str(self.source_urn),
            "record_category": self.record_category.value,
            "record_type": self.record_type.value,
            "cemetery_site_id": str(self.cemetery_site_id),
            "cemetery_name_raw": self.cemetery_name_raw,
            "location_id": str(self.location_id) if self.location_id else None,
        }
        for plot in self.plots:
            plot_ctx = {
                **base_header,
                "plot_locator": plot.plot_locator,
                "marker_urn": str(plot.marker_urn) if plot.marker_urn else None,
                "marker_source_id": str(plot.marker_source_id) if plot.marker_source_id else None,
                "condition": plot.condition.value if plot.condition else None,
            }
            for interment in plot.interments:
                rows.append({**plot_ctx, **interment.to_dict()})
        return tuple(rows)

    @classmethod
    def create(  # type: ignore[override]
        cls,
        source_id: SourceID | str,
        source_urn: ArchivalURN | str,
        description: str,
        repository_id: RepositoryID | str,
        cemetery_site_id: SiteID | str,
        cemetery_name_raw: str,
        plots: Sequence[CemeteryPlotEntry | dict[str, Any]],
        record_type: SourceRecordType | str = SourceRecordType.REGISTER_ENTRY,
        location_id: LocationID | str | None = None,
        sexton_or_custodian: str | None = None,
        survey_date: EventDate | dict[str, Any] | str | None = None,
        audit: AuditStamp | None = None,
        media_ids: Iterable[MediaID | str] | None = None,
        associated_people: Iterable[AssociatedIndividual | dict[str, Any]] | None = None,
        tombstone: Tombstone[SourceID] | dict[str, Any] | None = None,
    ) -> CemeteryRegistryRecord:
        """Factory constructor instantiating a validated CemeteryRegistryRecord."""
        base_kwargs = build_source_kwargs(
            source_id=source_id,
            source_urn=source_urn,
            record_category=SourceRecordCategory.CEMETERY,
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
            cemetery_site_id=coerce_id(cemetery_site_id, SiteID),
            cemetery_name_raw=cemetery_name_raw,
            plots=_coerce_plot_entries(plots),
            location_id=coerce_optional_id(location_id, LocationID),
            sexton_or_custodian=sexton_or_custodian,
            survey_date=coerce_optional_event_date(survey_date, "survey_date"),
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize CemeteryRegistryRecord to a dictionary."""
        data = super().to_dict()
        data.update(
            {
                "record_type": self.record_type.value,
                "cemetery_site_id": str(self.cemetery_site_id),
                "cemetery_name_raw": self.cemetery_name_raw,
                "plots": [p.to_dict() for p in self.plots],
            }
        )
        if self.location_id is not None:
            data["location_id"] = str(self.location_id)
        if self.sexton_or_custodian is not None:
            data["sexton_or_custodian"] = self.sexton_or_custodian
        if self.survey_date is not None:
            data["survey_date"] = self.survey_date.to_dict()
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CemeteryRegistryRecord:
        """Deserialize a dictionary payload into a CemeteryRegistryRecord."""
        if not isinstance(data, dict):
            raise ModelFormatError("CemeteryRegistryRecord payload must be a dictionary.")
        _validate_registry_dict_payload(data)

        return cls.create(
            source_id=str(data["source_id"]),
            source_urn=str(data["source_urn"]),
            description=str(data["description"]),
            repository_id=str(data["repository_id"]),
            cemetery_site_id=str(data["cemetery_site_id"]),
            cemetery_name_raw=str(data["cemetery_name_raw"]),
            plots=list(data["plots"]),
            record_type=data.get("record_type", SourceRecordType.REGISTER_ENTRY),
            location_id=data.get("location_id"),
            sexton_or_custodian=data.get("sexton_or_custodian"),
            survey_date=data.get("survey_date"),
            audit=AuditStamp.from_dict(data["audit"]),
            media_ids=data.get("media_ids", []),
            associated_people=data.get("associated_people", []),
            tombstone=data.get("tombstone"),
        )

    def __str__(self) -> str:
        return (
            f"CemeteryRegistryRecord [{self.cemetery_name_raw}] "
            f"({self.plot_count} plots, {self.total_interment_count} interments)"
        )
