"""Path: tests/test_gen_desk/test_model/test_source/test_manuscripts/test_manuscripts_bible_errors.py

Atomized boundary and validation failure tests for family Bible models.

Operational Role:
    Exercises duplicate line_number boundary guards, FactType whitelist
    enforcement, URN:BIBLE/URN:MS syntax rejection, blank surname/subject
    rejection, and malformed dict/JSON deserialization across
    BibleRegisterEntry and FamilyBibleRecord.
"""

from __future__ import annotations

from typing import Any

import pytest
from tests.test_gen_desk.test_model.conftest import SAMPLE_SOURCE_UUID_1

from gen_desk.core.enums.core import FactType
from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.urn import SourceURN
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.source.manuscripts import BibleRegisterEntry, FamilyBibleRecord

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Duplicate line_number boundary guard on FamilyBibleRecord.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_family_bible_rejects_duplicate_entry_line_numbers(
    canonical_source_urn: SourceURN,
) -> None:
    """Verify FamilyBibleRecord rejects duplicate BibleRegisterEntry line numbers."""
    with pytest.raises(ModelFormatError, match="Duplicate BibleRegisterEntry line_number"):
        FamilyBibleRecord.create(
            source_id=SAMPLE_SOURCE_UUID_1,
            source_urn=canonical_source_urn,
            description="Duplicate lines boundary",
            repository_id="REP-000001",
            family_surname="Abbott",
            entries=[
                {"line_number": 1, "subject_name_raw": "Person A"},
                {"line_number": 1, "subject_name_raw": "Person B"},
            ],
        )


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Parametrized validation errors across BibleRegisterEntry and FamilyBibleRecord.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("kwargs", "match_pattern"),
    [
        ({"line_number": 1, "subject_name_raw": "   "}, "subject_name_raw"),
        (
            {"line_number": 1, "subject_name_raw": "Test", "event_type": "INVALID"},
            "Invalid FactType value",
        ),
        (
            {"line_number": 1, "subject_name_raw": "Test", "event_type": FactType.CENSUS},
            "BibleRegisterEntry event_type must be in",
        ),
        (
            {"line_number": 1, "subject_name_raw": "Test", "event_date": 1844},
            "Invalid 'event_date' payload",
        ),
    ],
    ids=[
        "blank-subject",
        "invalid-fact-type-token",
        "disallowed-fact-type-census",
        "int-event-date",
    ],
)
def test_bible_register_entry_create_validation_errors(
    kwargs: dict[str, Any],
    match_pattern: str,
) -> None:
    """Verify BibleRegisterEntry.create enforces subject, FactType bounds, and date types."""
    with pytest.raises(ModelFormatError, match=match_pattern):
        BibleRegisterEntry.create(**kwargs)


@pytest.mark.unit
@pytest.mark.regression
def test_bible_register_entry_direct_and_serde_errors() -> None:
    """Verify BibleRegisterEntry direct init and dict/JSON deserialization errors."""
    with pytest.raises(ModelFormatError, match="BibleRegisterEntry event_type must be in"):
        BibleRegisterEntry(line_number=1, subject_name_raw="Test", event_type=FactType.CENSUS)

    with pytest.raises(ModelFormatError, match="must be a dictionary"):
        BibleRegisterEntry.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="requires 'line_number'"):
        BibleRegisterEntry.from_dict({"line_number": 1})

    with pytest.raises(ModelFormatError, match="Failed to parse BibleRegisterEntry JSON"):
        BibleRegisterEntry.from_json("{bad-json")


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("overrides", "match_pattern"),
    [
        ({"source_urn": "URN:BIBLE:bad"}, "Invalid Manuscript/Bible URN syntax"),
        ({"record_category": SourceRecordCategory.CENSUS}, "requires record_category in"),
        ({"record_type": SourceRecordType.BIRTH_CERTIFICATE}, "requires record_type in"),
        ({"family_surname": "   "}, "family_surname"),
    ],
    ids=[
        "invalid-bible-urn",
        "invalid-category",
        "invalid-record-type",
        "blank-family-surname",
    ],
)
def test_family_bible_create_validation_errors(
    canonical_source_urn: SourceURN,
    overrides: dict[str, Any],
    match_pattern: str,
) -> None:
    """Verify FamilyBibleRecord.create enforces URN, category, record_type, and surname."""
    base_args: dict[str, Any] = {
        "source_id": SAMPLE_SOURCE_UUID_1,
        "source_urn": canonical_source_urn,
        "description": "Validation check",
        "repository_id": "REP-000001",
        "family_surname": "Abbott",
    }
    base_args.update(overrides)
    with pytest.raises(ModelFormatError, match=match_pattern):
        FamilyBibleRecord.create(**base_args)


@pytest.mark.unit
@pytest.mark.regression
def test_family_bible_from_dict_error_branches(
    golden_audit: AuditStamp,
    canonical_source_urn: SourceURN,
) -> None:
    """Verify FamilyBibleRecord.from_dict rejects non-dicts, missing keys, and bad entries."""
    minimal = FamilyBibleRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=canonical_source_urn,
        description="Baseline valid payload",
        repository_id="REP-000001",
        family_surname="Kimball",
        audit=golden_audit,
    )
    base_dict = minimal.to_dict()

    with pytest.raises(ModelFormatError, match="must be a dictionary"):
        FamilyBibleRecord.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="requires source_id"):
        FamilyBibleRecord.from_dict({"source_id": SAMPLE_SOURCE_UUID_1})

    with pytest.raises(ModelFormatError, match="audit must be an AuditStamp or dictionary"):
        FamilyBibleRecord.from_dict({**base_dict, "audit": 123})

    with pytest.raises(ModelFormatError, match="'entries' must be a list or tuple"):
        FamilyBibleRecord.from_dict({**base_dict, "entries": "not-a-list"})
