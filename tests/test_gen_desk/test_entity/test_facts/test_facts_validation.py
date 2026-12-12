"""Path: tests/test_gen_desk/test_entity/test_facts/test_facts_validation.py

Comprehensive test suite for gda.entity.facts.validation.

Operational Role:
    Exercises valid_urn (with parametrized and Hypothesis property checks),
    valid_fact, valid_collection_references, valid_collection_tombstones,
    valid_collection_indexes, and valid_collection_all.
"""

from __future__ import annotations

from collections.abc import Callable
from unittest.mock import MagicMock

import pytest
from hypothesis import given
from hypothesis import strategies as st

from gen_desk.core.enums.core import AssociatedRole, FactType
from gen_desk.entity.facts.collection import Facts
from gen_desk.entity.facts.errors import FactValidationError
from gen_desk.entity.facts.validation import (
    valid_collection_all,
    valid_collection_indexes,
    valid_collection_references,
    valid_collection_tombstones,
    valid_fact,
    valid_urn,
)
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import FactID, IndividualID, LocationID, SiteID
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.entity.fact import Fact, FactParticipant

__version__ = "1.0.1+build.1"

_ST_URN_SEGMENT = st.from_regex(r"[a-z0-9][a-z0-9_-]{0,12}", fullmatch=True)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Conforming Fact URN, entity, and full collection validation smoke check.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_valid_fact_and_collection_all_smoke(make_fact: Callable[..., Fact]) -> None:
    """Verify valid_urn, valid_fact, and valid_collection_all pass on clean state."""
    assert valid_urn("urn:gda:fact:ind_000001:birth_f000001") is True
    fact = make_fact("FID-000001")
    assert valid_fact(fact) is True
    assert valid_collection_all(Facts([fact])) is True


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Hypothesis URN generation and optional FK reference verification.
# ==============================================================================


@pytest.mark.unit
@given(segments=st.lists(_ST_URN_SEGMENT, min_size=1, max_size=4))
def test_valid_urn_accepts_hypothesis_generated_fact_urns(segments: list[str]) -> None:
    """Verify valid_urn accepts any valid lowercase colon-delimited fact URN."""
    urn = "urn:gda:fact:" + ":".join(segments)
    assert valid_urn(urn) is True


@pytest.mark.unit
def test_valid_collection_references_passes_for_none_and_valid_fks(
    make_fact: Callable[..., Fact],
    mock_locations_collection: MagicMock,
    mock_sites_collection: MagicMock,
    mock_individuals_collection: MagicMock,
    mock_families_collection: MagicMock,
) -> None:
    """Verify valid_collection_references passes when FKs are None or active."""
    f_none = make_fact("FID-000001", location_id=None, site_id=None)
    f_valid = make_fact("FID-000002", location_id="LOC-000001", site_id="SID-000001")
    f_fam = make_fact(
        "FID-000005",
        fact_type=FactType.MARRIAGE,
        primary_subject_id="FAM-000001",
        location_id=None,
        site_id=None,
    )
    coll = Facts([f_none, f_valid, f_fam])
    assert (
        valid_collection_references(
            coll,
            locations_collection=mock_locations_collection,
            sites_collection=mock_sites_collection,
            individuals_collection=mock_individuals_collection,
            families_collection=mock_families_collection,
        )
        is True
    )
    assert valid_collection_references(coll) is True


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Malformed URNs, corrupt Fact attributes, broken FKs, tombstones, indexes.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("bad_urn", "match_pattern"),
    [
        ("", "Invalid canonical_urn format"),
        ("urn:gda:site:wrong_prefix", "Invalid canonical_urn format"),
        ("urn:gda:fact:ind_000001::birth", "Contains empty or adjacent delimiters"),
    ],
    ids=["empty", "wrong-prefix", "adjacent-colons"],
)
def test_valid_urn_rejects_malformed_inputs(bad_urn: str, match_pattern: str) -> None:
    """Verify valid_urn raises FactValidationError on invalid URN strings."""
    with pytest.raises(FactValidationError, match=match_pattern):
        valid_urn(bad_urn)


@pytest.mark.unit
@pytest.mark.regression
def test_valid_fact_rejects_corrupt_title_type_and_subject(
    make_fact: Callable[..., Fact],
) -> None:
    """Verify valid_fact enforces non-blank title, FactType enum, and subject ID type."""
    blank_title_fact = make_fact("FID-000002")
    object.__setattr__(blank_title_fact, "title", " ")
    with pytest.raises(FactValidationError, match="title cannot be blank"):
        valid_fact(blank_title_fact)

    bad_type_fact = make_fact("FID-000003")
    object.__setattr__(bad_type_fact, "fact_type", "NOT_AN_ENUM")
    with pytest.raises(FactValidationError, match="must be a FactType enum"):
        valid_fact(bad_type_fact)

    bad_subj_fact = make_fact("FID-000004")
    object.__setattr__(bad_subj_fact, "primary_subject_id", "NOT_AN_ID")
    with pytest.raises(FactValidationError, match="must be IndividualID or FamilyID"):
        valid_fact(bad_subj_fact)


