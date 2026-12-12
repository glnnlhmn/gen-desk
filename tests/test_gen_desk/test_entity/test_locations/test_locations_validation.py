"""Path: tests/test_gen_desk/test_entity/test_locations/test_locations_validation.py

Unit, regression, and property-based test suite for location validation primitives.

Operational Role:
    Verifies URN conformity, segment depths, comma counts, display text parsing,
    and raw tuple hierarchy integrity across Patterns 1 through 7 using
    parametrized tables and Hypothesis property strategies.
"""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from hypothesis import given
from hypothesis import strategies as st

from gen_desk.core.enums.location import JurisdictionCategory
from gen_desk.core.errors import ModelFormatError
from gen_desk.entity.locations.errors import LocationHierarchyError
from gen_desk.entity.locations.validation import (
    valid_display_text,
    valid_hierarchy,
    valid_urn,
    validate_urn_tier_sequence,
)

__version__ = "1.0.1+build.1"

type _HierarchyNode = tuple[str, str | None, JurisdictionCategory, bool]

_ST_URN_SEGMENT = st.from_regex(r"[a-z0-9][a-z0-9_-]{0,12}", fullmatch=True)
_ST_DISPLAY_SEGMENT = st.from_regex(r"[A-Za-z][A-Za-z0-9 -]{0,14}", fullmatch=True).filter(
    lambda s: bool(s.strip())
)

_DEPTH_TO_CATEGORY: dict[int, JurisdictionCategory] = {
    1: JurisdictionCategory.COUNTRY,
    2: JurisdictionCategory.STATOID,
    3: JurisdictionCategory.COUNTY_EQUIVALENT,
    4: JurisdictionCategory.CIVIL_TOWNSHIP,
    5: JurisdictionCategory.MUNICIPALITY,
}


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Smoke checks for Pattern 1 URN, display text, and 5-tier tuple hierarchy.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_locations_validation_smoke_entrypoints() -> None:
    """Verify valid_urn, valid_display_text, and valid_hierarchy pass on canonical inputs."""
    assert valid_urn("urn:gda:loc:united_states", JurisdictionCategory.COUNTRY) is True
    assert valid_display_text("USA", JurisdictionCategory.COUNTRY) is True
    assert (
        valid_hierarchy(
            [
                ("LOC-000001", None, JurisdictionCategory.COUNTRY, False),
                ("LOC-000002", "LOC-000001", JurisdictionCategory.STATOID, False),
            ]
        )
        is True
    )


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Parametrized Patterns 1-7 and Hypothesis property tests for URN/display text.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.parametrize(
    ("urn", "category"),
    [
        ("urn:gda:loc:united_states", JurisdictionCategory.COUNTRY),
        ("urn:gda:loc:united_states:nh", JurisdictionCategory.STATOID),
        ("urn:gda:loc:united_states:nh:merrimack", JurisdictionCategory.COUNTY_EQUIVALENT),
        ("urn:gda:loc:united_states:nh:merrimack:bow", JurisdictionCategory.CIVIL_TOWNSHIP),
        ("urn:gda:loc:united_states:nh:merrimack:bow:center", JurisdictionCategory.MUNICIPALITY),
        ("urn:gda:loc:united_states:ca:los_angeles:los_angeles", JurisdictionCategory.MUNICIPALITY),
        ("urn:gda:loc:united_states:va:richmond", JurisdictionCategory.MUNICIPALITY),
        (
            "urn:gda:loc:united_states:nh:merrimack:bow:bow_mills",
            JurisdictionCategory.UNINCORPORATED_PLACE,
        ),
        ("urn:gda:loc:canada", "COUNTRY"),
        ("urn:gda:loc:canada", None),
    ],
    ids=[
        "pattern-1-country",
        "pattern-2-statoid",
        "pattern-3-county",
        "pattern-4-township",
        "pattern-5-municipality-d5",
        "pattern-6-municipality-d4",
        "pattern-7-municipality-d3",
        "pattern-5-unincorporated-d5",
        "string-category",
        "none-category",
    ],
)
def test_valid_urn_accepts_patterns_1_through_7(
    urn: str,
    category: JurisdictionCategory | str | None,
) -> None:
    """Verify valid_urn accepts all Pattern 1-7 URNs and category representations."""
    assert valid_urn(urn, category) is True


