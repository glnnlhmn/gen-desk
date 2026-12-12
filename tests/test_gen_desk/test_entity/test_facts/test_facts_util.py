"""Path: tests/test_gen_desk/test_entity/test_facts/test_facts_util.py

Comprehensive test suite verifying Fact lifecycle, JSON I/O, and SQLite persistence.

Operational Role:
    Exercises can_tombstone, tombstone_fact, can_undelete, undelete_fact,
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
from gen_desk.core.enums.core import AssociatedRole, FactType
from gen_desk.entity.facts.collection import Facts
from gen_desk.entity.facts.errors import FactValidationError
from gen_desk.entity.facts.util import (
    can_tombstone,
    can_undelete,
    export_file,
    import_file,
    load_from_db,
    save_to_db,
    tombstone_fact,
    undelete_fact,
)
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import FactID, FamilyID, NoteID
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.note import Note
from gen_desk.model.base.source import SourceReference
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.entity.fact import Fact, FactParticipant

__version__ = "1.0.1+build.1"

_ST_FACT_TITLE = (
    st.text(
        alphabet=st.characters(
            whitelist_categories=("L", "N", "Zs"),
            blacklist_characters="\r\n\x00",
        ),
        min_size=1,
        max_size=28,
    )
    .map(lambda s: s.strip())
    .filter(bool)
)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Happy-path fact retirement with supersession and FK-verified restoration.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_tombstone_and_undelete_fact_smoke(
    make_fact: Callable[..., Fact],
    mock_locations_collection: MagicMock,
    mock_sites_collection: MagicMock,
    mock_individuals_collection: MagicMock,
    mock_families_collection: MagicMock,
) -> None:
    """Verify tombstone_fact and undelete_fact succeed on valid active and retired facts."""
    f1 = make_fact("FID-000001")
    f2 = make_fact("FID-000002")
    coll = Facts([f1, f2])

    retired = tombstone_fact(coll, f1.id, reason="Merged", superseded_by=f2.id)
    assert retired.tombstone.is_deprecated is True
    assert retired.tombstone.superseded_by == f2.id
    assert retired.is_dirty is True

    restored = undelete_fact(
        coll,
        f1.id,
        locations_collection=mock_locations_collection,
        sites_collection=mock_sites_collection,
        individuals_collection=mock_individuals_collection,
        families_collection=mock_families_collection,
    )
    assert restored.tombstone.is_deprecated is False
    assert restored.is_dirty is True


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Family-subject and standalone fact undelete branches.
# ==============================================================================


@pytest.mark.unit
def test_undelete_fact_family_subject_and_standalone_branches(
    make_fact: Callable[..., Fact],
    mock_families_collection: MagicMock,
    fixed_utc_timestamp: IsoTimestamp,
) -> None:
    """Verify undelete_fact restores family-subject and FK-less standalone facts."""
    valid_fam_dead = make_fact(
        "FID-000006",
        fact_type=FactType.MARRIAGE,
        primary_subject_id="FAM-000001",
        location_id=None,
        site_id=None,
        participants=[],
        tombstone=Tombstone[FactID]().retire(timestamp=fixed_utc_timestamp),
    )
    standalone_dead = make_fact(
        "FID-000005",
        location_id=None,
        site_id=None,
        tombstone=Tombstone[FactID]().retire(timestamp=fixed_utc_timestamp),
    )
    coll = Facts([valid_fam_dead, standalone_dead])

    restored_fam = undelete_fact(
        coll,
        valid_fam_dead.id,
        families_collection=mock_families_collection,
    )
    assert restored_fam.tombstone.is_deprecated is False

    restored_standalone = undelete_fact(coll, standalone_dead.id)
    assert restored_standalone.tombstone.is_deprecated is False


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Parametrized tombstone and undelete guard rejections.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("target_id", "superseded_by", "expected_msg"),
    [
        ("FID-999999", None, "does not exist"),
        ("FID-000003", None, "already tombstoned"),
        ("FID-000001", "FID-000001", "cannot be the entity itself"),
        ("FID-000001", "FID-888888", "does not exist"),
        ("FID-000001", "FID-000003", "itself tombstoned"),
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
    make_fact: Callable[..., Fact],
    fixed_utc_timestamp: IsoTimestamp,
    target_id: str,
    superseded_by: str | None,
    expected_msg: str,
) -> None:
    """Verify can_tombstone rejects all invalid retirement preconditions."""
    f1 = make_fact("FID-000001")
    dead = make_fact(
        "FID-000003",
        tombstone=Tombstone[FactID]().retire(timestamp=fixed_utc_timestamp),
    )
    coll = Facts([f1, dead])

    ok, err = can_tombstone(coll, target_id, superseded_by=superseded_by)
    assert ok is False
    assert expected_msg in str(err)

    with pytest.raises(FactValidationError, match=expected_msg):
        tombstone_fact(coll, target_id, reason="Invalid", superseded_by=superseded_by)


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("target_id", "expected_msg"),
    [
        ("FID-999999", "does not exist"),
        ("FID-000001", "is not tombstoned"),
        ("FID-000010", "primary subject individual 'IND-999999' is missing"),
        ("FID-000011", "primary subject family 'FAM-999999' is missing"),
        ("FID-000012", "participant individual 'IND-999999' is missing"),
        ("FID-000002", "governing location 'LOC-999999' is missing"),
        ("FID-000003", "venue site 'SID-999999' is missing"),
    ],
    ids=[
        "missing-target",
        "not-tombstoned",
        "missing-individual-subject",
        "missing-family-subject",
        "missing-participant",
        "missing-location",
        "missing-site",
    ],
)
def test_can_undelete_guard_rejections(
    make_fact: Callable[..., Fact],
    mock_locations_collection: MagicMock,
    mock_sites_collection: MagicMock,
    mock_individuals_collection: MagicMock,
    mock_families_collection: MagicMock,
    fixed_utc_timestamp: IsoTimestamp,
    target_id: str,
    expected_msg: str,
) -> None:
    """Verify can_undelete rejects missing, active, and FK-broken facts."""
    active = make_fact("FID-000001")
    dead_bad_ind_subj = make_fact(
        "FID-000010",
        primary_subject_id="IND-999999",
        tombstone=Tombstone[FactID]().retire(timestamp=fixed_utc_timestamp),
    )
    dead_bad_fam_subj = make_fact(
        "FID-000011",
        fact_type=FactType.MARRIAGE,
        primary_subject_id="FAM-999999",
        tombstone=Tombstone[FactID]().retire(timestamp=fixed_utc_timestamp),
    )
    dead_bad_part = make_fact(
        "FID-000012",
        primary_subject_id="IND-000001",
        participants=[FactParticipant.create("IND-999999", AssociatedRole.WITNESS)],
        tombstone=Tombstone[FactID]().retire(timestamp=fixed_utc_timestamp),
    )
    dead_bad_loc = make_fact(
        "FID-000002",
        location_id="LOC-999999",
        tombstone=Tombstone[FactID]().retire(timestamp=fixed_utc_timestamp),
    )
    dead_bad_site = make_fact(
        "FID-000003",
        location_id="LOC-000001",
        site_id="SID-999999",
        tombstone=Tombstone[FactID]().retire(timestamp=fixed_utc_timestamp),
    )
    coll = Facts(
        [
            active,
            dead_bad_ind_subj,
            dead_bad_fam_subj,
            dead_bad_part,
            dead_bad_loc,
            dead_bad_site,
        ]
    )

    ok, err = can_undelete(
        coll,
        target_id,
        locations_collection=mock_locations_collection,
        sites_collection=mock_sites_collection,
        individuals_collection=mock_individuals_collection,
        families_collection=mock_families_collection,
    )
    assert ok is False
    assert expected_msg in str(err)

    with pytest.raises(FactValidationError, match=expected_msg):
        undelete_fact(
            coll,
            target_id,
            locations_collection=mock_locations_collection,
            sites_collection=mock_sites_collection,
            individuals_collection=mock_individuals_collection,
            families_collection=mock_families_collection,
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
    """Verify import_file and export_file handle notes, participants, citations, audit, and graveyard."""
    assert import_file(Facts(), tmp_path / "nonexistent.json") == 0

    direct_note = Note.create(
        note_id=NoteID("NOT-000001"),
        note_type=NoteType.GENERAL,
        text="Direct note",
        audit=valid_audit,
    )
    direct_part = FactParticipant.create("IND-000020", AssociatedRole.CLERGY)
    direct_cit = SourceReference.create(
        citation_text="1880 Federal Census, p. 12",
        source_id="a1b2c3d4-e5f6-4a1b-8c2d-3e4f5a6b7c8d",
    )
    now_str = str(valid_audit.created_at)

    payload = {
        "facts": [
            {
                "id": "FID-000001",
                "canonical_urn": "urn:gda:fact:birth_1",
                "fact_type": "BIRTH",
                "title": "Birth of John",
                "primary_subject_id": "IND-000001",
                "date": "1842-05-14",
                "location_id": "LOC-000001",
                "site_id": "SID-000001",
                "participants": [
                    {"individual_id": "IND-000010", "role": "WITNESS"},
                    direct_part,
                    "ignored-non-dict",
                ],
                "citations": [
                    {
                        "citation_text": "1850 Census",
                        "page_or_side": "14A",
                    },
                    direct_cit,
                    "ignored-non-dict",
                ],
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
                "id": "FID-000002",
                "canonical_urn": "urn:gda:fact:marriage_1",
                "fact_type": FactType.MARRIAGE.value,
                "title": "Marriage",
                "primary_subject_id": FamilyID("FAM-000001"),
            },
        ]
    }
    in_path = tmp_path / "in_facts.json"
    in_path.write_text("{}", encoding="utf-8")

    coll = Facts()
    with patch("gen_desk.io.json.GDAJsonIO.read", return_value=payload):
        assert import_file(coll, in_path) == 2

    f1 = coll["FID-000001"]
    assert len(f1.participants) == 2
    assert len(f1.citations) == 2
    assert len(f1.notes) == 3

    coll.soft_delete("FID-000002", reason="Duplicate", superseded_by="FID-000001")
    out_all = tmp_path / "export" / "all_facts.json"
    out_active = tmp_path / "export" / "active_facts.json"
    assert export_file(coll, out_all, include_graveyard=True) == 2
    assert export_file(coll, out_active, include_graveyard=False) == 1

    reimported = Facts()
    assert import_file(reimported, out_all) == 2
    assert len(reimported) == 1
    assert len(reimported.find_tombstoned()) == 1


@pytest.mark.integration
@given(fact_title=_ST_FACT_TITLE, fact_type=st.sampled_from(list(FactType)))
@settings(max_examples=25)
def test_export_import_file_hypothesis_round_trip(
    tmp_path_factory: pytest.TempPathFactory,
    fact_title: str,
    fact_type: FactType,
) -> None:
    """Verify export_file -> import_file lossless round-trip across generated titles and types."""
    work_dir = tmp_path_factory.mktemp("fact_prop")
    json_path = work_dir / "prop_facts.json"

    coll = Facts()
    created = coll.create(
        fact_type=fact_type,
        title=fact_title,
        primary_subject_id="IND-000001",
    )
    assert export_file(coll, json_path) == 1

    restored = Facts()
    assert import_file(restored, json_path) == 1
    loaded = restored[created.id]
    assert loaded.title == created.title
    assert loaded.fact_type == created.fact_type
    assert loaded.canonical_urn == created.canonical_urn


@pytest.mark.unit
def test_load_from_db_and_save_to_db_with_mocked_mapper(
    active_fact: Fact,
) -> None:
    """Verify load_from_db and save_to_db execute queries via FactRowMapper."""
    mock_cursor = MagicMock()
    mock_cursor.fetchall.return_value = [{"id": "FID-000001"}]
    mock_conn = MagicMock()
    mock_conn.execute.return_value = mock_cursor
    mock_tx = MagicMock()

    mock_session = MagicMock()
    mock_session.get_connection.return_value.__enter__.return_value = mock_conn
    mock_session.transaction.return_value.__enter__.return_value = mock_tx

    mock_mapper = MagicMock()
    mock_mapper.from_row.return_value = active_fact
    mock_mapper.to_row.return_value = {"id": "FID-000001", "title": "Birth"}

    with (
        patch("gen_desk.db.session.DatabaseSessionManager", return_value=mock_session),
        patch("gen_desk.db.schema.SchemaManager") as mock_schema_cls,
        patch(
            "gen_desk.db.mapper.FactRowMapper",
            create=True,
            return_value=mock_mapper,
        ),
    ):
        coll = Facts([active_fact])
        assert save_to_db(coll) == 1
        assert mock_tx.execute.call_count == 1

        fresh = Facts()
        assert load_from_db(fresh) == 1
        assert len(fresh) == 1
        mock_schema_cls.return_value.init_db.assert_called()
