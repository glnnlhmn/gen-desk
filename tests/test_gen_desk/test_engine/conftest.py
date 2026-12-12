"""Path: tests/test_gen_desk/test_engine/conftest.py

Shared pytest fixtures and synthetic entity factories for gda.engine resolver tests.
"""

from __future__ import annotations

from collections.abc import Callable
from uuid import uuid4

import pytest

from gen_desk.core.dates import utc_now_iso
from gen_desk.core.enums.core import FactType
from gen_desk.model.atom.date import IsoTimestamp
from gen_desk.model.atom.id import FactID, FamilyID, IndividualID, MediaID
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.family import ChildLink
from gen_desk.model.base.name import NamePerson
from gen_desk.model.entity.fact import Fact, FactParticipant
from gen_desk.model.entity.family import Family
from gen_desk.model.entity.individual import Individual

__version__ = "1.0.1+build.1"


@pytest.fixture
def engine_audit() -> AuditStamp:
    """Provide a fresh UTC AuditStamp for synthetic entity construction."""
    now = IsoTimestamp(utc_now_iso())
    return AuditStamp(created_at=now, updated_at=now)


@pytest.fixture
def media_id_factory() -> Callable[[], MediaID]:
    """Return a factory producing fresh lowercase RFC 4122 UUIDv4 MediaIDs."""
    return lambda: MediaID(str(uuid4()))


@pytest.fixture
def individual_factory(engine_audit: AuditStamp) -> Callable[[str, str, str], Individual]:
    """Return a factory building synthetic Individual domain entities."""

    def _build(
        ind_id: str = "IND-000001",
        given: str = "John",
        surname: str = "Doe",
    ) -> Individual:
        slug = f"{given.lower()}_{surname.lower()}_{ind_id.lower().replace('-', '_')}"
        return Individual.create(
            individual_id=IndividualID(ind_id),
            name=NamePerson.create(raw=f"{given} {surname}", given=given, surname=surname),
            canonical_urn=f"urn:gda:ind:{slug}",
            audit=engine_audit,
        )

    return _build


@pytest.fixture
def family_factory(
    engine_audit: AuditStamp,
) -> Callable[[str, list[IndividualID], list[ChildLink]], Family]:
    """Return a factory building synthetic Family domain entities."""

    def _build(
        fam_id: str = "FAM-000001",
        partners: list[IndividualID] | None = None,
        children: list[ChildLink] | None = None,
    ) -> Family:
        return Family.create(
            family_id=FamilyID(fam_id),
            canonical_urn=f"urn:gda:fam:{fam_id.lower().replace('-', '_')}",
            partner_ids=partners or [],
            children=children or [],
            audit=engine_audit,
        )

    return _build


@pytest.fixture
def fact_factory(
    engine_audit: AuditStamp,
) -> Callable[[str, str | None, list[FactParticipant]], Fact]:
    """Return a factory building synthetic dated or dateless Fact domain entities."""

    def _build(
        fact_id: str = "FID-000001",
        date_str: str | None = "1865-06-15",
        participants: list[FactParticipant] | None = None,
    ) -> Fact:
        return Fact.create(
            fact_id=FactID(fact_id),
            canonical_urn=f"urn:gda:fact:{fact_id.lower().replace('-', '_')}",
            fact_type=FactType.MARRIAGE,
            title="Marriage Record",
            primary_subject_id=IndividualID("IND-000001"),
            date=date_str,
            participants=participants or [],
            audit=engine_audit,
        )

    return _build
