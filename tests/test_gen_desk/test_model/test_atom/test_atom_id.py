"""Path: tests/test_gen_desk/test_model/test_atom/test_atom_id.py

Comprehensive unit, regression, and property-based test suite for gda.model.atom.id.

Operational Role:
    Verifies that AtomID enforces the strict 6-digit 'AAA-######' format without
    silent mutation, validates specialized prefixes with canonical
    ERR_MODEL_PREFIX_MISMATCH codes, executes homogeneous total ordering, and
    validates RFC 4122 lowercase UUIDv4 identifiers.
"""

from __future__ import annotations

from dataclasses import FrozenInstanceError
from typing import Any

import pytest
from hypothesis import given
from tests.test_gen_desk.test_model.test_atom.conftest import INVALID_NON_STRING_VALUES
from tests.test_gen_desk.test_model.test_atom.strategies import (
    st_atom_id_strings,
    st_uuid_v4_strings,
)

from gen_desk.core.errors import ModelFormatError, ModelPrefixMismatchError
from gen_desk.model.atom.id import (
    AtomID,
    DraftRecordID,
    FactID,
    FamilyID,
    IndividualID,
    LocationID,
    MediaID,
    NoteID,
    OrganizationID,
    RepositoryID,
    ServiceRecordID,
    SiteID,
    SourceID,
    TranscriptID,
    UUIDv4Str,
)

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Representative valid AtomID instantiation and decomposition.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_atom_id_valid_formats() -> None:
    """Verify AtomID instantiates correctly with canonical 6-digit identifiers."""
    id_6 = AtomID("IND-000001")
    id_loc = AtomID("LOC-123456")

    assert id_6.value == "IND-000001"
    assert id_6.prefix == "IND"
    assert id_6.suffix == "000001"
    assert id_6.number == "000001"
    assert str(id_6) == "IND-000001"
    assert repr(id_6) == "AtomID(value='IND-000001')"
    assert id_loc.prefix == "LOC"
    assert id_loc.suffix == "123456"


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Specialized subclasses, UUIDv4Str subclasses, Hypothesis, and ordering.
# ==============================================================================


@pytest.mark.unit
def test_specialized_atom_subclasses_valid_instantiation() -> None:
    """Verify each specialized AtomID subclass instantiates with expected prefix."""
    assert IndividualID("IND-000001").prefix == "IND"
    assert FactID("FID-000002").prefix == "FID"
    assert LocationID("LOC-000003").prefix == "LOC"
    assert SiteID("SID-000004").prefix == "SID"
    assert FamilyID("FAM-000005").prefix == "FAM"
    assert NoteID("NOT-000006").prefix == "NOT"
    assert RepositoryID("REP-000007").prefix == "REP"
    assert OrganizationID("ORG-000008").prefix == "ORG"
    assert DraftRecordID("DRF-999999").prefix == "DRF"


@pytest.mark.unit
def test_uuid_v4_str_and_subclasses_valid_instantiation(sample_uuid_v4: str) -> None:
    """Verify UUIDv4Str and its domain subclasses accept canonical lowercase UUIDv4."""
    for cls in (UUIDv4Str, SourceID, MediaID, ServiceRecordID, TranscriptID):
        inst = cls(sample_uuid_v4)
        assert inst.value == sample_uuid_v4
        assert str(inst) == sample_uuid_v4
        assert repr(inst) == f"{cls.__name__}(value='{sample_uuid_v4}')"


@pytest.mark.unit
@given(raw_id=st_atom_id_strings)
def test_atom_id_hypothesis_accepts_canonical_six_digit_ids(raw_id: str) -> None:
    """Verify AtomID accepts every Hypothesis-generated canonical 6-digit ID."""
    atom = AtomID(raw_id)
    assert atom.value == raw_id


@pytest.mark.unit
@given(raw_uuid=st_uuid_v4_strings)
def test_uuid_v4_str_hypothesis_accepts_canonical_uuids(raw_uuid: str) -> None:
    """Verify UUIDv4Str accepts every Hypothesis-generated lowercase RFC 4122 UUIDv4."""
    assert UUIDv4Str(raw_uuid).value == raw_uuid


