"""Path: tests/test_gen_desk/test_model/test_base/test_base_date.py

Comprehensive unit, regression, and property-based test suite for gda.model.base.date.

Operational Role:
    Verifies EventDate approximation modifiers, BETWEEN range bounds (both ISO
    chronological ordering and non-ISO GEDCOM expressions), GEDCOM prefix
    parsing in .create(), serialization round-trips, TimePeriod full
    (year, month, day) sequence validation, and immutability with 100% coverage.
"""

from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest
from hypothesis import given
from pydantic import ValidationError
from tests.test_gen_desk.test_model.test_base.strategies import st_exact_event_dates

from gen_desk.core.enums.date import DateModifier
from gen_desk.core.errors import ModelFormatError, ModelRangeError
from gen_desk.model.atom.date import DateString
from gen_desk.model.base.date import EventDate, TimePeriod

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Single smoke check verifying EXACT, ABOUT, and BETWEEN EventDate formatting.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_event_date_exact_about_and_between_formatting() -> None:
    """Verify EventDate instantiates and formats EXACT, ABOUT, and BETWEEN dates."""
    exact = EventDate(date=DateString("1880-05-14"))
    assert str(exact) == "1880-05-14"
    assert (
        repr(exact)
        == f"EventDate(date=DateString(value='1880-05-14'), modifier={DateModifier.EXACT})"
    )

    abt = EventDate(date=DateString("1880"), modifier=DateModifier.ABOUT)
    assert str(abt) == "ABT 1880"

    bet = EventDate(
        date=DateString("1880-01-01"),
        modifier=DateModifier.BETWEEN,
        end_date=DateString("1880-12-31"),
    )
    assert str(bet) == "BET 1880-01-01 AND 1880-12-31"
    assert "end_date=DateString(value='1880-12-31')" in repr(bet)


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: .create() GEDCOM parsing, non-ISO BETWEEN, TimePeriod, and round-trips.
# ==============================================================================


@pytest.mark.unit
def test_event_date_create_factory_parses_prefixes_atoms_and_gedcom_between() -> None:
    """Verify EventDate.create() parses inline GEDCOM modifiers and non-ISO BETWEEN dates."""
    parsed_abt = EventDate.create("ABT 1850")
    assert parsed_abt.modifier == DateModifier.ABOUT
    assert parsed_abt.date == DateString("1850")

    parsed_circa = EventDate.create("circa 1865-04")
    assert parsed_circa.modifier == DateModifier.ABOUT
    assert parsed_circa.date == DateString("1865-04")

    from_atom = EventDate.create(DateString("1870"), modifier="BEF")
    assert from_atom.modifier == DateModifier.BEFORE

    none_mod = EventDate.create("1875", modifier=None, end_date="   ")
    assert none_mod.modifier == DateModifier.EXACT
    assert none_mod.end_date is None

    same_bet = EventDate.create("1880", modifier="BET", end_date="1880")
    assert str(same_bet) == "BET 1880 AND 1880"
    assert EventDate.from_dict("1880") == EventDate.create("1880")

    # Non-ISO GEDCOM expressions with BETWEEN must not crash ISO part parsing.
    gedcom_bet = EventDate.create("14 APR 1865", modifier="BET", end_date="20 MAY 1865")
    assert str(gedcom_bet) == "BET 14 APR 1865 AND 20 MAY 1865"
    assert EventDate.from_json(gedcom_bet.to_json()) == gedcom_bet

    non_mod_prefix = EventDate.create("NOT_A_MOD 1842")
    assert non_mod_prefix.modifier == DateModifier.EXACT
    assert non_mod_prefix.date == DateString("NOT_A_MOD 1842")


@pytest.mark.unit
@given(ev=st_exact_event_dates)
def test_event_date_hypothesis_json_roundtrip(ev: EventDate) -> None:
    """Verify every Hypothesis-generated EventDate round-trips losslessly via JSON."""
    assert EventDate.from_json(ev.to_json()) == ev


