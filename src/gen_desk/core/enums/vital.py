"""Path: src/gen_desk/core/enums/vital.py

Demographic statuses, vital event assertions, biographical traits, and domestic relations enums.

Operational Role:
    Defines controlled vocabularies for vital life events, domestic unions,
    marital dissolutions, pedigree linkages, mortuary disposition types,
    educational attainment, physical trait classifications, and synonym-aware
    normalizers for PedigreeType, UnionType, and UnionDissolutionType.
"""

from __future__ import annotations

from gen_desk.core.enums.base import GDAStrEnum
from gen_desk.core.enums.coercion import coerce_enum
from gen_desk.core.errors import ModelFormatError

__version__ = "1.0.1+build.1"

__all__ = [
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
]


# ==============================================================================
# Domestic Unions, Dissolutions & Lineage Pedigree
# ==============================================================================


class UnionType(GDAStrEnum):
    """Classification of union or domestic partnership inception."""

    MARRIED = "MARRIED"
    COMMON_LAW = "COMMON_LAW"
    CIVIL_UNION = "CIVIL_UNION"
    INFORMAL = "INFORMAL"
    UNKNOWN = "UNKNOWN"


class UnionDissolutionType(GDAStrEnum):
    """Classification of union dissolution, separation, or termination."""

    DIVORCE = "DIVORCE"
    ANNULMENT = "ANNULMENT"
    SEPARATION = "SEPARATION"
    DEATH = "DEATH"
    DESERTION = "DESERTION"
    UNKNOWN = "UNKNOWN"


class PedigreeType(GDAStrEnum):
    """Lineage pedigree classification connecting a child to a family unit."""

    BIRTH = "BIRTH"
    ADOPTED = "ADOPTED"
    STEP = "STEP"
    FOSTER = "FOSTER"
    UNKNOWN = "UNKNOWN"


_PEDIGREE_SYNONYMS: dict[str, PedigreeType] = {
    "BIOLOGICAL": PedigreeType.BIRTH,
}

_UNION_TYPE_SYNONYMS: dict[str, UnionType] = {
    "MARRIAGE": UnionType.MARRIED,
}

_DISSOLUTION_SYNONYMS: dict[str, UnionDissolutionType] = {
    "DIVORCED": UnionDissolutionType.DIVORCE,
    "ANNULLED": UnionDissolutionType.ANNULMENT,
    "SEPARATED": UnionDissolutionType.SEPARATION,
}


def normalize_pedigree(value: PedigreeType | str) -> PedigreeType:
    """Normalize a PedigreeType enum or string token (including 'BIOLOGICAL' -> BIRTH)."""
    if isinstance(value, PedigreeType):
        return value
    if not isinstance(value, str):
        raise ModelFormatError(f"Invalid PedigreeType type: {type(value).__name__}.")
    token = value.strip().upper()
    if token in _PEDIGREE_SYNONYMS:
        return _PEDIGREE_SYNONYMS[token]
    try:
        return coerce_enum(PedigreeType, value, field_name="pedigree")
    except ModelFormatError as err:
        raise ModelFormatError(
            f"Cannot normalize '{value}' to a valid PedigreeType.",
            details={"pedigree": value},
        ) from err


def normalize_union_type(value: UnionType | str) -> UnionType:
    """Normalize a UnionType enum or string token (including 'MARRIAGE' -> MARRIED)."""
    if isinstance(value, UnionType):
        return value
    if not isinstance(value, str):
        raise ModelFormatError(f"Invalid UnionType type: {type(value).__name__}.")
    token = value.strip().upper()
    if token in _UNION_TYPE_SYNONYMS:
        return _UNION_TYPE_SYNONYMS[token]
    try:
        return coerce_enum(UnionType, value, field_name="union_type")
    except ModelFormatError as err:
        raise ModelFormatError(
            f"Cannot normalize '{value}' to a valid UnionType.",
            details={"union_type": value},
        ) from err


def normalize_dissolution_type(
    value: UnionDissolutionType | str | None,
) -> UnionDissolutionType | None:
    """Normalize a UnionDissolutionType enum, string synonym, or None."""
    if value is None:
        return None
    if isinstance(value, UnionDissolutionType):
        return value
    if not isinstance(value, str):
        raise ModelFormatError(f"Invalid UnionDissolutionType type: {type(value).__name__}.")
    token = value.strip().upper()
    if token in _DISSOLUTION_SYNONYMS:
        return _DISSOLUTION_SYNONYMS[token]
    try:
        return coerce_enum(UnionDissolutionType, value, field_name="dissolution_type")
    except ModelFormatError as err:
        raise ModelFormatError(
            f"Cannot normalize '{value}' to a valid UnionDissolutionType.",
            details={"dissolution_type": value},
        ) from err


