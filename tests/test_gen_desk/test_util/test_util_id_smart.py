"""Path: tests/test_gen_desk/test_util/test_util_id_smart.py

Unit, regression, property-based (Hypothesis), and contract tests for gda.util.id.smart.
"""

from __future__ import annotations

import re
from typing import cast

import pytest
from hypothesis import example, given
from hypothesis import strategies as st
from tests.test_gen_desk.test_util.strategies import (
    is_canonical_smart_id,
    st_malformed_smart_ids,
    st_valid_smart_prefix,
    st_valid_smart_sequence,
)

import gen_desk.util.id.smart as smart
from gen_desk.core.enums import SmartIDPrefix

__version__ = "1.0.1+build.1"

_PEP440_BUILD_RE: re.Pattern[str] = re.compile(r"^\d+\.\d+\.\d+\+build\.\d+$")


# ==========================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: End-to-end lifecycle verification across format, verify, parse, and max.
# ==========================================================================


@pytest.mark.smoke
def test_smart_lifecycle_format_verify_parse_max_succeeds() -> None:
    """Verify format, verify, parse, and max operate coherently across a SmartID lifecycle."""
    # Arrange
    first_id = smart.format(SmartIDPrefix.LOC, 1)
    second_id = smart.format(SmartIDPrefix.LOC, 42)

    # Act
    is_valid = smart.verify(second_id, prefix=SmartIDPrefix.LOC)
    parsed_prefix, parsed_seq = smart.parse(second_id)
    highest = smart.max([first_id, second_id])

    # Assert
    assert first_id == "LOC-000001"
    assert second_id == "LOC-000042"
    assert is_valid is True
    assert parsed_prefix is SmartIDPrefix.LOC
    assert parsed_seq == 42
    assert highest == 42


# ==========================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Valid SmartID formatting, verification, parsing, max scanning, and round-trips.
# ==========================================================================


@pytest.mark.unit
def test_format_valid_prefix_and_sequence_formats_padded_id() -> None:
    """Verify format produces a 6-digit zero-padded SmartID string by default."""
    assert smart.format(SmartIDPrefix.LOC, 104) == "LOC-000104"


@pytest.mark.unit
def test_format_custom_padding_formats_requested_width() -> None:
    """Verify format honors an explicit padding width greater than the 6-digit default."""
    assert smart.format(SmartIDPrefix.IND, 42, padding=8) == "IND-00000042"


@pytest.mark.unit
@pytest.mark.parametrize("prefix", list(SmartIDPrefix))
def test_verify_valid_smart_id_returns_true(prefix: SmartIDPrefix) -> None:
    """Verify verify accepts every canonical SmartIDPrefix with and without prefix filtering."""
    candidate = f"{prefix.value}-000001"
    assert smart.verify(candidate) is True
    assert smart.verify(candidate, prefix=prefix) is True


@pytest.mark.unit
def test_verify_mismatched_prefix_returns_false() -> None:
    """Verify verify returns False when a valid SmartID does not match the requested prefix."""
    assert smart.verify("LOC-000001", prefix=SmartIDPrefix.IND) is False


@pytest.mark.unit
def test_parse_valid_smart_id_returns_prefix_and_sequence() -> None:
    """Verify parse returns the verified SmartIDPrefix enum member and integer sequence."""
    prefix, sequence = smart.parse("LOC-000104")
    assert prefix is SmartIDPrefix.LOC
    assert sequence == 104


@pytest.mark.unit
def test_max_iterable_returns_highest_sequence(sample_smart_id_batch: list[str]) -> None:
    """Verify max returns the highest numeric tail across an iterable of SmartIDs."""
    assert smart.max(sample_smart_id_batch) == 9999


@pytest.mark.unit
@given(prefix=st_valid_smart_prefix, sequence=st_valid_smart_sequence)
def test_format_verify_parse_roundtrip_hypothesis(prefix: SmartIDPrefix, sequence: int) -> None:
    """Verify formatted SmartIDs always pass verify and parse back to the exact prefix and sequence."""
    formatted = smart.format(prefix, sequence)
    assert smart.verify(formatted) is True
    assert smart.verify(formatted, prefix=prefix) is True
    assert smart.parse(formatted) == (prefix, sequence)