@pytest.mark.unit
@given(segments=st.lists(_ST_URN_SEGMENT, min_size=1, max_size=5))
def test_valid_urn_accepts_hypothesis_generated_tier_urns(segments: list[str]) -> None:
    """Verify valid_urn accepts any valid 1-to-5-segment URN paired with its tier category."""
    urn = "urn:gda:loc:" + ":".join(segments)
    category = _DEPTH_TO_CATEGORY[len(segments)]
    assert valid_urn(urn, category) is True
    assert valid_urn(urn, None) is True


@pytest.mark.unit
@pytest.mark.parametrize(
    ("display_text", "category"),
    [
        ("USA", JurisdictionCategory.COUNTRY),
        ("New Hampshire, USA", JurisdictionCategory.STATOID),
        ("New Hampshire, USA", "STATOID"),
        ("Merrimack County, New Hampshire, USA", JurisdictionCategory.COUNTY_EQUIVALENT),
        ("Bow, Merrimack County, New Hampshire, USA", JurisdictionCategory.CIVIL_TOWNSHIP),
        ("Center, Bow, Merrimack County, New Hampshire, USA", JurisdictionCategory.MUNICIPALITY),
        ("Richmond, Virginia, USA", JurisdictionCategory.MUNICIPALITY),
        ("Bow, Merrimack, NH, USA", None),
    ],
    ids=[
        "pattern-1-country",
        "pattern-2-statoid",
        "pattern-2-string-cat",
        "pattern-3-county",
        "pattern-4-township",
        "pattern-5-municipality",
        "pattern-7-independent-city",
        "none-category",
    ],
)
def test_valid_display_text_accepts_patterns_1_through_7(
    display_text: str,
    category: JurisdictionCategory | str | None,
) -> None:
    """Verify valid_display_text accepts all Pattern 1-7 comma-delimited strings."""
    assert valid_display_text(display_text, category) is True


@pytest.mark.unit
@given(parts=st.lists(_ST_DISPLAY_SEGMENT, min_size=1, max_size=5))
def test_valid_display_text_accepts_hypothesis_generated_paths(parts: list[str]) -> None:
    """Verify valid_display_text accepts any valid 1-to-5-tier comma-delimited path."""
    path_str = ", ".join(parts)
    category = _DEPTH_TO_CATEGORY[len(parts)]
    assert valid_display_text(path_str, category) is True
    assert valid_display_text(path_str, None) is True


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Empty/full/deprecated raw tuple hierarchies and legacy sequence helper.
# ==============================================================================


