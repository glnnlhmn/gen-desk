"""Path: tests/test_gen_desk/test_util/test_util_phonetics.py

Comprehensive unit and regression test suite for gda.util.phonetics.

Operational Role:
    Verifies American Soundex and canonical Taft (1970) NYSIIS phonetic
    encoders across standard surnames, diacritic inputs, prefix/suffix/digraph
    rules, multi-part/nobiliary/all-vowel names, empty tokens, and TypeError guards.
"""

from __future__ import annotations

import pytest

import gen_desk.util.phonetics as uphon

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Representative happy-path checks for Soundex and NYSIIS encoders.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_phonetic_soundex_standard_genealogical_surnames() -> None:
    """Verify phonetic_soundex encodes canonical genealogical surnames accurately."""
    assert uphon.phonetic_soundex("Smith") == "S530"
    assert uphon.phonetic_soundex("Smythe") == "S530"
    assert uphon.phonetic_soundex("Robert") == "R163"
    assert uphon.phonetic_soundex("Rupert") == "R163"
    assert uphon.phonetic_soundex("Ashcraft") == "A261"
    assert uphon.phonetic_soundex("Pfister") == "P236"


@pytest.mark.unit
@pytest.mark.smoke
def test_phonetic_nysiis_standard_genealogical_surnames() -> None:
    """Verify phonetic_nysiis encodes canonical genealogical surnames accurately."""
    assert uphon.phonetic_nysiis("Smith") == "SNAT"
    assert uphon.phonetic_nysiis("Schmidt") == "SNAD"
    assert uphon.phonetic_nysiis("MacDonald") == "MCDANALD"
    assert uphon.phonetic_nysiis("Knight") == "NAGT"
    assert uphon.phonetic_nysiis("Pfeiffer") == "FAFAR"
    assert uphon.phonetic_nysiis("White") == "WAT"
    assert uphon.phonetic_nysiis("Brown") == "BRAN"
    assert uphon.phonetic_nysiis("Kelly") == "CALY"


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Soundex padding/H-W rules and NYSIIS prefix, suffix, and digraph rules.
# ==============================================================================


@pytest.mark.unit
def test_phonetic_soundex_zero_pads_short_names() -> None:
    """Verify phonetic_soundex zero-pads names with fewer than three encoded consonants."""
    assert uphon.phonetic_soundex("Lee") == "L000"
    assert uphon.phonetic_soundex("Cox") == "C200"


@pytest.mark.unit
def test_phonetic_soundex_ignores_h_and_w_separators() -> None:
    """Verify phonetic_soundex ignores H and W without resetting previous consonant code."""
    assert uphon.phonetic_soundex("Hugh") == "H200"
    assert uphon.phonetic_soundex("Bowman") == "B550"


@pytest.mark.unit
def test_phonetic_encoders_normalize_diacritics(sample_diacritic_text: str) -> None:
    """Verify Soundex and NYSIIS transliterate accented names before encoding."""
    assert uphon.phonetic_soundex("Müller") == uphon.phonetic_soundex("Muller")
    assert uphon.phonetic_nysiis("Müller") == uphon.phonetic_nysiis("Muller")
    assert uphon.phonetic_soundex(sample_diacritic_text) == "J254"


@pytest.mark.unit
def test_phonetic_nysiis_prefix_rules() -> None:
    """Verify phonetic_nysiis initial prefix rules (K, PH, SCH)."""
    assert uphon.phonetic_nysiis("Kemp") == "CANP"
    assert uphon.phonetic_nysiis("Philip") == "FALAP"


@pytest.mark.unit
def test_phonetic_nysiis_suffix_reductions() -> None:
    """Verify phonetic_nysiis terminal suffix reductions (EE, IE, DT, RD, NT, ND, AY, S, A)."""
    assert uphon.phonetic_nysiis("McKee") == "MCY"
    assert uphon.phonetic_nysiis("Carlie") == "CARLY"
    assert uphon.phonetic_nysiis("Ford") == "FAD"
    assert uphon.phonetic_nysiis("Grant") == "GRAD"
    assert uphon.phonetic_nysiis("Bond") == "BAD"
    assert uphon.phonetic_nysiis("Clay") == "CLY"
    assert uphon.phonetic_nysiis("Williams") == "WALAN"
    assert uphon.phonetic_nysiis("Spann") == "SPAN"


