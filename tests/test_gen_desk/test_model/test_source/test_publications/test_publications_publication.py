"""Path: tests/test_gen_desk/test_model/test_source/test_publications/test_publications_publication.py

Atomized unit, regression, property-based, and invariant tests for Publication.

Operational Role:
    Exercises Publication factory creation, NameThing masthead forwarding,
    PUB_CODE_REGEX normalization, PublicationFrequency parsing, TimePeriod
    accessors, guarded evolve() coercion, Hypothesis JSON round-trip
    invariants, runtime frozen immutability, and defensive validation errors.
"""

from __future__ import annotations

from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st
from tests.test_gen_desk.test_model.conftest import (
    SAMPLE_MEDIA_UUID_1,
    SAMPLE_SOURCE_UUID_1,
    assert_model_frozen_attr,
)

from gen_desk.core.enums.archival import PublicationFrequency
from gen_desk.core.enums.sources import SourceRecordCategory
from gen_desk.core.enums.vital import HistoricNameType
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import LocationID, MediaID, RepositoryID, SourceID
from gen_desk.model.atom.urn import SourceURN
from gen_desk.model.base.association import AssociatedIndividual
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate, TimePeriod
from gen_desk.model.base.name import HistoricVariant, NameThing
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.source.publications import Publication

__version__ = "1.0.1+build.1"

_ST_PUB_CODE = st.from_regex(r"[A-Z0-9_-]{2,16}", fullmatch=True)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: End-to-end Publication creation with masthead history and serialization.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_publication_smoke_create_and_roundtrip(
    golden_audit: AuditStamp,
    sample_source_tombstone: Tombstone[SourceID],
    sample_source_associated_person: AssociatedIndividual,
) -> None:
    """Verify Publication.create with full masthead history, period, and serialization."""
    start = EventDate.create("1864-05-23")
    end = EventDate.create("1923-03-31")
    period = TimePeriod(start_date=start, end_date=end)
    title = NameThing(
        raw="Concord Daily Monitor",
        canonical="Concord Daily Monitor",
        aliases=["Daily Monitor", "Concord Monitor"],
        historic=[
            HistoricVariant(
                raw="Concord Monitor and New Hampshire Patriot",
                name="Concord Monitor and New Hampshire Patriot",
                historic_name_type=HistoricNameType.HISTORICAL,
            )
        ],
    )

    pub = Publication.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn="URN:SRC:1864:US_NH_CONCORD:CONCORD_MONITOR_RUN",
        description="Microfilm run of the Concord Daily Monitor (1864-1923).",
        repository_id="REP-000001",
        title=title,
        pub_code="  concord_monitor  ",
        record_category="news",
        record_type="miscellaneous",
        frequency="Daily",
        publisher_raw="Monitor & Statesman Co.",
        place_of_publication_raw="Concord, NH",
        location_id="LOC-000001",
        publication_period=period,
        issn_or_lccn="sn83021319",
        is_active=False,
        audit=golden_audit,
        media_ids=[SAMPLE_MEDIA_UUID_1],
        associated_people=[sample_source_associated_person],
        tombstone=sample_source_tombstone,
    )

    assert pub.canonical_title == "Concord Daily Monitor"
    assert pub.aliases == ["Daily Monitor", "Concord Monitor"]
    assert len(pub.historical_titles) == 1
    assert pub.pub_code == "CONCORD_MONITOR"
    assert pub.frequency is PublicationFrequency.DAILY
    assert pub.location_id == LocationID("LOC-000001")
    assert pub.first_issue_date == start
    assert pub.last_issue_date == end
    assert pub.is_active is False
    assert str(pub) == "Publication [Concord Daily Monitor] (CONCORD_MONITOR)"

    payload = pub.to_dict()
    assert payload["pub_code"] == "CONCORD_MONITOR"
    assert payload["frequency"] == "DAILY"
    assert Publication.from_dict(payload) == pub
    assert Publication.from_json(pub.to_json()) == pub


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Minimal serialization, evolve(), pre-typed payloads, and Hypothesis.
# ==============================================================================


