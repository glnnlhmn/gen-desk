"""Path: tests/test_gen_desk/test_model/test_base/test_base_association.py

Atomized behavioral test suite for AssociatedIndividual composite.

Operational Role:
    Verifies instantiation invariants, individual_id vs name_raw resolution rules,
    controlled AssociatedRole coercion (including spaced/hyphenated tokens and
    non-string ModelFormatError guards), tertiary_roles disjointness, SiteID
    residence links, strict mode boundaries, serialization, copy-on-write
    mutators, and introspection contracts with 100% statement and branch coverage.
"""

from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest
from pydantic import ValidationError

from gen_desk.core.enums.core import AssociatedRole
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import IndividualID, SiteID
from gen_desk.model.base.association import AssociatedIndividual

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Single smoke check verifying minimal AssociatedIndividual instantiation.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_associated_individual_init_with_name_raw_only() -> None:
    """Verify initialization when only verbatim name_raw is supplied."""
    assoc = AssociatedIndividual(name_raw="Rev. James Caldwell")
    assert assoc.name_raw == "Rev. James Caldwell"
    assert assoc.individual_id is None
    assert assoc.role == AssociatedRole.OTHER
    assert assoc.tertiary_roles == []
    assert assoc.residence is None
    assert assoc.role_verbatim is None
    assert assoc.comment is None


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: ID/name combinations, .create() coercion, mutators, and round-trips.
# ==============================================================================


@pytest.mark.unit
def test_associated_individual_init_with_id_and_full_fields(
    sample_individual_id: IndividualID,
    sample_site_id: SiteID,
) -> None:
    """Verify initialization with individual_id alone and with all optional fields."""
    id_only = AssociatedIndividual(individual_id=sample_individual_id)
    assert id_only.individual_id == sample_individual_id
    assert id_only.name_raw is None
    assert str(id_only) == "IND-000010 (OTHER)"

    full = AssociatedIndividual(
        individual_id=sample_individual_id,
        name_raw="Dr. Marcus Welby",
        role=AssociatedRole.PHYSICIAN,
        role_verbatim="Attending Physician",
        tertiary_roles=[AssociatedRole.WITNESS],
        residence=sample_site_id,
        comment="Signed affidavit on page 2",
    )
    assert full.role == AssociatedRole.PHYSICIAN
    assert full.tertiary_roles == [AssociatedRole.WITNESS]
    assert full.residence == sample_site_id
    assert "AssociatedIndividual(" in repr(full)


@pytest.mark.unit
def test_associated_individual_factory_create_coercion_and_mutators() -> None:
    """Verify factory constructor, spaced/hyphenated role coercion, and copy-on-write mutators."""
    assoc = AssociatedIndividual.create(
        individual_id="IND-000101",
        role="next-of-kin",
        tertiary_roles=["witness"],
        residence="SID-000001",
        comment="  Initial comment  ",
    )
    assert assoc.individual_id == IndividualID("IND-000101")
    assert assoc.role == AssociatedRole.NEXT_OF_KIN
    assert assoc.tertiary_roles == [AssociatedRole.WITNESS]
    assert assoc.residence == SiteID("SID-000001")
    assert assoc.comment == "Initial comment"

    up_role = assoc.update_role("informant")
    assert up_role is not assoc
    assert up_role.role == AssociatedRole.INFORMANT
    assert up_role.update_role(AssociatedRole.INFORMANT) is up_role

    up_res = assoc.update_residence("SID-000002")
    assert up_res is not assoc
    assert up_res.residence == SiteID("SID-000002")
    assert up_res.update_residence(SiteID("SID-000002")) is up_res
    assert up_res.update_residence(None).residence is None

    up_com = assoc.update_comment("  Updated note  ")
    assert up_com is not assoc
    assert up_com.comment == "Updated note"
    assert up_com.update_comment("Updated note") is up_com
    assert up_com.update_comment("   ").comment is None


@pytest.mark.unit
def test_associated_individual_dict_and_json_roundtrip(
    sample_individual_id: IndividualID,
    sample_site_id: SiteID,
) -> None:
    """Verify to_dict, from_dict, to_json, and from_json round-trip fidelity."""
    assoc = AssociatedIndividual.create(
        individual_id=sample_individual_id,
        name_raw="John Doe",
        role=AssociatedRole.WITNESS,
        role_verbatim="Witness to Will",
        tertiary_roles=[AssociatedRole.INFORMANT],
        residence=sample_site_id,
        comment="Signed with mark",
    )
    payload = assoc.to_dict()
    assert AssociatedIndividual.from_dict(payload) == assoc
    assert AssociatedIndividual.from_json(assoc.to_json()) == assoc


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Missing identity, role overlap/duplicates, non-str roles, bad payloads.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_associated_individual_identity_and_role_invariants() -> None:
    """Verify ModelFormatError on missing identity, role overlap, or duplicate tertiary roles."""
    with pytest.raises(ModelFormatError, match="requires either a valid 'individual_id'"):
        AssociatedIndividual()

    with pytest.raises(ModelFormatError, match="requires either a valid 'individual_id'"):
        AssociatedIndividual(name_raw="   ")

    with pytest.raises(ModelFormatError, match="cannot be duplicated in tertiary_roles"):
        AssociatedIndividual(
            name_raw="Jane Doe",
            role=AssociatedRole.WITNESS,
            tertiary_roles=[AssociatedRole.WITNESS],
        )

    with pytest.raises(ModelFormatError, match="Duplicate roles detected"):
        AssociatedIndividual(
            name_raw="Jane Doe",
            role=AssociatedRole.OTHER,
            tertiary_roles=[AssociatedRole.WITNESS, AssociatedRole.WITNESS],
        )


@pytest.mark.unit
@pytest.mark.regression
def test_associated_individual_coercion_strict_and_deserialization_errors() -> None:
    """Verify non-string roles raise ModelFormatError and bad payloads fail cleanly."""
    with pytest.raises(ModelFormatError, match="Invalid AssociatedRole type"):
        AssociatedIndividual.create(individual_id="IND-000101", role=123)  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="Invalid AssociatedRole type"):
        AssociatedIndividual.create(
            individual_id="IND-000101",
            tertiary_roles=[123],  # type: ignore[list-item]
        )

    with pytest.raises(ModelFormatError, match="Invalid AssociatedRole value"):
        AssociatedIndividual.create(individual_id="IND-000101", role="NOT_A_ROLE")

    assoc = AssociatedIndividual.create(individual_id="IND-000101")
    with pytest.raises(ModelFormatError, match="Invalid AssociatedRole value"):
        assoc.update_role("NOT_A_ROLE")

    with pytest.raises(ValidationError):
        AssociatedIndividual(individual_id="IND-000101")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="must be a dictionary"):
        AssociatedIndividual.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="Failed to parse AssociatedIndividual JSON"):
        AssociatedIndividual.from_json("{bad")


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Frozen immutability and IntrospectableMixin help discovery.
# ==============================================================================


@pytest.mark.integrity
@pytest.mark.unit
def test_associated_individual_immutability_and_introspection() -> None:
    """Verify AssociatedIndividual is frozen and exposes .help()."""
    assoc = AssociatedIndividual(name_raw="Jane Doe")
    with pytest.raises((FrozenInstanceError, TypeError, AttributeError)):
        assoc.name_raw = "Other"

    assert "AssociatedIndividual" in (assoc.help(as_str=True) or "")
