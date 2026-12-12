"""Path: tests/test_gen_desk/test_model/test_source/test_cemetery/test_cemetery_registry_errors.py

Atomized boundary and validation failure tests for cemetery registry models.

Operational Role:
    Exercises empty interment/plot guards, duplicate plot_locator rejection,
    bool-as-int year rejection, invalid enum/date payloads, wrong category/type
    guards, and malformed dict/JSON deserialization across RegistryInterment,
    CemeteryPlotEntry, and CemeteryRegistryRecord.
"""

from __future__ import annotations

from typing import Any

import pytest
from tests.test_gen_desk.conftest import INVALID_BOOL_VALUES
from tests.test_gen_desk.test_model.conftest import SAMPLE_SOURCE_UUID_1

from gen_desk.core.enums.sources import SourceRecordCategory, SourceRecordType
from gen_desk.core.errors import ModelFormatError
from gen_desk.model.atom.id import RepositoryID, SiteID, SourceID
from gen_desk.model.atom.urn import SourceURN
from gen_desk.model.base.audit import AuditStamp
from gen_desk.model.source.cemetery import (
    CemeteryPlotEntry,
    CemeteryRegistryRecord,
    RegistryInterment,
)

__version__ = "1.0.1+build.1"


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Empty collection and duplicate plot_locator boundary guards.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
def test_cemetery_plot_and_registry_empty_and_duplicate_boundaries(
    golden_audit: AuditStamp,
    canonical_source_urn: SourceURN,
) -> None:
    """Verify empty interments, empty plots, and duplicate plot_locator guards."""
    with pytest.raises(ModelFormatError, match="requires at least one RegistryInterment"):
        CemeteryPlotEntry(plot_locator="Row 1", interments=())

    with pytest.raises(ModelFormatError, match="requires at least one CemeteryPlotEntry"):
        CemeteryRegistryRecord(
            source_id=SourceID(SAMPLE_SOURCE_UUID_1),
            source_urn=canonical_source_urn,
            description="Empty plots boundary",
            repository_id=RepositoryID("REP-000001"),
            audit=golden_audit,
            cemetery_site_id=SiteID("SID-000002"),
            cemetery_name_raw="Old North Cemetery",
            plots=(),
        )

    with pytest.raises(ModelFormatError, match="Duplicate CemeteryPlotEntry plot_locator"):
        CemeteryRegistryRecord.create(
            source_id=SAMPLE_SOURCE_UUID_1,
            source_urn=canonical_source_urn,
            description="Duplicate plots",
            repository_id="REP-000001",
            cemetery_site_id="SID-000002",
            cemetery_name_raw="Old North Cemetery",
            plots=[
                {"plot_locator": "Lot 1", "interments": [{"inscribed_name": "Person A"}]},
                {"plot_locator": "Lot 1", "interments": [{"inscribed_name": "Person B"}]},
            ],
        )


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Parametrized validation errors across RegistryInterment, PlotEntry, Registry.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize("bad_bool", INVALID_BOOL_VALUES, ids=["true", "false"])
def test_registry_interment_rejects_bool_as_year(bad_bool: bool) -> None:
    """Verify RegistryInterment.create rejects boolean values passed to birth_year."""
    with pytest.raises(ModelFormatError, match="Invalid HistoricalYear"):
        RegistryInterment.create(inscribed_name="Hannah Kimball", birth_year=bad_bool)


@pytest.mark.unit
@pytest.mark.regression
def test_registry_interment_and_plot_entry_validation_and_serde_errors() -> None:
    """Verify RegistryInterment and CemeteryPlotEntry reject invalid inputs and JSON."""
    with pytest.raises(ModelFormatError, match="inscribed_name"):
        RegistryInterment.create(inscribed_name="   ")

    with pytest.raises(ModelFormatError, match="must be a dictionary"):
        RegistryInterment.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="requires 'inscribed_name'"):
        RegistryInterment.from_dict({})

    with pytest.raises(ModelFormatError, match="Failed to parse RegistryInterment JSON"):
        RegistryInterment.from_json("{bad-json")

    with pytest.raises(ModelFormatError, match="plot_locator"):
        CemeteryPlotEntry.create(
            plot_locator="   ",
            interments=[{"inscribed_name": "Hannah Kimball"}],
        )

    with pytest.raises(ModelFormatError, match="Invalid MarkerCondition value"):
        CemeteryPlotEntry.create(
            plot_locator="Row 1",
            interments=[{"inscribed_name": "Hannah Kimball"}],
            condition="DESTROYED",
        )

    with pytest.raises(ModelFormatError, match="must be a dictionary"):
        CemeteryPlotEntry.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="requires 'plot_locator' and 'interments'"):
        CemeteryPlotEntry.from_dict({"plot_locator": "Row 1"})

    with pytest.raises(ModelFormatError, match="'interments' must be a list or tuple"):
        CemeteryPlotEntry.from_dict({"plot_locator": "Row 1", "interments": "bad"})

    with pytest.raises(ModelFormatError, match="Failed to parse CemeteryPlotEntry JSON"):
        CemeteryPlotEntry.from_json("{bad-json")


