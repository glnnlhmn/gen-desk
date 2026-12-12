"""Path: tests/test_gen_desk/test_entity/test_individuals/test_individuals_validation.py

Comprehensive test suite for gda.entity.individuals.validation.

Operational Role:
    Exercises valid_urn (with parametrized and Hypothesis property checks),
    valid_individual, valid_collection_references, valid_collection_tombstones,
    valid_collection_indexes, and valid_collection_all.
"""

from __future__ import annotations

from collections.abc import Callable
from unittest.mock import MagicMock

import pytest
from hypothesis import given
from hypothesis import strategies as st

from gen_desk.entity.individuals.collection import Individuals
from gen_desk.entity.individuals.errors import IndividualValidationError
from gen_desk.entity.individuals.validation import (
    valid_collection_all,
    valid_collection_indexes,
    valid_collection_references,
    valid_collection_tombstones,
    valid_individual,
    valid_urn,
)
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import IndividualID, LocationID, SiteID
from gen_desk.model.base.name import NamePerson
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.entity.individual import Individual

__version__ = "1.0.1+build.1"

_ST_URN_SEGMENT = st.from_regex(r"[a-z0-9][a-z0-9_-]{0,12}", fullmatch=True)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Conforming Individual URN, entity, and full collection validation smoke check.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_valid_individual_and_collection_all_smoke(
    make_individual: Callable[..., Individual],
) -> None:
    """Verify valid_urn, valid_individual, and valid_collection_all pass on clean state."""
    assert valid_urn("urn:gda:ind:smith_john_1842") is True
    ind = make_individual("IND-000001")
    assert valid_individual(ind) is True
    assert valid_collection_all(Individuals([ind])) is True


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Hypothesis URN generation and vital place FK reference verification.
# ==============================================================================


@pytest.mark.unit
@given(segments=st.lists(_ST_URN_SEGMENT, min_size=1, max_size=4))
def test_valid_urn_accepts_hypothesis_generated_individual_urns(segments: list[str]) -> None:
    """Verify valid_urn accepts any valid lowercase colon-delimited individual URN."""
    urn = "urn:gda:ind:" + ":".join(segments)
    assert valid_urn(urn) is True


@pytest.mark.unit
def test_valid_collection_references_passes_for_none_and_valid_place_fks(
    make_individual: Callable[..., Individual],
    mock_locations_collection: MagicMock,
    mock_sites_collection: MagicMock,
) -> None:
    """Verify valid_collection_references passes when place FKs are None or active."""
    i_none = make_individual("IND-000001", birth_place_id=None, death_place_id=None)
    i_valid = make_individual(
        "IND-000002",
        birth_place_id="LOC-000001",
        death_place_id="SID-000001",
    )
    coll = Individuals([i_none, i_valid])
    assert (
        valid_collection_references(
            coll,
            locations_collection=mock_locations_collection,
            sites_collection=mock_sites_collection,
        )
        is True
    )
    assert valid_collection_references(coll) is True


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Malformed URNs, corrupt Individual attributes, broken FKs, tombstones, indexes.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("bad_urn", "match_pattern"),
    [
        ("", "Invalid canonical_urn format"),
        ("urn:gda:site:wrong_prefix", "Invalid canonical_urn format"),
        ("urn:gda:ind:smith::john", "Contains empty or adjacent delimiters"),
    ],
    ids=["empty", "wrong-prefix", "adjacent-colons"],
)
def test_valid_urn_rejects_malformed_inputs(bad_urn: str, match_pattern: str) -> None:
    """Verify valid_urn raises IndividualValidationError on invalid URN strings."""
    with pytest.raises(IndividualValidationError, match=match_pattern):
        valid_urn(bad_urn)


@pytest.mark.unit
@pytest.mark.regression
def test_valid_individual_rejects_blank_name_and_non_enum_gender(
    make_individual: Callable[..., Individual],
) -> None:
    """Verify valid_individual enforces non-blank canonical name and GenderAtom type."""
    blank_name_ind = make_individual("IND-000002")
    object.__setattr__(blank_name_ind.name, "canonical", " ")
    with pytest.raises(IndividualValidationError, match="canonical name cannot be blank"):
        valid_individual(blank_name_ind)

    bad_gender_ind = make_individual("IND-000003")
    object.__setattr__(bad_gender_ind, "gender", "NOT_A_GENDER_ATOM")
    with pytest.raises(IndividualValidationError, match="must be a GenderAtom instance"):
        valid_individual(bad_gender_ind)


