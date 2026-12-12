"""Path: tests/test_gen_desk/test_core/test_enums/test_vital_enums.py

Targeted behavioral test suite verifying demographic and vital event enums.

Operational Role:
    Verifies the 15 authoritative vital/biographical enums and 3 synonym-aware
    normalizers (normalize_pedigree, normalize_union_type,
    normalize_dissolution_type) in gda.core.enums.vital with 100% statement
    and branch coverage.

Test Structure & Protocol:
    - Atomized & parametrized tests: 1:1 behavioral contract mapping.
    - Fully decorated: 5-marker taxonomy (smoke, unit, regression).
    - Dependencies: In-memory only; zero physical disk I/O.
"""

from __future__ import annotations

from typing import Any

import pytest

import gen_desk.core.enums.vital as vital_enums
from gen_desk.core.enums.vital import (
    BirthPlurality,
    DispositionType,
    DivorceDecreeType,
    EducationLevel,
    EyeColor,
    HairColor,
    HistoricNameType,
    LegalPlaintiff,
    MannerOfDeath,
    MaritalStatus,
    PedigreeType,
    PhysicalBuild,
    UnionDissolutionType,
    UnionType,
    VitalModifier,
    normalize_dissolution_type,
    normalize_pedigree,
    normalize_union_type,
)
from gen_desk.core.errors import ModelFormatError

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Single smoke gate freezing the 18 authoritative vital exports.
# ==============================================================================


@pytest.mark.smoke
@pytest.mark.unit
def test_vital_enums_exposes_expected_public_interface() -> None:
    """Verify gda.core.enums.vital exports all 15 enums and 3 normalizers."""
    expected = {
        "BirthPlurality",
        "DispositionType",
        "DivorceDecreeType",
        "EducationLevel",
        "EyeColor",
        "HairColor",
        "HistoricNameType",
        "LegalPlaintiff",
        "MannerOfDeath",
        "MaritalStatus",
        "PedigreeType",
        "PhysicalBuild",
        "UnionDissolutionType",
        "UnionType",
        "VitalModifier",
        "normalize_dissolution_type",
        "normalize_pedigree",
        "normalize_union_type",
    }
    assert set(vital_enums.__all__) == expected


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Onomastic, domestic, lineage, mortuary, physical enums, and normalizers.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.parametrize(
    ("enum_cls", "expected_values"),
    [
        (
            HistoricNameType,
            {"PRIMARY", "HISTORICAL", "COLLOQUIAL", "COLONIAL", "INDIGENOUS"},
        ),
        (
            VitalModifier,
            {"STILLBORN", "INFANT", "ILLEGITIMATE", "POSTHUMOUS", "LEGITIMATED"},
        ),
    ],
)
def test_historic_name_type_and_vital_modifier_values(
    enum_cls: type[HistoricNameType] | type[VitalModifier],
    expected_values: set[str],
) -> None:
    """Verify HistoricNameType and VitalModifier canonical uppercase values."""
    assert {m.value for m in enum_cls} == expected_values


@pytest.mark.unit
def test_union_and_dissolution_types() -> None:
    """Verify UnionType and consolidated UnionDissolutionType string values."""
    assert UnionType.MARRIED == "MARRIED"
    assert UnionType.COMMON_LAW == "COMMON_LAW"
    assert UnionDissolutionType.DIVORCE == "DIVORCE"
    assert UnionDissolutionType.DEATH == "DEATH"


@pytest.mark.unit
def test_pedigree_type_upper_snake_case_values() -> None:
    """Verify PedigreeType uses UPPER_SNAKE_CASE tokens."""
    assert PedigreeType.BIRTH == "BIRTH"
    assert PedigreeType.ADOPTED == "ADOPTED"
    assert PedigreeType.STEP == "STEP"
    assert PedigreeType.FOSTER == "FOSTER"


@pytest.mark.unit
@pytest.mark.parametrize(
    ("member", "expected_value"),
    [
        (MannerOfDeath.NATURAL, "NATURAL"),
        (MannerOfDeath.ACCIDENT, "ACCIDENT"),
        (BirthPlurality.SINGLE, "SINGLE"),
        (BirthPlurality.TWIN, "TWIN"),
        (DispositionType.BURIAL, "BURIAL"),
        (DispositionType.CREMATION, "CREMATION"),
        (MaritalStatus.MARRIED, "MARRIED"),
        (MaritalStatus.WIDOWED, "WIDOWED"),
        (LegalPlaintiff.HUSBAND, "HUSBAND"),
        (DivorceDecreeType.ABSOLUTE, "ABSOLUTE"),
    ],
)
def test_vital_and_mortuary_upper_snake_case_values(
    member: str,
    expected_value: str,
) -> None:
    """Verify mortuary, marital, and decree enums use UPPER_SNAKE_CASE."""
    assert member == expected_value