@pytest.mark.unit
@pytest.mark.regression
@pytest.mark.parametrize(
    ("overrides", "match_pattern"),
    [
        ({"record_type": SourceRecordType.BIRTH_CERTIFICATE}, "requires record_type in"),
        ({"cemetery_name_raw": "   "}, "cemetery_name_raw"),
        ({"survey_date": 1925}, "Invalid 'survey_date' payload"),
    ],
    ids=["invalid-record-type", "blank-cemetery-name", "int-survey-date"],
)
def test_cemetery_registry_create_validation_errors(
    canonical_source_urn: SourceURN,
    overrides: dict[str, Any],
    match_pattern: str,
) -> None:
    """Verify CemeteryRegistryRecord.create rejects invalid record_type, name, and survey_date."""
    base_args: dict[str, Any] = {
        "source_id": SAMPLE_SOURCE_UUID_1,
        "source_urn": canonical_source_urn,
        "description": "Validation check",
        "repository_id": "REP-000001",
        "cemetery_site_id": "SID-000002",
        "cemetery_name_raw": "Old North Cemetery",
        "plots": [{"plot_locator": "Row 1", "interments": [{"inscribed_name": "Hannah"}]}],
    }
    base_args.update(overrides)
    with pytest.raises(ModelFormatError, match=match_pattern):
        CemeteryRegistryRecord.create(**base_args)


@pytest.mark.unit
@pytest.mark.regression
def test_cemetery_registry_direct_category_and_from_dict_errors(
    golden_audit: AuditStamp,
    canonical_source_urn: SourceURN,
) -> None:
    """Verify CemeteryRegistryRecord rejects wrong category and malformed dict payloads."""
    minimal = CemeteryRegistryRecord.create(
        source_id=SAMPLE_SOURCE_UUID_1,
        source_urn=canonical_source_urn,
        description="Baseline valid payload",
        repository_id="REP-000001",
        cemetery_site_id="SID-000002",
        cemetery_name_raw="Old North Cemetery",
        plots=[{"plot_locator": "Row 1", "interments": [{"inscribed_name": "Hannah"}]}],
        audit=golden_audit,
    )
    base_dict = minimal.to_dict()

    with pytest.raises(ModelFormatError, match="requires record_category CEMETERY"):
        CemeteryRegistryRecord(
            source_id=SourceID(SAMPLE_SOURCE_UUID_1),
            source_urn=canonical_source_urn,
            record_category=SourceRecordCategory.VITAL,
            description="Wrong category",
            repository_id=RepositoryID("REP-000001"),
            audit=golden_audit,
            cemetery_site_id=SiteID("SID-000002"),
            cemetery_name_raw="Old North Cemetery",
            plots=minimal.plots,
        )

    with pytest.raises(ModelFormatError, match="must be a dictionary"):
        CemeteryRegistryRecord.from_dict("bad")  # type: ignore[arg-type]

    with pytest.raises(ModelFormatError, match="requires source_id"):
        CemeteryRegistryRecord.from_dict({"source_id": SAMPLE_SOURCE_UUID_1})

    with pytest.raises(ModelFormatError, match="requires record_category CEMETERY"):
        CemeteryRegistryRecord.from_dict({**base_dict, "record_category": "LEGAL"})

    with pytest.raises(ModelFormatError, match="'plots' must be a list or tuple"):
        CemeteryRegistryRecord.from_dict({**base_dict, "plots": "not-a-list"})

    with pytest.raises(ModelFormatError, match="audit must be an AuditStamp or dictionary"):
        CemeteryRegistryRecord.from_dict({**base_dict, "audit": 999})
