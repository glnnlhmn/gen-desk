"""Path: tests/test_gen_desk/test_model/test_source/test_publications/test_publications_newspaper.py

Atomized unit, regression, property-based, and invariant tests for NewspaperClipRecord.

Operational Role:
    Exercises NewspaperClipRecord creation, category/record_type bounds,
    NEWS_CATEGORY_REGEX and PUB_CODE_REGEX normalization, EventDate coercion,
    guarded evolve() coercion, Hypothesis JSON round-trip invariants, runtime
    frozen immutability, and defensive validation errors.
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
from tests.test_gen_desk.test_model.test_source.conftest import SAMPLE_PARENT_SOURCE_UUID

from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import LocationID, MediaID, RepositoryID, SourceID
from gen_desk.model.atom.urn import SourceURN
from gen_desk.model.base.association import AssociatedIndividual
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.date import EventDate
from gen_desk.model.base.tombstone import Tombstone
from gen_desk.model.source.publications import NewspaperClipRecord

__version__ = "1.0.1+build.1"

_ST_NEWS_CAT = st.from_regex(r"[A-Z]{3,15}", fullmatch=True)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: End-to-end NewspaperClipRecord creation and round-trip smoke check.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_newspaper_clip_record_smoke_create_and_roundtrip(
    golden_audit: AuditStamp,
    sample_source_tombstone: Tombstone[SourceID],
    sample_source_associated_person: AssociatedIndividual,
) -> None:
    """Verify NewspaperClipRecord.create with full bibliographic fields and serialization."""
    issue_dt = EventDate.create("1942-11-20")

    clip = NewspaperClipRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn="URN:SRC:1942:US_NH_CONCORD:MONITOR_19421120_OBIT",
        description="Obituary of John H. Abbott in the Concord Daily Monitor.",
        repository_id="REP-000001",
        newspaper_name_raw="  Concord Daily Monitor  ",
        issue_date=issue_dt,
        news_category="  obituary  ",
        record_category="news",
        record_type="miscellaneous",
        parent_source_id=SAMPLE_PARENT_SOURCE_UUID,
        pub_code="  concord_monitor  ",
        publication_location_raw="Concord, NH",
        publication_location_id="LOC-000001",
        headline_raw="JOHN H. ABBOTT DIES AT 75; LONG A MASTER CARPENTER",
        byline_raw="Special Correspondent",
        volume_issue="Vol. LXXVIII, No. 274",
        page_column="p. 6, col. 3",
        edition="Evening Edition",
        article_summary="Lists surviving widow Mary E. Colby and son Samuel H. Abbott.",
        audit=golden_audit,
        media_ids=[SAMPLE_MEDIA_UUID_1],
        associated_people=[sample_source_associated_person],
        tombstone=sample_source_tombstone,
    )

    assert clip.newspaper_name_raw == "Concord Daily Monitor"
    assert clip.news_category == "OBITUARY"
    assert clip.pub_code == "CONCORD_MONITOR"
    assert clip.parent_source_id == SourceID(SAMPLE_PARENT_SOURCE_UUID)
    assert clip.publication_location_id == LocationID("LOC-000001")
    assert str(clip) == "NewspaperClipRecord [Concord Daily Monitor - OBITUARY] (1942-11-20)"

    payload = clip.to_dict()
    assert payload["parent_source_id"] == SAMPLE_PARENT_SOURCE_UUID
    assert payload["pub_code"] == "CONCORD_MONITOR"
    assert NewspaperClipRecord.from_dict(payload) == clip
    assert NewspaperClipRecord.from_json(clip.to_json()) == clip


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Minimal serialization, evolve(), pre-typed payloads, and Hypothesis.
# ==============================================================================


@pytest.mark.unit
def test_newspaper_clip_minimal_roundtrip_evolve_and_direct_objects(
    golden_audit: AuditStamp,
    canonical_source_urn: SourceURN,
) -> None:
    """Verify minimal NewspaperClipRecord round-trip, evolve(), and pre-typed payloads."""
    minimal = NewspaperClipRecord.create(
        source_id=SourceID(SAMPLE_SOURCE_UUID_1),
        source_urn=canonical_source_urn,
        description="Marriage notice in New Hampshire Patriot.",
        repository_id=RepositoryID("REP-000001"),
        newspaper_name_raw="New Hampshire Patriot",
        issue_date="1894-06-15",
        audit=golden_audit,
        media_ids=[MediaID(SAMPLE_MEDIA_UUID_1)],
    )
    min_dict = minimal.to_dict()
    for opt_key in (
        "parent_source_id",
        "pub_code",
        "publication_location_raw",
        "publication_location_id",
        "headline_raw",
        "byline_raw",
        "volume_issue",
        "page_column",
        "edition",
        "article_summary",
    ):
        assert opt_key not in min_dict
    assert NewspaperClipRecord.from_dict(min_dict) == minimal

    evolved = minimal.evolve(
        publication_location_id="LOC-000002",
        edition="Morning Edition",
    )
    assert evolved is not minimal
    assert evolved.publication_location_id == LocationID("LOC-000002")
    assert evolved.edition == "Morning Edition"

    # Direct constructor normalizes whitespace/case and accepts pre-typed from_dict values.
    direct = NewspaperClipRecord(
        source_id=SourceID(SAMPLE_SOURCE_UUID_1),
        source_urn=canonical_source_urn,
        description="Direct init test",
        repository_id=RepositoryID("REP-000001"),
        audit=golden_audit,
        newspaper_name_raw="  Trimmed Paper  ",
        issue_date=EventDate.create("1894-06-15"),
        news_category="  marriage  ",
        pub_code="  nh_patriot  ",
    )
    assert direct.newspaper_name_raw == "Trimmed Paper"
    assert direct.news_category == "MARRIAGE"
    assert direct.pub_code == "NH_PATRIOT"

    direct_payload: dict[str, Any] = {
        **direct.to_dict(),
        "audit": golden_audit,
        "issue_date": direct.issue_date,
    }
    assert NewspaperClipRecord.from_dict(direct_payload) == direct


@pytest.mark.unit
@given(news_category=_ST_NEWS_CAT)
def test_newspaper_clip_hypothesis_roundtrip_and_category_normalization(
    news_category: str,
) -> None:
    """Verify Hypothesis-generated news_category tokens normalize and round-trip via JSON."""
    clip = NewspaperClipRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn="URN:SRC:1894:US_NH_CONCORD:PATRIOT_CLIP",
        description="Property-based newspaper clipping.",
        repository_id="REP-000001",
        newspaper_name_raw="New Hampshire Patriot",
        issue_date="1894-06-15",
        news_category=f"  {news_category.lower()}  ",
    )
    assert clip.news_category == news_category
    assert NewspaperClipRecord.from_json(clip.to_json()) == clip


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Parametrized category, record_type, masthead, news_category, pub_code.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("overrides", "match_pattern"),
    [
        ({"record_category": SourceRecordCategory.CENSUS}, "requires record_category in"),
        ({"record_type": SourceRecordType.BAPTISM_REGISTER}, "requires record_type in"),
        ({"newspaper_name_raw": "   "}, "newspaper_name_raw"),
        ({"news_category": "OBIT_123"}, "Invalid news_category format"),
        ({"pub_code": "A"}, "Invalid pub_code format"),
        ({"issue_date": 18940615}, "Invalid 'issue_date' payload"),
    ],
    ids=[
        "invalid-category",
        "invalid-record-type",
        "blank-newspaper-name",
        "invalid-news-category",
        "short-pub-code",
        "int-issue-date",
    ],
)
def test_newspaper_clip_create_validation_errors(
    canonical_source_urn: SourceURN,
    overrides: dict[str, Any],
    match_pattern: str,
) -> None:
    """Verify NewspaperClipRecord.create rejects invalid categories, tokens, and dates."""
    base_args: dict[str, Any] = {
        "source_id": SAMPLE_SOURCE_UUID_1,
        "source_urn": canonical_source_urn,
        "description": "Validation check",
        "repository_id": "REP-000001",
        "newspaper_name_raw": "New Hampshire Patriot",
        "issue_date": "1894-06-15",
    }
    base_args.update(overrides)
    with pytest.raises(ModelFormatError, match=match_pattern):
        NewspaperClipRecord.create(**base_args)


@pytest.mark.unit
@pytest.mark.regression
def test_newspaper_clip_from_dict_error_branches(
    golden_audit: AuditStamp,
    canonical_source_urn: SourceURN,
) -> None:
    """Verify NewspaperClipRecord.from_dict rejects non-dicts, missing keys, and bad audits."""
    minimal = NewspaperClipRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=canonical_source_urn,
        description="Baseline valid payload",
        repository_id="REP-000001",
        newspaper_name_raw="New Hampshire Patriot",
        issue_date="1894-06-15",
        audit=golden_audit,
    )
    base_dict = minimal.to_dict()

    with pytest.raises(ModelFormatError, match="must be a dictionary"):
        NewspaperClipRecord.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="requires source_id"):
        NewspaperClipRecord.from_dict({"source_id": SAMPLE_SOURCE_UUID_1})

    with pytest.raises(ModelFormatError, match="audit must be an AuditStamp or dictionary"):
        NewspaperClipRecord.from_dict({**base_dict, "audit": 123})


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Runtime frozen immutability checks on NewspaperClipRecord.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
def test_newspaper_clip_runtime_immutability(
    golden_audit: AuditStamp,
    canonical_source_urn: SourceURN,
) -> None:
    """Verify NewspaperClipRecord rejects runtime attribute mutation on frozen instances."""
    clip = NewspaperClipRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=canonical_source_urn,
        description="Immutability check",
        repository_id="REP-000001",
        newspaper_name_raw="New Hampshire Patriot",
        issue_date="1894-06-15",
        audit=golden_audit,
    )
    assert_model_frozen_attr(clip, "newspaper_name_raw", "Mutated Paper")
    assert_model_frozen_attr(clip, "source_id", SourceID(SAMPLE_SOURCE_UUID_1))
