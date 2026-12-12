"""Path: tests/test_gen_desk/test_util/test_util_text.py

Comprehensive unit and regression test suite for pure stateless text utilities in gda.util.text.

Operational Role:
    Verifies string cleaning across 'display' and 'token' output styles,
    ordered NFC-normalized string-list deduplication, ASCII transliteration,
    and filesystem/URI slugging with 100% statement and branch coverage.
"""

from __future__ import annotations

import unicodedata

import pytest

import gen_desk.util.text as utext
from gen_desk.core.errors import ModelFormatError

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Representative happy-path checks for primary text sanitization entrypoints.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_clean_string_valid_strings_stripped_and_normalized() -> None:
    """Verify clean_string strips enclosing punctuation and normalizes separators."""
    assert utext.clean_string(" @#*John Doe*#@ ") == "John Doe"
    assert utext.clean_string("<<Jane_Doe>>") == "Jane Doe"
    assert utext.clean_string("Alice?Bob~Charlie") == "Alice Bob Charlie"
    assert utext.clean_string("Clean Text") == "Clean Text"


@pytest.mark.unit
@pytest.mark.smoke
def test_slugify_standard_uri_and_filesystem_mode() -> None:
    """Verify slugify generates lowercase hyphenated strings by default."""
    assert utext.slugify("New Hampshire") == "new-hampshire"
    assert utext.slugify("Saint-Jean-sur-Richelieu") == "saint-jean-sur-richelieu"
    assert utext.slugify(" Rock & Roll! ") == "rock-roll"


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Pure in-memory display/token styles, deduplication, ASCII, and slugging.
# ==============================================================================


@pytest.mark.unit
def test_clean_string_token_style_preserves_underscores_and_symbols() -> None:
    """Verify clean_string in token style trims whitespace without altering internal tokens."""
    assert utext.clean_string(" census_1880 ", output_style="token") == "census_1880"
    assert utext.clean_string(" @#*PA_1850*#@ ", output_style="token") == "@#*PA_1850*#@"


@pytest.mark.unit
def test_clean_unique_strings_deduplicates_preserving_order() -> None:
    """Verify clean_unique_strings trims, drops blanks/Nones, and deduplicates in order."""
    assert utext.clean_unique_strings(None) == []
    assert utext.clean_unique_strings([" Alpha_1 ", "", "Beta", "Alpha_1", None, " ", "Gamma"]) == [
        "Alpha_1",
        "Beta",
        "Gamma",
    ]


@pytest.mark.unit
def test_clean_unique_strings_display_style_delegates_to_clean_string() -> None:
    """Verify clean_unique_strings in display style scrubs punctuation and deduplicates."""
    raw_items = [" @#*John_Doe*#@ ", "<<John Doe>>", "___***", "Jane~Doe"]
    assert utext.clean_unique_strings(raw_items, output_style="display") == [
        "John Doe",
        "Jane Doe",
    ]


@pytest.mark.unit
def test_normalize_ascii_decomposes_diacritics_cleanly(sample_diacritic_text: str) -> None:
    """Verify normalize_ascii decomposes accents into pure ASCII equivalents."""
    raw = "Müller, François, Ångström, and Peña"
    assert utext.normalize_ascii(raw) == "Muller, Francois, Angstrom, and Pena"
    assert utext.normalize_ascii(sample_diacritic_text) == "Jose Muller-stergaard"


@pytest.mark.unit
def test_normalize_ascii_drops_non_latin_characters() -> None:
    """Verify normalize_ascii drops Unicode glyphs that have no ASCII equivalents."""
    raw = "Name: 姓名 (Test)"
    assert utext.normalize_ascii(raw) == "Name:  (Test)"


@pytest.mark.unit
def test_slugify_respects_custom_delimiter() -> None:
    """Verify slugify uses an alternative delimiter when supplied."""
    raw = "Document Ingestion 1910"
    assert utext.slugify(raw, delimiter="_") == "document_ingestion_1910"


@pytest.mark.unit
def test_slugify_allow_colons_for_urn_paths() -> None:
    """Verify slugify preserves colons and custom delimiters when allow_colons is True."""
    result = utext.slugify("urn:gda:loc:united states:nh", delimiter="_", allow_colons=True)
    assert result == "urn:gda:loc:united_states:nh"

    messy = ":::urn:gda:loc:state-name:sub district:::"
    cleaned = utext.slugify(messy, delimiter="_", allow_colons=True)
    assert cleaned == "urn:gda:loc:state_name:sub_district"


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Empty, blank, punctuation-only, non-NFKD European glyphs, and NFC/NFD.
# ==============================================================================