@pytest.mark.unit
@pytest.mark.regression
def test_valid_collection_references_detects_missing_and_malformed_place_fks(
    make_individual: Callable[..., Individual],
    mock_locations_collection: MagicMock,
    mock_sites_collection: MagicMock,
) -> None:
    """Verify valid_collection_references flags missing and malformed birth/death place FKs."""
    i_bad_missing = make_individual(
        "IND-000003",
        birth_place_id="LOC-000099",
        death_place_id="SID-000099",
    )
    i_bad_type = make_individual("IND-000004")
    object.__setattr__(i_bad_type, "birth_place_id", "BAD-1")
    object.__setattr__(i_bad_type, "death_place_id", "BAD-2")
    bad_coll = Individuals([i_bad_missing, i_bad_type])
    assert (
        valid_collection_references(
            bad_coll,
            locations_collection=mock_locations_collection,
            sites_collection=mock_sites_collection,
        )
        is False
    )


@pytest.mark.unit
@pytest.mark.regression
def test_valid_collection_tombstones_checks_all_supersession_branches(
    make_individual: Callable[..., Individual],
    fixed_utc_timestamp: IsoTimestamp,
) -> None:
    """Verify valid_collection_tombstones validates self, missing, and deprecated replacements."""
    active = make_individual("IND-000001")
    dead_no_sup = make_individual(
        "IND-000002",
        tombstone=Tombstone[IndividualID]().retire(timestamp=fixed_utc_timestamp),
    )
    dead_valid_sup = make_individual(
        "IND-000003",
        tombstone=Tombstone[IndividualID]().retire(
            timestamp=fixed_utc_timestamp, superseded_by=IndividualID("IND-000001")
        ),
    )
    assert valid_collection_tombstones(Individuals([active, dead_no_sup, dead_valid_sup])) is True

    dead_self = make_individual(
        "IND-000004",
        tombstone=Tombstone[IndividualID]().retire(timestamp=fixed_utc_timestamp),
    )
    object.__setattr__(dead_self.tombstone, "superseded_by", IndividualID("IND-000004"))

    dead_missing = make_individual(
        "IND-000005",
        tombstone=Tombstone[IndividualID]().retire(
            timestamp=fixed_utc_timestamp, superseded_by=IndividualID("IND-000099")
        ),
    )
    dead_to_dead = make_individual(
        "IND-000006",
        tombstone=Tombstone[IndividualID]().retire(
            timestamp=fixed_utc_timestamp, superseded_by=IndividualID("IND-000002")
        ),
    )
    bad_coll = Individuals([active, dead_no_sup, dead_self, dead_missing, dead_to_dead])
    assert valid_collection_tombstones(bad_coll) is False


@pytest.mark.unit
@pytest.mark.regression
def test_valid_collection_indexes_and_valid_collection_all_detect_corruption(
    make_individual: Callable[..., Individual],
) -> None:
    """Verify valid_collection_indexes detects desynchronization across all secondary indexes."""
    i1 = make_individual("IND-000001", birth_place_id=None, death_place_id=None)
    name2 = NamePerson.create(raw="Abigail Smith", given="Abigail", surname="Smith").add_alias(
        "Abby"
    )
    i2 = make_individual(
        "IND-000002",
        name=name2,
        canonical_urn="urn:gda:ind:smith_abigail",
        birth_place_id="LOC-000001",
        death_place_id="SID-000001",
    )
    coll = Individuals([i1, i2])
    assert valid_collection_indexes(coll) is True

    coll._urn_index["urn:gda:ind:smith_abigail"] = i1.id
    coll._urn_index.pop(i1.canonical_urn, None)
    coll._urn_index["urn:gda:ind:dangling"] = IndividualID("IND-999999")
    coll._alias_index.clear()
    coll._surname_index.clear()
    coll._location_index.clear()
    coll._site_index.clear()
    assert valid_collection_indexes(coll) is False

    coll2 = Individuals([i1, i2])
    coll2._alias_index["abby"].discard(i2.id)
    coll2._surname_index["smith"].discard(i2.id)
    coll2._location_index[LocationID("LOC-000001")].discard(i2.id)
    coll2._site_index[SiteID("SID-000001")].discard(i2.id)
    assert valid_collection_indexes(coll2) is False
    assert valid_collection_all(coll2) is False
