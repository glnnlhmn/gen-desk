"""Path: tests/test_gen_desk/test_model/test_atom/test_atom_urn.py

Atomized behavioral test suite for ArchivalURN hierarchy and domain URN value objects.

Operational Role:
    Verifies canonical URN syntax validation, ArchivalURN.parse() subclass
    dispatch (CIU-B3A-004), strict rejection of unnormalized whitespace,
    structural property decomposition, string equality, homogeneous ordering,
    immutability, and exception handling across all specialized URN classes.
"""

from __future__ import annotations

from dataclasses import FrozenInstanceError
from typing import Any, ClassVar

import pytest
from tests.test_gen_desk.test_model.test_atom.conftest import INVALID_NON_STRING_VALUES

from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.urn import (
    ArchivalURN,
    CemeteryPlotUrn,
    CensusUrn,
    MilitaryDraftUrn,
    SourceURN,
    VitalCertificateUrn,
)

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Base ArchivalURN instantiation and ArchivalURN.parse() dispatch.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_archival_urn_smoke_valid_initialization() -> None:
    """Verify minimal valid instantiation and representation of ArchivalURN."""
    urn = ArchivalURN("URN:GENERIC:SEGMENT_1:SEGMENT_2")
    assert str(urn) == "URN:GENERIC:SEGMENT_1:SEGMENT_2"
    assert repr(urn) == "ArchivalURN(value='URN:GENERIC:SEGMENT_1:SEGMENT_2')"
    assert urn.parts == ["URN", "GENERIC", "SEGMENT_1", "SEGMENT_2"]
    assert urn.nid == "GENERIC"


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: ArchivalURN.parse() dispatch, domain properties, equality, and ordering.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.parametrize(
    ("raw_urn", "expected_cls"),
    [
        ("URN:SRC:1917:NH_MERRIMACK:DOC_000101", SourceURN),
        ("URN:DRAFT:1917:US_PA:DRF_001", MilitaryDraftUrn),
        ("URN:CENSUS:1880:NH_MERRIMACK:ED178_S12A", CensusUrn),
        ("URN:VITAL:BIRTH:1880:NH_CONCORD:CERT_001", VitalCertificateUrn),
        ("URN:CEM:NH_BLOSSOM_HILL:SEC_A_LOT_12", CemeteryPlotUrn),
        ("URN:OTHER:1875:NH_BOW:RECEIPT_07", ArchivalURN),
    ],
)
def test_archival_urn_parse_dispatches_to_specialized_subclass(
    raw_urn: str,
    expected_cls: type[ArchivalURN],
) -> None:
    """Verify ArchivalURN.parse() returns the exact specialized subclass or ArchivalURN fallback."""
    parsed = ArchivalURN.parse(f"  {raw_urn}  ")
    assert type(parsed) is expected_cls
    assert parsed.value == raw_urn
    # Existing ArchivalURN instance passes through unchanged.
    assert ArchivalURN.parse(parsed) is parsed


@pytest.mark.unit
def test_specialized_urn_subclasses_property_decomposition(sample_source_urn: SourceURN) -> None:
    """Verify specialized URN subclasses expose accurate domain properties."""
    assert sample_source_urn.year == 1917
    assert sample_source_urn.jurisdiction == "NH_MERRIMACK"
    assert sample_source_urn.locator == "DOC_000101"

    draft = MilitaryDraftUrn("URN:DRAFT:1917:NH_MERRIMACK:CARD_001")
    assert draft.draft_year == 1917
    assert draft.jurisdiction == "NH_MERRIMACK"
    assert draft.card_locator == "CARD_001"

    census = CensusUrn("URN:CENSUS:1880:NH_MERRIMACK:ED178_S12A")
    assert census.census_year == 1880
    assert census.jurisdiction == "NH_MERRIMACK"
    assert census.enumeration_locator == "ED178_S12A"

    vital = VitalCertificateUrn("URN:VITAL:BIRTH:1880:NH_CONCORD:CERT_001")
    assert vital.event_type == "BIRTH"
    assert vital.certificate_year == 1880
    assert vital.jurisdiction == "NH_CONCORD"
    assert vital.certificate_number == "CERT_001"

    cem = CemeteryPlotUrn("URN:CEM:NH_BLOSSOM_HILL:SEC_A_LOT_12")
    assert cem.facility_code == "NH_BLOSSOM_HILL"
    assert cem.plot_locator == "SEC_A_LOT_12"


