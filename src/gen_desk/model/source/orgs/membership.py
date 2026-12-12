"""Path: src/gen_desk/model/source/orgs/membership.py

Evidentiary record models for individual organization memberships and affiliations.

Operational Role:
    Defines OrganizationMembershipRecord extending SourceRecord to capture primary
    documentary evidence of an individual's participation, initiation, ordination,
    office-holding, or membership standing within a voluntary association,
    religious congregation, fraternal lodge, choir, or civic society with guarded
    evolve() coercion.

Classes:
    OrganizationMembershipRecord: Primary archival record for organizational affiliation.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any, ClassVar

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.enums.orgs import AffiliationType, MembershipStatus, OrganizationCategory
from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import IndividualID, MediaID, OrganizationID, RepositoryID, SourceID
from gen_desk.model.atom.urn import ArchivalURN
from gen_desk.model.base._coerce import coerce_id, coerce_model_enum, coerce_optional_id
from gen_desk.model.base.association import AssociatedIndividual
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate, TimePeriod
from gen_desk.model.base.source import SourceRecord
from gen_desk.model.base.source._helpers import build_source_kwargs
from gen_desk.model.base.tombstone import Tombstone

__version__ = "1.0.1+build.1"

__all__ = [
    "OrganizationMembershipRecord",
]

_ORG_SOURCE_CATEGORIES: frozenset[SourceRecordCategory] = frozenset(
    {
        SourceRecordCategory.FRATERNAL,
        SourceRecordCategory.CHURCH,
        SourceRecordCategory.CIVIC,
        SourceRecordCategory.EDUCATION,
        SourceRecordCategory.MILITARY,
        SourceRecordCategory.OTHER,
    }
)


# ==============================================================================
# 1. COERCION & VALIDATION HELPERS
# ==============================================================================


def _coerce_optional_period(raw: Any) -> TimePeriod | None:
    """Coerce a TimePeriod instance or populated dict into TimePeriod | None."""
    if isinstance(raw, TimePeriod):
        return raw
    if isinstance(raw, dict) and (
        raw.get("start_date") is not None or raw.get("end_date") is not None
    ):
        return TimePeriod.from_dict(raw)
    return None


def _validate_membership_fields(record: OrganizationMembershipRecord) -> None:
    """Enforce category bounds and verbatim organization name hygiene."""
    cls_name = record.__class__.__name__
    if record.record_category not in record.ALLOWED_CATEGORIES:
        raise ModelFormatError(
            f"{cls_name} requires record_category in "
            f"{sorted(c.value for c in record.ALLOWED_CATEGORIES)}, "
            f"got '{record.record_category.value}'."
        )
    clean_org_name = record.organization_name_raw.strip()
    if not clean_org_name:
        raise ModelFormatError(f"{cls_name} 'organization_name_raw' cannot be empty or whitespace.")
    if clean_org_name != record.organization_name_raw:
        object.__setattr__(record, "organization_name_raw", clean_org_name)


def _validate_membership_dict_payload(data: dict[str, Any]) -> None:
    """Validate required keys and audit structure on raw OrganizationMembershipRecord dicts."""
    required = (
        "source_id",
        "source_urn",
        "description",
        "repository_id",
        "audit",
        "individual_id",
        "organization_name_raw",
    )
    if not all(data.get(key) for key in required):
        raise ModelFormatError(
            "OrganizationMembershipRecord requires source_id, source_urn, description, "
            "repository_id, audit, individual_id, and organization_name_raw."
        )
    if not isinstance(data.get("audit"), (AuditStamp, dict)):
        raise ModelFormatError(
            "OrganizationMembershipRecord audit must be an AuditStamp or dictionary."
        )


_MEMBERSHIP_EVOLVE_COERCERS: dict[str, Callable[[Any], Any]] = {
    "record_type": lambda v: coerce_model_enum(SourceRecordType, v, field_name="record_type"),
    "individual_id": lambda v: coerce_id(v, IndividualID),
    "org_id": lambda v: coerce_optional_id(v, OrganizationID),
    "org_category": lambda v: coerce_model_enum(OrganizationCategory, v, field_name="org_category"),
    "affiliation_type": lambda v: coerce_model_enum(
        AffiliationType, v, field_name="affiliation_type"
    ),
    "membership_status": lambda v: coerce_model_enum(
        MembershipStatus, v, field_name="membership_status"
    ),
    "membership_period": _coerce_optional_period,
}


# ==============================================================================
# 2. ORGANIZATION MEMBERSHIP SOURCE RECORD
# ==============================================================================


@dataclass(
    repr=False,
    config=ConfigDict(frozen=True, extra="forbid", strict=True),
    kw_only=True,
)
class OrganizationMembershipRecord(SourceRecord):
    """Primary archival record documenting an individual's organizational affiliation."""

    record_category: SourceRecordCategory = Field(
        default=SourceRecordCategory.FRATERNAL,
        description="High-level archival domain category (FRATERNAL, CHURCH, CIVIC, etc.).",
    )
    record_type: SourceRecordType = Field(
        default=SourceRecordType.LODGE_RECORD,
        description="Specific documentary record type (e.g., LODGE_RECORD, BAPTISM_REGISTER).",
    )
    individual_id: IndividualID = Field(
        ...,
        description="Canonical IndividualID of the member or participant.",
    )
    organization_name_raw: str = Field(
        ...,
        description="Verbatim organization, lodge, choir, or congregation name on the source.",
    )
    org_id: OrganizationID | None = Field(
        default=None,
        description="Resolved canonical OrganizationID if linked to a master Organization entity.",
    )
    org_category: OrganizationCategory = Field(
        default=OrganizationCategory.OTHER,
        description="Taxonomic classification of the organization.",
    )
    affiliation_type: AffiliationType = Field(
        default=AffiliationType.MEMBER,
        description="Functional capacity in which the individual participated.",
    )
    membership_status: MembershipStatus = Field(
        default=MembershipStatus.ACTIVE,
        description="Standing or lifecycle status recorded on the document.",
    )
    role_or_title_raw: str | None = Field(
        default=None,
        description="Verbatim office, voice part, or title (e.g., 'Worshipful Master', 'First Tenor').",
    )
    degree_or_rank_raw: str | None = Field(
        default=None,
        description="Verbatim fraternal degree, ecclesiastical order, or rank (e.g., 'Master Mason').",
    )
    membership_period: TimePeriod | None = Field(
        default=None,
        description="Structured temporal span covering initiation/admission through demit/exit.",
    )
    dues_or_contribution_raw: str | None = Field(
        default=None,
        description="Verbatim dues, initiation fee, or pledge notation recorded on the ledger.",
    )

    ALLOWED_CATEGORIES: ClassVar[frozenset[SourceRecordCategory]] = _ORG_SOURCE_CATEGORIES

    def __post_init__(self) -> None:
        """Enforce category bounds and verbatim organization name hygiene."""
        super().__post_init__()
        _validate_membership_fields(self)

    @property
    def date_joined(self) -> EventDate | None:
        """Convenience accessor for initiation/admission date from membership_period."""
        return self.membership_period.start_date if self.membership_period is not None else None

    @property
    def date_ended(self) -> EventDate | None:
        """Convenience accessor for demit/termination date from membership_period."""
        return self.membership_period.end_date if self.membership_period is not None else None

    def _coerce_evolve_changes(self, changes: dict[str, Any]) -> dict[str, Any]:
        """Coerce OrganizationMembershipRecord-specific fields prior to SourceRecord.evolve()."""
        resolved = super()._coerce_evolve_changes(changes)
        for key, val in list(resolved.items()):
            coercer = _MEMBERSHIP_EVOLVE_COERCERS.get(key)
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
        individual_id: IndividualID | str,
        organization_name_raw: str,
        record_category: SourceRecordCategory | str = SourceRecordCategory.FRATERNAL,
        record_type: SourceRecordType | str = SourceRecordType.LODGE_RECORD,
        org_id: OrganizationID | str | None = None,
        org_category: OrganizationCategory | str = OrganizationCategory.OTHER,
        affiliation_type: AffiliationType | str = AffiliationType.MEMBER,
        membership_status: MembershipStatus | str = MembershipStatus.ACTIVE,
        role_or_title_raw: str | None = None,
        degree_or_rank_raw: str | None = None,
        membership_period: TimePeriod | dict[str, Any] | None = None,
        dues_or_contribution_raw: str | None = None,
        audit: AuditStamp | None = None,
        media_ids: Iterable[MediaID | str] | None = None,
        associated_people: Iterable[AssociatedIndividual | dict[str, Any]] | None = None,
        tombstone: Tombstone[SourceID] | dict[str, Any] | None = None,
    ) -> OrganizationMembershipRecord:
        """Factory constructor instantiating a validated OrganizationMembershipRecord."""
        base_kwargs = build_source_kwargs(
            source_id=source_id,
            source_urn=source_urn,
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
            individual_id=coerce_id(individual_id, IndividualID),
            organization_name_raw=organization_name_raw,
            org_id=coerce_optional_id(org_id, OrganizationID),
            org_category=coerce_model_enum(
                OrganizationCategory, org_category, field_name="org_category"
            ),
            affiliation_type=coerce_model_enum(
                AffiliationType, affiliation_type, field_name="affiliation_type"
            ),
            membership_status=coerce_model_enum(
                MembershipStatus, membership_status, field_name="membership_status"
            ),
            role_or_title_raw=role_or_title_raw,
            degree_or_rank_raw=degree_or_rank_raw,
            membership_period=_coerce_optional_period(membership_period),
            dues_or_contribution_raw=dues_or_contribution_raw,
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize OrganizationMembershipRecord to a dictionary."""
        return super().to_dict()

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> OrganizationMembershipRecord:
        """Deserialize a dictionary payload into an OrganizationMembershipRecord."""
        if not isinstance(data, dict):
            raise ModelFormatError("OrganizationMembershipRecord payload must be a dictionary.")
        _validate_membership_dict_payload(data)

        return cls.create(
            source_id=str(data["source_id"]),
            source_urn=str(data["source_urn"]),
            description=str(data["description"]),
            repository_id=str(data["repository_id"]),
            individual_id=str(data["individual_id"]),
            organization_name_raw=str(data["organization_name_raw"]),
            record_category=data.get("record_category", SourceRecordCategory.FRATERNAL),
            record_type=data.get("record_type", SourceRecordType.LODGE_RECORD),
            org_id=data.get("org_id"),
            org_category=data.get("org_category", OrganizationCategory.OTHER),
            affiliation_type=data.get("affiliation_type", AffiliationType.MEMBER),
            membership_status=data.get("membership_status", MembershipStatus.ACTIVE),
            role_or_title_raw=data.get("role_or_title_raw"),
            degree_or_rank_raw=data.get("degree_or_rank_raw"),
            membership_period=data.get("membership_period"),
            dues_or_contribution_raw=data.get("dues_or_contribution_raw"),
            audit=AuditStamp.from_dict(data["audit"]),
            media_ids=data.get("media_ids", []),
            associated_people=data.get("associated_people", []),
            tombstone=data.get("tombstone"),
        )

    def __str__(self) -> str:
        return (
            f"Membership [{self.organization_name_raw}] "
            f"{self.individual_id} ({self.membership_status.value})"
        )
