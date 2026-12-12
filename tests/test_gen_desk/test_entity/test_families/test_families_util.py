"""Path: tests/test_gen_desk/test_entity/test_families/test_families_util.py

Comprehensive test suite verifying Family lifecycle, JSON I/O, and SQLite persistence.

Operational Role:
 Exercises can_tombstone, tombstone_family, can_undelete, undelete_family,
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
from gen_desk.core.enums.vital import PedigreeType
from gen_desk.entity.families.collection import Families
from gen_desk.entity.families.errors import FamilyValidationError
from gen_desk.entity.families.util import (
    can_tombstone,
    can_undelete,
    export_file,
    import_file,
    load_from_db,
    save_to_db,
    tombstone_family,
    undelete_family,
)
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import FamilyID, IndividualID, NoteID
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.family import ChildLink
from gen_desk.model.base.note import Note
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.entity.family import Family

__version__ = "1.0.1+build.3"

_ST_IND_ID = (
    st.integers(min_value=1, max_value=999999)
    .filter(lambda n: n != 999)
    .map(lambda n: f"IND-{n:06d}")
)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Happy-path family retirement with supersession and FK-verified restoration.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_tombstone_and_undelete_family_smoke(
    make_family: Callable[..., Family],
    mock_individuals_collection: MagicMock,
) -> None:
    """Verify tombstone_family and undelete_family succeed on valid active and retired families."""
    f1 = make_family("FAM-000001")
    f2 = make_family("FAM-000002")
    coll = Families([f1, f2])

    retired = tombstone_family(coll, f1.id, reason="Merged", superseded_by=f2.id)
    assert retired.tombstone.is_deprecated is True
    assert retired.tombstone.superseded_by == f2.id
    assert retired.is_dirty is True

    restored = undelete_family(
        coll,
        f1.id,
        individuals_collection=mock_individuals_collection,
    )
    assert restored.tombstone.is_deprecated is False
    assert restored.is_dirty is True


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Standalone family undelete branch without partner/child FKs.
# ==============================================================================


@pytest.mark.unit
def test_undelete_family_standalone_branch(
    make_family: Callable[..., Family],
    fixed_utc_timestamp: IsoTimestamp,
) -> None:
    """Verify undelete_family restores standalone families without individuals_collection."""
    standalone_dead = make_family(
        "FAM-000005",
        tombstone=Tombstone[FamilyID]().retire(timestamp=fixed_utc_timestamp),
    )
    coll = Families([standalone_dead])
    restored = undelete_family(coll, standalone_dead.id)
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
        ("FAM-999999", None, "does not exist"),
        ("FAM-000003", None, "already tombstoned"),
        ("FAM-000001", "FAM-000001", "cannot be the entity itself"),
        ("FAM-000001", "FAM-888888", "does not exist"),
        ("FAM-000001", "FAM-000003", "itself tombstoned"),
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
    make_family: Callable[..., Family],
    fixed_utc_timestamp: IsoTimestamp,
    target_id: str,
    superseded_by: str | None,
    expected_msg: str,
) -> None:
    """Verify can_tombstone rejects all invalid retirement preconditions."""
    f1 = make_family("FAM-000001")
    dead = make_family(
        "FAM-000003",
        tombstone=Tombstone[FamilyID]().retire(timestamp=fixed_utc_timestamp),
    )
    coll = Families([f1, dead])

    ok, err = can_tombstone(coll, target_id, superseded_by=superseded_by)
    assert ok is False
    assert expected_msg in str(err)

    with pytest.raises(FamilyValidationError, match=expected_msg):
        tombstone_family(coll, target_id, reason="Invalid", superseded_by=superseded_by)


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("target_id", "expected_msg"),
    [
        ("FAM-999999", "does not exist"),
        ("FAM-000001", "is not tombstoned"),
        ("FAM-000002", "partner individual 'IND-999999' is missing"),
        ("FAM-000003", "child individual 'IND-999999' is missing"),
    ],
    ids=[
        "missing-target",
        "not-tombstoned",
        "missing-partner",
        "missing-child",
    ],
)
def test_can_undelete_guard_rejections(
    make_family: Callable[..., Family],
    mock_individuals_collection: MagicMock,
    fixed_utc_timestamp: IsoTimestamp,
    target_id: str,
    expected_msg: str,
) -> None:
    """Verify can_undelete rejects missing, active, and FK-broken families."""
    active = make_family("FAM-000001")
    dead_bad_partner = make_family(
        "FAM-000002",
        partner_ids=["IND-999999"],
        children=[],
        tombstone=Tombstone[FamilyID]().retire(timestamp=fixed_utc_timestamp),
    )
    dead_bad_child = make_family(
        "FAM-000003",
        partner_ids=["IND-000001"],
        children=[("IND-999999", PedigreeType.BIRTH)],
        tombstone=Tombstone[FamilyID]().retire(timestamp=fixed_utc_timestamp),
    )
    coll = Families([active, dead_bad_partner, dead_bad_child])

    ok, err = can_undelete(
        coll,
        target_id,
        individuals_collection=mock_individuals_collection,
    )
    assert ok is False
    assert expected_msg in str(err)

    with pytest.raises(FamilyValidationError, match=expected_msg):
        undelete_family(
            coll,
            target_id,
            individuals_collection=mock_individuals_collection,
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
    """Verify import_file and export_file handle partners, children, union, notes, audit, and graveyard."""
    assert import_file(Families(), tmp_path / "nonexistent.json") == 0

    direct_note = Note.create(
        note_id=NoteID("NOT-000001"),
        note_type=NoteType.GENERAL,
        text="Direct note",
        audit=valid_audit,
    )
    direct_child = ChildLink.create("IND-000004", PedigreeType.ADOPTED)
    now_str = str(valid_audit.created_at)

    payload = {
        "families": [
            {
                "id": "FAM-000001",
                "canonical_urn": "urn:gda:fam:adams_1",
                "partner_ids": ["IND-000001", "IND-000002"],
                "children": [
                    {"child_id": "IND-000003", "pedigree": "BIRTH"},
                    direct_child,
                    ("IND-000005", "FOSTER"),
                    "ignored-non-child-link",
                ],
                "union": {"union_type": "MARRIAGE"},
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
                "id": "FAM-000002",
                "canonical_urn": "urn:gda:fam:adams_2",
            },
        ]
    }
    in_path = tmp_path / "in_fams.json"
    in_path.write_text("{}", encoding="utf-8")

    coll = Families()
    with patch("gen_desk.io.json.GDAJsonIO.read", return_value=payload):
        assert import_file(coll, in_path) == 2

    f1 = coll["FAM-000001"]
    assert len(f1.children) == 3
    assert len(f1.notes) == 3

    coll.soft_delete("FAM-000002", reason="Duplicate", superseded_by="FAM-000001")
    out_all = tmp_path / "export" / "all_fams.json"
    out_active = tmp_path / "export" / "active_fams.json"
    assert export_file(coll, out_all, include_graveyard=True) == 2
    assert export_file(coll, out_active, include_graveyard=False) == 1

    reimported = Families()
    assert import_file(reimported, out_all) == 2
    assert len(reimported) == 1
    assert len(reimported.find_tombstoned()) == 1


@pytest.mark.integration
@given(
    partners=st.lists(_ST_IND_ID, min_size=0, max_size=2, unique=True),
    pedigree=st.sampled_from(list(PedigreeType)),
)
@settings(max_examples=25)
def test_export_import_file_hypothesis_round_trip(
    tmp_path_factory: pytest.TempPathFactory,
    partners: list[str],
    pedigree: PedigreeType,
) -> None:
    """Verify export_file -> import_file lossless round-trip across generated partner/child setups."""
    work_dir = tmp_path_factory.mktemp("fam_prop")
    json_path = work_dir / "prop_fams.json"

    coll = Families()
    created = coll.create(
        partner_ids=list[IndividualID | str](partners),
        children=[("IND-000999", pedigree)],
    )
    assert export_file(coll, json_path) == 1

    restored = Families()
    assert import_file(restored, json_path) == 1
    loaded = restored[created.id]
    assert loaded.partner_ids == created.partner_ids
    assert loaded.children == created.children
    assert loaded.canonical_urn == created.canonical_urn


@pytest.mark.unit
def test_load_from_db_and_save_to_db_with_mocked_mapper(
    active_family: Family,
) -> None:
    """Verify load_from_db and save_to_db execute queries via FamilyRowMapper."""
    mock_cursor = MagicMock()
    mock_cursor.fetchall.return_value = [{"id": "FAM-000001"}]
    mock_conn = MagicMock()
    mock_conn.execute.return_value = mock_cursor
    mock_tx = MagicMock()

    mock_session = MagicMock()
    mock_session.get_connection.return_value.__enter__.return_value = mock_conn
    mock_session.transaction.return_value.__enter__.return_value = mock_tx

    mock_mapper = MagicMock()
    mock_mapper.from_row.return_value = active_family
    mock_mapper.to_row.return_value = {"id": "FAM-000001", "canonical_urn": "urn:gda:fam:unit"}

    with (
        patch("gen_desk.db.session.DatabaseSessionManager", return_value=mock_session),
        patch("gen_desk.db.schema.SchemaManager") as mock_schema_cls,
        patch(
            "gen_desk.db.mapper.FamilyRowMapper",
            create=True,
            return_value=mock_mapper,
        ),
    ):
        coll = Families([active_family])
        assert save_to_db(coll) == 1
        assert mock_tx.execute.call_count == 1

        fresh = Families()
        assert load_from_db(fresh) == 1
        assert len(fresh) == 1
        mock_schema_cls.return_value.init_db.assert_called()