@pytest.mark.unit
def test_relocated_biographical_enums_member_sets() -> None:
    """Verify EyeColor and HairColor declare complete canonical member sets."""
    assert {m.value for m in EyeColor} == {
        "BLUE",
        "BROWN",
        "GREY",
        "HAZEL",
        "BLACK",
        "GREEN",
        "OTHER",
        "UNKNOWN",
    }
    assert {m.value for m in HairColor} == {
        "BLONDE",
        "BROWN",
        "BLACK",
        "RED",
        "GREY",
        "BALD",
        "WHITE",
        "OTHER",
        "UNKNOWN",
    }


@pytest.mark.unit
def test_relocated_biographical_enums_coercion_and_samples() -> None:
    """Verify relocated biographical enums support from_raw coercion and canonical members."""
    assert EyeColor.from_raw("green") is EyeColor.GREEN
    assert HairColor.from_raw("white") is HairColor.WHITE
    assert PhysicalBuild.MEDIUM == "MEDIUM"
    assert EducationLevel.COLL == "COLL"


@pytest.mark.unit
@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (PedigreeType.ADOPTED, PedigreeType.ADOPTED),
        ("biological", PedigreeType.BIRTH),
        (" BIOLOGICAL ", PedigreeType.BIRTH),
        ("foster", PedigreeType.FOSTER),
    ],
)
def test_normalize_pedigree_accepts_enums_synonyms_and_tokens(
    raw: PedigreeType | str,
    expected: PedigreeType,
) -> None:
    """Verify normalize_pedigree handles enum passthrough, synonyms, and canonical tokens."""
    assert normalize_pedigree(raw) is expected


@pytest.mark.unit
@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (UnionType.COMMON_LAW, UnionType.COMMON_LAW),
        ("marriage", UnionType.MARRIED),
        ("civil union", UnionType.CIVIL_UNION),
    ],
)
def test_normalize_union_type_accepts_enums_synonyms_and_tokens(
    raw: UnionType | str,
    expected: UnionType,
) -> None:
    """Verify normalize_union_type handles enum passthrough, synonyms, and canonical tokens."""
    assert normalize_union_type(raw) is expected


@pytest.mark.unit
@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (None, None),
        (UnionDissolutionType.DEATH, UnionDissolutionType.DEATH),
        ("divorced", UnionDissolutionType.DIVORCE),
        ("annulled", UnionDissolutionType.ANNULMENT),
        ("separated", UnionDissolutionType.SEPARATION),
        ("desertion", UnionDissolutionType.DESERTION),
    ],
)
def test_normalize_dissolution_type_accepts_none_enums_synonyms_and_tokens(
    raw: UnionDissolutionType | str | None,
    expected: UnionDissolutionType | None,
) -> None:
    """Verify normalize_dissolution_type handles None, enums, synonyms, and canonical tokens."""
    assert normalize_dissolution_type(raw) is expected


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Strict invalid-value and non-string type rejection on vital enums/normalizers.
# ==============================================================================


@pytest.mark.regression
@pytest.mark.parametrize("bad_value", ["invalid", "DIVORCED", " MARRIED ", ""])
def test_union_dissolution_type_rejects_invalid_values(bad_value: str) -> None:
    """Verify UnionDissolutionType strictly rejects unregistered and untrimmed tokens."""
    with pytest.raises(ValueError):
        UnionDissolutionType(bad_value)


@pytest.mark.regression
@pytest.mark.parametrize("bad_type", [123, True, ["BIRTH"]])
def test_vital_normalizers_reject_non_string_types(bad_type: Any) -> None:
    """Verify all three vital normalizers raise ModelFormatError on non-string inputs."""
    with pytest.raises(ModelFormatError, match="Invalid PedigreeType type"):
        normalize_pedigree(bad_type)
    with pytest.raises(ModelFormatError, match="Invalid UnionType type"):
        normalize_union_type(bad_type)
    with pytest.raises(ModelFormatError, match="Invalid UnionDissolutionType type"):
        normalize_dissolution_type(bad_type)


@pytest.mark.regression
def test_vital_normalizers_reject_unregistered_tokens() -> None:
    """Verify all three vital normalizers raise ModelFormatError on unknown string tokens."""
    with pytest.raises(ModelFormatError, match="Cannot normalize"):
        normalize_pedigree("UNKNOWN_PEDIGREE")
    with pytest.raises(ModelFormatError, match="Cannot normalize"):
        normalize_union_type("UNKNOWN_UNION")
    with pytest.raises(ModelFormatError, match="Cannot normalize"):
        normalize_dissolution_type("UNKNOWN_DISSOLUTION")
