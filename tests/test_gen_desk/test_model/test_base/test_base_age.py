"""Path: tests/test_gen_desk/test_model/test_base/test_base_age.py

Comprehensive unit, regression, and property-based test suite for gda.model.base.age.

Operational Role:
    Verifies Age unit formatting, verbatim raw_text fallback, ModelRangeError
    bounds (years >= 0, months 0..11, days 0..31), strict mode bool/str
    rejection, .create() factory, dict/JSON round-trips, immutability, and
    introspection with 100% statement and branch coverage.
"""

from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest
from hypothesis import given
from pydantic import ValidationError
from tests.test_gen_desk.test_model.test_base.strategies import st_ages

from gen_desk.core.errors import ModelFormatError, ModelRangeError
from gen_desk.model.base.age import Age

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Single smoke check for full numeric Age formatting and representations.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_age_full_numeric_units() -> None:
    """Verify Age with years, months, and days formats correctly."""
    age = Age(years=72, months=4, days=12, raw_text="72y 4m 12d")
    assert age.years == 72
    assert age.months == 4
    assert age.days == 12
    assert age.raw_text == "72y 4m 12d"
    assert age.formatted_age == "72y 4m 12d"
    assert str(age) == "72y 4m 12d"
    assert repr(age) == "Age(raw_text='72y 4m 12d', years=72, months=4, days=12)"


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Partial units, raw_text fallback, .create(), and dict/JSON round-trips.
# ==============================================================================


@pytest.mark.unit
def test_age_partial_units_and_raw_text_fallback() -> None:
    """Verify Age formats partial numeric units and falls back to trimmed raw_text."""
    assert str(Age(years=45)) == "45y"
    assert str(Age(months=6, days=3)) == "6m 3d"
    assert str(Age(raw_text="  about 30 years  ")) == "about 30 years"


@pytest.mark.unit
def test_age_create_factory_and_serialization_roundtrip() -> None:
    """Verify Age.create() trims raw_text and round-trips losslessly via dict and JSON."""
    created = Age.create(raw_text="  72y 4m  ", years=72, months=4)
    assert created.raw_text == "72y 4m"
    assert created.to_dict() == {"raw_text": "72y 4m", "years": 72, "months": 4}
    assert Age.from_dict(created.to_dict()) == created
    assert Age.from_json(created.to_json()) == created

    blank_raw = Age.create(raw_text="   ", years=10)
    assert blank_raw.raw_text is None
    assert blank_raw.to_dict() == {"years": 10}

    assert Age(raw_text="infant").to_dict() == {"raw_text": "infant"}


@pytest.mark.unit
@given(age=st_ages)
def test_age_hypothesis_json_roundtrip(age: Age) -> None:
    """Verify every Hypothesis-generated Age round-trips losslessly via JSON."""
    assert Age.from_json(age.to_json()) == age


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Empty record, ModelRangeError bounds, strict mode, and bad payloads.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_age_empty_or_whitespace_only_raises_format_error() -> None:
    """Verify Age raises ModelFormatError when completely unpopulated or blank raw_text."""
    with pytest.raises(ModelFormatError, match="must specify raw_text or at least one of"):
        Age()

    with pytest.raises(ModelFormatError, match="must specify raw_text or at least one of"):
        Age(raw_text="   ")


@pytest.mark.unit
@pytest.mark.regression
def test_age_out_of_bounds_raises_range_error() -> None:
    """Verify Age raises ModelRangeError on negative years or out-of-range months/days."""
    with pytest.raises(ModelRangeError, match="cannot be negative"):
        Age(years=-1)

    for bad_month in (-1, 12, 100):
        with pytest.raises(ModelRangeError, match="must be between 0 and 11"):
            Age(months=bad_month)

    for bad_day in (-1, 32, 100):
        with pytest.raises(ModelRangeError, match="must be between 0 and 31"):
            Age(days=bad_day)


@pytest.mark.unit
@pytest.mark.regression
def test_age_strict_mode_and_deserialization_errors() -> None:
    """Verify strict=True rejects booleans/strings and from_dict/from_json reject bad inputs."""
    with pytest.raises(ValidationError):
        Age(years=True)

    with pytest.raises(ValidationError):
        Age(years="50")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="Age payload must be a dictionary"):
        Age.from_dict("not-a-dict")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="Failed to parse Age JSON"):
        Age.from_json("{bad-json")


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Frozen immutability and IntrospectableMixin help discovery.
# ==============================================================================


@pytest.mark.integrity
@pytest.mark.unit
def test_age_immutability_and_introspection() -> None:
    """Verify Age is frozen and renders .help()."""
    age = Age(years=50)
    with pytest.raises((FrozenInstanceError, TypeError, AttributeError)):
        age.years = 51

    help_text = age.help(as_str=True)
    assert help_text is not None
    assert "=== Age Public Directory ===" in help_text
    assert "formatted_age" in help_text
