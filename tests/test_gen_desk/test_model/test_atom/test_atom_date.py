"""Path: tests/test_gen_desk/test_model/test_atom/test_atom_date.py

Comprehensive unit, regression, and property-based test suite for gda.model.atom.date.

Operational Role:
    Verifies DateString and IsoTimestamp format validation, strict rejection of
    unnormalized outer whitespace, Gregorian calendar day bounds on ISO dates,
    string equality, full @total_ordering (<, <=, >, >=), frozen immutability,
    and introspection invariants.
"""

from __future__ import annotations

from dataclasses import FrozenInstanceError
from typing import Any

import pytest
from hypothesis import given
from pydantic import ValidationError
from tests.test_gen_desk.test_model.test_atom.conftest import INVALID_NON_STRING_VALUES
from tests.test_gen_desk.test_model.test_atom.strategies import (
    st_iso_date_strings,
    st_utc_timestamp_strings,
)

from gen_desk.core.dates import utc_now_iso
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.date import DateString, IsoTimestamp

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Representative valid instantiation for DateString and IsoTimestamp.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
@pytest.mark.parametrize(
    "valid_date",
    ["1880", "1880-05", "1880-05-14", "1880-02-29", "14 APR 1865", "ABT 1850", "BEF 1900"],
)
def test_date_string_valid_instantiation(valid_date: str) -> None:
    """Verify DateString preserves canonical genealogical date expressions."""
    ds = DateString(valid_date)
    assert ds.value == valid_date
    assert str(ds) == valid_date
    assert repr(ds) == f"DateString(value={valid_date!r})"


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: IsoTimestamp instantiation, Hypothesis properties, equality, total ordering.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.parametrize(
    "valid_ts",
    [
        "2026-10-16T08:57:00Z",
        "2026-10-16T08:57:00.123456Z",
        "2026-10-16T08:57:00-04:00",
    ],
)
def test_iso_timestamp_valid_instantiation(valid_ts: str) -> None:
    """Verify IsoTimestamp accepts valid canonical UTC and offset timestamps."""
    ts = IsoTimestamp(valid_ts)
    assert ts.value == valid_ts
    assert str(ts) == valid_ts
    assert repr(ts) == f"IsoTimestamp(value={valid_ts!r})"


@pytest.mark.unit
def test_iso_timestamp_accepts_utc_now_iso() -> None:
    """Verify IsoTimestamp integrates cleanly with utc_now_iso."""
    now_str = utc_now_iso()
    ts = IsoTimestamp(now_str)
    assert ts.value == now_str


@pytest.mark.unit
@given(raw_date=st_iso_date_strings)
def test_date_string_hypothesis_accepts_all_valid_iso_dates(raw_date: str) -> None:
    """Verify DateString accepts every Hypothesis-generated canonical ISO date."""
    assert DateString(raw_date).value == raw_date


@pytest.mark.unit
@given(raw_ts=st_utc_timestamp_strings)
def test_iso_timestamp_hypothesis_accepts_all_valid_utc_timestamps(raw_ts: str) -> None:
    """Verify IsoTimestamp accepts every Hypothesis-generated UTC timestamp."""
    assert IsoTimestamp(raw_ts).value == raw_ts


@pytest.mark.unit
def test_temporal_atoms_equality_hashing_and_full_total_ordering(
    sample_date_string: DateString,
    sample_iso_timestamp: IsoTimestamp,
) -> None:
    """Verify raw string equality, hashing, and full @total_ordering (<, <=, >, >=)."""
    d1 = DateString("1850-01-01")
    d2 = DateString("1880-05-14")
    d3 = DateString("1880-05-14")

    assert d2 == d3
    assert d2 == "1880-05-14"
    assert (d2 == 1880) is False
    assert hash(d2) == hash(d3) == hash("1880-05-14")
    assert d1 < d2
    assert d1 <= d2 <= d3
    assert d2 > d1
    assert d3 >= d2 >= d1
    assert sample_date_string == "14 APR 1865"

    t1 = IsoTimestamp("2026-10-16T10:00:00Z")
    t2 = sample_iso_timestamp
    t3 = IsoTimestamp("2026-10-16T12:00:00Z")

    assert t2 == t3
    assert t2 == "2026-10-16T12:00:00Z"
    assert (t2 == 123) is False
    assert hash(t2) == hash(t3) == hash("2026-10-16T12:00:00Z")
    assert t1 < t2
    assert t1 <= t2 <= t3
    assert t2 > t1
    assert t3 >= t2 >= t1

    with pytest.raises(TypeError):
        _ = d1 < "1880-05-14"
    with pytest.raises(TypeError):
        _ = t1 < "2026-10-16T12:00:00Z"


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Empty, padded, impossible calendar dates, malformed timestamps, non-str.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    "invalid_date",
    [
        "",
        " ",
        "\t\n",
        " 1880",
        "1880 ",
        " 12 MAY 1880 ",
        "\t1880-05-14\n",
        "1880-02-30",
        "1881-02-29",
        "1900-04-31",
        "1880-13-01",
    ],
)
def test_date_string_empty_padded_or_impossible_calendar_raises_format_error(
    invalid_date: str,
) -> None:
    """Verify DateString raises ModelFormatError on empty, padded, or impossible ISO dates."""
    with pytest.raises(ModelFormatError, match="Invalid DateString"):
        DateString(invalid_date)


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize("bad_type", INVALID_NON_STRING_VALUES)
def test_date_string_non_string_raises_error(bad_type: Any) -> None:
    """Verify DateString rejects non-string inputs without coercion."""
    with pytest.raises((ModelFormatError, ValidationError, TypeError)):
        DateString(bad_type)


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    "invalid_ts",
    [
        "",
        " ",
        "2026-10-16",
        "2026-10-16 08:57:00Z",
        " 2026-10-16T08:57:00Z",
        "2026-10-16T08:57:00Z ",
        "not-a-timestamp",
    ],
)
def test_iso_timestamp_invalid_syntax_raises_format_error(invalid_ts: str) -> None:
    """Verify IsoTimestamp rejects malformed or whitespace-padded strings."""
    with pytest.raises(ModelFormatError, match="Invalid IsoTimestamp"):
        IsoTimestamp(invalid_ts)


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize("bad_type", INVALID_NON_STRING_VALUES)
def test_iso_timestamp_non_string_raises_error(bad_type: Any) -> None:
    """Verify IsoTimestamp rejects non-string inputs without coercion."""
    with pytest.raises((ModelFormatError, ValidationError, TypeError)):
        IsoTimestamp(bad_type)


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Frozen immutability and IntrospectableMixin help discovery.
# ==============================================================================


@pytest.mark.integrity
@pytest.mark.unit
def test_temporal_atoms_immutability_and_introspection(
    sample_date_string: DateString,
    sample_iso_timestamp: IsoTimestamp,
) -> None:
    """Verify DateString and IsoTimestamp are frozen and expose .help()."""
    with pytest.raises((FrozenInstanceError, TypeError, AttributeError)):
        sample_date_string.value = "1900"
    with pytest.raises((FrozenInstanceError, TypeError, AttributeError)):
        sample_iso_timestamp.value = "2026-10-16T00:00:00Z"

    assert "DateString" in (sample_date_string.help(as_str=True) or "")
    assert "IsoTimestamp" in (sample_iso_timestamp.help(as_str=True) or "")
