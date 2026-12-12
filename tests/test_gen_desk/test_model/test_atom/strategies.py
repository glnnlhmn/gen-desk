"""Path: tests/test_gen_desk/test_model/test_atom/strategies.py

Reusable Hypothesis property-testing strategies for gda.model.atom primitives.

Operational Role:
    Composes Tier-0 strategies from test_core/strategies.py and
    test_util/strategies.py into domain-valid and boundary-violating
    generators for atomic value objects (years, geo coordinates, scalars,
    genders, dates, timestamps, AtomIDs, and UUIDv4s).
"""

from __future__ import annotations

from hypothesis import strategies as st
from tests.test_gen_desk.test_core.strategies import iso_date_strings, utc_timestamps
from tests.test_gen_desk.test_util.strategies import st_valid_uuid_v4

from gen_desk.core.constants import (
    GENDER_CODES,
    MAX_CONFIDENCE_SCORE,
    MAX_HISTORICAL_YEAR,
    MAX_LATITUDE,
    MAX_LONGITUDE,
    MAX_QUAY_SCORE,
    MIN_AHNENTAFEL,
    MIN_CONFIDENCE_SCORE,
    MIN_HISTORICAL_YEAR,
    MIN_LATITUDE,
    MIN_LONGITUDE,
    MIN_QUAY_SCORE,
)
from gen_desk.core.enums import SmartIDPrefix

__version__ = "1.0.1+build.1"

__all__ = [
    "st_atom_id_strings",
    "st_confidence_values",
    "st_gender_codes",
    "st_historical_years",
    "st_iso_date_strings",
    "st_latitude_values",
    "st_longitude_values",
    "st_out_of_range_years",
    "st_positive_ahnentafel",
    "st_quay_values",
    "st_utc_timestamp_strings",
    "st_uuid_v4_strings",
]

st_historical_years: st.SearchStrategy[int] = st.integers(
    min_value=MIN_HISTORICAL_YEAR,
    max_value=MAX_HISTORICAL_YEAR,
)

st_out_of_range_years: st.SearchStrategy[int] = st.one_of(
    st.integers(min_value=-1000, max_value=MIN_HISTORICAL_YEAR - 1),
    st.integers(min_value=MAX_HISTORICAL_YEAR + 1, max_value=9999),
)

st_latitude_values: st.SearchStrategy[float] = st.floats(
    min_value=MIN_LATITUDE,
    max_value=MAX_LATITUDE,
    allow_nan=False,
    allow_infinity=False,
)

st_longitude_values: st.SearchStrategy[float] = st.floats(
    min_value=MIN_LONGITUDE,
    max_value=MAX_LONGITUDE,
    allow_nan=False,
    allow_infinity=False,
)

st_quay_values: st.SearchStrategy[int] = st.integers(
    min_value=MIN_QUAY_SCORE,
    max_value=MAX_QUAY_SCORE,
)

st_confidence_values: st.SearchStrategy[float] = st.floats(
    min_value=MIN_CONFIDENCE_SCORE,
    max_value=MAX_CONFIDENCE_SCORE,
    allow_nan=False,
    allow_infinity=False,
)

st_positive_ahnentafel: st.SearchStrategy[int] = st.integers(
    min_value=MIN_AHNENTAFEL,
    max_value=10_000,
)

st_gender_codes: st.SearchStrategy[str] = st.sampled_from(sorted(GENDER_CODES))

st_atom_id_strings: st.SearchStrategy[str] = st.builds(
    lambda pfx, seq: f"{pfx.value}-{seq:06d}",
    st.sampled_from(list(SmartIDPrefix)),
    st.integers(min_value=1, max_value=999_999),
)

st_iso_date_strings: st.SearchStrategy[str] = iso_date_strings()
st_utc_timestamp_strings: st.SearchStrategy[str] = utc_timestamps()
st_uuid_v4_strings: st.SearchStrategy[str] = st_valid_uuid_v4
