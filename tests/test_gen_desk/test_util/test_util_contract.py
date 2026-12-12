"""Path: tests/test_gen_desk/test_util/test_util_contract.py

Public API surface and signature contract tests for gen_desk.util.
"""

from __future__ import annotations

import inspect

import pytest

import gen_desk.util
import gen_desk.util.id.smart as util_smart
import gen_desk.util.id.source as util_source
import gen_desk.util.phonetics as util_phonetics
import gen_desk.util.text as util_text

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Package facade export freeze, disjointness, and callable signatures.
# ==============================================================================


@pytest.mark.integrity
@pytest.mark.unit
def test_util_public_all_matches_expected_exports() -> None:
    """Verify gen_desk.util.__all__ exposes text helpers, phonetic encoders, and id submodules."""
    expected = [
        "clean_string",
        "clean_unique_strings",
        "normalize_ascii",
        "phonetic_nysiis",
        "phonetic_soundex",
        "slugify",
        "smart",
        "source",
    ]
    assert gen_desk.util.__all__ == expected
    for name in expected:
        assert hasattr(gen_desk.util, name)


@pytest.mark.integrity
@pytest.mark.unit
def test_util_reexports_bind_canonical_targets() -> None:
    """Verify gen_desk.util re-exports point directly to their canonical submodules."""
    assert gen_desk.util.smart is util_smart
    assert gen_desk.util.source is util_source
    assert gen_desk.util.clean_string is util_text.clean_string
    assert gen_desk.util.clean_unique_strings is util_text.clean_unique_strings
    assert gen_desk.util.normalize_ascii is util_text.normalize_ascii
    assert gen_desk.util.phonetic_nysiis is util_phonetics.phonetic_nysiis
    assert gen_desk.util.phonetic_soundex is util_phonetics.phonetic_soundex
    assert gen_desk.util.slugify is util_text.slugify


@pytest.mark.integrity
@pytest.mark.unit
def test_util_text_and_phonetics_exports_are_disjoint() -> None:
    """Verify phonetic helpers live exclusively in gen_desk.util.phonetics and retired helpers are absent."""
    text_exports = set(util_text.__all__)
    phonetic_exports = set(util_phonetics.__all__)

    assert text_exports == {
        "clean_string",
        "clean_unique_strings",
        "normalize_ascii",
        "slugify",
    }
    assert phonetic_exports == {"phonetic_nysiis", "phonetic_soundex"}
    assert text_exports.isdisjoint(phonetic_exports)
    assert not hasattr(util_text, "phonetic_nysiis")
    assert not hasattr(util_text, "phonetic_soundex")
    assert not hasattr(util_text, "require_non_empty")
    assert not hasattr(util_text, "clean_whitespace")


@pytest.mark.integrity
@pytest.mark.unit
def test_util_id_smart_public_signatures() -> None:
    """Verify gen_desk.util.id.smart exposes format, max, parse, and verify."""
    assert callable(gen_desk.util.smart.format)
    assert callable(gen_desk.util.smart.max)
    assert callable(gen_desk.util.smart.parse)
    assert callable(gen_desk.util.smart.verify)

    assert "prefix" in inspect.signature(gen_desk.util.smart.format).parameters
    assert "prefix" in inspect.signature(gen_desk.util.smart.verify).parameters


@pytest.mark.integrity
@pytest.mark.unit
def test_util_id_source_public_signatures() -> None:
    """Verify gen_desk.util.id.source exposes mint and verify."""
    assert list(inspect.signature(gen_desk.util.source.mint).parameters) == []
    assert callable(gen_desk.util.source.verify)
