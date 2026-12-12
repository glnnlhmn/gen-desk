"""Path: tests/test_gen_desk/test_model/test_base/test_base_name_person.py

Unit and regression test suite verifying gda.model.base.name.person and _helpers.

Operational Role:
    Verifies NameLifecycleMixin, NameBase, and NamePerson invariants, discrete
    personal name assembly, copy-on-write mutators, multilingual Unicode edge
    cases, dict/JSON round-trips, and frozen immutability with 100% coverage.
"""

from __future__ import annotations

from dataclasses import FrozenInstanceError
from typing import Any

import pytest

from gen_desk.core.errors import ModelFormatError
from gen_desk.model.base.name import CanonicalName
from gen_desk.model.base.name.person import NameBase, NamePerson

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Single smoke check verifying NamePerson full specification and formatting.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_name_person_full_specification(sample_name_person: NamePerson) -> None:
    """Verify NamePerson instantiates with all attributes and constructs full_name."""
    person = sample_name_person
    assert person.raw == "Col. John Quincy Adams Jr."
    assert person.canonical == "John Quincy Adams Jr."
    assert person.prefix == "Col."
    assert person.given == "John"
    assert person.middle == "Quincy"
    assert person.surname == "Adams"
    assert person.suffix == "Jr."
    assert person.married == ["Adams-Smith"]
    assert person.aliases == ["Old Man Eloquent"]
    assert person.alt_spellings == ["Addams"]
    assert person.full_name == "Col. John Quincy Adams Jr."
    assert str(person) == "Col. John Quincy Adams Jr."
    assert "NamePerson(" in repr(person)


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Factory creation, mutators, Unicode support, and dict/JSON round-trips.
# ==============================================================================


@pytest.mark.unit
def test_name_person_factory_and_deduplication() -> None:
    """Verify NamePerson.create computes canonical fallback and deduplicates lists."""
    person = NamePerson.create(
        raw="rev j smith",
        prefix="Rev.",
        given="John",
        surname="Smith",
    )
    assert person.canonical == "Rev. John Smith"
    assert person.full_name == "Rev. John Smith"

    mononym = NamePerson.create(raw="Aristotle")
    assert mononym.canonical == "Aristotle"
    assert mononym.full_name == "Aristotle"

    blank_parts = NamePerson.create(
        raw="Socrates",
        prefix=" ",
        given=" ",
        middle=" ",
        surname=" ",
        suffix=" ",
    )
    assert blank_parts.canonical == "Socrates"
    assert blank_parts.full_name == "Socrates"

    deduped = NamePerson.create(
        raw="Mary Smith",
        married=["Jones", " Jones ", "Smith-Jones", "", " "],
        aliases=["Molly", " Molly ", "Polly", ""],
        alt_spellings=["Smyth", " Smyth ", "Smythe", ""],
    )
    assert deduped.married == ["Jones", "Smith-Jones"]
    assert deduped.aliases == ["Molly", "Polly"]
    assert deduped.alt_spellings == ["Smyth", "Smythe"]