@pytest.mark.unit
def test_valid_hierarchy_and_tier_sequence_edge_cases() -> None:
    """Verify empty, 5-tier, deprecated-branch hierarchies and valid tier sequences."""
    assert valid_hierarchy([]) is True
    assert (
        valid_hierarchy(
            [
                ("LOC-000001", None, JurisdictionCategory.COUNTRY, False),
                ("LOC-000002", "LOC-000001", JurisdictionCategory.STATOID, False),
                ("LOC-000003", "LOC-000002", JurisdictionCategory.COUNTY_EQUIVALENT, False),
                ("LOC-000004", "LOC-000003", JurisdictionCategory.CIVIL_TOWNSHIP, False),
                ("LOC-000005", "LOC-000004", JurisdictionCategory.MUNICIPALITY, False),
                ("LOC-000006", "LOC-000004", JurisdictionCategory.MUNICIPALITY, False),
            ]
        )
        is True
    )
    assert (
        valid_hierarchy(
            [
                ("LOC-000001", None, JurisdictionCategory.COUNTRY, True),
                ("LOC-000002", "LOC-000001", JurisdictionCategory.STATOID, True),
            ]
        )
        is True
    )

    validate_urn_tier_sequence("USA", "NH", "Merrimack", "Bow", "Center")
    validate_urn_tier_sequence("USA", "NH", "Merrimack", None, "Center")
    validate_urn_tier_sequence("USA", "VA", None, None, "Richmond")


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Malformed URNs, bad display paths, corrupt hierarchy tuples, bad sequences.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("urn", "category", "match_pattern"),
    [
        ("urn:gda:loc:usa", "INVALID_CAT", "Invalid jurisdiction category"),
        ("invalid:prefix:usa", JurisdictionCategory.COUNTRY, "Invalid canonical_urn format"),
        ("urn:gda:loc:UPPERCASE_BAD", JurisdictionCategory.COUNTRY, "Invalid canonical_urn format"),
        (" ", JurisdictionCategory.COUNTRY, "Invalid canonical_urn format"),
        ("urn:gda:loc:", JurisdictionCategory.COUNTRY, "Invalid canonical_urn format"),
        ("urn:gda:loc:::", JurisdictionCategory.COUNTRY, "Missing path segments after prefix"),
        ("urn:gda:loc:usa::nh", JurisdictionCategory.STATOID, "Contains empty or adjacent"),
        ("urn:gda:loc:usa:nh", JurisdictionCategory.COUNTRY, "invalid for category 'COUNTRY'"),
    ],
    ids=[
        "invalid-category-str",
        "bad-prefix",
        "uppercase",
        "whitespace",
        "prefix-only",
        "empty-segments-only",
        "consecutive-colons",
        "depth-mismatch",
    ],
)
def test_valid_urn_rejects_malformed_inputs(
    urn: str,
    category: JurisdictionCategory | str,
    match_pattern: str,
) -> None:
    """Verify malformed URNs and depth mismatches raise ModelFormatError."""
    with pytest.raises(ModelFormatError, match=match_pattern):
        valid_urn(urn, category)


