"""Path: tests/test_gen_desk/test_db/test_mapper/test_personas.py

Unit, property, and regression verification suite for IndividualRowMapper and FamilyRowMapper.

Operational Role:
    1:1 verification suite for src/gda/db/mapper/personas.py. Validates
    lossless round-trip mapping for Individual and Family entities (including
    Hypothesis property round-trips and corrupt JSON column guards).
"""

from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

import gen_desk.db.mapper.personas as personas_mod
from gen_desk.core.enums.date import DateModifier
from gen_desk.core.enums.vital import PedigreeType, UnionDissolutionType, UnionType
from gen_desk.db.exceptions import EntityMappingError
from gen_desk.db.mapper.personas import FamilyRowMapper, IndividualRowMapper
from gen_desk.model.atom.id import FamilyID, IndividualID
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate, TimePeriod
from gen_desk.model.base.family import ChildLink, FamilyUnion
from gen_desk.model.base.name import NamePerson
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.entity.family import Family
from gen_desk.model.entity.individual import Individual

__version__ = "1.0.1+build.1"

_ST_PERSON_NAME = (
    st.from_regex(r"[A-Za-z][A-Za-z '\-]{0,20}", fullmatch=True)
    .map(lambda s: " ".join(s.split()))
    .filter(bool)
)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Public __all__ manifest smoke check.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
@pytest.mark.integrity
def test_personas_mapper_dunder_all() -> None:
    """Verify gda.db.mapper.personas.__all__ is sorted."""
    assert personas_mod.__all__ == ["FamilyRowMapper", "IndividualRowMapper"]


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Full and sparse Individual/Family row mapping round-trips.
# ==============================================================================


@pytest.mark.integration
def test_individual_row_mapper_full_and_sparse_round_trip(
    valid_audit: AuditStamp,
) -> None:
    """Verify IndividualRowMapper round-trips full and minimal Individual entities."""
    name_obj = NamePerson(
        raw="Dr. Abigail Quincy Smith Jr.",
        canonical="Abigail Quincy Smith",
        prefix="Dr.",
        given="Abigail",
        middle="Quincy",
        surname="Smith",
        suffix="Jr.",
        married=["Adams"],
        aliases=["Abby"],
        alt_spellings=["Smyth"],
        comment="First Lady",
    )
    ind = Individual.create(
        individual_id="IND-000001",
        canonical_urn="urn:gda:ind:smith_abigail",
        name=name_obj,
        gender="F",
        birth_date="1744-11-22",
        birth_place_id="LOC-000001",
        death_date="1818-10-28",
        death_place_id="SID-000001",
        is_deceased=True,
        audit=valid_audit,
        tombstone=Tombstone(
            is_deprecated=True,
            deprecated_at=valid_audit.updated_at,
            superseded_by=IndividualID("IND-000002"),
        ),
    )

    mapper = IndividualRowMapper()
    assert mapper.from_row(mapper.to_row(ind)) == ind

    b_between = EventDate.create(
        date="1850-01-01",
        modifier=DateModifier.BETWEEN,
        end_date="1850-12-31",
    )
    ind_sparse = Individual.create(
        individual_id="IND-000005",
        canonical_urn="urn:gda:ind:jane_smith_1850",
        name="Jane Smith",
        gender="F",
        birth_date=b_between,
        audit=valid_audit,
    )
    sparse_row = mapper.to_row(ind_sparse)
    sparse_row["married_names_json"] = None
    sparse_row["aliases_json"] = None
    sparse_row["alt_spellings_json"] = None
    assert mapper.from_row(sparse_row) == ind_sparse