@pytest.mark.unit
def test_atom_id_and_uuid_equality_hashing_and_homogeneous_ordering(
    sample_uuid_v4: str,
    sample_uuid_v4_2: str,
) -> None:
    """Verify raw string equality, hashing, and strict same-class ordering."""
    i1 = IndividualID("IND-000001")
    i2 = IndividualID("IND-000002")
    f1 = FactID("FID-000001")

    assert i1 == IndividualID("IND-000001")
    assert i1 == "IND-000001"
    assert (i1 == f1) is False
    assert (i1 == 123) is False
    assert hash(i1) == hash("IND-000001")
    assert i1 < i2
    assert i1 <= i2
    assert i2 > i1
    with pytest.raises(TypeError):
        _ = i1 < f1

    u1 = SourceID(sample_uuid_v4)
    u2 = SourceID(sample_uuid_v4_2)
    m1 = MediaID(sample_uuid_v4)

    assert u1 == SourceID(sample_uuid_v4)
    assert u1 == sample_uuid_v4
    assert (u1 == m1) is False
    assert (u1 == 123) is False
    assert hash(u1) == hash(sample_uuid_v4)
    assert u1 < u2
    with pytest.raises(TypeError):
        _ = u1 < m1


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Malformed syntax, canonical ERR_MODEL_PREFIX_MISMATCH, and non-strings.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    "invalid_id",
    [
        "",
        " ",
        " IND-000001",
        "IND-000001 ",
        "IND000001",
        "IN-000001",
        "IND-12345",
        "IND-1234567",
        "ind-000001",
        "IND-00000A",
        "IND_000001",
    ],
)
def test_atom_id_invalid_syntax_raises_format_error(invalid_id: str) -> None:
    """Verify AtomID raises ModelFormatError when syntax deviates from 'AAA-######'."""
    with pytest.raises(ModelFormatError, match="Invalid AtomID format"):
        AtomID(invalid_id)


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize("bad_type", INVALID_NON_STRING_VALUES)
def test_atom_id_and_uuid_non_string_raises_error(bad_type: Any) -> None:
    """Verify AtomID and UUIDv4Str reject non-string inputs without coercion."""
    with pytest.raises((ModelFormatError, TypeError, ValueError)):
        AtomID(bad_type)
    with pytest.raises((ModelFormatError, TypeError, ValueError)):
        UUIDv4Str(bad_type)


@pytest.mark.unit
@pytest.mark.regression
def test_atom_id_prefix_mismatch_uses_canonical_error_code() -> None:
    """Verify ModelPrefixMismatchError retains canonical ERR_MODEL_PREFIX_MISMATCH code."""
    atom = AtomID("ABC-000001", expected_prefix="ABC")
    assert atom.prefix == "ABC"

    with pytest.raises(ModelPrefixMismatchError, match="Prefix mismatch for AtomID") as exc_info:
        AtomID("ABC-000001", expected_prefix="XYZ")
    assert exc_info.value.error_code == "ERR_MODEL_PREFIX_MISMATCH"

    with pytest.raises(ModelPrefixMismatchError, match="Prefix mismatch for IndividualID") as exc2:
        IndividualID("FID-000001")
    assert exc2.value.error_code == "ERR_MODEL_PREFIX_MISMATCH"


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    "invalid_uuid",
    [
        "",
        " ",
        "A1B2C3D4-E5F6-4A1B-8C2D-3E4F5A6B7C8D",
        " a1b2c3d4-e5f6-4a1b-8c2d-3e4f5a6b7c8d",
        "a1b2c3d4-e5f6-1a1b-8c2d-3e4f5a6b7c8d",
        "not-a-uuid",
    ],
)
def test_uuid_v4_str_invalid_syntax_raises_format_error(invalid_uuid: str) -> None:
    """Verify UUIDv4Str rejects uppercase, padded, non-v4, and malformed UUIDs."""
    with pytest.raises(ModelFormatError, match="Invalid UUIDv4 format"):
        UUIDv4Str(invalid_uuid)


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Frozen immutability and IntrospectableMixin help discovery.
# ==============================================================================


@pytest.mark.integrity
@pytest.mark.unit
def test_id_atoms_immutability_and_introspection(
    sample_individual_id: IndividualID,
    sample_uuid: UUIDv4Str,
) -> None:
    """Verify AtomID and UUIDv4Str are frozen and expose .help()."""
    with pytest.raises((FrozenInstanceError, TypeError, AttributeError)):
        sample_individual_id.value = "IND-999999"
    with pytest.raises((FrozenInstanceError, TypeError, AttributeError)):
        sample_uuid.value = "00000000-0000-4000-8000-000000000000"

    assert "IndividualID" in (sample_individual_id.help(as_str=True) or "")
    assert "UUIDv4Str" in (sample_uuid.help(as_str=True) or "")