@pytest.mark.unit
def test_time_period_creation_formatting_and_roundtrip(
    event_date_1850: EventDate,
    event_date_1910: EventDate,
) -> None:
    """Verify TimePeriod creation, open-ended bounds, and dict/JSON round-trip."""
    span = TimePeriod.create(start_date="1850", end_date="1910")
    assert span.start_date == event_date_1850
    assert span.end_date == event_date_1910
    assert span.is_bounded is True
    assert str(span) == "1850 - 1910"
    assert "TimePeriod(" in repr(span)
    assert TimePeriod.from_dict(span.to_dict()) == span
    assert TimePeriod.from_json(span.to_json()) == span
    assert (
        TimePeriod.from_dict({"start_date": event_date_1850, "end_date": event_date_1910}) == span
    )

    start_only = TimePeriod.create(start_date=event_date_1850)
    assert start_only.is_bounded is False
    assert str(start_only) == "from 1850"
    assert TimePeriod.from_dict(start_only.to_dict()) == start_only

    end_only = TimePeriod.create(end_date=event_date_1910)
    assert end_only.is_bounded is False
    assert str(end_only) == "until 1910"
    assert TimePeriod.from_dict(end_only.to_dict()) == end_only

    # Non-ISO GEDCOM endpoints in TimePeriod must also succeed cleanly.
    gedcom_span = TimePeriod.create(start_date="14 APR 1865", end_date="20 MAY 1865")
    assert str(gedcom_span) == "14 APR 1865 - 20 MAY 1865"


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: BETWEEN invariants, chronological inversions, and bad dict/JSON payloads.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_event_date_validation_and_deserialization_errors() -> None:
    """Verify EventDate enforces BETWEEN invariants, chronological order, and input types."""
    with pytest.raises(ModelFormatError, match="modifier BETWEEN requires an end_date"):
        EventDate(date=DateString("1880"), modifier=DateModifier.BETWEEN)

    with pytest.raises(ModelFormatError, match="end_date is only valid when modifier is BETWEEN"):
        EventDate(date=DateString("1880"), modifier=DateModifier.EXACT, end_date=DateString("1885"))

    with pytest.raises(ModelRangeError, match="cannot precede date"):
        EventDate(
            date=DateString("1885"), modifier=DateModifier.BETWEEN, end_date=DateString("1880")
        )

    with pytest.raises(ModelRangeError, match="cannot precede date"):
        EventDate.create("1880-08", modifier="BET", end_date="1880-02")

    with pytest.raises(ModelFormatError, match="'date' cannot be empty"):
        EventDate.create("   ")

    with pytest.raises(ModelFormatError, match="Invalid EventDate 'date' type"):
        EventDate.create(1880)  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="Invalid DateModifier value"):
        EventDate.create("1880", modifier="NOT_A_MOD")

    with pytest.raises(ModelFormatError, match="Invalid EventDate 'end_date' type"):
        EventDate.create("1880", modifier=DateModifier.BETWEEN, end_date=1885)  # type: ignore[arg-type]

    with pytest.raises(ValidationError):
        EventDate(date="1880")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="must be a dictionary or string"):
        EventDate.from_dict(123)  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="Missing required field 'date'"):
        EventDate.from_dict({})

    with pytest.raises(ModelFormatError, match="Failed to parse EventDate JSON"):
        EventDate.from_json("{bad")


@pytest.mark.unit
@pytest.mark.regression
def test_time_period_validation_and_deserialization_errors() -> None:
    """Verify TimePeriod rejects empty bounds, inverted dates, and bad payloads."""
    with pytest.raises(ModelFormatError, match="at least one boundary date"):
        TimePeriod()

    with pytest.raises(ModelRangeError, match="cannot precede inception date"):
        TimePeriod.create(start_date="1910", end_date="1850")

    with pytest.raises(ModelFormatError, match="must be a dictionary"):
        TimePeriod.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="Failed to parse TimePeriod JSON"):
        TimePeriod.from_json("{bad")


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Frozen immutability and IntrospectableMixin help discovery.
# ==============================================================================


@pytest.mark.integrity
@pytest.mark.unit
def test_date_composites_immutability_and_introspection(
    event_date_1850: EventDate,
    golden_time_period: TimePeriod,
) -> None:
    """Verify EventDate and TimePeriod are frozen and expose .help()."""
    with pytest.raises((FrozenInstanceError, TypeError, AttributeError)):
        event_date_1850.modifier = DateModifier.ABOUT
    with pytest.raises((FrozenInstanceError, TypeError, AttributeError)):
        golden_time_period.start_date = None

    assert "EventDate" in (event_date_1850.help(as_str=True) or "")
    assert "TimePeriod" in (golden_time_period.help(as_str=True) or "")
