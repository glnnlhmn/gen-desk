"""Path: tests/test_gen_desk/test_model/test_base/test_base_source_reference.py

Unit and regression test suite verifying gda.model.base.source.reference.

Operational Role:
    Verifies SourceReference creation, copy-on-write mutators, string
    representations, boundary validations, dict/JSON round-trips, and frozen
    immutability with 100% statement and branch coverage.
"""

from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest

from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import SourceID
from gen_desk.model.atom.scalar import ConfidenceScore, QuayScore
from gen_desk.model.base.source.reference import SourceReference

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Single smoke check verifying SourceReference.create and string formatting.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_source_reference_creation_and_representations(golden_guid: str) -> None:
    """Verify SourceReference.create normalizes fields and formats str/repr."""
    sid = SourceID(golden_guid)
    ref = SourceReference.create(
        citation_text=" 1880 US Federal Census, Merrimack Co., NH ",
        source_id=golden_guid,
        page_or_side=" ED 12, Sheet 4B ",
        quay=2,
        confidence=0.85,
    )
    assert ref.citation_text == "1880 US Federal Census, Merrimack Co., NH"
    assert ref.source_id == sid
    assert ref.page_or_side == "ED 12, Sheet 4B"
    assert ref.quay == QuayScore(2)
    assert ref.confidence == ConfidenceScore(0.85)
    assert str(ref) == "1880 US Federal Census, Merrimack Co., NH (p. ED 12, Sheet 4B)"
    assert "SourceReference(" in repr(ref)


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Copy-on-write mutators and dict/JSON serialization round-trips.
# ==============================================================================


@pytest.mark.unit
def test_source_reference_mutators(golden_guid: str) -> None:
    """Verify SourceReference copy-on-write mutators and idempotent no-ops."""
    sid = SourceID(golden_guid)
    sid_2 = SourceID("b2c3d4e5-f6a7-4b8c-9d0e-1f2a3b4c5d6e")
    ref = SourceReference.create(
        citation_text="1880 US Federal Census, Merrimack Co., NH",
        source_id=golden_guid,
        page_or_side="ED 12, Sheet 4B",
        quay=2,
        confidence=0.85,
    )

    assert ref.update_citation("1880 US Federal Census, Merrimack Co., NH") is ref
    assert ref.update_citation("Revised Citation").citation_text == "Revised Citation"

    assert ref.update_source_id(sid) is ref
    assert ref.update_source_id(sid_2.value).source_id == sid_2
    assert ref.update_source_id(None).source_id is None

    assert ref.update_page_or_side("ED 12, Sheet 4B") is ref
    up_page = ref.update_page_or_side("Sheet 5A")
    assert up_page.page_or_side == "Sheet 5A"
    no_page = up_page.update_page_or_side(None)
    assert no_page.page_or_side is None
    assert str(no_page) == "1880 US Federal Census, Merrimack Co., NH"

    assert ref.update_quay(QuayScore(2)) is ref
    assert ref.update_quay(3).quay == QuayScore(3)
    assert ref.update_quay(None).quay is None

    assert ref.update_confidence(ConfidenceScore(0.85)) is ref
    assert ref.update_confidence(0.95).confidence == ConfidenceScore(0.95)
    assert ref.update_confidence(None).confidence is None


@pytest.mark.unit
def test_source_reference_dict_and_json_roundtrip(golden_guid: str) -> None:
    """Verify SourceReference to_dict, from_dict, to_json, and from_json round-trip."""
    full_ref = SourceReference.create(
        citation_text="Town Vital Register",
        source_id=SourceID(golden_guid),
        page_or_side="p. 42",
        quay=QuayScore(3),
        confidence=ConfidenceScore(0.99),
    )
    assert SourceReference.from_dict(full_ref.to_dict()) == full_ref
    assert SourceReference.from_json(full_ref.to_json()) == full_ref

    min_ref = SourceReference.create("Minimal Citation")
    assert min_ref.to_dict() == {"citation_text": "Minimal Citation"}
    assert SourceReference.from_dict(min_ref.to_dict()) == min_ref


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Blank fields and malformed dict/JSON payloads.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_source_reference_validation_and_deserialization_errors() -> None:
    """Verify SourceReference rejects blank fields and invalid dict/JSON payloads."""
    min_ref = SourceReference.create("Minimal Citation")

    with pytest.raises(ModelFormatError, match="citation_text cannot be empty"):
        SourceReference(citation_text=" ")

    with pytest.raises(ModelFormatError, match="page_or_side cannot be blank"):
        SourceReference(citation_text="Valid", page_or_side=" ")

    with pytest.raises(ModelFormatError, match="citation_text cannot be empty"):
        SourceReference.create(" ")

    with pytest.raises(ModelFormatError, match="citation_text cannot be empty"):
        min_ref.update_citation(" ")

    with pytest.raises(ModelFormatError, match="payload must be a dictionary"):
        SourceReference.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="Missing required field 'citation_text'"):
        SourceReference.from_dict({})

    with pytest.raises(ModelFormatError, match="Failed to parse SourceReference JSON"):
        SourceReference.from_json("{bad")


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Frozen immutability and IntrospectableMixin help discovery.
# ==============================================================================


@pytest.mark.integrity
@pytest.mark.unit
def test_source_reference_immutability_and_introspection() -> None:
    """Verify SourceReference is frozen and exposes .help()."""
    ref = SourceReference.create("Bible")
    with pytest.raises((FrozenInstanceError, TypeError, AttributeError)):
        ref.citation_text = "New"

    assert "SourceReference" in (ref.help(as_str=True) or "")
