"""Path: tests/test_gen_desk/test_entity/test_individuals/test_individuals_util.py

Comprehensive test suite verifying Individual lifecycle, JSON I/O, and SQLite persistence.

Operational Role:
    Exercises can_tombstone, tombstone_individual, can_undelete, undelete_individual,
    JSON export/import round-trips (including Hypothesis property tests),
    and SQLite database persistence routines.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from gen_desk.core.enums.archival import NoteType
from gen_desk.entity.individuals.collection import Individuals
from gen_desk.entity.individuals.errors import IndividualValidationError
from gen_desk.entity.individuals.util import (
    _check_place_ref,
    can_tombstone,
    can_undelete,
    export_file,
    import_file,
    load_from_db,
    save_to_db,
    tombstone_individual,
    undelete_individual,
)
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import IndividualID, NoteID
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.note import Note
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.entity.individual import Individual

__version__ = "1.0.1+build.1"

_ST_PERSON_NAME = (
    st.text(
        alphabet=st.characters(
            whitelist_categories=("L", "Zs"),
            blacklist_characters="\r\n\x00",
        ),
        min_size=1,
        max_size=24,
    )
    .map(lambda s: s.strip())
    .filter(bool)
)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Happy-path individual retirement with supersession and FK-verified restoration.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_tombstone_and_undelete_individual_smoke(
    make_individual: Callable[..., Individual],
    mock_locations_collection: MagicMock,
    mock_sites_collection: MagicMock,
) -> None:
    """Verify tombstone_individual and undelete_individual succeed on valid active/retired personas."""
    i1 = make_individual("IND-000001")
    i2 = make_individual("IND-000002")
    coll = Individuals([i1, i2])

    retired = tombstone_individual(coll, i1.id, reason="Merged", superseded_by=i2.id)
    assert retired.tombstone.is_deprecated is True
    assert retired.tombstone.superseded_by == i2.id
    assert retired.is_dirty is True

    restored = undelete_individual(
        coll,
        i1.id,
        locations_collection=mock_locations_collection,
        sites_collection=mock_sites_collection,
    )
    assert restored.tombstone.is_deprecated is False
    assert restored.is_dirty is True


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Standalone individual undelete branch and _check_place_ref non-ID fallback.
# ==============================================================================


@pytest.mark.unit
def test_undelete_individual_standalone_and_place_ref_fallback(
    make_individual: Callable[..., Individual],
    mock_locations_collection: MagicMock,
    mock_sites_collection: MagicMock,
    fixed_utc_timestamp: IsoTimestamp,
) -> None:
    """Verify standalone undelete without vital place FKs and _check_place_ref fallback."""
    assert (
        _check_place_ref(
            "unexpected-type",  # type: ignore[arg-type]
            "birth place",
            IndividualID("IND-000001"),
            mock_locations_collection,
            mock_sites_collection,
        )
        is None
    )

    standalone_dead = make_individual(
        "IND-000005",
        birth_place_id=None,
        death_place_id=None,
        tombstone=Tombstone[IndividualID]().retire(timestamp=fixed_utc_timestamp),
    )
    coll = Individuals([standalone_dead])
    restored = undelete_individual(coll, standalone_dead.id)
    assert restored.tombstone.is_deprecated is False


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Parametrized tombstone and undelete guard rejections.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("target_id", "superseded_by", "expected_msg"),
    [
        ("IND-999999", None, "does not exist"),
        ("IND-000003", None, "already tombstoned"),
        ("IND-000001", "IND-000001", "cannot be the entity itself"),
        ("IND-000001", "IND-888888", "does not exist"),
        ("IND-000001", "IND-000003", "itself tombstoned"),
    ],
    ids=[
        "missing-target",
        "already-tombstoned",
        "self-supersession",
        "missing-replacement",
        "tombstoned-replacement",
    ],
)
def test_can_tombstone_guard_rejections(
    make_individual: Callable[..., Individual],
    fixed_utc_timestamp: IsoTimestamp,
    target_id: str,
    superseded_by: str | None,
    expected_msg: str,
) -> None:
    """Verify can_tombstone rejects all invalid retirement preconditions."""
    i1 = make_individual("IND-000001")
    dead = make_individual(
        "IND-000003",
        tombstone=Tombstone[IndividualID]().retire(timestamp=fixed_utc_timestamp),
    )
    coll = Individuals([i1, dead])

    ok, err = can_tombstone(coll, target_id, superseded_by=superseded_by)
    assert ok is False
    assert expected_msg in str(err)

    with pytest.raises(IndividualValidationError, match=expected_msg):
        tombstone_individual(coll, target_id, reason="Invalid", superseded_by=superseded_by)


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("target_id", "expected_msg"),
    [
        ("IND-999999", "does not exist"),
        ("IND-000001", "is not tombstoned"),
        ("IND-000002", "birth place location 'LOC-999999' is missing"),
        ("IND-000003", "death place site 'SID-999999' is missing"),
    ],
    ids=[
        "missing-target",
        "not-tombstoned",
        "missing-birth-location",
        "missing-death-site",
    ],
)
def test_can_undelete_guard_rejections(
    make_individual: Callable[..., Individual],
    mock_locations_collection: MagicMock,
    mock_sites_collection: MagicMock,
    fixed_utc_timestamp: IsoTimestamp,
    target_id: str,
    expected_msg: str,
) -> None:
    """Verify can_undelete rejects missing, active, and FK-broken individuals."""
    active = make_individual("IND-000001")
    dead_bad_birth_loc = make_individual(
        "IND-000002",
        birth_place_id="LOC-999999",
        death_place_id=None,
        tombstone=Tombstone[IndividualID]().retire(timestamp=fixed_utc_timestamp),
    )
    dead_bad_death_site = make_individual(
        "IND-000003",
        birth_place_id="LOC-000001",
        death_place_id="SID-999999",
        tombstone=Tombstone[IndividualID]().retire(timestamp=fixed_utc_timestamp),
    )
    coll = Individuals([active, dead_bad_birth_loc, dead_bad_death_site])

    ok, err = can_undelete(
        coll,
        target_id,
        locations_collection=mock_locations_collection,
        sites_collection=mock_sites_collection,
    )
    assert ok is False
    assert expected_msg in str(err)

    with pytest.raises(IndividualValidationError, match=expected_msg):
        undelete_individual(
            coll,
            target_id,
            locations_collection=mock_locations_collection,
            sites_collection=mock_sites_collection,
        )


# ==============================================================================
# GROUP 5: Filesystem, CLI & Integration
# Note: JSON export/import round-trips (including Hypothesis) and SQLite persistence.
# ==============================================================================


@pytest.mark.integration
def test_import_and_export_file_round_trip_and_branches(
    valid_audit: AuditStamp,
    tmp_path: Path,
) -> None:
    """Verify import_file and export_file handle NamePerson dicts/strings, mononyms, audit, and graveyard."""
    assert import_file(Individuals(), tmp_path / "nonexistent.json") == 0

    direct_note = Note.create(
        note_id=NoteID("NOT-000001"),
        note_type=NoteType.GENERAL,
        text="Direct note",
        audit=valid_audit,
    )
    now_str = str(valid_audit.created_at)

    payload = {
        "individuals": [
            {
                "id": "IND-000001",
                "name": {
                    "raw": "Abigail Smith",
                    "canonical": "Abigail Smith",
                    "given": "Abigail",
                    "surname": "Smith",
                    "aliases": ["Abby"],
                    "married": ["Adams"],
                },
                "canonical_urn": "urn:gda:ind:smith_abigail",
                "gender": "F",
                "birth_date": "1744-11-22",
                "death_date": "1818-10-28",
                "birth_place_id": "LOC-000001",
                "death_place_id": "SID-000001",
                "alternate_names": ["Abby", "First Lady Abby"],
                "married_names": ["Adams", "Quincy-Adams"],
                "notes": [
                    {
                        "note_id": "NOT-000002",
                        "note_type": "RESEARCH",
                        "text": "With explicit audit",
                        "audit": {"created_at": now_str, "updated_at": now_str},
                    },
                    {
                        "note_id": "NOT-000003",
                        "note_type": "GENERAL",
                        "text": "Without explicit audit",
                    },
                    direct_note,
                    "ignored-non-dict-note",
                ],
                "audit": {"created_at": now_str, "updated_at": now_str},
                "tombstone": {
                    "is_deprecated": False,
                    "deprecated_at": None,
                    "superseded_by": None,
                },
            },
            {
                "id": "IND-000002",
                "name": "John Adams",
                "canonical_urn": "urn:gda:ind:adams_john",
                "sex": "M",
            },
            {
                "id": "IND-000003",
                "name": "Pocahontas",
                "canonical_urn": "urn:gda:ind:pocahontas",
                "sex": "F",
            },
        ]
    }
    in_path = tmp_path / "in_inds.json"
    in_path.write_text("{}", encoding="utf-8")

    coll = Individuals()
    with patch("gen_desk.io.json.GDAJsonIO.read", return_value=payload):
        assert import_file(coll, in_path) == 3

    i1 = coll["IND-000001"]
    assert "First Lady Abby" in i1.aliases
    assert "Quincy-Adams" in i1.married_names
    assert len(i1.notes) == 3

    coll.soft_delete("IND-000002", reason="Duplicate", superseded_by="IND-000001")
    out_all = tmp_path / "export" / "all_inds.json"
    out_active = tmp_path / "export" / "active_inds.json"
    assert export_file(coll, out_all, include_graveyard=True) == 3
    assert export_file(coll, out_active, include_graveyard=False) == 2

    reimported = Individuals()
    assert import_file(reimported, out_all) == 3
    assert len(reimported) == 2
    assert len(reimported.find_tombstoned()) == 1


@pytest.mark.integration
@given(person_name=_ST_PERSON_NAME, gender=st.sampled_from(["M", "F", "U"]))
@settings(max_examples=25)
def test_export_import_file_hypothesis_round_trip(
    tmp_path_factory: pytest.TempPathFactory,
    person_name: str,
    gender: str,
) -> None:
    """Verify export_file -> import_file lossless round-trip across generated person names."""
    work_dir = tmp_path_factory.mktemp("ind_prop")
    json_path = work_dir / "prop_inds.json"

    coll = Individuals()
    created = coll.create(name=person_name, gender=gender)
    assert export_file(coll, json_path) == 1

    restored = Individuals()
    assert import_file(restored, json_path) == 1
    loaded = restored[created.id]
    assert loaded.canonical_name == created.canonical_name
    assert loaded.gender == created.gender
    assert loaded.canonical_urn == created.canonical_urn


@pytest.mark.unit
def test_load_from_db_and_save_to_db_with_mocked_mapper(
    active_individual: Individual,
) -> None:
    """Verify load_from_db and save_to_db execute queries via IndividualRowMapper."""
    mock_cursor = MagicMock()
    mock_cursor.fetchall.return_value = [{"id": "IND-000001"}]
    mock_conn = MagicMock()
    mock_conn.execute.return_value = mock_cursor
    mock_tx = MagicMock()

    mock_session = MagicMock()
    mock_session.get_connection.return_value.__enter__.return_value = mock_conn
    mock_session.transaction.return_value.__enter__.return_value = mock_tx

    mock_mapper = MagicMock()
    mock_mapper.from_row.return_value = active_individual
    mock_mapper.to_row.return_value = {"id": "IND-000001", "name": "John Quincy Adams"}

    with (
        patch("gen_desk.db.session.DatabaseSessionManager", return_value=mock_session),
        patch("gen_desk.db.schema.SchemaManager") as mock_schema_cls,
        patch(
            "gen_desk.db.mapper.IndividualRowMapper",
            create=True,
            return_value=mock_mapper,
        ),
    ):
        coll = Individuals([active_individual])
        assert save_to_db(coll) == 1
        assert mock_tx.execute.call_count == 1

        fresh = Individuals()
        assert load_from_db(fresh) == 1
        assert len(fresh) == 1
        mock_schema_cls.return_value.init_db.assert_called()
