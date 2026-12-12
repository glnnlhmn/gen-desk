"""Path: tests/test_gen_desk/test_model/test_base/test_base_family.py

Comprehensive unit and regression test suite for gda.model.base.family.

Operational Role:
    Verifies ChildLink pedigree normalization (delegated to gda.core.enums.vital),
    total ordering, mutators, FamilyUnion inception/dissolution/date mutators,
    strict validation, and JSON/dict serialization round-trips with 100% coverage.
"""

from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest
from pydantic import ValidationError

from gen_desk.core.enums.vital import PedigreeType, UnionDissolutionType, UnionType
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import IndividualID
from gen_desk.model.base.date import EventDate, TimePeriod
from gen_desk.model.base.family import ChildLink, FamilyUnion

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Single smoke check verifying ChildLink creation, ordering, and mutators.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_child_link_creation_ordering_and_mutators(sample_individual_id: IndividualID) -> None:
    """Verify ChildLink instantiation, total ordering, and update_pedigree mutator."""
    c1 = ChildLink.create("IND-000010", pedigree="biological")
    c2 = ChildLink.create(sample_individual_id, pedigree=PedigreeType.ADOPTED)
    c3 = ChildLink.create("IND-000202", pedigree=PedigreeType.STEP)

    assert c1.child_id == sample_individual_id
    assert c1.pedigree == PedigreeType.BIRTH
    assert str(c1) == "IND-000010 (BIRTH)"
    assert "ChildLink(" in repr(c1)

    assert sorted([c3, c1, c2]) == [c2, c1, c3]
    with pytest.raises(TypeError):
        _ = c1 < "not-a-child-link"

    updated = c1.update_pedigree("foster")
    assert updated is not c1
    assert updated.pedigree == PedigreeType.FOSTER
    assert updated.update_pedigree(PedigreeType.FOSTER) is updated


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: ChildLink and FamilyUnion mutators, synonym coercion, and round-trips.
# ==============================================================================


@pytest.mark.unit
def test_child_link_serialization_roundtrip(sample_individual_id: IndividualID) -> None:
    """Verify ChildLink to_dict, from_dict, to_json, and from_json round-trip fidelity."""
    link = ChildLink.create("IND-000101", pedigree="adopted")
    payload = link.to_dict()
    assert payload == {"child_id": "IND-000101", "pedigree": "ADOPTED"}
    assert ChildLink.from_dict(payload) == link
    assert ChildLink.from_dict({"child_id": sample_individual_id}).child_id == sample_individual_id
    assert ChildLink.from_json(link.to_json()) == link


@pytest.mark.unit
def test_family_union_creation_mutators_and_dates(golden_time_period: TimePeriod) -> None:
    """Verify FamilyUnion factory, spaced/hyphenated coercion, mutators, and round-trip."""
    union = FamilyUnion.create(
        union_type="marriage",
        dissolution_type="divorced",
        period=golden_time_period,
    )
    assert union.union_type == UnionType.MARRIED
    assert union.dissolution_type == UnionDissolutionType.DIVORCE
    assert "Type: MARRIED" in str(union)
    assert "Dissolved: DIVORCE" in str(union)
    assert "Period: 1850-01-01 - 1900-12-31" in str(union)
    assert "FamilyUnion(" in repr(union)

    blank = FamilyUnion()
    assert str(blank) == "Type: UNKNOWN"
    assert blank.update_period(None) is blank
    assert blank.to_dict() == {"union_type": "UNKNOWN"}
    assert FamilyUnion.from_dict(blank.to_dict()) == blank

    up_type = union.update_type("civil-union")
    assert up_type.union_type == UnionType.CIVIL_UNION
    assert up_type.update_type(UnionType.CIVIL_UNION) is up_type
    assert up_type.update_type("common law").union_type == UnionType.COMMON_LAW

    up_diss = up_type.update_dissolution("separated")
    assert up_diss.dissolution_type == UnionDissolutionType.SEPARATION
    assert up_diss.update_dissolution(UnionDissolutionType.SEPARATION) is up_diss
    assert up_diss.update_dissolution(None).dissolution_type is None

    m_date = EventDate.create("1850")
    d_date = EventDate.create("1890")
    with_m = blank.update_marriage_date(m_date)
    assert with_m.period is not None and with_m.period.start_date == m_date
    with_d = with_m.update_dissolution_date(d_date)
    assert with_d.period is not None and with_d.period.end_date == d_date
    cleared_m = with_d.update_marriage_date(None)
    assert cleared_m.period is not None and cleared_m.period.start_date is None
    cleared_all = cleared_m.update_dissolution_date(None)
    assert cleared_all.period is None

    assert FamilyUnion.from_dict(union.to_dict()) == union
    assert FamilyUnion.from_json(union.to_json()) == union
    assert FamilyUnion.from_dict({"period": golden_time_period}).period == golden_time_period


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Invalid enum tokens/types, strict mode, and malformed dict/JSON payloads.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_family_validation_and_deserialization_errors() -> None:
    """Verify ChildLink and FamilyUnion reject invalid enums, types, and payloads."""
    with pytest.raises(ModelFormatError, match="Cannot normalize"):
        ChildLink.create("IND-000101", pedigree="INVALID")
    with pytest.raises(ModelFormatError, match="Invalid PedigreeType type"):
        ChildLink.create("IND-000101", pedigree=123)  # type: ignore[arg-type]
    with pytest.raises(ValidationError):
        ChildLink(child_id="IND-000101")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="ChildLink payload must be a dictionary"):
        ChildLink.from_dict("bad")  # type: ignore[arg-type]
    with pytest.raises(ModelFormatError, match="Missing required field 'child_id'"):
        ChildLink.from_dict({"pedigree": "BIRTH"})
    with pytest.raises(ModelFormatError, match="Failed to parse ChildLink JSON"):
        ChildLink.from_json("{bad-json")

    with pytest.raises(ModelFormatError, match="Cannot normalize"):
        FamilyUnion.create(union_type="INVALID")
    with pytest.raises(ModelFormatError, match="Invalid UnionType type"):
        FamilyUnion.create(union_type=123)  # type: ignore[arg-type]
    with pytest.raises(ModelFormatError, match="Cannot normalize"):
        FamilyUnion.create(dissolution_type="INVALID")
    with pytest.raises(ModelFormatError, match="Invalid UnionDissolutionType type"):
        FamilyUnion.create(dissolution_type=123)  # type: ignore[arg-type]
    with pytest.raises(ModelFormatError, match="FamilyUnion payload must be a dictionary"):
        FamilyUnion.from_dict("bad")  # type: ignore[arg-type]
    with pytest.raises(ModelFormatError, match="Failed to parse FamilyUnion JSON"):
        FamilyUnion.from_json("{bad-json")


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Frozen immutability and IntrospectableMixin help discovery.
# ==============================================================================


@pytest.mark.integrity
@pytest.mark.unit
def test_family_composites_immutability_and_introspection() -> None:
    """Verify ChildLink and FamilyUnion are frozen and expose .help()."""
    link = ChildLink.create("IND-000101")
    union = FamilyUnion()
    with pytest.raises((FrozenInstanceError, TypeError, AttributeError)):
        link.pedigree = PedigreeType.ADOPTED
    with pytest.raises((FrozenInstanceError, TypeError, AttributeError)):
        union.union_type = UnionType.MARRIED

    assert "ChildLink" in (link.help(as_str=True) or "")
    assert "FamilyUnion" in (union.help(as_str=True) or "")