# ==========================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Sequence overflow, empty/zero/single-pass iterables, and subtle pollution.
# ==========================================================================


@pytest.mark.regression
def test_sequence_overflow_seven_plus_digits_roundtrips() -> None:
    """Verify 7+ digit sequences beyond 999,999 remain valid across format, verify, parse, and max."""
    # Boundary: 1,000,000 exceeds the default 6-digit zero-padding width.
    overflow_id = smart.format(SmartIDPrefix.IND, 1_000_000)
    assert overflow_id == "IND-1000000"
    assert smart.verify(overflow_id, prefix=SmartIDPrefix.IND) is True
    assert smart.parse(overflow_id) == (SmartIDPrefix.IND, 1_000_000)
    assert smart.max(["IND-999999", overflow_id]) == 1_000_000


@pytest.mark.regression
def test_max_empty_and_zero_sequence_return_zero() -> None:
    """Verify max returns 0 for an empty iterable or a 6-digit all-zero SmartID."""
    assert smart.max([]) == 0
    assert smart.max(["IND-000000"]) == 0


@pytest.mark.regression
def test_max_single_pass_generator_returns_highest_sequence() -> None:
    """Verify max consumes a single-pass generator expression without exhausting it prematurely."""
    gen = (f"LOC-{seq:06d}" for seq in (3, 19, 7, 105, 12))
    assert smart.max(gen) == 105


@pytest.mark.regression
@pytest.mark.parametrize(
    "polluted",
    [
        "ind-000001",
        "Ind-000001",
        " IND-000001",
        "IND-000001 ",
        " IND-000001 ",
        "IND-000001\n",
        "\tIND-000001",
    ],
)
def test_verify_case_and_whitespace_pollution_returns_false(polluted: str) -> None:
    """Verify verify strictly rejects lowercase, mixed-case, and whitespace-padded SmartIDs."""
    assert smart.verify(polluted) is False


@pytest.mark.regression
@pytest.mark.parametrize(
    "edge_bad_id",
    [
        "IND-000000",  # Zero sequence is below the 1-based sequence floor.
        "IND-\u0660\u0661\u0662\u0663\u0664\u0665",  # Arabic-Indic digits must not pass ASCII check.
        "IND-00000\uff11",  # Fullwidth digit must not pass ASCII check.
    ],
)
def test_verify_and_parse_unicode_digits_and_zero_sequence_reject(edge_bad_id: str) -> None:
    """Verify verify and parse reject zero-sequence IDs and non-ASCII Unicode numerals."""
    assert smart.verify(edge_bad_id) is False
    with pytest.raises(ValueError):
        smart.parse(edge_bad_id)


# ==========================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Hypothesis malformed ID fuzzing, strict ValueError/TypeError guards, and container rejection.
# ==========================================================================


@pytest.mark.regression
@given(candidate=st_malformed_smart_ids)
@example("%!000001")
@example("WR#0001")
@example("PR-1")
@example("")
@example("   ")
@example("IND-00000")
@example("ZZZ-000001")
def test_verify_hypothesis_malformed_candidates_returns_false(candidate: str) -> None:
    """Verify verify returns False for Hypothesis-generated malformed SmartID candidates."""
    assert smart.verify(candidate) is False


@pytest.mark.regression
@given(candidate=st_malformed_smart_ids)
@example("%!000001")
@example("WR#0001")
@example("PR-1")
@example("")
@example("   ")
@example("IND-00000")
@example("ZZZ-000001")
def test_parse_hypothesis_malformed_candidates_raises_value_error(candidate: str) -> None:
    """Verify parse raises ValueError for Hypothesis-generated malformed SmartID candidates."""
    with pytest.raises(ValueError):
        smart.parse(candidate)


@pytest.mark.regression
@given(candidate=st.text().filter(lambda s: not is_canonical_smart_id(s)))
def test_verify_and_parse_hypothesis_arbitrary_text_rejects_invalid(candidate: str) -> None:
    """Verify arbitrary non-canonical Unicode text fails verify and raises ValueError in parse."""
    assert smart.verify(candidate) is False
    with pytest.raises(ValueError):
        smart.parse(candidate)


@pytest.mark.regression
@pytest.mark.parametrize("blank", ["", "   ", "\t\n"])
def test_parse_empty_and_whitespace_strings_raise_value_error(blank: str) -> None:
    """Verify parse rejects both empty and whitespace-only strings with ValueError."""
    with pytest.raises(ValueError):
        smart.parse(blank)


