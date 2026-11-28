"""Path: tests/test_gda/test_util/test_util_contract.py

Public API surface and signature contract tests for gda.util.
"""

from __future__ import annotations

import inspect

import pytest

import gda.util
import gda.util.id.smart as util_smart
import gda.util.id.source as util_source
import gda.util.phonetics as util_phonetics
import gda.util.text as util_text

__version__ = "1.0.0+build.3"


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Package facade export freeze, disjointness, and callable signatures.
# ==============================================================================


@pytest.mark.integrity
@pytest.mark.unit
def test_util_public_all_matches_expected_exports() -> None:
    """Verify gda.util.__all__ exposes text helpers, phonetic encoders, and id submodules."""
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
    assert gda.util.__all__ == expected
    for name in expected:
        assert hasattr(gda.util, name)


@pytest.mark.integrity
@pytest.mark.unit
def test_util_reexports_bind_canonical_targets() -> None:
    """Verify gda.util re-exports point directly to their canonical submodules."""
    assert gda.util.smart is util_smart
    assert gda.util.source is util_source
    assert gda.util.clean_string is util_text.clean_string
    assert gda.util.clean_unique_strings is util_text.clean_unique_strings
    assert gda.util.normalize_ascii is util_text.normalize_ascii
    assert gda.util.phonetic_nysiis is util_phonetics.phonetic_nysiis
    assert gda.util.phonetic_soundex is util_phonetics.phonetic_soundex
    assert gda.util.slugify is util_text.slugify


@pytest.mark.integrity
@pytest.mark.unit
def test_util_text_and_phonetics_exports_are_disjoint() -> None:
    """Verify phonetic helpers live exclusively in gda.util.phonetics and retired helpers are absent."""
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
    """Verify gda.util.id.smart exposes format, max, parse, and verify."""
    assert callable(gda.util.smart.format)
    assert callable(gda.util.smart.max)
    assert callable(gda.util.smart.parse)
    assert callable(gda.util.smart.verify)

    assert "prefix" in inspect.signature(gda.util.smart.format).parameters
    assert "prefix" in inspect.signature(gda.util.smart.verify).parameters


@pytest.mark.integrity
@pytest.mark.unit
def test_util_id_source_public_signatures() -> None:
    """Verify gda.util.id.source exposes mint and verify."""
    assert list(inspect.signature(gda.util.source.mint).parameters) == []
    assert callable(gda.util.source.verify)