class MaritalStatus(GDAStrEnum):
    """Marital status recorded on historical schedules and vital certificates."""

    SINGLE = "SINGLE"
    MARRIED = "MARRIED"
    WIDOWED = "WIDOWED"
    DIVORCED = "DIVORCED"
    UNKNOWN = "UNKNOWN"


class DivorceDecreeType(GDAStrEnum):
    """Legal classifications for divorce and dissolution decrees."""

    ABSOLUTE = "ABSOLUTE"
    BED_AND_BOARD = "BED_AND_BOARD"
    ANNULMENT = "ANNULMENT"
    DISMISSED = "DISMISSED"
    OTHER = "OTHER"


class LegalPlaintiff(GDAStrEnum):
    """Designation of plaintiff party in civil proceedings."""

    HUSBAND = "HUSBAND"
    WIFE = "WIFE"
    OTHER = "OTHER"


# ==============================================================================
# Vital Birth, Mortality & Disposition Assertions
# ==============================================================================


class MannerOfDeath(GDAStrEnum):
    """Categorical manner of death classification."""

    NATURAL = "NATURAL"
    ACCIDENT = "ACCIDENT"
    SUICIDE = "SUICIDE"
    HOMICIDE = "HOMICIDE"
    PENDING = "PENDING"
    UNKNOWN = "UNKNOWN"


class BirthPlurality(GDAStrEnum):
    """Birth plurality recorded on vital birth registers."""

    SINGLE = "SINGLE"
    TWIN = "TWIN"
    TRIPLET = "TRIPLET"
    QUADRUPLET = "QUADRUPLET"


class DispositionType(GDAStrEnum):
    """Manner of mortal disposition on death certificates."""

    BURIAL = "BURIAL"
    CREMATION = "CREMATION"
    REMOVAL = "REMOVAL"
    ENTOMBMENT = "ENTOMBMENT"
    DONATION = "DONATION"
    OTHER = "OTHER"


class VitalModifier(GDAStrEnum):
    """Vital condition modifiers for birth and infant death assertions."""

    STILLBORN = "STILLBORN"
    INFANT = "INFANT"
    ILLEGITIMATE = "ILLEGITIMATE"
    POSTHUMOUS = "POSTHUMOUS"
    LEGITIMATED = "LEGITIMATED"


# ==============================================================================
# Onomastic Contexts & Biographical Traits
# ==============================================================================


class HistoricNameType(GDAStrEnum):
    """Functional classification of historical naming variants and cultural contexts."""

    PRIMARY = "PRIMARY"
    HISTORICAL = "HISTORICAL"
    COLLOQUIAL = "COLLOQUIAL"
    COLONIAL = "COLONIAL"
    INDIGENOUS = "INDIGENOUS"


class PhysicalBuild(GDAStrEnum):
    """Physical build classifications extracted from historical draft records."""

    SLENDER = "SLENDER"
    MEDIUM = "MEDIUM"
    STOUT = "STOUT"


class EyeColor(GDAStrEnum):
    """Eye color categories extracted from historical draft or identification cards."""

    BLUE = "BLUE"
    BROWN = "BROWN"
    GREY = "GREY"
    HAZEL = "HAZEL"
    BLACK = "BLACK"
    GREEN = "GREEN"
    OTHER = "OTHER"
    UNKNOWN = "UNKNOWN"


class HairColor(GDAStrEnum):
    """Hair color categories extracted from historical draft or identification cards."""

    BLONDE = "BLONDE"
    BROWN = "BROWN"
    BLACK = "BLACK"
    RED = "RED"
    GREY = "GREY"
    BALD = "BALD"
    WHITE = "WHITE"
    OTHER = "OTHER"
    UNKNOWN = "UNKNOWN"


class EducationLevel(GDAStrEnum):
    """Standard educational attainment tokens."""

    ELEM = "ELEM"
    HS = "HS"
    COLL = "COLL"
    GRAD = "GRAD"
    VOC = "VOC"
    OTHER = "OTHER"