@pytest.mark.unit
def test_phonetic_nysiis_internal_digraph_and_consonant_rules() -> None:
    """Verify phonetic_nysiis internal digraph, consonant, H, and W translation rules."""
    assert uphon.phonetic_nysiis("Trevor") == "TRAFAR"
    assert uphon.phonetic_nysiis("McQuinn") == "MCGAN"
    assert uphon.phonetic_nysiis("Hazard") == "HASAD"
    assert uphon.phonetic_nysiis("Campbell") == "CANBAL"
    assert uphon.phonetic_nysiis("Buckner") == "BACNAR"
    assert uphon.phonetic_nysiis("Baker") == "BACAR"
    assert uphon.phonetic_nysiis("Blackwood") == "BLACWAD"
    assert uphon.phonetic_nysiis("Mark") == "MARC"
    assert uphon.phonetic_nysiis("Riesch") == "RAS"
    assert uphon.phonetic_nysiis("Joseph") == "JASAF"
    assert uphon.phonetic_nysiis("Rhodes") == "RAD"
    assert uphon.phonetic_nysiis("Abraham") == "ABRAHAN"
    assert uphon.phonetic_nysiis("Bowman") == "BANAN"


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Non-alphabetic inputs, single chars, duplicate runs, and compound names.
# ==============================================================================


@pytest.mark.regression
def test_phonetic_soundex_non_alphabetic_returns_zero_code() -> None:
    """Verify phonetic_soundex returns '0000' when no alphabetic characters are present."""
    assert uphon.phonetic_soundex("") == "0000"
    assert uphon.phonetic_soundex("12345") == "0000"
    assert uphon.phonetic_soundex("---") == "0000"


@pytest.mark.regression
def test_phonetic_nysiis_non_alphabetic_returns_empty() -> None:
    """Verify phonetic_nysiis returns an empty string when given non-alphabetic inputs."""
    assert uphon.phonetic_nysiis("") == ""
    assert uphon.phonetic_nysiis("12345") == ""
    assert uphon.phonetic_nysiis("@#$%") == ""


@pytest.mark.regression
def test_phonetic_nysiis_single_character_and_duplicate_initial_runs() -> None:
    """Verify phonetic_nysiis handles single characters and collapses initial duplicate runs."""
    assert uphon.phonetic_nysiis("A") == "A"
    assert uphon.phonetic_nysiis("K") == "C"
    assert uphon.phonetic_nysiis("David") == "DAVAD"
    assert uphon.phonetic_nysiis("Lloyd") == "LAYD"
    assert uphon.phonetic_nysiis("BBB") == "B"


@pytest.mark.regression
@pytest.mark.parametrize(
    ("surname", "expected_soundex", "expected_nysiis"),
    [
        ("Van Der Berg", "V536", "VANDARBARG"),
        ("De La Cruz", "D426", "DALACR"),
        ("O'Connor", "O256", "OCANAR"),
        ("St. Clair", "S324", "STCLAR"),
        ("Smith-Jones", "S532", "SNATJAN"),
        ("Aue", "A000", "A"),
        ("Eau", "E000", "E"),
    ],
)
def test_phonetic_encoders_handle_multipart_nobiliary_and_all_vowel_surnames(
    surname: str,
    expected_soundex: str,
    expected_nysiis: str,
) -> None:
    """Verify Soundex and NYSIIS produce deterministic keys for compound and all-vowel names."""
    assert uphon.phonetic_soundex(surname) == expected_soundex
    assert uphon.phonetic_nysiis(surname) == expected_nysiis


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Strict TypeError guards for non-string inputs.
# ==============================================================================


@pytest.mark.regression
def test_phonetic_soundex_non_string_raises_type_error() -> None:
    """Verify phonetic_soundex raises TypeError on non-string inputs."""
    with pytest.raises(TypeError, match="Expected str"):
        uphon.phonetic_soundex(None)  # type: ignore[arg-type]


@pytest.mark.regression
def test_phonetic_nysiis_non_string_raises_type_error() -> None:
    """Verify phonetic_nysiis raises TypeError when passed non-string inputs."""
    with pytest.raises(TypeError, match="Expected str"):
        uphon.phonetic_nysiis(None)  # type: ignore[arg-type]
