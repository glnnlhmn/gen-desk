"""Path: tests/test_gen_desk/test_model/test_base/strategies.py

Reusable Hypothesis property-testing strategies for gda.model.base composites.

Operational Role:
    Composes atom strategies from test_atom/strategies.py into generators for
    composite value objects (Age, Coordinates, Address, EventDate, AuditStamp,
    and clean non-blank text tokens) used across base model round-trip and
    invariant tests.
"""

from __future__ import annotations

from hypothesis import strategies as st
from tests.test_gen_desk.test_model.test_atom.strategies import (
    st_iso_date_strings,
    st_latitude_values,
    st_longitude_values,
    st_utc_timestamp_strings,
)

from gen_desk.model.atom.date import DateString, IsoTimestamp
from gen_desk.model.base.address import Address
from gen_desk.model.base.age import Age
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.base.geo import Coordinates

__version__ = "1.0.1+build.1"

__all__ = [
    "st_addresses",
    "st_ages",
    "st_audit_stamps",
    "st_coordinates",
    "st_exact_event_dates",
    "st_non_blank_text",
]

st_non_blank_text: st.SearchStrategy[str] = st.text(
    alphabet=st.characters(
        whitelist_categories=("L", "N", "Zs"), min_codepoint=32, max_codepoint=255
    ),
    min_size=1,
    max_size=40,
).filter(lambda s: bool(s.strip()))

st_coordinates: st.SearchStrategy[Coordinates] = st.builds(
    Coordinates.create,
    latitude=st_latitude_values,
    longitude=st_longitude_values,
)

st_ages: st.SearchStrategy[Age] = st.builds(
    lambda y, m, d: Age(years=y, months=m, days=d),
    st.integers(min_value=0, max_value=120),
    st.one_of(st.none(), st.integers(min_value=0, max_value=11)),
    st.one_of(st.none(), st.integers(min_value=0, max_value=31)),
)

st_addresses: st.SearchStrategy[Address] = st.builds(
    Address.create,
    address_line_1=st_non_blank_text,
    city=st.one_of(st.none(), st_non_blank_text),
    state=st.one_of(st.none(), st_non_blank_text),
    postal_code=st.one_of(st.none(), st_non_blank_text),
)

st_exact_event_dates: st.SearchStrategy[EventDate] = st.builds(
    lambda raw: EventDate(date=DateString(raw)),
    st_iso_date_strings,
)


@st.composite
def st_audit_stamps(draw: st.DrawFn) -> AuditStamp:
    """Generate a valid AuditStamp where updated_at >= created_at."""
    ts1 = draw(st_utc_timestamp_strings)
    ts2 = draw(st_utc_timestamp_strings)
    first, second = (ts1, ts2) if ts1 <= ts2 else (ts2, ts1)
    return AuditStamp(
        created_at=IsoTimestamp(first),
        updated_at=IsoTimestamp(second),
    )
