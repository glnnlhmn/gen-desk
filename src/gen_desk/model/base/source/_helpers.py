"""Path: src/gen_desk/model/base/source/_helpers.py

Shared composite coercion, serialization, and factory helpers for documentary source records.

Operational Role:
    Centralizes EventDate and Age coercion/serialization, MediaID deduplication,
    and canonical SourceRecord envelope assembly (CIU-B4A-001 through CIU-B4A-004).
    Lives inside gda.model.base.source to avoid circular imports with
    gda.model.base._coerce (which is imported by base/date.py and base/age.py).

Functions:
    coerce_event_date: Coerce EventDate, dict, or compact date string.
    coerce_optional_event_date: Optional wrapper around coerce_event_date.
    coerce_age: Coerce Age, dict, non-bool int years, or raw text string.
    coerce_optional_age: Optional wrapper around coerce_age.
    serialize_age: Serialize an Age value object omitting None fields.
    deduplicate_media_ids: Coerce and order-preserving deduplicate MediaIDs.
    build_source_kwargs: Normalize shared SourceRecord fields for .create() factories.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from gen_desk.core.enums.sources import SourceRecordCategory
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import MediaID, RepositoryID, SourceID
from gen_desk.model.atom.urn import ArchivalURN
from gen_desk.model.base._coerce import coerce_id, coerce_model_enum, coerce_optional_str
from gen_desk.model.base.age import Age
from gen_desk.model.base.association import AssociatedIndividual
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.base.tombstone import Tombstone

__version__ = "1.0.1+build.1"

__all__ = [
    "build_source_kwargs",
    "coerce_age",
    "coerce_event_date",
    "coerce_optional_age",
    "coerce_optional_event_date",
    "deduplicate_media_ids",
    "serialize_age",
]


def coerce_event_date(raw: Any, field_name: str) -> EventDate:
    """Coerce an EventDate instance, dictionary payload, or compact date string."""
    if isinstance(raw, EventDate):
        return raw
    if isinstance(raw, (dict, str)):
        return EventDate.from_dict(raw)
    raise ModelFormatError(f"Invalid '{field_name}' payload: expected EventDate, dict, or str.")


def coerce_optional_event_date(raw: Any, field_name: str) -> EventDate | None:
    """Coerce an optional EventDate input or return None when absent."""
    if raw is None:
        return None
    return coerce_event_date(raw, field_name)


def coerce_age(raw: Any, field_name: str) -> Age:
    """Coerce an Age instance, dictionary, non-bool integer years, or raw text string."""
    if isinstance(raw, Age):
        return raw
    if isinstance(raw, dict):
        return Age(
            raw_text=raw.get("raw_text"),
            years=raw.get("years"),
            months=raw.get("months"),
            days=raw.get("days"),
        )
    # Reject bool explicitly because bool subclasses int in Python.
    if isinstance(raw, int) and not isinstance(raw, bool):
        return Age(years=raw)
    if isinstance(raw, str):
        return Age(raw_text=raw)
    raise ModelFormatError(f"Invalid '{field_name}' payload: expected Age, dict, int, or str.")


def coerce_optional_age(raw: Any, field_name: str) -> Age | None:
    """Coerce an optional Age input or return None when absent."""
    if raw is None:
        return None
    return coerce_age(raw, field_name)


def serialize_age(age: Age) -> dict[str, Any]:
    """Serialize an Age value object to a dictionary, omitting None attributes."""
    data: dict[str, Any] = {}
    if age.raw_text is not None:
        data["raw_text"] = age.raw_text
    if age.years is not None:
        data["years"] = age.years
    if age.months is not None:
        data["months"] = age.months
    if age.days is not None:
        data["days"] = age.days
    return data


def deduplicate_media_ids(media_ids: Iterable[MediaID | str] | None) -> list[MediaID]:
    """Coerce and deduplicate an optional sequence of MediaID or UUID string references."""
    if media_ids is None:
        return []
    resolved: list[MediaID] = []
    seen: set[MediaID] = set()
    for item in media_ids:
        mid = coerce_id(item, MediaID)
        if mid not in seen:
            seen.add(mid)
            resolved.append(mid)
    return resolved


def build_source_kwargs(
    *,
    source_id: SourceID | str,
    source_urn: ArchivalURN | str,
    record_category: SourceRecordCategory | str,
    description: str,
    repository_id: RepositoryID | str,
    audit: AuditStamp | None = None,
    media_ids: Iterable[MediaID | str] | None = None,
    associated_people: Iterable[AssociatedIndividual | dict[str, Any]] | None = None,
    tombstone: Tombstone[SourceID] | dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Normalize and validate base SourceRecord parameters for .create() factories."""
    clean_desc = coerce_optional_str(description)
    if clean_desc is None:
        raise ModelFormatError("SourceRecord description cannot be empty or whitespace.")

    resolved_people = [
        person
        if isinstance(person, AssociatedIndividual)
        else AssociatedIndividual.from_dict(person)
        for person in (associated_people or [])
    ]
    resolved_tomb: Tombstone[SourceID] | None = None
    if tombstone is not None:
        resolved_tomb = (
            tombstone
            if isinstance(tombstone, Tombstone)
            else Tombstone.from_dict(tombstone, id_cls=SourceID)
        )

    return {
        "source_id": coerce_id(source_id, SourceID),
        "source_urn": ArchivalURN.parse(source_urn),
        "record_category": coerce_model_enum(
            SourceRecordCategory, record_category, field_name="record_category"
        ),
        "description": clean_desc,
        "repository_id": coerce_id(repository_id, RepositoryID),
        "audit": audit if audit is not None else AuditStamp.now(),
        "media_ids": deduplicate_media_ids(media_ids),
        "associated_people": resolved_people,
        "tombstone": resolved_tomb,
    }