@pytest.mark.unit
def test_name_person_copy_on_write_mutators(sample_name_person: NamePerson) -> None:
    """Verify NamePerson mutators return distinct immutable copies and support clearing."""
    original = sample_name_person

    updated_raw = original.update_raw("President J. Q. Adams")
    assert updated_raw is not original
    assert updated_raw.raw == "President J. Q. Adams"
    assert updated_raw.update_raw("President J. Q. Adams") is updated_raw

    updated_can = original.update_canonical("John Adams Jr.")
    assert updated_can is not original
    assert updated_can.canonical == "John Adams Jr."
    assert updated_can.update_canonical("John Adams Jr.") is updated_can

    updated_parts = original.update_parts(prefix="Hon.", suffix="Esq.")
    assert updated_parts is not original
    assert updated_parts.prefix == "Hon."
    assert updated_parts.suffix == "Esq."
    assert updated_parts.full_name == "Hon. John Quincy Adams Esq."

    cleared_parts = updated_parts.update_parts(prefix=None, middle=" ")
    assert cleared_parts.prefix is None
    assert cleared_parts.middle is None
    assert cleared_parts.given == "John"

    with_married = original.add_married("Adams-Lee")
    assert with_married is not original
    assert "Adams-Lee" in with_married.married
    assert with_married.add_married("Adams-Lee") is with_married

    with_removed_married = with_married.remove_married("Adams-Smith")
    assert with_removed_married is not with_married
    assert "Adams-Smith" not in with_removed_married.married
    assert with_removed_married.remove_married("NONEXISTENT") is with_removed_married
    assert with_removed_married.remove_married(" ") is with_removed_married

    with_alias = original.add_alias("Diplomat")
    assert with_alias is not original
    assert "Diplomat" in with_alias.aliases
    assert with_alias.add_alias("Diplomat") is with_alias

    with_removed_alias = with_alias.remove_alias("Old Man Eloquent")
    assert with_removed_alias is not with_alias
    assert "Old Man Eloquent" not in with_removed_alias.aliases
    assert with_removed_alias.remove_alias("NONEXISTENT") is with_removed_alias

    with_spelling = original.add_spelling("Adames")
    assert with_spelling is not original
    assert "Adames" in with_spelling.alt_spellings
    assert with_spelling.add_spelling("Adames") is with_spelling

    with_removed_spelling = with_spelling.remove_spelling("Addams")
    assert with_removed_spelling is not with_spelling
    assert "Addams" not in with_removed_spelling.alt_spellings
    assert with_removed_spelling.remove_spelling("NONEXISTENT") is with_removed_spelling

    with_comment = original.update_comment("Revised biographical comment.")
    assert with_comment is not original
    assert with_comment.comment == "Revised biographical comment."
    assert with_comment.update_comment("Revised biographical comment.") is with_comment
    assert with_comment.update_comment(None).comment is None
    assert original.update_comment(None) is original


@pytest.mark.unit
def test_name_person_serialization_round_trips(sample_name_person: NamePerson) -> None:
    """Verify NamePerson dict/JSON serialization, optional field omission, and legacy keys."""
    payload = sample_name_person.to_dict()
    assert payload["raw"] == "Col. John Quincy Adams Jr."
    assert payload["prefix"] == "Col."
    assert payload["married"] == ["Adams-Smith"]
    assert NamePerson.from_dict(payload) == sample_name_person

    with_comment = NamePerson.create(
        raw="Benjamin Franklin",
        canonical="Benjamin Franklin",
        comment="Founding father and printer.",
    )
    assert with_comment.to_dict()["comment"] == "Founding father and printer."
    assert NamePerson.from_dict(with_comment.to_dict()).comment == "Founding father and printer."

    mononym = NamePerson.create(raw="Plato", canonical="Plato", surname="Plato")
    mono_data = mononym.to_dict()
    for omitted in ("prefix", "given", "middle", "suffix", "comment"):
        assert omitted not in mono_data

    given_only = NamePerson.create(raw="Aristotle", canonical="Aristotle", given="Aristotle")
    assert "surname" not in given_only.to_dict()

    legacy_payload: dict[str, Any] = {
        "raw_name": "Mary Smith",
        "canonical_name": "Mary Smith",
        "married_names": ["Jones"],
        "alternate_spellings": ["Smyth"],
        "notes": "Legacy note text.",
    }
    restored = NamePerson.from_dict(legacy_payload)
    assert restored.married == ["Jones"]
    assert restored.alt_spellings == ["Smyth"]
    assert restored.comment == "Legacy note text."

    assert NamePerson.from_json(sample_name_person.to_json()) == sample_name_person


