"""Path: src/gen_desk/model/base/audit.py

Immutable temporal audit stamping for archive records and entities.

Operational Role:
    Provides the AuditStamp value object and structural helper functions
    (touch_audit, is_modified) for tracking creation and last-modification
    UTC timestamps across all GDA domain models.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import replace
from typing import Any, Self, cast

from pydantic import ConfigDict
from pydantic.dataclasses import dataclass

from gen_desk.core.dates import parse_iso_timestamp, utc_now_iso
from gen_desk.core.errors import ModelFormatError, ModelRangeError
from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.model.atom.date import IsoTimestamp

__version__ = "1.0.1+build.1"

__all__ = [
    "AuditStamp",
    "is_modified",
    "touch_audit",
]


@dataclass(config=ConfigDict(frozen=True, extra="forbid", strict=True))
class AuditStamp(IntrospectableMixin):
    """Immutable creation and modification timestamp container.

    Attributes:
        created_at: UTC timestamp recording initial record creation.
        updated_at: UTC timestamp recording the most recent record modification.
    """

    created_at: IsoTimestamp
    updated_at: IsoTimestamp

    def __post_init__(self) -> None:
        """Verify that updated_at does not chronologically precede created_at."""
        c_dt = parse_iso_timestamp(self.created_at.value)
        u_dt = parse_iso_timestamp(self.updated_at.value)
        if u_dt < c_dt:
            raise ModelRangeError(
                f"updated_at ({self.updated_at}) cannot precede created_at ({self.created_at}).",
                error_code="ERR_MODEL_RANGE",
                details={
                    "created_at": self.created_at.value,
                    "updated_at": self.updated_at.value,
                },
            )

    @classmethod
    def now(cls) -> Self:
        """Mint a fresh AuditStamp with created_at and updated_at set to current UTC time."""
        current = IsoTimestamp(utc_now_iso())
        return cls(created_at=current, updated_at=current)

    def touch(self, timestamp: IsoTimestamp | str | None = None) -> AuditStamp:
        """Return a new AuditStamp with updated_at advanced to the given or current UTC time."""
        if timestamp is None:
            resolved_ts = IsoTimestamp(utc_now_iso())
        elif isinstance(timestamp, IsoTimestamp):
            resolved_ts = timestamp
        else:
            resolved_ts = IsoTimestamp(timestamp)
        return AuditStamp(created_at=self.created_at, updated_at=resolved_ts)

    def to_dict(self) -> dict[str, str]:
        """Serialize AuditStamp into a JSON-compatible dictionary of ISO strings."""
        return {
            "created_at": self.created_at.value,
            "updated_at": self.updated_at.value,
        }

    @classmethod
    def from_dict(cls, data: Any) -> Self:
        """Rehydrate an AuditStamp from a dictionary or existing AuditStamp instance."""
        if isinstance(data, cls):
            return data
        if not isinstance(data, Mapping):
            raise ModelFormatError(
                f"AuditStamp.from_dict expected dict, got {type(data).__name__}.",
                error_code="ERR_MODEL_FORMAT",
                details={"data": repr(data)},
            )
        if "created_at" not in data or "updated_at" not in data:
            raise ModelFormatError(
                "AuditStamp payload requires both 'created_at' and 'updated_at' keys.",
                error_code="ERR_MODEL_FORMAT",
                details={"keys": list(data.keys())},
            )

        raw_created = data["created_at"]
        raw_updated = data["updated_at"]
        created_ts = (
            raw_created if isinstance(raw_created, IsoTimestamp) else IsoTimestamp(raw_created)
        )
        updated_ts = (
            raw_updated if isinstance(raw_updated, IsoTimestamp) else IsoTimestamp(raw_updated)
        )
        return cls(created_at=created_ts, updated_at=updated_ts)

    def to_json(self) -> str:
        """Serialize AuditStamp to a deterministic JSON string."""
        return json.dumps(self.to_dict(), sort_keys=True)

    @classmethod
    def from_json(cls, raw_json: str) -> Self:
        """Deserialize an AuditStamp from a JSON string."""
        if not isinstance(raw_json, str):
            raise ModelFormatError(
                f"AuditStamp.from_json expected str, got {type(raw_json).__name__}.",
                error_code="ERR_MODEL_FORMAT",
            )
        try:
            parsed = json.loads(raw_json)
        except json.JSONDecodeError as err:
            raise ModelFormatError(
                f"Invalid AuditStamp JSON: {err}",
                error_code="ERR_MODEL_FORMAT",
            ) from err
        return cls.from_dict(parsed)

    def __str__(self) -> str:
        return f"Created: {self.created_at.value} | Updated: {self.updated_at.value}"

    def __repr__(self) -> str:
        return (
            f"AuditStamp(created_at='{self.created_at.value}', "
            f"updated_at='{self.updated_at.value}')"
        )


def touch_audit[T](entity: T, timestamp: IsoTimestamp | str | None = None) -> T:
    """Return a copy of a dataclass entity with its .audit attribute touched."""
    current_audit = getattr(entity, "audit", None)
    if not isinstance(current_audit, AuditStamp):
        raise AttributeError(
            f"Object of type '{type(entity).__name__}' does not have a valid 'audit' AuditStamp."
        )
    updated: T = replace(cast(Any, entity), audit=current_audit.touch(timestamp))
    return updated


def is_modified(entity: Any) -> bool:
    """Check whether an AuditStamp or audited entity has been modified since creation."""
    stamp = entity if isinstance(entity, AuditStamp) else getattr(entity, "audit", None)
    if not isinstance(stamp, AuditStamp):
        raise AttributeError(
            f"Object of type '{type(entity).__name__}' does not have a valid 'audit' AuditStamp."
        )
    return parse_iso_timestamp(stamp.updated_at.value) > parse_iso_timestamp(stamp.created_at.value)
