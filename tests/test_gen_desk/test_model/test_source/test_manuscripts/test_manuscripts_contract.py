"""Path: tests/test_gen_desk/test_model/test_source/test_manuscripts/test_manuscripts_contract.py

Authoritative public interface and contract verification suite for gda.model.source.manuscripts.

Operational Role:
    Freezes and validates the 2-submodule topology (bible, narrative), sorted
    __all__ facade, SourceRecord and IntrospectableMixin inheritance, frozen and
    strict Pydantic dataclass configuration, centralized URN_REGEXES integration,
    and public factory/evolve/serialization signatures for BibleRegisterEntry,
    FamilyBibleRecord, and NarrativeManuscriptRecord.
"""

from __future__ import annotations

import dataclasses
import inspect
import pkgutil
from typing import Any

import pytest
from pydantic import ValidationError

import gen_desk.model.source.manuscripts as manuscripts_pkg
import gen_desk.model.source.manuscripts.bible as bible_mod
import gen_desk.model.source.manuscripts.narrative as narrative_mod
from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.introspectable import IntrospectableMixin
from gen_desk.core.types import URN_REGEXES
from gen_desk.model.base.source import SourceRecord
from gen_desk.model.source.manuscripts import (
    BibleRegisterEntry,
    FamilyBibleRecord,
    NarrativeManuscriptRecord,
)

__version__ = "1.0.1+build.1"

AUTHORITATIVE_MANUSCRIPTS_EXPORTS: list[str] = [
    "BibleRegisterEntry",
    "FamilyBibleRecord",
    "NarrativeManuscriptRecord",
]

_BASE_SOURCE_FIELDS: frozenset[str] = frozenset(
    {
        "source_id",
        "source_urn",
        "record_category",
        "record_type",
        "description",
        "repository_id",
        "audit",
        "media_ids",
        "associated_people",
        "tombstone",
    }
)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Submodule topology, sorted __all__ facade, and URN regex bindings.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
@pytest.mark.integrity
def test_manuscripts_package_topology_and_exports_contract() -> None:
    """Verify gda.model.source.manuscripts submodule topology and sorted __all__ exports."""
    discovered = {m.name for m in pkgutil.iter_modules(manuscripts_pkg.__path__)}
    assert discovered == {"bible", "narrative"}
    assert manuscripts_pkg.__all__ == AUTHORITATIVE_MANUSCRIPTS_EXPORTS
    assert manuscripts_pkg.__all__ == sorted(manuscripts_pkg.__all__)
    assert bible_mod.__all__ == ["BibleRegisterEntry", "FamilyBibleRecord"]
    assert narrative_mod.__all__ == ["NarrativeManuscriptRecord"]
    assert bible_mod._MS_URN_PATTERN is URN_REGEXES["MS"]
    assert bible_mod._BIBLE_URN_PATTERN is URN_REGEXES["BIBLE"]
    assert narrative_mod._MS_URN_PATTERN is URN_REGEXES["MS"]
    assert narrative_mod._NARRATIVE_URN_PATTERN is URN_REGEXES["NARRATIVE"]


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Inheritance, frozen/strict config, signatures, fields, and enum bounds.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
@pytest.mark.parametrize(
    "cls",
    (BibleRegisterEntry, FamilyBibleRecord, NarrativeManuscriptRecord),
    ids=lambda c: c.__name__,
)
def test_manuscripts_classes_enforce_frozen_strict_and_serialization(cls: type[Any]) -> None:
    """Verify all manuscript dataclasses enforce frozen/strict config and serialization methods."""
    cls_name = cls.__name__
    assert dataclasses.is_dataclass(cls)
    assert issubclass(cls, IntrospectableMixin)

    pydantic_cfg: dict[str, Any] = getattr(cls, "__pydantic_config__", {})
    assert pydantic_cfg.get("frozen") is True, f"{cls_name} must enforce frozen=True"
    assert pydantic_cfg.get("extra") == "forbid", f"{cls_name} must enforce extra='forbid'"
    assert pydantic_cfg.get("strict") is True, f"{cls_name} must enforce strict=True"

    if cls is not BibleRegisterEntry:
        assert issubclass(cls, SourceRecord)
        assert callable(getattr(cls, "evolve", None))
        create_sig = inspect.signature(cls.create)
        for required_param in ("source_id", "source_urn", "description", "repository_id"):
            assert required_param in create_sig.parameters
    else:
        raw_ctor: Any = cls
        with pytest.raises(ValidationError):
            raw_ctor(__unexpected_extra_probe__="bad")

    for method in ("create", "to_dict", "from_dict", "to_json", "from_json"):
        assert callable(getattr(cls, method, None))


@pytest.mark.unit
@pytest.mark.integrity
def test_family_bible_and_entry_field_and_enum_contract() -> None:
    """Lock down FamilyBibleRecord and BibleRegisterEntry fields and enum bounds."""
    entry_fields = {f.name for f in dataclasses.fields(BibleRegisterEntry)}
    assert entry_fields == {
        "line_number",
        "event_type",
        "subject_name_raw",
        "subject_id",
        "secondary_name_raw",
        "secondary_id",
        "event_date",
        "place_raw",
        "place_id",
        "transcription_raw",
    }

    rec_fields = {f.name for f in dataclasses.fields(FamilyBibleRecord)}
    expected_rec_fields = _BASE_SOURCE_FIELDS | {
        "family_surname",
        "edition_imprint",
        "publication_year",
        "original_owner_raw",
        "original_owner_id",
        "custodian_or_provenance",
        "entries",
    }
    assert rec_fields == expected_rec_fields
    assert FamilyBibleRecord.ALLOWED_CATEGORIES == frozenset(
        {
            SourceRecordCategory.MANUSCRIPT,
            SourceRecordCategory.VITAL,
            SourceRecordCategory.OTHER,
        }
    )
    assert FamilyBibleRecord.ALLOWED_RECORD_TYPES == frozenset({SourceRecordType.BIBLE_RECORD})


@pytest.mark.unit
@pytest.mark.integrity
def test_narrative_manuscript_field_and_enum_contract() -> None:
    """Lock down NarrativeManuscriptRecord fields and allowed category/record_type tokens."""
    rec_fields = {f.name for f in dataclasses.fields(NarrativeManuscriptRecord)}
    expected_rec_fields = _BASE_SOURCE_FIELDS | {
        "title_or_subject",
        "author_or_sender_raw",
        "author_or_sender_id",
        "recipient_raw",
        "recipient_id",
        "collection_name",
        "box_folder_or_page",
        "origin_place_raw",
        "origin_place_id",
        "destination_place_raw",
        "destination_place_id",
        "date_written_or_published",
        "transcript_excerpt",
    }
    assert rec_fields == expected_rec_fields
    assert NarrativeManuscriptRecord.ALLOWED_CATEGORIES == frozenset(
        {
            SourceRecordCategory.MANUSCRIPT,
            SourceRecordCategory.NARRATIVE,
            SourceRecordCategory.LEGAL,
            SourceRecordCategory.OTHER,
        }
    )
    assert NarrativeManuscriptRecord.ALLOWED_RECORD_TYPES == frozenset(
        {
            SourceRecordType.AFFIDAVIT,
            SourceRecordType.DEPOSITION,
            SourceRecordType.MEMOIR,
            SourceRecordType.ORAL_HISTORY,
            SourceRecordType.INTERVIEW_TRANSCRIPT,
            SourceRecordType.PERSONAL_LETTER,
            SourceRecordType.DIARY,
            SourceRecordType.CORRESPONDENCE,
        }
    )