@pytest.mark.unit
@pytest.mark.parametrize(
    ("raw", "prefix", "given", "surname", "expected_full"),
    [
        (
            "M. René François Lévesque",
            "M.",
            "René François",
            "Lévesque",
            "M. René François Lévesque",
        ),
        (
            "Iníon Siobhán Ní Dhomhnaill",
            "Iníon",
            "Siobhán",
            "Ní Dhomhnaill",
            "Iníon Siobhán Ní Dhomhnaill",
        ),
        ("Hr. Björn Åkesson", "Hr.", "Björn", "Åkesson", "Hr. Björn Åkesson"),
        ("Vincent van Gogh", None, "Vincent", "van Gogh", "Vincent van Gogh"),
        ("Пётр Ильич Чайковский", None, "Пётр Ильич", "Чайковский", "Пётр Ильич Чайковский"),
        ("徳川 家康", None, "家康", "徳川", "家康 徳川"),
    ],
)
def test_name_person_multilingual_unicode_support(
    raw: str, prefix: str | None, given: str, surname: str, expected_full: str
) -> None:
    """Verify NamePerson preserves diacritics, particles, and non-Latin scripts."""
    person = NamePerson.create(raw=raw, prefix=prefix, given=given, surname=surname)
    assert person.full_name == expected_full
    assert NamePerson.from_dict(person.to_dict()) == person


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Blank/duplicate invariants, mutator rejections, and bad dict/JSON.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize("blank_text", ["", " ", "\t\n"])
def test_name_base_blank_raw_and_canonical_raise_error(blank_text: str) -> None:
    """Verify NameBase raises ModelFormatError if raw or canonical is empty or whitespace."""
    with pytest.raises(ModelFormatError, match="'raw' cannot be empty"):
        NamePerson(raw=blank_text, canonical="Valid Canonical")

    with pytest.raises(ModelFormatError, match="'canonical' cannot be empty"):
        NamePerson(raw="Valid Raw", canonical=blank_text)


@pytest.mark.unit
@pytest.mark.regression
def test_name_base_and_person_list_invariants(failure_note_blank_text: str) -> None:
    """Verify NameBase/NamePerson reject blank/duplicate list entries and blank comments."""
    with pytest.raises(ModelFormatError, match="aliases cannot contain empty"):
        NameBase(raw="John", canonical="John", aliases=[" "])

    with pytest.raises(ModelFormatError, match="Duplicate entries found in aliases"):
        NamePerson(raw="John", canonical="John", aliases=["Jack", "Jack"])

    with pytest.raises(ModelFormatError, match="alt_spellings cannot contain empty"):
        NameBase(raw="John", canonical="John", alt_spellings=[" "])

    with pytest.raises(ModelFormatError, match="Duplicate entries found in alt_spellings"):
        NamePerson(raw="John", canonical="John", alt_spellings=["Jhon", "Jhon"])

    with pytest.raises(ModelFormatError, match="'comment' cannot be blank"):
        NameBase(raw="John", canonical="John", comment=" ")

    with pytest.raises(ModelFormatError, match="married cannot contain empty"):
        NamePerson(raw="Mary Smith", canonical="Mary Smith", married=[" "])

    with pytest.raises(ModelFormatError, match="Duplicate entries found in married"):
        NamePerson(raw="Mary Smith", canonical="Mary Smith", married=["Jones", "Jones"])

    with pytest.raises(ModelFormatError, match="NamePerson 'raw' cannot be empty"):
        NamePerson.create(raw=" ")

    sample = NamePerson.create(raw="John Smith", canonical="John Smith")
    with pytest.raises(ModelFormatError, match="Raw name cannot be empty"):
        sample.update_raw(failure_note_blank_text)
    with pytest.raises(ModelFormatError, match="Canonical name cannot be empty"):
        sample.update_canonical(failure_note_blank_text)
    with pytest.raises(ModelFormatError, match="Alias cannot be empty"):
        sample.add_alias(failure_note_blank_text)
    with pytest.raises(ModelFormatError, match="Alternate spelling cannot be empty"):
        sample.add_spelling(failure_note_blank_text)
    with pytest.raises(ModelFormatError, match="Married name cannot be empty"):
        sample.add_married(failure_note_blank_text)

    with pytest.raises(ModelFormatError, match="payload must be a dictionary"):
        NamePerson.from_dict("not-a-dict")  # type: ignore[arg-type]
    with pytest.raises(ModelFormatError, match="Missing required field 'raw'"):
        NamePerson.from_dict({"raw": failure_note_blank_text})
    with pytest.raises(ModelFormatError, match="Failed to parse NamePerson JSON string"):
        NamePerson.from_json("{broken json")


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Frozen immutability, IntrospectableMixin, and CanonicalName alias.
# ==============================================================================


@pytest.mark.integrity
@pytest.mark.unit
def test_name_person_immutability_introspection_and_alias(sample_name_person: NamePerson) -> None:
    """Verify NamePerson is frozen, supports .help(), and exports CanonicalName."""
    with pytest.raises((FrozenInstanceError, TypeError, AttributeError)):
        sample_name_person.given = "Jane"

    assert NamePerson(raw="John", canonical="John").help(as_str=True) is not None
    assert CanonicalName is NamePerson
