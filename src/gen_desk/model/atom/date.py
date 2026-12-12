"""Path: src/gen_desk/model/atom/date.py

Atomic temporal value primitives for calendar dates and UTC timestamps.

Operational Role:
    Defines immutable, self-validating wrapper classes for genealogical date
    strings (DateString) and ISO-8601 UTC timestamps (IsoTimestamp). Enforces
    strict Pydantic typing, outer-whitespace rejection, Gregorian calendar day
    validity on ISO-formatted dates via gda.core.types.NUMERIC_ISO_CANDIDATE_REGEX,
    and homogeneous total ordering.
"""

from __future__ import annotations

from functools import total_ordering
from typing import Any

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from gen_desk.core.dates import validate_iso_date, validate_iso_timestamp
from gen_desk.core.errors import ModelFormatError
from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.core.types import NUMERIC_ISO_CANDIDATE_REGEX

__version__ = "1.0.1+build.1"

__all__ = [
    "DateString",
    "IsoTimestamp",
]


@total_ordering
@dataclass(eq=False, repr=False, config=ConfigDict(frozen=True, extra="forbid", strict=True))
class DateString(IntrospectableMixin):
    """Immutable atomic wrapper for normalized genealogical date expressions.

    Accepts canonical ISO dates ('YYYY', 'YYYY-MM', 'YYYY-MM-DD') as well as
    GEDCOM-style historical expressions ('14 APR 1865', 'ABT 1850'). When the
    string matches an ISO numeric date structure, real Gregorian calendar bounds
    are verified via validate_iso_date().
    """

    value: str = Field(..., description="Non-empty, whitespace-trimmed date string.")

    def __post_init__(self) -> None:
        """Validate non-empty trimmed string and Gregorian bounds on ISO dates."""
        if not isinstance(self.value, str) or not self.value or self.value != self.value.strip():
            raise ModelFormatError(
                f"Invalid DateString: '{self.value}' must be a non-empty, trimmed string.",
                error_code="ERR_MODEL_FORMAT",
                details={"value": self.value},
            )

        # Enforce real calendar day/month bounds when formatted as a numeric YYYY-M[-D] string
        if NUMERIC_ISO_CANDIDATE_REGEX.match(self.value) and not validate_iso_date(self.value):
            raise ModelFormatError(
                f"Invalid DateString calendar value: '{self.value}'.",
                error_code="ERR_MODEL_FORMAT",
                details={"value": self.value},
            )

    def __str__(self) -> str:
        return self.value

    def __repr__(self) -> str:
        return f"DateString(value={self.value!r})"

    def __eq__(self, other: object) -> bool:
        if isinstance(other, DateString):
            return self.value == other.value
        if isinstance(other, str):
            return self.value == other
        return False

    def __hash__(self) -> int:
        return hash(self.value)

    def __lt__(self, other: Any) -> bool:
        if isinstance(other, DateString):
            return self.value < other.value
        return NotImplemented


@total_ordering
@dataclass(eq=False, repr=False, config=ConfigDict(frozen=True, extra="forbid", strict=True))
class IsoTimestamp(IntrospectableMixin):
    """Immutable atomic wrapper for canonical ISO-8601 timestamps."""

    value: str = Field(..., description="Validated ISO-8601 timestamp string.")

    def __post_init__(self) -> None:
        """Validate canonical ISO-8601 timestamp syntax without outer whitespace."""
        if (
            not isinstance(self.value, str)
            or self.value != self.value.strip()
            or not validate_iso_timestamp(self.value)
        ):
            raise ModelFormatError(
                f"Invalid IsoTimestamp format: '{self.value}'.",
                error_code="ERR_MODEL_FORMAT",
                details={"value": self.value},
            )

    def __str__(self) -> str:
        return self.value

    def __repr__(self) -> str:
        return f"IsoTimestamp(value={self.value!r})"

    def __eq__(self, other: object) -> bool:
        if isinstance(other, IsoTimestamp):
            return self.value == other.value
        if isinstance(other, str):
            return self.value == other
        return False

    def __hash__(self) -> int:
        return hash(self.value)

    def __lt__(self, other: Any) -> bool:
        if isinstance(other, IsoTimestamp):
            return self.value < other.value
        return NotImplemented
