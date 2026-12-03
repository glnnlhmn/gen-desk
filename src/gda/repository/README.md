<!--Path: src/gda/repository/README.md-->
# Package Documentation (src/gda/repository)

## Architectural Role
Architectural subsystem package.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_repository/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Subpackages
- **`cemetery/`**: SQLite repositories and in-memory collections for Cemetery archival source records.
- **`education/`**: SQLite repository and in-memory collection for Education archival source records.
- **`entity/`**: SQLite repositories for the 6 core GDA entities (Location, Site, Organization,
- **`enumerated/`**: SQLite repositories and in-memory collections for Enumerated archival source records.
- **`immigration/`**: SQLite repositories and in-memory collections for Immigration archival source records.
- **`land/`**: SQLite repositories and in-memory collections for Land archival source records.
- **`manuscripts/`**: SQLite repositories and in-memory collections for Manuscripts archival sources.
- **`military/`**: SQLite repositories and in-memory collections for Military archival source records.
- **`orgs/`**: SQLite repositories and in-memory collections for Organization archival sources.
- **`other/`**: SQLite repository and in-memory collection for Other Miscellaneous archival sources.
- **`probate/`**: SQLite repositories and in-memory collections for Probate archival source records.
- **`publications/`**: SQLite repositories and in-memory collections for Publications archival source records.
- **`vital/`**: SQLite repositories and in-memory collections for Vital archival source records.
- **`xref/`**: SQLite repositories and in-memory collections for Cross-Reference (gda.model.xref)

## Module Inventory & Descriptions
| Module | Version | Canonical Description |
| :--- | :--- | :--- |
| `_collection_io.py` | `1.0.0+build.1` | Shared JSON export/import and tombstone lifecycle helpers for repository collections. |
| `base.py` | `1.0.0+build.7` | Generic SQLite CRUD repository base class for GDA domain persistence. |
| `collection.py` | `1.0.0+build.6` | In-memory archival source collection base class with editing, dirty-tracking, |
| `errors.py` | `1.0.0+build.3` | Domain repository exception hierarchy for the GDA persistence layer. |
| `query.py` | `1.0.0+build.3` | Parameterized SQLite query builder and SQL identifier validation utilities. |

## Public Exports & Consumption Contract
Exports: `AcademicCredentialCollection`, `AcademicCredentialRepository`, `BaptismCollection`, `BaptismRepository`, `BaseSQLiteRepository`, `BaseSourceCollection`, `BaseXRefCollection`, `BirthCollection`, `BirthRepository`, `BountyLandWarrantCollection`, `BountyLandWarrantRepository`, `CemeteryMarkerCollection`, `CemeteryMarkerRepository`, `CemeteryRegistryCollection`, `CemeteryRegistryRepository`, `DeathCollection`, `DeathRepository`, `DirectoryRollCollection`, `DirectoryRollRepository`, `DivorceCollection`, `DivorceRepository`, `DuplicateRecordError`, `EstateInventoryCollection`, `EstateInventoryRepository`, `FactParticipantXRefCollection`, `FactParticipantXRefRepository`, `FactRepository`, `FamilyBibleCollection`, `FamilyBibleRepository`, `FamilyRepository`, `FilterOp`, `ImmigrationManifestCollection`, `ImmigrationManifestRepository`, `IndividualFamilyXRefCollection`, `IndividualFamilyXRefRepository`, `IndividualOrganizationXRefCollection`, `IndividualOrganizationXRefRepository`, `IndividualRepository`, `IndividualSourceXRefCollection`, `IndividualSourceXRefRepository`, `IndividualSurnameXRefCollection`, `IndividualSurnameXRefRepository`, `LandDeedCollection`, `LandDeedRepository`, `LandGrantCollection`, `LandGrantRepository`, `LocationRepository`, `LocationXRefCollection`, `LocationXRefRepository`, `MarriageCollection`, `MarriageRepository`, `MediaXRefCollection`, `MediaXRefRepository`, `MilitaryAwardCollection`, `MilitaryAwardRepository`, `MilitaryCasualtyCollection`, `MilitaryCasualtyRepository`, `MilitaryDraftCollection`, `MilitaryDraftRepository`, `MilitaryPensionCollection`, `MilitaryPensionRepository`, `MilitaryServiceCollection`, `MilitaryServiceRepository`, `NarrativeManuscriptCollection`, `NarrativeManuscriptRepository`, `NaturalizationCollection`, `NaturalizationRepository`, `NewspaperClipCollection`, `NewspaperClipRepository`, `OrganizationMembershipCollection`, `OrganizationMembershipRepository`, `OrganizationRepository`, `OrganizationRosterCollection`, `OrganizationRosterRepository`, `OtherMiscellaneousCollection`, `OtherMiscellaneousRepository`, `PeriodicalArticleCollection`, `PeriodicalArticleRepository`, `PopulationScheduleCollection`, `PopulationScheduleRepository`, `ProbateCollection`, `ProbateRepository`, `PublicationCollection`, `PublicationRepository`, `QueryBuilder`, `QueryValidationError`, `RecordNotFoundError`, `RepositoryError`, `SiteRepository`, `SiteXRefCollection`, `SiteXRefRepository`, `SortOrder`, `SupplementalScheduleCollection`, `SupplementalScheduleRepository`, `SurnameXRefCollection`, `SurnameXRefRepository`, `TaxAssessmentCollection`, `TaxAssessmentRepository`, `build_insert_sql`, `build_upsert_sql`, `validate_sql_identifier`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gdrm`).
<!-- gdrm-hash: 1ee1e27d4efa5b03 -->
