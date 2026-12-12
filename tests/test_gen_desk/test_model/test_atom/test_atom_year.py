"""Path: tests/test_gen_desk/test_model/test_atom/test_atom_year.py

Comprehensive unit, regression, and property-based test suite for gda.model.atom.year.

Operational Role:
    Verifies valid calendar year ranges (1000..2100), range error rejections,
    strict type enforcement (rejecting bool/str/float), cross-subclass
    lifecycle ordering (BirthYear <= DeathYear), raw integer equality,
    hashability, immutability, and introspection via public APIs only.
"""

from __future__ import annotations

from dataclasses import FrozenInstanceError
from typing import Any

import pytest
from hypothesis import given
from tests.test_gen_desk.test_model.test_atom.conftest import INVALID_NON_NUMERIC_VALUES
from tests.test_gen_desk.test_model.test_atom.strategies import (
    st_historical_years,
    st_out_of_range_years,
)

from gen_desk.core.errors import ModelFormatError, ModelRangeError
from gen_desk.model.atom.year import BirthYear, DeathYear, HistoricalYear

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Representative valid calendar year construction across 1000..2100.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
@pytest.mark.parametrize("year_val", [1000, 1492, 1776, 1880, 1945, 2026, 2100])
def test_historical_year_valid_boundaries(year_val: int) -> None:
    """Verify HistoricalYear instantiates across the supported 1000..2100 range."""
    year = HistoricalYear(year_val)
    assert year.value == year_val
    assert int(year) == year_val
    assert str(year) == str(year_val)
    assert repr(year) == f"HistoricalYear(value={year_val})"


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Subclasses, cross-lifecycle ordering, Hypothesis valid years, hashing.
# ==============================================================================


@pytest.mark.unit
@given(year_val=st_historical_years)
def test_historical_year_hypothesis_accepts_in_range_years(year_val: int) -> None:
    """Verify HistoricalYear accepts every Hypothesis-generated year in 1000..2100."""
    assert HistoricalYear(year_val).value == year_val


@pytest.mark.unit
def test_birth_and_death_year_subclasses(
    sample_birth_year: BirthYear,
    sample_death_year: DeathYear,
) -> None:
    """Verify BirthYear and DeathYear specialize HistoricalYear and support lifecycle ordering."""
    assert isinstance(sample_birth_year, HistoricalYear)
    assert isinstance(sample_death_year, HistoricalYear)
    assert repr(sample_birth_year) == "BirthYear(value=1844)"
    assert repr(sample_death_year) == "DeathYear(value=1912)"

    assert sample_birth_year < sample_death_year
    assert sample_birth_year <= sample_death_year
    assert sample_death_year > sample_birth_year
    assert sample_death_year >= sample_birth_year
    assert BirthYear(1900) <= DeathYear(1900)
    assert BirthYear(1900) == DeathYear(1900)


@pytest.mark.unit
def test_historical_year_ordering_equality_and_hashing() -> None:
    """Verify comparison ordering, raw int equality, hashing, and non-atom mismatch handling."""
    y1 = HistoricalYear(1850)
    y2 = HistoricalYear(1880)
    y3 = HistoricalYear(1880)

    assert y1 < y2
    assert y2 <= y3
    assert y2 == y3
    assert y2 == 1880
    assert (y2 == True) is False  # noqa: E712
    assert (y2 == "1880") is False
    assert hash(y2) == hash(y3) == hash(1880)
    with pytest.raises(TypeError):
        _ = y1 < 1880


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Out-of-bounds years (including Hypothesis) and strict type rejections.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@given(invalid_year=st_out_of_range_years)
def test_historical_year_out_of_bounds_raises_range_error(invalid_year: int) -> None:
    """Verify HistoricalYear raises ModelRangeError for any year outside 1000..2100."""
    with pytest.raises(ModelRangeError, match="out of range. Must be between 1000 and 2100"):
        HistoricalYear(invalid_year)


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize("bad_type", [*INVALID_NON_NUMERIC_VALUES, 1880.0, 1950.5])
def test_historical_year_non_int_or_bool_raises_error(bad_type: Any) -> None:
    """Verify HistoricalYear strictly rejects booleans, floats, and strings without coercion."""
    with pytest.raises((ModelFormatError, TypeError, ValueError)):
        HistoricalYear(bad_type)


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Frozen immutability and IntrospectableMixin help discovery.
# ==============================================================================


@pytest.mark.integrity
@pytest.mark.unit
def test_historical_year_immutability_and_introspection(sample_birth_year: BirthYear) -> None:
    """Verify BirthYear is frozen and exposes .help()."""
    with pytest.raises((FrozenInstanceError, TypeError, AttributeError)):
        sample_birth_year.value = 1900
    assert "BirthYear" in (sample_birth_year.help(as_str=True) or "")
