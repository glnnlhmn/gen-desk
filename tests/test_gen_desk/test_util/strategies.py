"""Path: tests/test_gen_desk/test_util/strategies.py

Reusable Hypothesis strategies for gda.util identifier and text test suites.
"""

from __future__ import annotations

import re

from hypothesis import strategies as st

from gen_desk.core.enums import SmartIDPrefix

__version__ = "1.0.1+build.1"

__all__ = [
    "is_canonical_smart_id",
    "is_canonical_uuid_v4",
    "st_bad_prefix_smart_ids",
    "st_malformed_smart_ids",
    "st_malformed_uuid_v4s",
    "st_polluted_valid_smart_ids",
    "st_short_or_bad_digit_smart_ids",
    "st_symbol_corrupted_smart_ids",
    "st_uppercase_uuid_v4",
    "st_valid_smart_prefix",
    "st_valid_smart_sequence",
    "st_valid_uuid_v4",
    "st_whitespace_polluted_uuid_v4",
    "st_wrapped_or_unhyphenated_uuids",
    "st_wrong_version_or_variant_uuids",
]

# Canonical SmartID format: registered 3-letter prefix + "-" + 6+ ASCII digits (sequence >= 1).
_VALID_PREFIX_VALUES: frozenset[str] = frozenset(member.value for member in SmartIDPrefix)
_VALID_SMART_ID_RE: re.Pattern[str] = re.compile(
    rf"^(?:{'|'.join(sorted(_VALID_PREFIX_VALUES))})-[0-9]{{6,}}$"
)

# Canonical lowercase RFC 4122 UUIDv4: 8-4-4-4-12 hex, version nibble 4, variant nibble [89ab].
_VALID_UUID_V4_RE: re.Pattern[str] = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
)


def is_canonical_smart_id(candidate: str) -> bool:
    """Return True only when candidate is a canonical SmartID with sequence >= 1."""
    if _VALID_SMART_ID_RE.fullmatch(candidate) is None:
        return False
    return int(candidate.split("-", 1)[1]) >= 1


def is_canonical_uuid_v4(candidate: str) -> bool:
    """Return True only when candidate is a canonical lowercase RFC 4122 UUIDv4 string."""
    return _VALID_UUID_V4_RE.fullmatch(candidate) is not None


# ==========================================================================
# SmartID Strategies
# ==========================================================================

st_valid_smart_prefix: st.SearchStrategy[SmartIDPrefix] = st.sampled_from(list(SmartIDPrefix))
st_valid_smart_sequence: st.SearchStrategy[int] = st.integers(min_value=1, max_value=9_999_999)

# Punctuation/symbol prefixes and wrong or missing separators (e.g., "%!000001", "WR#0001").
st_symbol_corrupted_smart_ids: st.SearchStrategy[str] = st.builds(
    lambda pfx, sep, num: f"{pfx}{sep}{num}",
    st.text(alphabet="%!@#$^&*()_+=/\\?~WR12", min_size=1, max_size=4),
    st.sampled_from(["", "#", "_", "/", ":", " ", "-", "--"]),
    st.text(alphabet="0123456789", min_size=1, max_size=8),
).filter(lambda s: not is_canonical_smart_id(s))

# Unknown or wrong-length uppercase prefixes with digits (e.g., "PR-1", "ZZZ-000001").
st_bad_prefix_smart_ids: st.SearchStrategy[str] = st.builds(
    lambda pfx, num: f"{pfx}-{num}",
    st.text(alphabet="ABCDEFGHIJKLMNOPQRSTUVWXYZ", min_size=1, max_size=5).filter(
        lambda p: p not in _VALID_PREFIX_VALUES
    ),
    st.text(alphabet="0123456789", min_size=1, max_size=8),
)

# Valid prefix with fewer than 6 digits or non-digit payload (e.g., "IND-1", "LOC-12345").
st_short_or_bad_digit_smart_ids: st.SearchStrategy[str] = st.one_of(
    st.builds(
        lambda pfx, digits: f"{pfx.value}-{digits}",
        st_valid_smart_prefix,
        st.text(alphabet="0123456789", min_size=0, max_size=5),
    ),
    st.builds(
        lambda pfx, tail: f"{pfx.value}-{tail}",
        st_valid_smart_prefix,
        st.text(alphabet="0123456789abcXYZ-_# .", min_size=6, max_size=10).filter(
            lambda t: not t.isascii() or not t.isdigit()
        ),
    ),
)