@pytest.mark.unit
@pytest.mark.regression
def test_valid_collection_references_detects_missing_and_malformed_fks(
    make_fact: Callable[..., Fact],
    mock_locations_collection: MagicMock,
    mock_sites_collection: MagicMock,
    mock_individuals_collection: MagicMock,
    mock_families_collection: MagicMock,
) -> None:
    """Verify valid_collection_references flags missing and malformed subject/participant/place FKs."""
    f_bad_missing = make_fact(
        "FID-000003",
        primary_subject_id="IND-000099",
        location_id="LOC-000099",
        site_id="SID-000099",
        participants=[FactParticipant.create("IND-000098", AssociatedRole.WITNESS)],
    )
    f_bad_fam = make_fact(
        "FID-000006",
        fact_type=FactType.MARRIAGE,
        primary_subject_id="FAM-000099",
    )
    f_bad_prefix = make_fact("FID-000004")
    object.__setattr__(f_bad_prefix, "primary_subject_id", "BAD-SUBJ")
    object.__setattr__(f_bad_prefix, "location_id", "BAD-1")
    object.__setattr__(f_bad_prefix, "site_id", "BAD-2")
    bad_coll = Facts([f_bad_missing, f_bad_fam, f_bad_prefix])
    assert (
        valid_collection_references(
            bad_coll,
            locations_collection=mock_locations_collection,
            sites_collection=mock_sites_collection,
            individuals_collection=mock_individuals_collection,
            families_collection=mock_families_collection,
        )
        is False
    )


@pytest.mark.unit
@pytest.mark.regression
def test_valid_collection_tombstones_checks_all_supersession_branches(
    make_fact: Callable[..., Fact],
    fixed_utc_timestamp: IsoTimestamp,
) -> None:
    """Verify valid_collection_tombstones validates self, missing, and deprecated replacements."""
    active = make_fact("FID-000001")
    dead_no_sup = make_fact(
        "FID-000002",
        tombstone=Tombstone[FactID]().retire(timestamp=fixed_utc_timestamp),
    )
    dead_valid_sup = make_fact(
        "FID-000003",
        tombstone=Tombstone[FactID]().retire(
            timestamp=fixed_utc_timestamp, superseded_by=FactID("FID-000001")
        ),
    )
    assert valid_collection_tombstones(Facts([active, dead_no_sup, dead_valid_sup])) is True

    dead_self = make_fact(
        "FID-000004",
        tombstone=Tombstone[FactID]().retire(timestamp=fixed_utc_timestamp),
    )
    object.__setattr__(dead_self.tombstone, "superseded_by", FactID("FID-000004"))

    dead_missing = make_fact(
        "FID-000005",
        tombstone=Tombstone[FactID]().retire(
            timestamp=fixed_utc_timestamp, superseded_by=FactID("FID-000099")
        ),
    )
    dead_to_dead = make_fact(
        "FID-000006",
        tombstone=Tombstone[FactID]().retire(
            timestamp=fixed_utc_timestamp, superseded_by=FactID("FID-000002")
        ),
    )
    bad_coll = Facts([active, dead_no_sup, dead_self, dead_missing, dead_to_dead])
    assert valid_collection_tombstones(bad_coll) is False


@pytest.mark.unit
@pytest.mark.regression
def test_valid_collection_indexes_and_valid_collection_all_detect_corruption(
    make_fact: Callable[..., Fact],
) -> None:
    """Verify valid_collection_indexes detects desynchronization across all secondary indexes."""
    f1 = make_fact("FID-000001", location_id=None, site_id=None, participants=[])
    f2 = make_fact(
        "FID-000002",
        canonical_urn="urn:gda:fact:event_2",
        location_id="LOC-000001",
        site_id="SID-000001",
    )
    coll = Facts([f1, f2])
    assert valid_collection_indexes(coll) is True

    coll._urn_index["urn:gda:fact:event_2"] = f1.id
    coll._urn_index.pop(f1.canonical_urn, None)
    coll._urn_index["urn:gda:fact:dangling"] = FactID("FID-999999")
    coll._subject_index.clear()
    coll._type_index.clear()
    coll._location_index.clear()
    coll._site_index.clear()
    coll._participant_index.clear()
    assert valid_collection_indexes(coll) is False

    coll2 = Facts([f1, f2])
    coll2._subject_index[f2.primary_subject_id].discard(f2.id)
    coll2._type_index[f2.fact_type].discard(f2.id)
    coll2._location_index[LocationID("LOC-000001")].discard(f2.id)
    coll2._site_index[SiteID("SID-000001")].discard(f2.id)
    coll2._participant_index[IndividualID("IND-000010")].discard(f2.id)
    assert valid_collection_indexes(coll2) is False
    assert valid_collection_all(coll2) is False
