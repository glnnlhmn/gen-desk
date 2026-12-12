"""Path: tests/test_gen_desk/test_model/test_base/test_base_media.py

Targeted behavioral test suite verifying Media metadata value objects.

Operational Role:
    Verifies digital media attachment metadata validation, DocumentSide
    orientation coercion, MIME type validation boundaries, .create() factory,
    copy-on-write mutators, and JSON/dict serialization round-trips with 100%
    statement and branch coverage.
"""

from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest
from pydantic import ValidationError

from gen_desk.core.enums.archival import DocumentSide
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import MediaID
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.base.media import Media

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Single smoke check verifying standard Media instantiation.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_media_valid_initialization(sample_uuid_v4: str, golden_audit: AuditStamp) -> None:
    """Verify standard Media instantiation with valid parameters."""
    media = Media(
        media_id=MediaID(sample_uuid_v4),
        file_name="census_1880_page_12.jpg",
        mime_type="image/jpeg",
        audit=golden_audit,
        side=DocumentSide.FRONT,
        description="1880 Federal Census scan",
    )
    assert media.media_id == MediaID(sample_uuid_v4)
    assert media.file_name == "census_1880_page_12.jpg"
    assert media.mime_type == "image/jpeg"
    assert media.side == DocumentSide.FRONT
    assert media.description == "1880 Federal Census scan"
    assert "census_1880_page_12.jpg" in str(media)
    assert "Media(" in repr(media)


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: .create() normalization, copy-on-write mutators, and dict/JSON round-trip.
# ==============================================================================


@pytest.mark.unit
def test_media_create_factory_and_copy_on_write_mutators(
    sample_uuid_v4: str,
    sample_media: Media,
) -> None:
    """Verify Media.create() normalization and update_description/update_side mutators."""
    created = Media.create(
        media_id=sample_uuid_v4,
        file_name="  scan.png  ",
        mime_type="  IMAGE/PNG  ",
        side="back",
        description="  Reverse stamp  ",
    )
    assert created.file_name == "scan.png"
    assert created.mime_type == "image/png"
    assert created.side == DocumentSide.BACK
    assert created.description == "Reverse stamp"

    updated_desc = sample_media.update_description("  New caption  ")
    assert updated_desc is not sample_media
    assert updated_desc.description == "New caption"
    assert updated_desc.update_description("New caption") is updated_desc
    assert updated_desc.update_description(None).description is None

    updated_side = sample_media.update_side("envelope")
    assert updated_side is not sample_media
    assert updated_side.side == DocumentSide.ENVELOPE
    assert updated_side.update_side(DocumentSide.ENVELOPE) is updated_side


@pytest.mark.unit
def test_media_dict_and_json_roundtrip(
    sample_uuid_v4: str,
    sample_media: Media,
    golden_audit: AuditStamp,
) -> None:
    """Verify Media to_dict, from_dict, to_json, and from_json round-trip fidelity."""
    payload = sample_media.to_dict()
    assert Media.from_dict(payload) == sample_media
    assert Media.from_json(sample_media.to_json()) == sample_media

    with_audit_obj = dict(payload)
    with_audit_obj["audit"] = golden_audit
    assert Media.from_dict(with_audit_obj) == sample_media

    no_desc = Media.create(
        media_id=sample_uuid_v4,
        file_name="minimal.jpg",
        mime_type="image/jpeg",
        audit=golden_audit,
    )
    assert "description" not in no_desc.to_dict()
    assert Media.from_dict(no_desc.to_dict()) == no_desc


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Blank file_name/description, invalid MIME/DocumentSide, and bad payloads.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_media_validation_and_deserialization_errors(
    sample_uuid_v4: str,
    golden_audit: AuditStamp,
    sample_media: Media,
) -> None:
    """Verify Media rejects invalid fields, non-string sides, and malformed dict/JSON."""
    with pytest.raises(ModelFormatError, match="Media file_name cannot be empty"):
        Media(
            media_id=MediaID(sample_uuid_v4),
            file_name="   ",
            mime_type="image/jpeg",
            audit=golden_audit,
        )

    with pytest.raises(ModelFormatError, match="Invalid Media mime_type"):
        Media(
            media_id=MediaID(sample_uuid_v4),
            file_name="photo.jpg",
            mime_type="invalid_mime",
            audit=golden_audit,
        )

    with pytest.raises(ModelFormatError, match="Media description cannot be blank"):
        Media(
            media_id=MediaID(sample_uuid_v4),
            file_name="photo.jpg",
            mime_type="image/jpeg",
            audit=golden_audit,
            description="   ",
        )

    with pytest.raises(ModelFormatError, match="Invalid DocumentSide value"):
        Media.create(sample_uuid_v4, "scan.png", "image/png", side="INVALID_SIDE")

    with pytest.raises(ModelFormatError, match="Invalid DocumentSide type"):
        Media.create(sample_uuid_v4, "scan.png", "image/png", side=123)  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="Invalid DocumentSide value"):
        sample_media.update_side("NO_SUCH_SIDE")

    with pytest.raises(ModelFormatError, match="Invalid DocumentSide type"):
        sample_media.update_side(99)  # type: ignore[arg-type]

    with pytest.raises(ValidationError):
        Media(
            media_id=sample_uuid_v4,  # type: ignore[arg-type]
            file_name="scan.png",
            mime_type="image/png",
            audit=golden_audit,
        )

    with pytest.raises(ModelFormatError, match="Media payload must be a dictionary"):
        Media.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="Missing required fields for Media"):
        Media.from_dict({"media_id": sample_uuid_v4})

    with pytest.raises(ModelFormatError, match="Failed to parse Media JSON"):
        Media.from_json("{bad")


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Frozen immutability and IntrospectableMixin help discovery.
# ==============================================================================


@pytest.mark.integrity
@pytest.mark.unit
def test_media_immutability_and_introspection(sample_media: Media) -> None:
    """Verify Media is frozen and exposes .help()."""
    with pytest.raises((FrozenInstanceError, TypeError, AttributeError)):
        sample_media.file_name = "other.jpg"

    assert "Media" in (sample_media.help(as_str=True) or "")
