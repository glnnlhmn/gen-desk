"""Path: tests/test_gen_desk/test_entity/test_facts/test_facts_collection.py

Comprehensive unit and regression test suite for Facts collection manager.

Operational Role:
    Verifies Facts initialization, containment, graveyard isolation,
    resolve_active, atomic evolve() and update() index synchronization,
    chronological timeline queries, FK validation guards, and persistence
    facade delegation.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from gen_desk.core.enums.core import AssociatedRole, FactType
from gen_desk.core.errors import ModelFormatError
from gen_desk.entity.facts.collection import Facts
from gen_desk.entity.facts.errors import FactNotFoundError, FactValidationError
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import FactID, FamilyID, IndividualID, LocationID, SiteID
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.entity.fact import Fact, FactParticipant

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Initialization, dirty tracking, and active/graveyard iteration smoke checks.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_facts_init_and_dirty_tracking_smoke(make_fact: Callable[..., Fact]) -> None:
    """Verify Facts initialization with empty state and pre-populated list."""
    empty = Facts()
    assert len(empty) == 0
    assert empty.is_dirty is False

    f1 = make_fact("FID-000001").mark_dirty()
    f2 = make_fact(
        "FID-000002",
        fact_type=FactType.MARRIAGE,
        title="Marriage of John and Abigail",
        primary_subject_id=FamilyID("FAM-000001"),
    )
    populated = Facts([f1, f2])
    assert len(populated) == 2
    assert populated.is_dirty is True
    assert populated.dirty_entities() == [f1]
    populated.mark_clean()
    assert populated.is_dirty is False
    assert populated.dirty_entities() == []


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Evolve/update index synchronization, timeline sorting, and creation modes.
# ==============================================================================


@pytest.mark.unit
def test_facts_evolve_and_update_reindex_all_buckets(
    make_fact: Callable[..., Fact],
) -> None:
    """Verify evolve() and update() synchronize URN, subject, type, place, and participant indexes."""
    coll = Facts()
    fact = make_fact(
        "FID-000001",
        fact_type=FactType.BIRTH,
        primary_subject_id="IND-000001",
        canonical_urn="urn:gda:fact:birth_1",
        location_id="LOC-000001",
        site_id="SID-000001",
        participants=[FactParticipant.create("IND-000010", AssociatedRole.WITNESS)],
    )
    coll.add(fact)

    updated = coll.evolve(
        "FID-000001",
        fact_type=FactType.MARRIAGE,
        primary_subject_id=FamilyID("FAM-000001"),
        canonical_urn="urn:gda:fact:marriage_1",
        location_id=LocationID("LOC-000002"),
        site_id=SiteID("SID-000002"),
        participants=[FactParticipant.create("IND-000011", AssociatedRole.CLERGY)],
    )

    assert "urn:gda:fact:birth_1" not in coll._urn_index
    assert coll["urn:gda:fact:marriage_1"] is updated
    assert coll.find_by_subject("IND-000001") == []
    assert coll.find_by_subject("FAM-000001") == [updated]
    assert coll.find_by_subject(FamilyID("FAM-000001")) == [updated]
    assert coll.find_by_type("BIRTH") == []
    assert coll.find_by_type(FactType.MARRIAGE) == [updated]
    assert coll.find_by_location("LOC-000001") == []
    assert coll.find_by_location(LocationID("LOC-000002")) == [updated]
    assert coll.find_by_site("SID-000001") == []
    assert coll.find_by_site(SiteID("SID-000002")) == [updated]
    assert coll.find_by_participant("IND-000010") == []
    assert coll.find_by_participant(IndividualID("IND-000011")) == [updated]


@pytest.mark.unit
def test_facts_create_variants_and_chronological_timeline(
    mock_locations_collection: MagicMock,
    mock_sites_collection: MagicMock,
    mock_individuals_collection: MagicMock,
    mock_families_collection: MagicMock,
) -> None:
    """Verify Facts.create supports auto-URN, explicit URN, family subjects, and timeline sorting."""
    coll = Facts()

    f1 = coll.create(
        fact_type="DEATH",
        title="Death of John",
        primary_subject_id="IND-000001",
        date="1910-04-02",
        participants=[FactParticipant.create("IND-000010", AssociatedRole.WITNESS)],
        individuals_collection=mock_individuals_collection,
    )
    assert f1.id == FactID("FID-000001")
    assert f1.canonical_urn == "urn:gda:fact:ind_000001:death_f000001"

    f2 = coll.create(
        fact_type=FactType.BIRTH,
        title="Birth of John",
        primary_subject_id=IndividualID("IND-000001"),
        canonical_urn="urn:gda:fact:custom:birth_1",
        date="1842-05-14",
        location_id=LocationID("LOC-000001"),
        site_id=SiteID("SID-000001"),
        locations_collection=mock_locations_collection,
        sites_collection=mock_sites_collection,
        individuals_collection=mock_individuals_collection,
    )
    assert f2.canonical_urn == "urn:gda:fact:custom:birth_1"

    f3 = coll.create(
        fact_type=FactType.MARRIAGE,
        title="Marriage of Family",
        primary_subject_id=FamilyID("FAM-000001"),
        families_collection=mock_families_collection,
    )
    assert f3.primary_subject_id == FamilyID("FAM-000001")

    timeline = coll.find_by_subject("IND-000001")
    assert [f.id for f in timeline] == [f2.id, f1.id]


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Graveyard isolation, resolve_active chains/cycles, and shared bucket retention.
# ==============================================================================


@pytest.mark.unit
def test_facts_containment_graveyard_and_resolve_active(
    make_fact: Callable[..., Fact],
    active_fact: Fact,
    tombstoned_fact: Fact,
    fixed_utc_timestamp: IsoTimestamp,
) -> None:
    """Verify containment, lookup, graveyard isolation, and resolve_active chains/cycles."""
    sup_fact = make_fact(
        "FID-000003",
        tombstone=Tombstone[FactID]().retire(
            timestamp=fixed_utc_timestamp, superseded_by=active_fact.id
        ),
    )
    cyc1 = make_fact(
        "FID-000004",
        tombstone=Tombstone[FactID]().retire(
            timestamp=fixed_utc_timestamp, superseded_by=FactID("FID-000005")
        ),
    )
    cyc2 = make_fact(
        "FID-000005",
        tombstone=Tombstone[FactID]().retire(
            timestamp=fixed_utc_timestamp, superseded_by=FactID("FID-000004")
        ),
    )
    coll = Facts([active_fact, tombstoned_fact, sup_fact, cyc1, cyc2])

    assert active_fact.id in coll
    assert "FID-000001" in coll
    assert active_fact.canonical_urn in coll
    assert tombstoned_fact.id not in coll
    assert "FID-000002" not in coll
    assert tombstoned_fact.canonical_urn not in coll
    assert "FID-999999" not in coll
    assert "urn:gda:fact:missing" not in coll
    assert 12345 not in coll  # type: ignore[operator]

    assert coll[active_fact.id] is active_fact
    assert coll["FID-000001"] is active_fact
    assert coll[active_fact.canonical_urn] is active_fact
    assert coll.get("FID-000001") is active_fact
    assert coll.get("FID-999999") is None

    assert coll.get_any("FID-000002") is tombstoned_fact
    assert coll.get_any("FID-999999") is None
    assert coll.get_any(12345) is None  # type: ignore[arg-type]
    assert len(coll.find_tombstoned()) == 4
    assert coll.resolve_active("FID-000001") is active_fact
    assert coll.resolve_active("FID-000003") is active_fact
    assert coll.resolve_active("FID-000002") is None
    assert coll.resolve_active("FID-000004") is None
    assert coll.resolve_active("FID-999999") is None

    active_only = Facts([active_fact, tombstoned_fact])
    assert list(active_only) == [active_fact]
    assert list(active_only.iter_all()) == [active_fact, tombstoned_fact]


@pytest.mark.unit
def test_facts_update_retains_shared_buckets_and_handles_none_fks(
    make_fact: Callable[..., Fact],
) -> None:
    """Verify update retains index buckets when other facts share them and handles None FKs."""
    f1 = make_fact(
        "FID-000001",
        fact_type=FactType.CENSUS,
        primary_subject_id="IND-000001",
        location_id="LOC-000001",
        site_id="SID-000001",
        participants=[FactParticipant.create("IND-000010", AssociatedRole.WITNESS)],
    )
    f2 = make_fact(
        "FID-000002",
        fact_type=FactType.CENSUS,
        primary_subject_id="IND-000001",
        canonical_urn="urn:gda:fact:census_2",
        location_id="LOC-000001",
        site_id="SID-000001",
        participants=[
            FactParticipant.create("IND-000010", AssociatedRole.WITNESS),
            FactParticipant.create("IND-000012", AssociatedRole.INFORMANT),
        ],
    )
    coll = Facts([f1, f2])

    f2_updated = f2.evolve(
        fact_type=FactType.RESIDENCE,
        primary_subject_id=IndividualID("IND-000002"),
        location_id=None,
        site_id=None,
        participants=[FactParticipant.create("IND-000012", AssociatedRole.INFORMANT)],
    )
    coll.update(f2_updated)
    assert IndividualID("IND-000001") in coll._subject_index
    assert FactType.CENSUS in coll._type_index
    assert LocationID("LOC-000001") in coll._location_index
    assert SiteID("SID-000001") in coll._site_index
    assert IndividualID("IND-000010") in coll._participant_index

    coll.update(f2_updated.evolve(title="Updated Residence Title"))
    assert coll["FID-000002"].title == "Updated Residence Title"


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Lookup errors, type guards, and invalid FK rejections in create().
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_facts_lookup_type_and_create_error_guards(
    make_fact: Callable[..., Fact],
    tombstoned_fact: Fact,
    mock_locations_collection: MagicMock,
    mock_sites_collection: MagicMock,
    mock_individuals_collection: MagicMock,
    mock_families_collection: MagicMock,
) -> None:
    """Verify error handling for missing/tombstoned keys, bad types, and invalid FKs."""
    coll = Facts([tombstoned_fact])

    with pytest.raises(FactNotFoundError, match="not found"):
        _ = coll["FID-999999"]
    with pytest.raises(FactNotFoundError, match="not found"):
        _ = coll[12345]  # type: ignore[index]
    with pytest.raises(FactNotFoundError, match="tombstoned"):
        _ = coll[tombstoned_fact.id]

    with pytest.raises(TypeError, match="Expected Fact instance"):
        coll.add("not-a-fact")  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="Expected Fact instance"):
        coll.update("not-a-fact")  # type: ignore[arg-type]
    with pytest.raises(FactNotFoundError, match="not found in registry"):
        coll.update(make_fact("FID-000099"))

    with pytest.raises(ModelFormatError, match="cannot be blank"):
        coll.create(fact_type=FactType.BIRTH, title=" ", primary_subject_id="IND-000001")

    with pytest.raises(FactValidationError, match="Primary subject individual"):
        coll.create(
            fact_type=FactType.BIRTH,
            title="Birth",
            primary_subject_id="IND-999999",
            individuals_collection=mock_individuals_collection,
        )

    with pytest.raises(FactValidationError, match="Primary subject family"):
        coll.create(
            fact_type=FactType.MARRIAGE,
            title="Marriage",
            primary_subject_id="FAM-999999",
            families_collection=mock_families_collection,
        )

    with pytest.raises(FactValidationError, match="Participant individual"):
        coll.create(
            fact_type=FactType.BIRTH,
            title="Birth",
            primary_subject_id="IND-000001",
            participants=[FactParticipant.create("IND-999999", AssociatedRole.WITNESS)],
            individuals_collection=mock_individuals_collection,
        )

    with pytest.raises(FactValidationError, match="Governing location"):
        coll.create(
            fact_type=FactType.BIRTH,
            title="Birth",
            primary_subject_id="IND-000001",
            location_id="LOC-999999",
            locations_collection=mock_locations_collection,
        )

    with pytest.raises(FactValidationError, match="Venue site"):
        coll.create(
            fact_type=FactType.BIRTH,
            title="Birth",
            primary_subject_id="IND-000001",
            site_id="SID-999999",
            sites_collection=mock_sites_collection,
        )


# ==============================================================================
# GROUP 5: Filesystem, CLI & Integration
# Note: Database and JSON file facade delegation.
# ==============================================================================


@pytest.mark.unit
def test_facts_persistence_and_file_facades(
    active_fact: Fact,
    tmp_path: Path,
) -> None:
    """Verify from_database, load_from_db, save_to_db, refresh, import_file, and export_file."""
    with (
        patch("gen_desk.entity.facts.collection.load_from_db", return_value=1) as mock_load,
        patch("gen_desk.entity.facts.collection.save_to_db", return_value=1) as mock_save,
    ):
        db_coll = Facts.from_database()
        mock_load.assert_called_once_with(db_coll)

        db_coll.add(active_fact)
        assert db_coll.save_to_db() == 1
        assert db_coll.is_dirty is False
        mock_save.assert_called_once_with(db_coll)

        assert db_coll.load_from_db() == 1
        assert db_coll.refresh() == 1
        assert len(db_coll) == 0

    out_file = tmp_path / "facts.json"
    coll = Facts([active_fact])
    assert coll.export_file(out_file) == 1
    fresh = Facts()
    assert fresh.import_file(out_file) == 1
    assert len(fresh) == 1
