"""Path: src/gen_desk/model/base/age.py

Age record representation using Pydantic dataclasses.

Operational Role:
    Defines the structured age representation ('Age') recorded at the time
    of an event across vital certificates, census returns, and mortuary markers.
    Preserves verbatim text while validating discrete years, months, and days
    with ModelRangeError bounds and lossless dict/JSON serialization.
"""

from __future__ import annotations

import json
from typing import Any

from pydantic import ConfigDict
from pydantic.dataclasses import dataclass

from gen_desk.core.errors import ModelFormatError, ModelRangeError
from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.core.logging import GDALogger
from gen_desk.model.base._coerce import coerce_optional_str, parse_json_payload

__version__ = "1.0.1+build.1"

__all__ = ["Age"]

_logger = GDALogger(__name__)


def _validate_age_bounds(
    years: int | None,
    months: int | None,
    days: int | None,
) -> None:
    """Validate discrete age unit bounds, raising ModelRangeError on violations."""
    if years is not None and years < 0:
        raise ModelRangeError(
            f"Age years '{years}' cannot be negative.",
            details={"years": years},
        )
    if months is not None and not (0 <= months <= 11):
        raise ModelRangeError(
            f"Age months '{months}' must be between 0 and 11.",
            details={"months": months},
        )
    if days is not None and not (0 <= days <= 31):
        raise ModelRangeError(
            f"Age days '{days}' must be between 0 and 31.",
            details={"days": days},
        )


@dataclass(repr=False, config=ConfigDict(frozen=True, extra="forbid", strict=True))
class Age(IntrospectableMixin):
    """Event age assertion capturing discrete units and verbatim historical strings."""

    raw_text: str | None = None
    years: int | None = None
    months: int | None = None
    days: int | None = None

    def __post_init__(self) -> None:
        """Enforce non-empty age assertion and numeric unit bounds."""
        has_text = self.raw_text is not None and bool(self.raw_text.strip())
        has_numeric = self.years is not None or self.months is not None or self.days is not None

        if not has_text and not has_numeric:
            err_msg = "Age must specify raw_text or at least one of (years, months, days)."
            _logger.debug("Age validation failed: empty record")
            raise ModelFormatError(err_msg, details={"record": repr(self)})

        _validate_age_bounds(self.years, self.months, self.days)

    @classmethod
    def create(
        cls,
        raw_text: str | None = None,
        *,
        years: int | None = None,
        months: int | None = None,
        days: int | None = None,
    ) -> Age:
        """Factory constructor normalizing optional raw_text and validating unit bounds."""
        return cls(
            raw_text=coerce_optional_str(raw_text),
            years=years,
            months=months,
            days=days,
        )

    @property
    def formatted_age(self) -> str:
        """Render normalized unit shorthand or fallback to verbatim text."""
        parts: list[str] = []
        if self.years is not None:
            parts.append(f"{self.years}y")
        if self.months is not None:
            parts.append(f"{self.months}m")
        if self.days is not None:
            parts.append(f"{self.days}d")

        if parts:
            return " ".join(parts)
        return self.raw_text.strip() if self.raw_text is not None else ""

    def to_dict(self) -> dict[str, Any]:
        """Serialize Age to a dictionary, omitting unset None fields."""
        data: dict[str, Any] = {}
        if self.raw_text is not None:
            data["raw_text"] = self.raw_text
        if self.years is not None:
            data["years"] = self.years
        if self.months is not None:
            data["months"] = self.months
        if self.days is not None:
            data["days"] = self.days
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Age:
        """Deserialize a dictionary payload into an immutable Age instance."""
        if not isinstance(data, dict):
            raise ModelFormatError("Age payload must be a dictionary.")
        return cls.create(
            raw_text=data.get("raw_text"),
            years=data.get("years"),
            months=data.get("months"),
            days=data.get("days"),
        )

    def to_json(self) -> str:
        """Serialize Age to a deterministic JSON string."""
        return json.dumps(self.to_dict(), sort_keys=True, ensure_ascii=False)

    @classmethod
    def from_json(cls, payload: str) -> Age:
        """Deserialize a JSON string into an Age instance."""
        return cls.from_dict(parse_json_payload(payload, "Age"))

    def __str__(self) -> str:
        return self.formatted_age

    def __repr__(self) -> str:
        return (
            f"{self.__class__.__name__}(raw_text={self.raw_text!r}, "
            f"years={self.years}, months={self.months}, days={self.days})"
        )
