"""Path: tests/test_gen_desk/test_model/test_entity/test_entity_fact_participant.py

Unit, regression, and serialization test suite for FactParticipant.

Operational Role:
    Validates FactParticipant factory construction, AssociatedRole coercion,
    copy-on-write mutators, total ordering, dict/JSON serialization parity,
    defensive error boundaries, and frozen immutability with 100% statement
    and branch coverage.
"""

from __future__ import annotations

import pytest
from tests.test_gen_desk.test_model.conftest import assert_model_frozen_attr

from gen_desk.core.enums.core import AssociatedRole
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import IndividualID
from gen_desk.model.entity.fact_participant import FactParticipant

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Single smoke check verifying FactParticipant creation and mutators.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_fact_participant_factory_and_mutators() -> None:
    """Verify FactParticipant factory instantiation, copy-on-write mutators, and ordering."""
    p = FactParticipant.create(
        individual_id="IND-000001",
        role=AssociatedRole.CLERGY,
        notes="Officiating minister",
    )
    assert p.individual_id == IndividualID("IND-000001")
    assert p.role == AssociatedRole.CLERGY
    assert p.notes == "Officiating minister"
    assert str(p) == f"IND-000001 [{AssociatedRole.CLERGY.value}] (Officiating minister)"
    assert "FactParticipant(" in repr(p)

    # update_role
    up_role = p.update_role(AssociatedRole.WITNESS)
    assert up_role is not p
    assert up_role.role == AssociatedRole.WITNESS
    assert up_role.update_role(AssociatedRole.WITNESS) is up_role

    # update_notes
    up_notes = p.update_notes("New note")
    assert up_notes is not p
    assert up_notes.notes == "New note"
    assert up_notes.update_notes("New note") is up_notes

    # ordering (different individual IDs)
    p2 = FactParticipant.create("IND-000002", AssociatedRole.WITNESS)
    assert p < p2

    # ordering tiebreaker (identical individual ID, different roles)
    p_same_id_clergy = FactParticipant.create("IND-000001", AssociatedRole.CLERGY)
    p_same_id_witness = FactParticipant.create("IND-000001", AssociatedRole.WITNESS)
    assert p_same_id_clergy < p_same_id_witness

    # Rich comparison protocol returns NotImplemented for non-participant objects
    assert p.__lt__("not-a-participant") is NotImplemented
    with pytest.raises(TypeError):
        _ = p < "not-a-participant"


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Role normalization variants and dict/JSON serialization round-trips.
# ==============================================================================


@pytest.mark.unit
def test_fact_participant_role_normalization_variants() -> None:
    """Verify _normalize_role handles canonical uppercase/lowercase tokens including OFFICIAL."""
    p_by_val = FactParticipant.create("IND-000001", role="witness")
    assert p_by_val.role == AssociatedRole.WITNESS

    p_official = FactParticipant.create("IND-000001", role="OFFICIAL")
    assert p_official.role == AssociatedRole.OFFICIAL

    p_officiant = FactParticipant.create("IND-000001", role="OFFICIANT")
    assert p_officiant.role == AssociatedRole.OFFICIANT


@pytest.mark.unit
@pytest.mark.integration
def test_fact_participant_serialization_round_trip() -> None:
    """Verify FactParticipant dictionary and JSON serialization round trip."""
    p = FactParticipant.create("IND-000005", AssociatedRole.INFORMANT, "Test note")
    data = p.to_dict()
    assert data == {
        "individual_id": "IND-000005",
        "role": AssociatedRole.INFORMANT.value,
        "notes": "Test note",
    }

    restored = FactParticipant.from_dict(data)
    assert restored == p

    json_str = p.to_json()
    assert FactParticipant.from_json(json_str) == p

    # to_dict without notes
    p_no_notes = FactParticipant.create("IND-000006", AssociatedRole.WITNESS)
    data_no_notes = p_no_notes.to_dict()
    assert "notes" not in data_no_notes
    assert FactParticipant.from_dict(data_no_notes).notes is None


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Malformed payloads, missing keys, bad JSON, and invalid roles.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_fact_participant_defensive_errors() -> None:
    """Verify FactParticipant defensive error handling."""
    with pytest.raises(ModelFormatError, match="must be a dictionary"):
        FactParticipant.from_dict("not-a-dict")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="Missing required field 'individual_id'"):
        FactParticipant.from_dict({"role": "WITNESS"})

    with pytest.raises(ModelFormatError, match="Failed to parse FactParticipant JSON"):
        FactParticipant.from_json("{broken-json")

    with pytest.raises(ModelFormatError, match="Cannot normalize"):
        FactParticipant.create("IND-000001", "NONEXISTENT_ROLE")


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Frozen immutability enforcement.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
def test_fact_participant_immutability() -> None:
    """Verify FactParticipant attributes cannot be mutated in place."""
    p = FactParticipant.create("IND-000001", AssociatedRole.WITNESS)
    assert_model_frozen_attr(p, "role", AssociatedRole.CLERGY)
    assert_model_frozen_attr(p, "notes", "Mutated")