@pytest.mark.unit
@pytest.mark.regression
def test_valid_urn_unsupported_category_raises_error() -> None:
    """Verify category not in allowed segment mapping raises ModelFormatError."""
    mock_category = MagicMock(spec=JurisdictionCategory)
    mock_category.value = "CUSTOM_TIER"
    with pytest.raises(ModelFormatError, match="Unsupported jurisdiction category"):
        valid_urn("urn:gda:loc:usa:custom", mock_category)


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("display_text", "category", "match_pattern"),
    [
        (" ", None, "Location path string cannot be empty"),
        (", USA", None, "cannot have leading or trailing commas"),
        ("USA, ", None, "cannot have leading or trailing commas"),
        ("Bow, , NH, USA", None, "Contains empty segments"),
        ("A, B, C, D, E, F", None, "maximum allowed depth"),
        (
            "Concord, Merrimack, NH, USA",
            JurisdictionCategory.STATOID,
            "invalid for category 'STATOID'",
        ),
    ],
    ids=[
        "empty",
        "leading-comma",
        "trailing-comma",
        "empty-inner-segment",
        "excessive-depth",
        "comma-mismatch",
    ],
)
def test_valid_display_text_rejects_malformed_inputs(
    display_text: str,
    category: JurisdictionCategory | None,
    match_pattern: str,
) -> None:
    """Verify invalid location display strings raise ModelFormatError."""
    with pytest.raises(ModelFormatError, match=match_pattern):
        valid_display_text(display_text, category)


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("nodes", "exc_cls", "match_pattern"),
    [
        (
            [("LOC-000001", "LOC-000001", JurisdictionCategory.COUNTRY, False)],
            LocationHierarchyError,
            "Cyclic reference detected",
        ),
        (
            [(" ", None, JurisdictionCategory.COUNTRY, False)],
            ModelFormatError,
            "cannot be blank",
        ),
        (
            [
                ("LOC-000001", None, JurisdictionCategory.COUNTRY, False),
                ("LOC-000001", None, JurisdictionCategory.COUNTRY, False),
            ],
            ModelFormatError,
            "Duplicate location ID encountered",
        ),
        (
            [
                ("LOC-000001", "LOC-000002", JurisdictionCategory.COUNTRY, False),
                ("LOC-000002", None, JurisdictionCategory.COUNTRY, False),
            ],
            ModelFormatError,
            "cannot have a parent jurisdiction",
        ),
        (
            [("LOC-000001", None, JurisdictionCategory.STATOID, False)],
            ModelFormatError,
            "must have a valid parent jurisdiction",
        ),
        (
            [("LOC-000001", "LOC-999999", JurisdictionCategory.STATOID, False)],
            ModelFormatError,
            "references non-existent parent",
        ),
        (
            [
                ("LOC-000001", None, JurisdictionCategory.COUNTRY, True),
                ("LOC-000002", "LOC-000001", JurisdictionCategory.STATOID, False),
            ],
            LocationHierarchyError,
            "cannot link to tombstoned parent",
        ),
        (
            [
                ("LOC-000003", "LOC-000002", JurisdictionCategory.COUNTY_EQUIVALENT, False),
                ("LOC-000002", "LOC-000001", JurisdictionCategory.STATOID, False),
                ("LOC-000001", None, JurisdictionCategory.COUNTRY, True),
            ],
            LocationHierarchyError,
            "has tombstoned ancestor 'LOC-000001'",
        ),
        (
            [
                ("LOC-000001", None, JurisdictionCategory.COUNTRY, False),
                ("LOC-000002", "LOC-000001", JurisdictionCategory.STATOID, False),
                ("LOC-000003", "LOC-000002", JurisdictionCategory.STATOID, False),
            ],
            ModelFormatError,
            "Expected parent of type: COUNTRY",
        ),
        (
            [
                ("LOC-000001", None, JurisdictionCategory.COUNTRY, False),
                ("LOC-000002", "LOC-000001", JurisdictionCategory.COUNTY_EQUIVALENT, False),
            ],
            ModelFormatError,
            "Expected parent of type: STATOID",
        ),
        (
            [
                ("LOC-000001", None, JurisdictionCategory.COUNTRY, False),
                ("LOC-000002", "LOC-000001", JurisdictionCategory.STATOID, False),
                ("LOC-000003", "LOC-000002", JurisdictionCategory.CIVIL_TOWNSHIP, False),
            ],
            ModelFormatError,
            "Expected parent of type: COUNTY_EQUIVALENT",
        ),
        (
            [
                ("LOC-000001", None, JurisdictionCategory.COUNTRY, False),
                ("LOC-000002", "LOC-000001", JurisdictionCategory.MUNICIPALITY, False),
            ],
            ModelFormatError,
            "Expected parent of type:",
        ),
    ],
    ids=[
        "direct-cycle",
        "blank-id",
        "duplicate-id",
        "country-with-parent",
        "non-country-without-parent",
        "dangling-parent",
        "tombstoned-parent",
        "tombstoned-ancestor",
        "statoid-under-statoid",
        "county-under-country",
        "township-under-statoid",
        "municipality-under-country",
    ],
)
def test_valid_hierarchy_rejects_corrupt_tuples(
    nodes: list[_HierarchyNode],
    exc_cls: type[Exception],
    match_pattern: str,
) -> None:
    """Verify valid_hierarchy enforces cycle, ID, tombstone, and tier-parent rules."""
    with pytest.raises(exc_cls, match=match_pattern):
        valid_hierarchy(nodes)


@pytest.mark.unit
@pytest.mark.regression
def test_validate_urn_tier_sequence_invalid_calls_raise_error() -> None:
    """Verify legacy sequence helper rejects invalid hierarchies."""
    with pytest.raises(ModelFormatError, match="must contain a country"):
        validate_urn_tier_sequence(None, "NH", "Merrimack", "Bow", "Center")
    with pytest.raises(ModelFormatError, match="without state"):
        validate_urn_tier_sequence("USA", None, "Merrimack", "Bow", "Center")
    with pytest.raises(ModelFormatError, match="without county"):
        validate_urn_tier_sequence("USA", "NH", None, "Bow", "Center")
