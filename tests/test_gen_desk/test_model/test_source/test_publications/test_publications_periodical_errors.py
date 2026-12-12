"""Path: tests/test_gen_desk/test_model/test_source/test_publications/test_publications_periodical_errors.py

Atomized boundary and validation failure tests for periodical models.

Operational Role:
    Exercises duplicate line_number boundary guards, blank string rejection,
    PUB_CODE_REGEX validation, category and record_type bounds, and malformed
    dict/JSON deserialization across PublicationEntry and PeriodicalArticleRecord.
"""

from __future__ import annotations

from typing import Any

import pytest
from tests.test_gen_desk.test_model.conftest import SAMPLE_SOURCE_UUID_1

from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.urn import SourceURN
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.source.publications import PeriodicalArticleRecord, PublicationEntry

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Duplicate line_number boundary guard on PeriodicalArticleRecord.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_periodical_rejects_duplicate_entry_line_numbers(
    canonical_source_urn: SourceURN,
) -> None:
    """Verify PeriodicalArticleRecord rejects duplicate PublicationEntry line numbers."""
    with pytest.raises(ModelFormatError, match="Duplicate PublicationEntry line_number"):
        PeriodicalArticleRecord.create(
            source_id=SAMPLE_SOURCE_UUID_1,
            source_urn=canonical_source_urn,
            description="Duplicate lines boundary",
            repository_id="REP-000001",
            publication_title_raw="The Concordian",
            date_published="1918",
            entries=[
                PublicationEntry.create(line_number=1, subject_name_verbatim="Person A"),
                PublicationEntry.create(line_number=1, subject_name_verbatim="Person B"),
            ],
        )


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Parametrized validation errors across PublicationEntry and PeriodicalArticleRecord.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_publication_entry_validation_and_serde_errors() -> None:
    """Verify PublicationEntry rejects blank subject names and malformed dict/JSON payloads."""
    with pytest.raises(ModelFormatError, match="subject_name_verbatim"):
        PublicationEntry.create(line_number=1, subject_name_verbatim="   ")

    with pytest.raises(ModelFormatError, match="must be a dictionary"):
        PublicationEntry.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="requires 'line_number'"):
        PublicationEntry.from_dict({"line_number": 1})

    with pytest.raises(ModelFormatError, match="Failed to parse PublicationEntry JSON"):
        PublicationEntry.from_json("{not-json")


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("overrides", "match_pattern"),
    [
        ({"record_category": SourceRecordCategory.TAX}, "requires record_category in"),
        ({"record_type": SourceRecordType.DEATH_CERTIFICATE}, "requires record_type in"),
        ({"publication_title_raw": "   "}, "publication_title_raw"),
        ({"publication_kind": "   "}, "publication_kind"),
        ({"pub_code": "X"}, "Invalid pub_code format"),
        ({"date_published": 1885}, "Invalid 'date_published' payload"),
    ],
    ids=[
        "invalid-category",
        "invalid-record-type",
        "blank-title",
        "blank-kind",
        "short-pub-code",
        "int-date-published",
    ],
)
def test_periodical_create_validation_errors(
    canonical_source_urn: SourceURN,
    overrides: dict[str, Any],
    match_pattern: str,
) -> None:
    """Verify PeriodicalArticleRecord.create enforces category, type, tokens, and date."""
    base_args: dict[str, Any] = {
        "source_id": SAMPLE_SOURCE_UUID_1,
        "source_urn": canonical_source_urn,
        "description": "Validation check",
        "repository_id": "REP-000001",
        "publication_title_raw": "The Concordian",
        "date_published": "1885",
    }
    base_args.update(overrides)
    with pytest.raises(ModelFormatError, match=match_pattern):
        PeriodicalArticleRecord.create(**base_args)


@pytest.mark.unit
@pytest.mark.regression
def test_periodical_from_dict_error_branches(
    golden_audit: AuditStamp,
    canonical_source_urn: SourceURN,
) -> None:
    """Verify PeriodicalArticleRecord.from_dict rejects non-dicts, missing keys, and bad entries."""
    minimal = PeriodicalArticleRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=canonical_source_urn,
        description="Baseline valid payload",
        repository_id="REP-000001",
        publication_title_raw="The Concordian",
        date_published="1885",
        audit=golden_audit,
    )
    base_dict = minimal.to_dict()

    with pytest.raises(ModelFormatError, match="must be a dictionary"):
        PeriodicalArticleRecord.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="requires source_id"):
        PeriodicalArticleRecord.from_dict({"source_id": SAMPLE_SOURCE_UUID_1})

    with pytest.raises(ModelFormatError, match="audit must be an AuditStamp or dictionary"):
        PeriodicalArticleRecord.from_dict({**base_dict, "audit": 123})

    with pytest.raises(ModelFormatError, match="'entries' must be a list or tuple"):
        PeriodicalArticleRecord.from_dict({**base_dict, "entries": "not-a-list"})