# Case and leading/trailing whitespace pollution around otherwise valid SmartIDs.
st_polluted_valid_smart_ids: st.SearchStrategy[str] = st.one_of(
    st.builds(
        lambda pfx, seq: f"{pfx.value.lower()}-{seq:06d}",
        st_valid_smart_prefix,
        st_valid_smart_sequence,
    ),
    st.builds(
        lambda lead, pfx, seq, trail: f"{lead}{pfx.value}-{seq:06d}{trail}",
        st.sampled_from([" ", "\t", "\n", "  "]),
        st_valid_smart_prefix,
        st_valid_smart_sequence,
        st.sampled_from(["", " ", "\n"]),
    ),
    st.builds(
        lambda pfx, seq, trail: f"{pfx.value}-{seq:06d}{trail}",
        st_valid_smart_prefix,
        st_valid_smart_sequence,
        st.sampled_from([" ", "\t", "\n", "  "]),
    ),
)

# Combined adversarial strategy covering structured non-standard SmartID shapes.
st_malformed_smart_ids: st.SearchStrategy[str] = st.one_of(
    st_symbol_corrupted_smart_ids,
    st_bad_prefix_smart_ids,
    st_short_or_bad_digit_smart_ids,
    st_polluted_valid_smart_ids,
)


# ==========================================================================
# UUIDv4 (SourceID) Strategies
# ==========================================================================

st_valid_uuid_v4: st.SearchStrategy[str] = st.uuids(version=4).map(str)

# Uppercase variants of otherwise valid UUIDv4 strings (must be rejected; no silent .lower()).
st_uppercase_uuid_v4: st.SearchStrategy[str] = st_valid_uuid_v4.map(str.upper).filter(
    lambda s: any(ch in "ABCDEF" for ch in s)
)

# Leading/trailing whitespace pollution around otherwise valid UUIDv4 strings.
st_whitespace_polluted_uuid_v4: st.SearchStrategy[str] = st.one_of(
    st.builds(
        lambda lead, u, trail: f"{lead}{u}{trail}",
        st.sampled_from([" ", "\t", "\n", "  "]),
        st_valid_uuid_v4,
        st.sampled_from(["", " ", "\n"]),
    ),
    st.builds(
        lambda u, trail: f"{u}{trail}",
        st_valid_uuid_v4,
        st.sampled_from([" ", "\t", "\n", "  "]),
    ),
)

# Valid 8-4-4-4-12 hex structure with wrong version nibble (!= 4) or wrong variant nibble (!= 89ab).
st_wrong_version_or_variant_uuids: st.SearchStrategy[str] = st.one_of(
    st.uuids(version=1).map(str),
    st.uuids(version=3).map(str),
    st.uuids(version=5).map(str),
    st.builds(
        lambda u, bad_var: f"{u[:19]}{bad_var}{u[20:]}",
        st_valid_uuid_v4,
        st.sampled_from(["0", "1", "2", "3", "4", "5", "6", "7", "c", "d", "e", "f"]),
    ),
)

# Non-canonical wrappers and unhyphenated 32-char hex representations.
st_wrapped_or_unhyphenated_uuids: st.SearchStrategy[str] = st.one_of(
    st_valid_uuid_v4.map(lambda u: f"{{{u}}}"),
    st_valid_uuid_v4.map(lambda u: f"urn:uuid:{u}"),
    st_valid_uuid_v4.map(lambda u: u.replace("-", "")),
)

# Combined adversarial strategy covering structured non-standard UUIDv4 shapes.
st_malformed_uuid_v4s: st.SearchStrategy[str] = st.one_of(
    st_uppercase_uuid_v4,
    st_whitespace_polluted_uuid_v4,
    st_wrong_version_or_variant_uuids,
    st_wrapped_or_unhyphenated_uuids,
)
