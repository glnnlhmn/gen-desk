"""Path: tests/test_gen_desk/test_model/test_base/test_base_transcript.py

Comprehensive unit, regression, and integrity test suite for gda.model.base.transcript.

Operational Role:
    Verifies Transcript instantiation, word_count calculation, .create()
    factory, copy-on-write mutators, strict validation invariants, and
    JSON/dict serialization round-trips with 100% statement and branch coverage.
"""

from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest
from pydantic import ValidationError

from gen_desk.core.enums.archival import Legibility, TextQuality
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import TranscriptID
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.transcript import Transcript

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Single smoke check verifying minimal Transcript instantiation.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_transcript_instantiation_minimal(
    sample_uuid_v4: str,
    golden_audit: AuditStamp,
) -> None:
    """Verify default instantiation of Transcript with valid fields."""
    tid = TranscriptID(sample_uuid_v4)
    transcript = Transcript(
        transcript_id=tid,
        verbatim_text="In the name of God, Amen. I, John Doe...",
        audit=golden_audit,
    )
    assert transcript.transcript_id == tid
    assert transcript.word_count == 9
    assert transcript.text_quality == TextQuality.VERBATIM
    assert transcript.legibility == Legibility.CLEAR
    assert transcript.abstract is None
    assert str(transcript) == "In the name of God, Amen. I, John Doe..."


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Metadata, .create() normalization, mutators, and dict/JSON round-trip.
# ==============================================================================


@pytest.mark.unit
def test_transcript_metadata_factory_and_mutators(
    sample_uuid_v4_2: str,
    golden_audit: AuditStamp,
    sample_transcript: Transcript,
) -> None:
    """Verify long-text truncation, Transcript.create() normalization, and mutators."""
    long_text = ("Word " * 20).strip()
    transcript = Transcript(
        transcript_id=TranscriptID(sample_uuid_v4_2),
        verbatim_text=long_text,
        audit=golden_audit,
        abstract="Summary of testamentary bequest.",
        keywords=["will", "probate", "1850"],
        text_quality=TextQuality.PARTIAL,
        legibility=Legibility.FADED,
    )
    assert transcript.word_count == 20
    assert str(transcript).endswith("...")
    assert "Transcript(" in repr(transcript)

    created = Transcript.create(
        transcript_id=sample_uuid_v4_2,
        verbatim_text="  Full verbatim extract.  ",
        abstract="  Short abstract  ",
        keywords=["probate", " probate ", "deed", ""],
        text_quality="abstract",
        legibility="poor_handwriting",
    )
    assert created.verbatim_text == "Full verbatim extract."
    assert created.abstract == "Short abstract"
    assert created.keywords == ["probate", "deed"]
    assert created.text_quality == TextQuality.ABSTRACT
    assert created.legibility == Legibility.POOR_HANDWRITING

    up_text = sample_transcript.update_text("  Updated transcript text  ")
    assert up_text is not sample_transcript
    assert up_text.verbatim_text == "Updated transcript text"

    up_abs = sample_transcript.update_abstract("  Concise abstract  ")
    assert up_abs.abstract == "Concise abstract"
    assert up_abs.update_abstract("Concise abstract") is up_abs
    assert up_abs.update_abstract(None).abstract is None


@pytest.mark.unit
def test_transcript_dict_and_json_roundtrip(
    sample_transcript: Transcript,
    golden_audit: AuditStamp,
) -> None:
    """Verify Transcript to_dict, from_dict, to_json, and from_json round-trips."""
    with_abs = sample_transcript.update_abstract("Brief abstract")
    assert Transcript.from_dict(with_abs.to_dict()) == with_abs
    assert Transcript.from_json(with_abs.to_json()) == with_abs

    minimal_dict = sample_transcript.to_dict()
    assert "abstract" not in minimal_dict
    assert Transcript.from_dict(minimal_dict) == sample_transcript

    with_audit_obj = dict(minimal_dict)
    with_audit_obj["audit"] = golden_audit
    assert Transcript.from_dict(with_audit_obj) == sample_transcript


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Blank text/abstract/keywords, duplicates, bad enums, and bad payloads.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_transcript_validation_and_deserialization_errors(
    sample_uuid_v4: str,
    golden_audit: AuditStamp,
) -> None:
    """Verify Transcript rejects blank fields, duplicate keywords, bad enums, and bad payloads."""
    tid = TranscriptID(sample_uuid_v4)

    with pytest.raises(ModelFormatError, match="verbatim_text cannot be empty"):
        Transcript(transcript_id=tid, verbatim_text="   ", audit=golden_audit)

    with pytest.raises(ModelFormatError, match="abstract cannot be blank"):
        Transcript(transcript_id=tid, verbatim_text="Valid", audit=golden_audit, abstract="   ")

    with pytest.raises(ModelFormatError, match="keywords cannot contain empty"):
        Transcript(transcript_id=tid, verbatim_text="Valid", audit=golden_audit, keywords=["  "])

    with pytest.raises(ModelFormatError, match="Duplicate keyword entries"):
        Transcript(
            transcript_id=tid,
            verbatim_text="Valid",
            audit=golden_audit,
            keywords=["deed", "deed"],
        )

    with pytest.raises(ModelFormatError, match="Invalid TextQuality value"):
        Transcript.create(sample_uuid_v4, "Text", text_quality="BAD_QUALITY")

    with pytest.raises(ModelFormatError, match="Invalid TextQuality type"):
        Transcript.create(sample_uuid_v4, "Text", text_quality=123)  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="Invalid Legibility value"):
        Transcript.create(sample_uuid_v4, "Text", legibility="BAD_LEGIBILITY")

    with pytest.raises(ModelFormatError, match="Invalid Legibility type"):
        Transcript.create(sample_uuid_v4, "Text", legibility=123)  # type: ignore[arg-type]

    with pytest.raises(ValidationError):
        Transcript(
            transcript_id=sample_uuid_v4,  # type: ignore[arg-type]
            verbatim_text="Valid",
            audit=golden_audit,
        )

    with pytest.raises(ModelFormatError, match="Transcript payload must be a dictionary"):
        Transcript.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="Missing required fields for Transcript"):
        Transcript.from_dict({"transcript_id": sample_uuid_v4})

    with pytest.raises(ModelFormatError, match="Failed to parse Transcript JSON"):
        Transcript.from_json("{bad")


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Frozen immutability and IntrospectableMixin help discovery.
# ==============================================================================


@pytest.mark.integrity
@pytest.mark.unit
def test_transcript_immutability_and_introspection(sample_transcript: Transcript) -> None:
    """Verify Transcript is frozen and exposes .help()."""
    with pytest.raises((FrozenInstanceError, TypeError, AttributeError)):
        sample_transcript.verbatim_text = "Mutated"

    assert "Transcript" in (sample_transcript.help(as_str=True) or "")