@pytest.mark.unit
def test_publication_minimal_roundtrip_evolve_and_direct_objects(
    golden_audit: AuditStamp,
    canonical_source_urn: SourceURN,
) -> None:
    """Verify minimal Publication round-trip, evolve() coercion, and direct object inputs."""
    minimal = Publication.create(
        source_id=SourceID(SAMPLE_SOURCE_UUID_1),
        source_urn=canonical_source_urn,
        description="New Hampshire Patriot serial container.",
        repository_id=RepositoryID("REP-000001"),
        title="New Hampshire Patriot",
        pub_code="NH_PATRIOT",
        frequency=PublicationFrequency.WEEKLY,
        audit=golden_audit,
        media_ids=[MediaID(SAMPLE_MEDIA_UUID_1)],
    )
    assert minimal.first_issue_date is None
    assert minimal.last_issue_date is None

    evolved = minimal.evolve(
        frequency="monthly",
        location_id="LOC-000002",
        is_active=False,
    )
    assert evolved is not minimal
    assert evolved.frequency is PublicationFrequency.MONTHLY
    assert evolved.location_id == LocationID("LOC-000002")
    assert evolved.is_active is False

    # Direct constructor normalizes lowercase pub_code and omits optional keys.
    direct = Publication(
        source_id=SourceID(SAMPLE_SOURCE_UUID_1),
        source_urn=canonical_source_urn,
        description="Direct init test",
        repository_id=RepositoryID("REP-000001"),
        audit=golden_audit,
        title=NameThing.create(raw="Direct Title", canonical="Direct Title"),
        pub_code="  nh_patriot  ",
    )
    assert direct.pub_code == "NH_PATRIOT"
    min_dict = direct.to_dict()
    for opt_key in (
        "frequency",
        "publisher_raw",
        "place_of_publication_raw",
        "location_id",
        "publication_period",
        "issn_or_lccn",
    ):
        assert opt_key not in min_dict
    assert Publication.from_dict(min_dict) == direct

    # Pre-typed AuditStamp, TimePeriod, NameThing, and member-name frequency in from_dict.
    period = TimePeriod(start_date=EventDate.create("1864"), end_date=EventDate.create("1923"))
    direct_payload: dict[str, Any] = {
        **min_dict,
        "audit": golden_audit,
        "publication_period": period,
        "title": direct.title,
        "frequency": "SEMI_WEEKLY",
    }
    restored_direct = Publication.from_dict(direct_payload)
    assert restored_direct.frequency is PublicationFrequency.SEMI_WEEKLY
    assert restored_direct.publication_period == period


@pytest.mark.unit
@given(
    pub_code=_ST_PUB_CODE,
    frequency=st.sampled_from(list(PublicationFrequency)),
)
def test_publication_hypothesis_roundtrip_and_code_normalization(
    pub_code: str,
    frequency: PublicationFrequency,
) -> None:
    """Verify Hypothesis-generated pub_code and frequency round-trip losslessly via JSON."""
    pub = Publication.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn="URN:SRC:1890:US_NH_CONCORD:SERIAL_RUN",
        description="Property-based publication run.",
        repository_id="REP-000001",
        title="Granite State Register",
        pub_code=f"  {pub_code.lower()}  ",
        frequency=frequency,
    )
    assert pub.pub_code == pub_code
    assert Publication.from_json(pub.to_json()) == pub


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Parametrized category, pub_code, title, frequency, and from_dict errors.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("overrides", "exc_cls", "match_pattern"),
    [
        (
            {"record_category": SourceRecordCategory.VITAL},
            ModelFormatError,
            "requires record_category in",
        ),
        ({"pub_code": "X"}, ModelFormatError, "Invalid pub_code format"),
        ({"title": "   "}, ModelFormatError, "cannot be empty or whitespace"),
        ({"title": 12345}, TypeError, "must be NameThing or str"),
        ({"frequency": "DECENNIAL"}, ModelFormatError, "Invalid PublicationFrequency value"),
    ],
    ids=[
        "invalid-category",
        "short-pub-code",
        "blank-title",
        "non-string-title",
        "invalid-frequency",
    ],
)
def test_publication_create_validation_errors(
    canonical_source_urn: SourceURN,
    overrides: dict[str, Any],
    exc_cls: type[Exception],
    match_pattern: str,
) -> None:
    """Verify Publication.create rejects invalid categories, pub_codes, titles, and frequencies."""
    base_args: dict[str, Any] = {
        "source_id": SAMPLE_SOURCE_UUID_1,
        "source_urn": canonical_source_urn,
        "description": "Validation check",
        "repository_id": "REP-000001",
        "title": "New Hampshire Patriot",
        "pub_code": "NH_PATRIOT",
    }
    base_args.update(overrides)
    with pytest.raises(exc_cls, match=match_pattern):
        Publication.create(**base_args)


@pytest.mark.unit
@pytest.mark.regression
def test_publication_from_dict_error_branches(
    golden_audit: AuditStamp,
    canonical_source_urn: SourceURN,
) -> None:
    """Verify Publication.from_dict rejects non-dicts, missing keys, and invalid audits."""
    minimal = Publication.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=canonical_source_urn,
        description="Baseline valid payload",
        repository_id="REP-000001",
        title="New Hampshire Patriot",
        pub_code="NH_PATRIOT",
        audit=golden_audit,
    )
    base_dict = minimal.to_dict()

    with pytest.raises(ModelFormatError, match="must be a dictionary"):
        Publication.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="requires source_id"):
        Publication.from_dict({"source_id": SAMPLE_SOURCE_UUID_1})

    with pytest.raises(ModelFormatError, match="audit must be an AuditStamp or dictionary"):
        Publication.from_dict({**base_dict, "audit": "bad"})


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Runtime frozen immutability checks on Publication.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
def test_publication_runtime_immutability(
    golden_audit: AuditStamp,
    canonical_source_urn: SourceURN,
) -> None:
    """Verify Publication rejects runtime attribute mutation on frozen instances."""
    pub = Publication.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=canonical_source_urn,
        description="Immutability check",
        repository_id="REP-000001",
        title="New Hampshire Patriot",
        pub_code="NH_PATRIOT",
        audit=golden_audit,
    )
    assert_model_frozen_attr(pub, "pub_code", "MUTATED")
    assert_model_frozen_attr(pub, "source_id", SourceID(SAMPLE_SOURCE_UUID_1))
