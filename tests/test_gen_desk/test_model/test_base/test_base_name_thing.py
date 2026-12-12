"""Path: tests/test_gen_desk/test_model/test_base/test_base_name_thing.py

Unit and regression test suite verifying gda.model.base.name.thing.

Operational Role:
    Verifies HistoricVariant and NameThing creation, temporal period
    serialization, variant add/remove mutators, validation errors, dict/JSON
    round-trips, frozen immutability, and HistoricalName alias with 100% coverage.
"""

from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest

from gen_desk.core.enums.vital import HistoricNameType
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.base.date import TimePeriod
from gen_desk.model.base.name import HistoricalName
from gen_desk.model.base.name.person import NameBase
from gen_desk.model.base.name.thing import HistoricVariant, NameThing

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Single smoke check verifying HistoricVariant and NameThing creation.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_historic_variant_and_name_thing_creation(
    sample_historic_variant: HistoricVariant,
    sample_name_thing: NameThing,
) -> None:
    """Verify HistoricVariant and NameThing instantiate and format str/repr."""
    assert str(sample_historic_variant) == "Manchester"
    assert "HistoricVariant(" in repr(sample_historic_variant)
    assert str(sample_name_thing) == "Manchester"
    assert "NameThing(" in repr(sample_name_thing)

    base = NameBase(raw="Base", canonical="Base")
    assert str(base) == "Base"
    assert repr(base) == (
        "NameBase(raw='Base', canonical='Base', aliases=[], alt_spellings=[], comment=None)"
    )


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Variant mutators, deduplication, and dict/JSON round-trips.
# ==============================================================================


@pytest.mark.unit
def test_historic_variant_and_name_thing_mutators_and_roundtrip(
    sample_historic_variant: HistoricVariant,
    sample_name_thing: NameThing,
    golden_time_period: TimePeriod,
) -> None:
    """Verify variant mutators and dict/JSON serialization for HistoricVariant and NameThing."""
    payload = sample_historic_variant.to_dict()
    assert payload["valid_period"]["start_date"] == {
        "date": "1850-01-01",
        "modifier": "EXACT",
    }
    assert HistoricVariant.from_dict(payload) == sample_historic_variant

    minimal = HistoricVariant.create(raw="Bow", historic_name_type="colloquial")
    assert minimal.historic_name_type == HistoricNameType.COLLOQUIAL
    assert "valid_period" not in minimal.to_dict()
    assert "comment" not in minimal.to_dict()

    with_period_obj = HistoricVariant.from_dict({"raw": "Bow", "valid_period": golden_time_period})
    assert with_period_obj.valid_period == golden_time_period

    assert NameThing.create(raw="Penacook", canonical=" ").canonical == "Penacook"
    deduped = NameThing.create(
        raw="Bow",
        aliases=["Bow Town", " Bow Town ", "Bow Center", ""],
        alt_spellings=["Bowe", " Bowe ", "Bow Mills", ""],
    )
    assert deduped.aliases == ["Bow Town", "Bow Center"]
    assert deduped.alt_spellings == ["Bowe", "Bow Mills"]

    with_added = sample_name_thing.add_historic_variant(
        raw="Amoskeag",
        name="Amoskeag Village",
        historic_name_type=HistoricNameType.INDIGENOUS,
        valid_period=golden_time_period,
        comment="Native settlement at the falls.",
    )
    assert len(with_added.historic) == 2
    assert (
        with_added.add_historic_variant(
            raw="Amoskeag",
            name="Amoskeag Village",
            historic_name_type=HistoricNameType.INDIGENOUS,
            valid_period=golden_time_period,
            comment="Native settlement at the falls.",
        )
        is with_added
    )

    with_removed = with_added.remove_historic_variant("Derryfield")
    assert len(with_removed.historic) == 1
    assert with_removed.remove_historic_variant("NONEXISTENT") is with_removed
    assert with_removed.remove_historic_variant(" ") is with_removed

    assert NameThing.from_dict(sample_name_thing.to_dict()) == sample_name_thing

    with_comment = NameThing.create(raw="Concord", comment="State capital.")
    assert with_comment.to_dict()["comment"] == "State capital."
    assert NameThing.from_dict(with_comment.to_dict()).comment == "State capital."

    mixed_historic = NameThing.from_dict(
        {
            "raw_name": "City of Bow",
            "canonical_name": "Bow",
            "alternate_spellings": ["Bowe"],
            "notes": "Town note.",
            "historic": [
                {"raw": "Bow Mills", "historic_name_type": "COLLOQUIAL"},
                sample_historic_variant,
                "ignored_item",
            ],
        }
    )
    assert mixed_historic.canonical == "Bow"
    assert mixed_historic.comment == "Town note."
    assert len(mixed_historic.historic) == 2

    non_list_historic = NameThing.from_dict({"raw": "Bow", "historic": "not-a-list"})
    assert non_list_historic.historic == []

    assert NameThing.from_json(sample_name_thing.to_json()) == sample_name_thing


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Blank fields, invalid HistoricNameType, and bad dict/JSON payloads.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_historic_variant_and_name_thing_errors(failure_note_blank_text: str) -> None:
    """Verify HistoricVariant and NameThing reject invalid inputs and payloads."""
    with pytest.raises(ModelFormatError, match="'raw' cannot be empty"):
        HistoricVariant(raw=" ", name="Valid Name")
    with pytest.raises(ModelFormatError, match="'name' cannot be empty"):
        HistoricVariant(raw="Valid Raw", name=" ")
    with pytest.raises(ModelFormatError, match="'comment' cannot be blank"):
        HistoricVariant(raw="Valid Raw", name="Valid Name", comment=" ")
    with pytest.raises(ModelFormatError, match="'raw' cannot be empty"):
        HistoricVariant.create(raw=" ")
    with pytest.raises(ModelFormatError, match="Invalid HistoricNameType"):
        HistoricVariant.create(raw="Bow", historic_name_type="BAD_TYPE")
    with pytest.raises(ModelFormatError, match="Invalid HistoricNameType"):
        HistoricVariant.create(raw="Bow", historic_name_type=123)  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="NameThing 'raw' cannot be empty"):
        NameThing.create(raw=" ")
    with pytest.raises(ModelFormatError, match="payload must be a dictionary"):
        NameThing.from_dict(["not", "dict"])  # type: ignore[arg-type]
    with pytest.raises(ModelFormatError, match="Missing required field 'raw'"):
        NameThing.from_dict({"raw": failure_note_blank_text})
    with pytest.raises(ModelFormatError, match="Failed to parse NameThing JSON string"):
        NameThing.from_json("{broken json")

    with pytest.raises(ModelFormatError, match="HistoricVariant payload must be a dictionary"):
        HistoricVariant.from_dict(["not", "dict"])  # type: ignore[arg-type]
    with pytest.raises(ModelFormatError, match="Missing required field 'raw'"):
        HistoricVariant.from_dict({"raw": failure_note_blank_text})


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Frozen immutability, IntrospectableMixin, and HistoricalName alias.
# ==============================================================================


@pytest.mark.integrity
@pytest.mark.unit
def test_name_thing_immutability_introspection_and_alias(sample_name_thing: NameThing) -> None:
    """Verify NameThing is frozen, supports .help(), and exports HistoricalName."""
    with pytest.raises((FrozenInstanceError, TypeError, AttributeError)):
        sample_name_thing.canonical = "Concord"

    assert NameThing(raw="Town", canonical="Town").help(as_str=True) is not None
    assert HistoricalName is NameThing