@pytest.mark.regression
@pytest.mark.parametrize(
    ("sequence", "padding"),
    [
        (0, 6),
        (-1, 6),
        (-999, 6),
        (1, 5),
        (1, 0),
        (1, -3),
    ],
)
def test_format_invalid_sequence_or_padding_raises_value_error(sequence: int, padding: int) -> None:
    """Verify format raises ValueError when sequence < 1 or padding < 6."""
    with pytest.raises(ValueError):
        smart.format(SmartIDPrefix.LOC, sequence, padding=padding)


@pytest.mark.regression
@pytest.mark.parametrize("bad_prefix", ["LOC", "IND", "", 123, None, ("LOC",)])
def test_format_non_enum_prefix_raises_type_error(bad_prefix: object) -> None:
    """Verify format enforces SmartIDPrefix enum inputs and rejects raw strings or other types."""
    with pytest.raises(TypeError):
        smart.format(cast(SmartIDPrefix, bad_prefix), 1)


@pytest.mark.regression
@pytest.mark.parametrize(
    ("sequence", "padding"),
    [
        (True, 6),
        (False, 6),
        ("1", 6),
        (1, True),
        (1, False),
        (1, "6"),
    ],
)
def test_format_boolean_or_non_int_sequence_or_padding_raises_type_error(
    sequence: object,
    padding: object,
) -> None:
    """Verify format rejects bool and non-int values for sequence and padding."""
    with pytest.raises(TypeError):
        smart.format(SmartIDPrefix.LOC, cast(int, sequence), padding=cast(int, padding))


@pytest.mark.regression
@pytest.mark.parametrize(
    "bad_input",
    [
        None,
        123,
        True,
        ("LOC-000001",),
        ["LOC-000001"],
        {"value": "LOC-000001"},
        {"LOC-000001"},
    ],
)
def test_verify_and_parse_non_string_and_container_inputs_raise_type_error(
    bad_input: object,
) -> None:
    """Verify verify and parse reject non-string primitives and container types with TypeError."""
    with pytest.raises(TypeError):
        smart.verify(cast(str, bad_input))
    with pytest.raises(TypeError):
        smart.parse(cast(str, bad_input))


@pytest.mark.regression
@pytest.mark.parametrize("bad_prefix", ["LOC", 42, ["LOC"]])
def test_verify_non_enum_prefix_raises_type_error(bad_prefix: object) -> None:
    """Verify verify rejects non-SmartIDPrefix prefix filters with TypeError."""
    with pytest.raises(TypeError):
        smart.verify("LOC-000001", prefix=cast(SmartIDPrefix, bad_prefix))


@pytest.mark.regression
@pytest.mark.parametrize(
    "bad_item",
    [
        "IND111111",
        "WNSNFJERER",
        "IND-123456-123456",
        "-123456",
        "%!000001",
        "WR#0001",
        "PR-1",
        "IND-12345",
        "LOC-bad",
        "LOC-",
        "LOC-\u0660\u0661\u0662\u0663\u0664\u0665",
    ],
)
def test_max_malformed_item_raises_value_error(bad_item: str) -> None:
    """Verify max raises ValueError on missing hyphens, extra hyphens, short tails, or bad digits."""
    with pytest.raises(ValueError):
        smart.max(["LOC-000001", bad_item])


@pytest.mark.regression
@pytest.mark.parametrize("bad_item", [None, 123, ("LOC-000001",)])
def test_max_non_string_item_raises_type_error(bad_item: object) -> None:
    """Verify max raises TypeError when an iterable contains a non-string item."""
    with pytest.raises(TypeError):
        smart.max(["LOC-000001", cast(str, bad_item)])


# ==========================================================================
# GROUP 6: Integrity & Invariants
# Note: Public module export surface and PEP 440 build version contract.
# ==========================================================================


@pytest.mark.integrity
def test_smart_module_exports_and_version_contract() -> None:
    """Verify gda.util.id.smart exposes sorted __all__ verbs and a valid PEP 440 build version."""
    assert smart.__all__ == ["format", "max", "parse", "verify"]
    assert _PEP440_BUILD_RE.fullmatch(smart.__version__) is not None
