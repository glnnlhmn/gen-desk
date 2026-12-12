"""Path: tests/test_gen_desk/test_model/test_source/test_enumerated/taxes/test_taxes.py

Atomized behavioral test suite for TaxAssessmentRecord and SeptennialCensusRecord.

Operational Role:
    Verifies real estate, personal property, poll, occupation, and Pennsylvania
    septennial tax assessment records, guarded evolve() coercion, Hypothesis
    round-trip properties, runtime frozen immutability, and dict/JSON
    serialization.
"""

from __future__ import annotations

from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st
from tests.test_gen_desk.test_model.conftest import assert_model_frozen_attr

from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import IndividualID, RepositoryID, SourceID
from gen_desk.model.atom.urn import SourceURN
from gen_desk.model.atom.year import HistoricalYear
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.source.enumerated.taxes import (
    AssessedProperty,
    SeptennialCensusRecord,
    TaxAssessmentRecord,
    TaxpayerClassification,
)

__version__ = "1.0.1+build.1"

_ST_TRIMMED_TEXT = st.text(
    alphabet=st.characters(blacklist_categories=("Cc", "Cs")),
    min_size=1,
    max_size=40,
).filter(lambda s: s == s.strip() and len(s) > 0)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: End-to-end TaxAssessmentRecord, AssessedProperty, and Septennial round-trip.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
def test_tax_assessment_and_septennial_valid_and_roundtrip(
    valid_source_id: SourceID,
    valid_tax_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify TaxAssessmentRecord, AssessedProperty, SeptennialCensusRecord, and JSON round-trips."""
    prop = AssessedProperty(
        acres_seated=120.5,
        acres_unseated=30.0,
        horses=3,
        cattle_or_cows=4,
        mills_distilleries_taverns="1 Gristmill",
        total_valuation_raw="$1,450",
        county_tax_amount_raw="$4.35",
        state_tax_amount_raw="$1.45",
    )
    assert "AssessedProperty(" in repr(prop)
    assert AssessedProperty.from_json(prop.to_json()) == prop

    tax_rec = TaxAssessmentRecord(
        source_id=valid_source_id,
        source_urn=valid_tax_urn,
        record_category=SourceRecordCategory.TAX,
        record_type=SourceRecordType.REAL_ESTATE_TAX,
        description="1807 Hopewell Township Tax Assessment",
        repository_id=valid_repo_id,
        audit=valid_audit,
        enumeration_year=HistoricalYear(1807),
        jurisdiction_raw="Hopewell Township, Cumberland County, PA",
        roll_locator_raw="  Page 14, Line 8  ",
        schedule_name="Seated Land",
        line_number=8,
        taxpayer_id=IndividualID("IND-000001"),
        taxpayer_name_raw="  Glenn Lehman  ",
        classification=TaxpayerClassification.FREEHOLDER,
        stated_occupation="Miller",
        assessed_property=prop,
    )
    assert tax_rec.roll_locator_raw == "Page 14, Line 8"
    assert tax_rec.taxpayer_name_raw == "Glenn Lehman"
    assert tax_rec.assessed_property is prop
    assert TaxAssessmentRecord.from_json(tax_rec.to_json()) == tax_rec

    sept_clean = SeptennialCensusRecord(
        source_id=valid_source_id,
        source_urn=valid_tax_urn,
        description="1807 Pennsylvania Septennial Census Return",
        repository_id=valid_repo_id,
        audit=valid_audit,
        enumeration_year=HistoricalYear(1807),
        jurisdiction_raw="Hopewell Township, Cumberland County, PA",
        roll_locator_raw="Page 14",
        taxpayer_name_raw="Glenn Lehman",
        stated_occupation="Miller",
    )
    assert sept_clean.record_category == SourceRecordCategory.CENSUS_EQUIVALENT
    assert sept_clean.record_type == SourceRecordType.SEPTENNIAL_CENSUS
    assert SeptennialCensusRecord.from_json(sept_clean.to_json()) == sept_clean


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Guarded evolve() coercion, pre-typed property pass-through, and Hypothesis.
# ==============================================================================


@pytest.mark.unit
def test_tax_assessment_evolve_and_direct_deserialization(
    valid_source_id: SourceID,
    valid_tax_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify guarded evolve() ID/enum/property coercion and direct AssessedProperty pass-through."""
    tax_rec = TaxAssessmentRecord(
        source_id=valid_source_id,
        source_urn=valid_tax_urn,
        record_category=SourceRecordCategory.TAX,
        description="1807 Hopewell Township Tax Assessment",
        repository_id=valid_repo_id,
        audit=valid_audit,
        enumeration_year=HistoricalYear(1807),
        jurisdiction_raw="Hopewell Township, Cumberland County, PA",
        roll_locator_raw="Page 14",
        taxpayer_name_raw="Glenn Lehman",
    )

    evolved = tax_rec.evolve(
        taxpayer_id="IND-000002",
        classification="SINGLE_FREEMAN",
        assessed_property={"acres_seated": 50.0, "horses": 2},
        tax_note="Adjusted on appeal",
    )
    assert evolved is not tax_rec
    assert evolved.taxpayer_id == IndividualID("IND-000002")
    assert evolved.classification is TaxpayerClassification.SINGLE_FREEMAN
    assert evolved.assessed_property == AssessedProperty(acres_seated=50.0, horses=2)
    assert evolved.tax_note == "Adjusted on appeal"

    prop = AssessedProperty(acres_seated=75.0)
    direct_payload: dict[str, Any] = {
        **tax_rec.to_dict(),
        "assessed_property": prop,
    }
    restored_direct = TaxAssessmentRecord.from_dict(direct_payload)
    assert restored_direct.assessed_property == prop


@pytest.mark.unit
@given(
    locator=_ST_TRIMMED_TEXT,
    taxpayer_name=_ST_TRIMMED_TEXT,
)
def test_tax_assessment_hypothesis_roundtrip_and_whitespace_idempotence(
    locator: str,
    taxpayer_name: str,
) -> None:
    """Verify Hypothesis-generated locator and taxpayer strings normalize and round-trip via JSON."""
    now = "2026-01-01T00:00:00Z"
    rec = TaxAssessmentRecord.from_dict(
        {
            "source_id": "11111111-1111-4111-8111-111111111111",
            "source_urn": "URN:SRC:1807:PA_CUMBERLAND:TAX_HOPEWELL_P14",
            "record_category": "TAX",
            "description": "Property-based tax roll check",
            "repository_id": "REP-000001",
            "audit": {"created_at": now, "updated_at": now},
            "enumeration_year": 1807,
            "jurisdiction_raw": "Hopewell Township, PA",
            "roll_locator_raw": f"  {locator}  ",
            "taxpayer_name_raw": f"  {taxpayer_name}  ",
        }
    )
    assert rec.roll_locator_raw == locator
    assert rec.taxpayer_name_raw == taxpayer_name
    assert TaxAssessmentRecord.from_json(rec.to_json()) == rec


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Parametrized category, record_type, year floor, blank text, and serde errors.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_assessed_property_deserialization_errors() -> None:
    """Verify AssessedProperty rejects non-dicts and malformed JSON strings."""
    with pytest.raises(ModelFormatError, match="AssessedProperty payload must be a dictionary"):
        AssessedProperty.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="Failed to parse AssessedProperty JSON"):
        AssessedProperty.from_json("{bad")


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("overrides", "match_pattern"),
    [
        ({"record_category": SourceRecordCategory.MILITARY}, "requires record_category in"),
        ({"record_type": SourceRecordType.POPULATION_SCHEDULE}, "requires record_type in"),
        ({"enumeration_year": HistoricalYear(1599)}, "enumeration_year must be 1600 or later"),
        ({"roll_locator_raw": "   "}, "'roll_locator_raw' cannot be empty"),
        ({"taxpayer_name_raw": "   "}, "'taxpayer_name_raw' cannot be empty"),
    ],
    ids=[
        "invalid-category",
        "invalid-record-type",
        "year-before-1600",
        "blank-roll-locator",
        "blank-taxpayer-name",
    ],
)
def test_tax_assessment_validation_errors(
    valid_source_id: SourceID,
    valid_tax_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
    overrides: dict[str, Any],
    match_pattern: str,
) -> None:
    """Verify TaxAssessmentRecord enforces category, record_type, year floor, and strings."""
    base_kwargs: dict[str, Any] = {
        "source_id": valid_source_id,
        "source_urn": valid_tax_urn,
        "record_category": SourceRecordCategory.TAX,
        "description": "Validation check",
        "repository_id": valid_repo_id,
        "audit": valid_audit,
        "enumeration_year": HistoricalYear(1807),
        "jurisdiction_raw": "Hopewell Twp, PA",
        "roll_locator_raw": "P. 14",
        "taxpayer_name_raw": "Glenn Lehman",
    }
    base_kwargs.update(overrides)
    with pytest.raises(ModelFormatError, match=match_pattern):
        TaxAssessmentRecord(**base_kwargs)


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: Runtime frozen immutability checks on AssessedProperty and TaxAssessmentRecord.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
def test_tax_assessment_runtime_immutability(
    valid_source_id: SourceID,
    valid_tax_urn: SourceURN,
    valid_repo_id: RepositoryID,
    valid_audit: AuditStamp,
) -> None:
    """Verify AssessedProperty and TaxAssessmentRecord reject runtime attribute mutation."""
    prop = AssessedProperty(acres_seated=50.0)
    assert_model_frozen_attr(prop, "acres_seated", 99.0)

    rec = TaxAssessmentRecord(
        source_id=valid_source_id,
        source_urn=valid_tax_urn,
        record_category=SourceRecordCategory.TAX,
        description="Immutability check",
        repository_id=valid_repo_id,
        audit=valid_audit,
        enumeration_year=HistoricalYear(1807),
        jurisdiction_raw="Hopewell Twp, PA",
        roll_locator_raw="P. 14",
        taxpayer_name_raw="Glenn Lehman",
    )
    assert_model_frozen_attr(rec, "taxpayer_name_raw", "Mutated Name")
    assert_model_frozen_attr(rec, "source_id", valid_source_id)
