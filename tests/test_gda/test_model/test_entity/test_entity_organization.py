"""Path: tests/test_gda/test_model/test_entity/test_entity_organization.py

Atomized unit, regression, and integrity tests for Organization.

Operational Role:
    Exercises construction, parent/predecessor/successor institutional hierarchy
    invariants, dirty-state tracking, immutability, copy-on-write mutators,
    AuditStamp, Tombstone, embedded Note lifecycle methods, and dict/JSON
    serialization parity across 100% of statements and branches.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest
from tests.test_gda.test_model.conftest import assert_model_frozen_attr
from tests.test_gda.test_model.test_entity.conftest import assert_frozen_and_dirty_cycle

from gda.core.enums.archival import NoteType
from gda.core.enums.orgs import OrganizationCategory
from gda.core.enums.vital import HistoricNameType
from gda.core.errors import ModelFormatError
from gda.model.atom.date import IsoTimestamp
from gda.model.atom.id import LocationID, NoteID, OrganizationID, SiteID
from gda.model.base.audit import AuditStamp
from gda.model.base.date import EventDate, TimePeriod
from gda.model.base.name import NameThing
from gda.model.base.note import Note
from gda.model.base.tombstone import Tombstone
from gda.model.entity import Organization, OrganizationEntityModel

__version__ = "1.0.0+build.2"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Single smoke check verifying Organization.create and core properties.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_organization_create_and_properties() -> None:
    """Verify Organization.create defaults, parent/lineage links, and accessors."""
    assert OrganizationEntityModel is Organization

    period = TimePeriod(
        start_date=EventDate.create("1919"),
        end_date=EventDate.create("2020"),
    )
    org = Organization.create(
        org_id="ORG-000411",
        name="VFW Post 411",
        category="veterans",
        canonical_urn="  urn:gda:org:us:nh:concord:vfw_post_411  ",
        parent_org_id="ORG-000001",
        predecessor_ids=["ORG-000002", OrganizationID("ORG-000003")],
        successor_ids=["ORG-000004", OrganizationID("ORG-000005")],
        location_id="LOC-000010",
        meeting_site_id="SID-000020",
        period=period,
        is_active=True,
    )

    assert org.id == OrganizationID("ORG-000411")
    assert org.canonical_name == "VFW Post 411"
    assert org.category is OrganizationCategory.VETERANS
    assert org.canonical_urn == "urn:gda:org:us:nh:concord:vfw_post_411"
    assert org.parent_org_id == OrganizationID("ORG-000001")
    assert org.parent_id == OrganizationID("ORG-000001")
    assert org.predecessor_ids == [OrganizationID("ORG-000002"), OrganizationID("ORG-000003")]
    assert org.successor_ids == [OrganizationID("ORG-000004"), OrganizationID("ORG-000005")]
    assert org.location_id == LocationID("LOC-000010")
    assert org.meeting_site_id == SiteID("SID-000020")
    assert org.date_founded == EventDate.create("1919")
    assert org.date_dissolved == EventDate.create("2020")
    assert org.is_active is True
    assert org.is_dirty is False
    assert org.aliases == []
    assert org.alternate_names == []
    assert org.historical_names == []
    assert str(org) == "VFW Post 411 [VETERANS] (ORG-000411)"
    assert "Organization(id=OrganizationID" in repr(org)


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Typed factory inputs, mutators, hierarchy, lifecycle, and round-trips.
# ==============================================================================


@pytest.mark.unit
def test_organization_create_with_typed_instances_and_urn_trimming(
    golden_audit: AuditStamp,
) -> None:
    """Verify Organization.create with typed inputs and direct-init URN normalization."""
    org_typed = Organization.create(
        org_id=OrganizationID("ORG-000412"),
        name=NameThing.create(raw="Concord Men's Choir", canonical="Concord Men's Choir"),
        category=OrganizationCategory.CULTURAL_ARTS,
        canonical_urn="urn:gda:org:us:nh:concord:mens_choir",
        parent_org_id=OrganizationID("ORG-000001"),
        location_id=LocationID("LOC-000010"),
        meeting_site_id=SiteID("SID-000020"),
    )
    assert org_typed.date_founded is None
    assert org_typed.date_dissolved is None
    assert org_typed.predecessor_ids == []
    assert org_typed.successor_ids == []

    direct = Organization(
        id=OrganizationID("ORG-000001"),
        name=NameThing.create(raw="Test Org", canonical="Test Org"),
        category=OrganizationCategory.CIVIC_SERVICE,
        canonical_urn="  urn:gda:org:test  ",
        audit=golden_audit,
    )
    assert direct.canonical_urn == "urn:gda:org:test"


@pytest.mark.unit
def test_organization_name_alias_historic_and_category_mutators() -> None:
    """Verify copy-on-write name, alias, historic variant, and category mutators."""
    org = Organization.create(
        org_id="ORG-000411",
        name="VFW Post 411",
        category=OrganizationCategory.VETERANS,
        canonical_urn="urn:gda:org:us:nh:concord:vfw_post_411",
    )
    assert org.mark_clean() is org
    assert org.mark_dirty().mark_dirty().is_dirty is True

    renamed = assert_frozen_and_dirty_cycle(
        org,
        lambda o: o.update_name("VFW Capital City Post 411"),
    )
    assert renamed.canonical_name == "VFW Capital City Post 411"
    assert org.update_name("VFW Post 411") is org
    assert org.update_name(org.name) is org

    with_alias = org.add_alias("Post 411")
    assert with_alias.aliases == ["Post 411"]
    assert with_alias.alternate_names == ["Post 411"]
    assert with_alias.add_alias("Post 411") is with_alias
    without_alias = with_alias.remove_alias("Post 411")
    assert without_alias.aliases == []
    assert without_alias.remove_alias("Post 411") is without_alias

    with_hist = org.add_historic_variant(
        raw="Veterans of Foreign Wars Post No. 411",
        historic_name_type=HistoricNameType.HISTORICAL,
    )
    assert len(with_hist.historical_names) == 1
    without_hist = with_hist.remove_historic_variant("Veterans of Foreign Wars Post No. 411")
    assert without_hist.historical_names == []
    assert without_hist.remove_historic_variant("Nonexistent") is without_hist

    assert org.update_category(OrganizationCategory.VETERANS) is org
    assert org.update_category("veterans") is org
    recat = org.update_category("civic_service")
    assert recat.category is OrganizationCategory.CIVIC_SERVICE
    assert recat.is_dirty is True


@pytest.mark.unit
def test_organization_hierarchy_location_period_and_lifecycle_mutators() -> None:
    """Verify parent, lineage, location, site, period, active, URN, and note mutators."""
    note = Note.create(
        note_id=NoteID("NOT-000001"),
        text="Founded by local veterans.",
        note_type=NoteType.GENERAL,
    )
    org = Organization.create(
        org_id="ORG-000411",
        name="VFW Post 411",
        category=OrganizationCategory.VETERANS,
        canonical_urn="urn:gda:org:us:nh:concord:vfw_post_411",
        notes=[note],
    )

    # Parent, predecessor, successor
    assert org.update_parent_org(None) is org
    with_parent = org.update_parent("ORG-000001")
    assert with_parent.parent_org_id == OrganizationID("ORG-000001")
    assert with_parent.parent_id == OrganizationID("ORG-000001")
    assert with_parent.update_parent_org(OrganizationID("ORG-000001")) is with_parent

    with_pred = org.add_predecessor("ORG-000010")
    assert with_pred.predecessor_ids == [OrganizationID("ORG-000010")]
    assert with_pred.add_predecessor(OrganizationID("ORG-000010")) is with_pred
    without_pred = with_pred.remove_predecessor(OrganizationID("ORG-000010"))
    assert without_pred.predecessor_ids == []
    assert without_pred.remove_predecessor("ORG-000010") is without_pred

    with_succ = org.add_successor("ORG-000020")
    assert with_succ.successor_ids == [OrganizationID("ORG-000020")]
    assert with_succ.add_successor(OrganizationID("ORG-000020")) is with_succ
    without_succ = with_succ.remove_successor(OrganizationID("ORG-000020"))
    assert without_succ.successor_ids == []
    assert without_succ.remove_successor("ORG-000020") is without_succ

    # Location, meeting site, period, active, URN
    assert org.update_location(None) is org
    with_loc = org.update_location("LOC-000005")
    assert with_loc.location_id == LocationID("LOC-000005")
    assert with_loc.update_location(LocationID("LOC-000005")) is with_loc

    assert org.update_meeting_site(None) is org
    with_site = org.update_meeting_site("SID-000009")
    assert with_site.meeting_site_id == SiteID("SID-000009")
    assert with_site.update_meeting_site(SiteID("SID-000009")) is with_site

    assert org.update_period(None) is org
    period = TimePeriod(start_date=EventDate.create("1920"))
    assert org.update_period(period).period == period

    assert org.update_active(True) is org
    assert org.update_active(False).is_active is False

    assert org.update_urn("urn:gda:org:us:nh:concord:vfw_post_411") is org
    assert org.update_urn("urn:gda:org:us:nh:concord:vfw_411").canonical_urn == (
        "urn:gda:org:us:nh:concord:vfw_411"
    )

    # Notes & Tombstone lifecycle
    assert org.update_note("NOT-999999") is org
    updated_note_org = org.update_note("NOT-000001", text="Updated historical note.")
    assert updated_note_org.is_dirty is True
    assert updated_note_org.notes[0].text == "Updated historical note."

    deprecated_org = org.deprecate(superseded_by=OrganizationID("ORG-000999"))
    assert deprecated_org.is_deprecated is True
    assert deprecated_org.tombstone.superseded_by == OrganizationID("ORG-000999")
    assert deprecated_org.restore().is_deprecated is False


@pytest.mark.unit
def test_organization_dict_and_json_serialization_roundtrip() -> None:
    """Verify full, pre-typed, and minimal to_dict/from_dict/to_json/from_json parity."""
    now = IsoTimestamp("2026-02-01T12:00:00Z")
    period = TimePeriod(start_date=EventDate.create("1885"))
    tomb = Tombstone[OrganizationID](
        is_deprecated=True,
        deprecated_at=now,
        superseded_by=OrganizationID("ORG-000999"),
    )
    note = Note.create(
        note_id=NoteID("NOT-000002"),
        text="Merged into Post 999.",
        note_type=NoteType.RESEARCH,
    )
    org = Organization.create(
        org_id="ORG-000100",
        name="Eureka Lodge No. 70, F. & A.M.",
        category=OrganizationCategory.FRATERNAL,
        canonical_urn="urn:gda:org:us:nh:concord:eureka_lodge_70",
        parent_org_id="ORG-000010",
        predecessor_ids=["ORG-000011"],
        successor_ids=["ORG-000012"],
        location_id="LOC-000001",
        meeting_site_id="SID-000002",
        audit=AuditStamp(created_at=now, updated_at=now),
        tombstone=tomb,
        notes=[note],
        period=period,
        is_active=False,
    )

    payload = org.to_dict()
    assert Organization.from_dict(payload) == org
    assert Organization.from_json(org.to_json()) == org

    payload_with_period_obj: dict[str, Any] = {**payload, "period": period}
    assert Organization.from_dict(payload_with_period_obj) == org

    minimal = Organization.from_dict(
        {
            "id": "ORG-000200",
            "name": "St. Paul's Men's Choir",
            "category": "CULTURAL_ARTS",
            "canonical_urn": "urn:gda:org:us:nh:concord:st_pauls_choir",
        }
    )
    assert minimal.parent_org_id is None
    assert minimal.location_id is None
    assert minimal.meeting_site_id is None
    assert minimal.period is None
    assert "parent_org_id" not in minimal.to_dict()
    assert replace(minimal, is_active=False).is_active is False


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: ID/URN guards, relational self-references, mutator & deserializer errors.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_organization_identity_and_urn_validation_errors(golden_audit: AuditStamp) -> None:
    """Verify Organization rejects wrong ID types, bad ID patterns, and malformed URNs."""
    name = NameThing.create(raw="Test Org", canonical="Test Org")

    with pytest.raises(TypeError, match="Organization 'id' must be an instance of OrganizationID"):
        Organization(
            id=SiteID("SID-000001"),  # type: ignore[arg-type]
            name=name,
            category=OrganizationCategory.CIVIC_SERVICE,
            canonical_urn="urn:gda:org:test",
            audit=golden_audit,
        )

    with pytest.raises(ModelFormatError, match="Invalid AtomID format"):
        OrganizationID("ORG-1234567")

    bypassed_id = OrganizationID("ORG-000001")
    object.__setattr__(bypassed_id, "value", "ORG-1234567")
    with pytest.raises(ModelFormatError, match="Invalid OrganizationID format"):
        Organization(
            id=bypassed_id,
            name=name,
            category=OrganizationCategory.CIVIC_SERVICE,
            canonical_urn="urn:gda:org:test",
            audit=golden_audit,
        )

    for bad_urn in ("urn:gda:site:wrong", ""):
        with pytest.raises(ModelFormatError, match="Invalid canonical_urn format"):
            Organization.create(
                org_id="ORG-000001",
                name="Test Org",
                category=OrganizationCategory.CIVIC_SERVICE,
                canonical_urn=bad_urn,
            )


@pytest.mark.unit
@pytest.mark.regression
def test_organization_hierarchy_and_factory_validation_errors(golden_audit: AuditStamp) -> None:
    """Verify self-reference, duplicate lineage, and invalid name/category errors."""
    with pytest.raises(ModelFormatError, match="cannot be its own parent_org_id"):
        Organization.create(
            org_id="ORG-000001",
            name="Test Org",
            category=OrganizationCategory.CIVIC_SERVICE,
            canonical_urn="urn:gda:org:test",
            parent_org_id="ORG-000001",
        )

    with pytest.raises(ModelFormatError, match="cannot reference itself in predecessor_ids"):
        Organization.create(
            org_id="ORG-000001",
            name="Test Org",
            category=OrganizationCategory.CIVIC_SERVICE,
            canonical_urn="urn:gda:org:test",
            predecessor_ids=["ORG-000001"],
        )

    with pytest.raises(ModelFormatError, match="cannot reference itself in successor_ids"):
        Organization.create(
            org_id="ORG-000001",
            name="Test Org",
            category=OrganizationCategory.CIVIC_SERVICE,
            canonical_urn="urn:gda:org:test",
            successor_ids=["ORG-000001"],
        )

    with pytest.raises(ModelFormatError, match="Duplicate entries found in predecessor_ids"):
        Organization.create(
            org_id="ORG-000001",
            name="Test Org",
            category=OrganizationCategory.CIVIC_SERVICE,
            canonical_urn="urn:gda:org:test",
            predecessor_ids=["ORG-000002", "ORG-000002"],
        )

    with pytest.raises(ModelFormatError, match="Duplicate entries found in successor_ids"):
        Organization.create(
            org_id="ORG-000001",
            name="Test Org",
            category=OrganizationCategory.CIVIC_SERVICE,
            canonical_urn="urn:gda:org:test",
            successor_ids=["ORG-000003", "ORG-000003"],
        )

    with pytest.raises(ModelFormatError, match="cannot be superseded by itself"):
        Organization.create(
            org_id="ORG-000001",
            name="Test Org",
            category=OrganizationCategory.CIVIC_SERVICE,
            canonical_urn="urn:gda:org:test",
            tombstone=Tombstone[OrganizationID](
                is_deprecated=True,
                deprecated_at=golden_audit.created_at,
                superseded_by=OrganizationID("ORG-000001"),
            ),
        )

    with pytest.raises(ModelFormatError, match="cannot be empty"):
        Organization.create(
            org_id="ORG-000001",
            name=" ",
            category=OrganizationCategory.CIVIC_SERVICE,
            canonical_urn="urn:gda:org:test",
        )

    with pytest.raises(TypeError, match="NameThing or str"):
        Organization.create(
            org_id="ORG-000001",
            name=123,  # type: ignore[arg-type]
            category=OrganizationCategory.CIVIC_SERVICE,
            canonical_urn="urn:gda:org:test",
        )

    with pytest.raises(ModelFormatError, match="Invalid OrganizationCategory value"):
        Organization.create(
            org_id="ORG-000001",
            name="Test Org",
            category="NOT_A_CATEGORY",
            canonical_urn="urn:gda:org:test",
        )

    with pytest.raises(TypeError, match="OrganizationCategory or str"):
        Organization.create(
            org_id="ORG-000001",
            name="Test Org",
            category=999,  # type: ignore[arg-type]
            canonical_urn="urn:gda:org:test",
        )


@pytest.mark.unit
@pytest.mark.regression
def test_organization_mutator_and_deserializer_errors() -> None:
    """Verify invalid mutator arguments and malformed dict/JSON deserialization errors."""
    org = Organization.create(
        org_id="ORG-000411",
        name="VFW Post 411",
        category=OrganizationCategory.VETERANS,
        canonical_urn="urn:gda:org:us:nh:concord:vfw_post_411",
    )

    with pytest.raises(ModelFormatError, match="cannot be empty"):
        org.update_name(" ")
    with pytest.raises(TypeError, match="NameThing or str"):
        org.update_name(42)  # type: ignore[arg-type]
    with pytest.raises(ModelFormatError, match="Invalid OrganizationCategory value"):
        org.update_category("BOGUS")
    with pytest.raises(TypeError, match="OrganizationCategory or str"):
        org.update_category(123)  # type: ignore[arg-type]
    with pytest.raises(ModelFormatError, match="cannot be its own parent_org_id"):
        org.update_parent_org("ORG-000411")
    with pytest.raises(ModelFormatError, match="cannot reference itself in predecessor_ids"):
        org.add_predecessor("ORG-000411")
    with pytest.raises(ModelFormatError, match="cannot reference itself in successor_ids"):
        org.add_successor("ORG-000411")
    with pytest.raises(ModelFormatError, match="Invalid canonical_urn format"):
        org.update_urn("bad-urn")
    with pytest.raises(ModelFormatError, match="Invalid canonical_urn format"):
        org.update_urn("")

    with pytest.raises(ModelFormatError, match="must be a dictionary"):
        Organization.from_dict("not-a-dict")  # type: ignore[arg-type]

    base_payload = org.to_dict()
    for missing_key in ("id", "name", "category"):
        bad = dict(base_payload)
        bad.pop(missing_key)
        with pytest.raises(ModelFormatError, match=f"Missing required field '{missing_key}'"):
            Organization.from_dict(bad)

    with pytest.raises(ModelFormatError, match="Failed to parse Organization JSON"):
        Organization.from_json("{invalid json")


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Frozen immutability enforcement.
# ==============================================================================


@pytest.mark.integrity
@pytest.mark.unit
def test_organization_frozen_immutability() -> None:
    """Verify Organization attributes cannot be mutated in place."""
    org = Organization.create(
        org_id="ORG-000411",
        name="VFW Post 411",
        category=OrganizationCategory.VETERANS,
        canonical_urn="urn:gda:org:us:nh:concord:vfw_post_411",
    )
    assert_model_frozen_attr(org, "canonical_urn", "urn:gda:org:mutated")
    assert_model_frozen_attr(org, "is_active", False)
