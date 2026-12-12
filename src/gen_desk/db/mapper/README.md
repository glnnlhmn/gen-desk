<!--Path: src/gen_desk/db/mapper/README.md-->
# Package Documentation (src/gen_desk/db/mapper)

## Architectural Role
Public facade and registry for GDA bidirectional SQLite row mappers.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_db/test_mapper/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module                                | Version         | Canonical Description                                                                  |
| :------------------------------------ | :-------------- | :------------------------------------------------------------------------------------- |
| `base.py`                             | `1.1.1+build.1` | Base contract and shared serialization helpers for GDA SQLite row mappers.             |
| `education_manuscripts_orgs_other.py` | `1.1.1+build.1` | Bidirectional SQLite row mappers for Education, Manuscripts, Orgs, and Other           |
| `enumerated_publications.py`          | `1.1.1+build.1` | Bidirectional SQLite row mappers for Enumerated and Publications source records.       |
| `facts.py`                            | `1.1.1+build.1` | Bidirectional SQLite row mapper for Fact domain entities.                              |
| `immigration_military.py`             | `1.1.1+build.1` | Bidirectional and polymorphic SQLite row mappers for Immigration and Military sources. |
| `organizations.py`                    | `1.1.1+build.1` | Bidirectional SQLite row mapper for Organization domain entities.                      |
| `personas.py`                         | `1.1.1+build.1` | Bidirectional SQLite row mappers for Individual and Family entities.                   |
| `places.py`                           | `1.1.1+build.1` | Bidirectional SQLite row mappers for Location and Site place entities.                 |
| `probate_land.py`                     | `1.1.1+build.1` | Bidirectional SQLite row mappers for Probate and Land archival source records.         |
| `vital_cemetery.py`                   | `1.1.1+build.1` | Bidirectional SQLite row mappers for Vital and Cemetery archival source records.       |
| `xref.py`                             | `1.1.1+build.1` | Bidirectional SQLite row mappers for Cross-Reference (gen_desk.model.xref) models.     |

## Public Exports & Consumption Contract
Exports: `AcademicCredentialRecordMapper`, `BaptismRecordMapper`, `BaseRowMapper`, `BirthRecordMapper`, `BountyLandWarrantRecordMapper`, `CemeteryMarkerRecordMapper`, `CemeteryRegistryRecordMapper`, `DeathRecordMapper`, `DirectoryRollRecordMapper`, `DivorceRecordMapper`, `EstateInventoryRecordMapper`, `FactParticipantXRefMapper`, `FactRowMapper`, `FamilyBibleRecordMapper`, `FamilyRowMapper`, `ImmigrationManifestRecordMapper`, `IndividualFamilyXRefMapper`, `IndividualOrganizationXRefMapper`, `IndividualRowMapper`, `IndividualSourceXRefMapper`, `IndividualSurnameXRefMapper`, `LandDeedRecordMapper`, `LandGrantRecordMapper`, `LocationRowMapper`, `LocationXRefMapper`, `MarriageRecordMapper`, `MediaXRefMapper`, `MilitaryAwardRecordMapper`, `MilitaryCasualtyRecordMapper`, `MilitaryDraftRecordMapper`, `MilitaryPensionRecordMapper`, `MilitaryServiceRecordMapper`, `NarrativeManuscriptRecordMapper`, `NaturalizationRecordMapper`, `NewspaperClipRecordMapper`, `OrganizationMembershipRecordMapper`, `OrganizationRosterRecordMapper`, `OrganizationRowMapper`, `OtherMiscellaneousRecordMapper`, `PeriodicalArticleRecordMapper`, `PopulationScheduleMapper`, `ProbateRecordMapper`, `PublicationMapper`, `SiteRowMapper`, `SiteXRefMapper`, `SupplementalScheduleMapper`, `SurnameXRefMapper`, `TaxAssessmentRecordMapper`, `_extract_id_str`, `_extract_year_from_text`, `get_mapper`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: 70ad0d6830023ef8 -->