@pytest.mark.unit
def test_source_urn_equality_hashing_and_ordering() -> None:
    """Verify SourceURN implements value equality, string equality, hashing, and ordering."""
    urn1 = SourceURN("URN:SRC:1863:CIVIL_WAR:DRAFT_001")
    urn2 = SourceURN("URN:SRC:1863:CIVIL_WAR:DRAFT_001")
    urn3 = SourceURN("URN:SRC:1863:CIVIL_WAR:DRAFT_002")

    assert urn1 == urn2
    assert urn1 == "URN:SRC:1863:CIVIL_WAR:DRAFT_001"
    assert urn1 != urn3
    assert (urn1 == 123) is False
    assert hash(urn1) == hash(urn2) == hash("URN:SRC:1863:CIVIL_WAR:DRAFT_001")
    assert urn1 < urn3
    assert urn1 <= urn2 <= urn3
    assert urn3 > urn1
    with pytest.raises(TypeError):
        _ = urn1 < "URN:SRC:1863:CIVIL_WAR:DRAFT_002"


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Scheme/NID mismatches, malformed/padded strings, and non-string inputs.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_archival_urn_scheme_and_nid_mismatch_fails() -> None:
    """Verify ModelFormatError raised on scheme or NID mismatch."""

    class MockCustomSchemeURN(ArchivalURN):
        EXPECTED_SCHEME: ClassVar[str] = "XURN"

    with pytest.raises(ModelFormatError, match="Invalid URN scheme 'URN'"):
        MockCustomSchemeURN("URN:GENERIC:SEGMENT_1")

    with pytest.raises(ModelFormatError, match="Invalid URN namespace 'CENSUS'"):
        SourceURN("URN:CENSUS:1880:NH_MERRIMACK:ED178_S12A")


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    "bad_urn",
    [
        "",
        " ",
        " URN:GENERIC:SEGMENT_1:SEGMENT_2",
        "URN:GENERIC:SEGMENT_1:SEGMENT_2 ",
        "NOT_A_URN",
        "URN:",
        "urn:lowercase:not:allowed",
    ],
)
def test_archival_urn_malformed_or_padded_fails(bad_urn: str) -> None:
    """Verify ModelFormatError raised for empty, padded whitespace, or malformed URN strings."""
    with pytest.raises(ModelFormatError, match=r"Invalid (ArchivalURN syntax|URN scheme)"):
        ArchivalURN(bad_urn)


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize("bad_type", INVALID_NON_STRING_VALUES)
def test_archival_urn_non_string_raises_error(bad_type: Any) -> None:
    """Verify ArchivalURN and ArchivalURN.parse reject non-string inputs."""
    with pytest.raises((ModelFormatError, TypeError, ValueError)):
        ArchivalURN(bad_type)
    with pytest.raises((ModelFormatError, TypeError, ValueError)):
        ArchivalURN.parse(bad_type)


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Frozen immutability and IntrospectableMixin help discovery.
# ==============================================================================


@pytest.mark.integrity
@pytest.mark.unit
def test_urn_immutability_and_introspection(sample_source_urn: SourceURN) -> None:
    """Verify SourceURN is frozen and exposes .help()."""
    with pytest.raises((FrozenInstanceError, TypeError, AttributeError)):
        sample_source_urn.value = "URN:SRC:1900:X:Y"
    assert "SourceURN" in (sample_source_urn.help(as_str=True) or "")