@pytest.mark.regression
def test_clean_string_non_string_or_empty_returns_none() -> None:
    """Verify clean_string returns None for non-strings, pure whitespace, or delimiters."""
    assert utext.clean_string(None) is None
    assert utext.clean_string(12345) is None
    assert utext.clean_string([]) is None
    assert utext.clean_string("") is None
    assert utext.clean_string(" ") is None
    assert utext.clean_string("@#*\"'<>") is None
    assert utext.clean_string("___***???") is None
    assert utext.clean_string(" ", output_style="token") is None


@pytest.mark.regression
def test_slugify_returns_empty_when_no_alphanumeric_characters_exist() -> None:
    """Verify slugify returns an empty string when no alphanumeric characters exist."""
    assert utext.slugify("---!@#$%^---") == ""
    assert utext.slugify("") == ""


@pytest.mark.regression
@pytest.mark.parametrize(
    ("raw_text", "expected_ascii", "expected_slug"),
    [
        ("Straße", "Strae", "strae"),
        ("Østergaard", "stergaard", "stergaard"),
        ("Þórsson", "orsson", "orsson"),
        ("Ðorđević", "orevic", "orevic"),
        ("Łódź", "odz", "odz"),
        ("Æther", "ther", "ther"),
        ("Œuvre", "uvre", "uvre"),
        ("ßØÞÐŁÆŒ", "", ""),
    ],
)
def test_normalize_ascii_and_slugify_non_nfkd_european_characters(
    raw_text: str,
    expected_ascii: str,
    expected_slug: str,
) -> None:
    """Verify non-NFKD European glyphs and ligatures strip deterministically without error."""
    # NFKD drops non-decomposable glyphs rather than raising or leaking raw bytes.
    assert utext.normalize_ascii(raw_text) == expected_ascii
    assert utext.slugify(raw_text) == expected_slug


@pytest.mark.regression
def test_clean_unique_strings_deduplicates_nfc_and_nfd_visual_duplicates() -> None:
    """Verify visually identical NFC and NFD Unicode strings collapse to one NFC entry."""
    nfc_name = unicodedata.normalize("NFC", "José")
    nfd_name = unicodedata.normalize("NFD", "José")
    assert nfc_name != nfd_name

    # Token style: NFC first, then NFD duplicate
    assert utext.clean_unique_strings([nfc_name, nfd_name]) == [nfc_name]

    # Display style: NFD first still returns canonical NFC output
    assert utext.clean_unique_strings(
        [f"  {nfd_name}  ", f"<<{nfc_name}>>"],
        output_style="display",
    ) == [nfc_name]


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Invalid output styles and strict type validation failures.
# ==============================================================================


@pytest.mark.regression
def test_clean_string_invalid_output_style_raises_value_error() -> None:
    """Verify clean_string rejects unsupported output_style values with ValueError."""
    with pytest.raises(ValueError, match="Unsupported output_style"):
        utext.clean_string("John Doe", output_style="invalid")  # type: ignore[arg-type]


@pytest.mark.regression
def test_clean_unique_strings_invalid_output_style_raises_value_error() -> None:
    """Verify clean_unique_strings propagates ValueError on unsupported output_style values."""
    with pytest.raises(ValueError, match="Unsupported output_style"):
        utext.clean_unique_strings(["John Doe"], output_style="invalid")  # type: ignore[arg-type]


@pytest.mark.regression
def test_clean_unique_strings_rejects_non_string_elements() -> None:
    """Verify clean_unique_strings raises ModelFormatError when an element is not a str."""
    with pytest.raises(ModelFormatError, match="Expected str"):
        utext.clean_unique_strings(["Valid", 123])


@pytest.mark.regression
def test_normalize_ascii_non_string_raises_type_error() -> None:
    """Verify normalize_ascii raises TypeError on invalid types."""
    with pytest.raises(TypeError, match="Expected str"):
        utext.normalize_ascii(None)  # type: ignore[arg-type]


@pytest.mark.regression
def test_slugify_non_string_raises_type_error() -> None:
    """Verify slugify raises TypeError on non-string inputs."""
    with pytest.raises(TypeError, match="Expected str"):
        utext.slugify(None)  # type: ignore[arg-type]