@pytest.mark.integration
def test_family_row_mapper_full_and_sparse_round_trip(
    valid_audit: AuditStamp,
) -> None:
    """Verify FamilyRowMapper round-trips full and minimal Family entities."""
    union = FamilyUnion.create(
        union_type=UnionType.MARRIED,
        dissolution_type=UnionDissolutionType.DEATH,
        period=TimePeriod(
            start_date=EventDate.create("1764-10-25"),
            end_date=EventDate.create("1818-10-28"),
        ),
    )
    fam = Family.create(
        family_id="FAM-000001",
        canonical_urn="urn:gda:fam:adams_smith",
        union=union,
        partner_ids=["IND-000001", "IND-000002"],
        children=[ChildLink.create("IND-000003", PedigreeType.BIRTH)],
        audit=valid_audit,
        tombstone=Tombstone(
            is_deprecated=True,
            deprecated_at=valid_audit.updated_at,
            superseded_by=FamilyID("FAM-000002"),
        ),
    )

    mapper = FamilyRowMapper()
    assert mapper.from_row(mapper.to_row(fam)) == fam

    fam_min = Family.create(
        family_id="FAM-000002",
        canonical_urn="urn:gda:fam:minimal",
        partner_ids=["IND-000001"],
        audit=valid_audit,
    )
    min_row = mapper.to_row(fam_min)
    min_row["partner_ids_json"] = None
    min_row["children_json"] = None
    restored_min = mapper.from_row(min_row)
    assert restored_min.id == FamilyID("FAM-000002")
    assert restored_min.partner_ids == []
    assert restored_min.children == []


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Hypothesis lossless round-trips for Individual and Family (GAP-02).
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
@given(
    person_name=_ST_PERSON_NAME,
    gender=st.sampled_from(["M", "F", "U"]),
)
@settings(max_examples=25)
def test_individual_row_mapper_hypothesis_round_trip(
    person_name: str,
    gender: str,
) -> None:
    """Verify IndividualRowMapper lossless to_row -> from_row round-trip."""
    ind = Individual.create(
        individual_id="IND-000001",
        canonical_urn="urn:gda:ind:prop_test",
        name=person_name,
        gender=gender,
    )
    mapper = IndividualRowMapper()
    assert mapper.from_row(mapper.to_row(ind)) == ind


@pytest.mark.unit
@pytest.mark.integrity
@given(
    union_type=st.sampled_from(list(UnionType)),
    pedigree=st.sampled_from(list(PedigreeType)),
)
@settings(max_examples=25)
def test_family_row_mapper_hypothesis_round_trip(
    union_type: UnionType,
    pedigree: PedigreeType,
) -> None:
    """Verify FamilyRowMapper lossless to_row -> from_row round-trip."""
    fam = Family.create(
        family_id="FAM-000001",
        canonical_urn="urn:gda:fam:prop_test",
        union=FamilyUnion.create(union_type=union_type),
        partner_ids=["IND-000001", "IND-000002"],
        children=[ChildLink.create("IND-000003", pedigree)],
    )
    mapper = FamilyRowMapper()
    assert mapper.from_row(mapper.to_row(fam)) == fam


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Corrupt rows and malformed JSON columns wrapped in EntityMappingError (GAP-03).
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_personas_mappers_corrupt_rows_and_json_raise_error(
    valid_audit: AuditStamp,
) -> None:
    """Verify IndividualRowMapper and FamilyRowMapper wrap corrupt rows/JSON in EntityMappingError."""
    with pytest.raises(EntityMappingError, match="Failed to map row to Individual"):
        IndividualRowMapper().from_row({"id": None})

    with pytest.raises(EntityMappingError, match="Failed to map row to Family"):
        FamilyRowMapper().from_row({"id": None})

    ind = Individual.create(
        individual_id="IND-000001",
        canonical_urn="urn:gda:ind:smith",
        name="John Smith",
        audit=valid_audit,
    )
    bad_ind_row = IndividualRowMapper().to_row(ind)
    bad_ind_row["aliases_json"] = "{corrupt"
    with pytest.raises(EntityMappingError, match="Failed to map row to Individual"):
        IndividualRowMapper().from_row(bad_ind_row)

    fam = Family.create(
        family_id="FAM-000001",
        canonical_urn="urn:gda:fam:smith",
        audit=valid_audit,
    )
    bad_fam_row = FamilyRowMapper().to_row(fam)
    bad_fam_row["children_json"] = "{corrupt"
    with pytest.raises(EntityMappingError, match="Failed to map row to Family"):
        FamilyRowMapper().from_row(bad_fam_row)
