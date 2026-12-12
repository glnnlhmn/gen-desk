<!--Path: src/gen_desk/repository/README.md-->
# Package Documentation (src/gen_desk/repository)

## Architectural Role
Unified persistence, query, and in-memory collection layer for GDA.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_repository/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Subpackages
- **[cemetery/](cemetery/README.md)**: SQLite repositories and in-memory collections for Cemetery archival source records.
- **[education/](education/README.md)**: SQLite repository and in-memory collection for Education archival source records.
- **[entity/](entity/README.md)**: SQLite repositories for the 6 core GDA entities (Location, Site, Organization,
- **[enumerated/](enumerated/README.md)**: SQLite repositories and in-memory collections for Enumerated archival source records.
- **[immigration/](immigration/README.md)**: SQLite repositories and in-memory collections for Immigration archival source records.
- **[land/](land/README.md)**: SQLite repositories and in-memory collections for Land archival source records.
- **[manuscripts/](manuscripts/README.md)**: SQLite repositories and in-memory collections for Manuscripts archival sources.
- **[military/](military/README.md)**: SQLite repositories and in-memory collections for Military archival source records.
- **[orgs/](orgs/README.md)**: SQLite repositories and in-memory collections for Organization archival sources.
- **[other/](other/README.md)**: SQLite repository and in-memory collection for Other Miscellaneous archival sources.
- **[probate/](probate/README.md)**: SQLite repositories and in-memory collections for Probate archival source records.
- **[publications/](publications/README.md)**: SQLite repositories and in-memory collections for Publications archival source records.
- **[vital/](vital/README.md)**: SQLite repositories and in-memory collections for Vital archival source records.
- **[xref/](xref/README.md)**: SQLite repositories and in-memory collections for Cross-Reference (gen_desk.model.xref)

## Module Inventory & Descriptions

| Module              | Version         | Canonical Description                                                                 |
| :------------------ | :-------------- | :------------------------------------------------------------------------------------ |
| `_collection_io.py` | `1.1.1+build.1` | Shared JSON export/import and tombstone lifecycle helpers for repository collections. |
| `base.py`           | `1.1.1+build.1` | Generic SQLite CRUD repository base class for GDA domain persistence.                 |
| `collection.py`     | `1.1.1+build.1` | In-memory archival source collection base class with editing, dirty-tracking,         |
| `errors.py`         | `1.1.1+build.1` | Domain repository exception hierarchy for the GDA persistence layer.                  |
| `query.py`          | `1.1.1+build.1` | Parameterized SQLite query builder and SQL identifier validation utilities.           |

## Public Exports & Consumption Contract
Exports: `AcademicCredentialCollection`, `AcademicCredentialRepository`, `BaptismCollection`, `BaptismRepository`, `BaseSQLiteRepository`, `BaseSourceCollection`, `BaseXRefCollection`, `BirthCollection`, `BirthRepository`, `BountyLandWarrantCollection`, `BountyLandWarrantRepository`, `CemeteryMarkerCollection`, `CemeteryMarkerRepository`, `CemeteryRegistryCollection`, `CemeteryRegistryRepository`, `DeathCollection`, `DeathRepository`, `DirectoryRollCollection`, `DirectoryRollRepository`, `DivorceCollection`, `DivorceRepository`, `DuplicateRecordError`, `EstateInventoryCollection`, `EstateInventoryRepository`, `FactParticipantXRefCollection`, `FactParticipantXRefRepository`, `FactRepository`, `FamilyBibleCollection`, `FamilyBibleRepository`, `FamilyRepository`, `FilterOp`, `ImmigrationManifestCollection`, `ImmigrationManifestRepository`, `IndividualFamilyXRefCollection`, `IndividualFamilyXRefRepository`, `IndividualOrganizationXRefCollection`, `IndividualOrganizationXRefRepository`, `IndividualRepository`, `IndividualSourceXRefCollection`, `IndividualSourceXRefRepository`, `IndividualSurnameXRefCollection`, `IndividualSurnameXRefRepository`, `LandDeedCollection`, `LandDeedRepository`, `LandGrantCollection`, `LandGrantRepository`, `LocationRepository`, `LocationXRefCollection`, `LocationXRefRepository`, `MarriageCollection`, `MarriageRepository`, `MediaXRefCollection`, `MediaXRefRepository`, `MilitaryAwardCollection`, `MilitaryAwardRepository`, `MilitaryCasualtyCollection`, `MilitaryCasualtyRepository`, `MilitaryDraftCollection`, `MilitaryDraftRepository`, `MilitaryPensionCollection`, `MilitaryPensionRepository`, `MilitaryServiceCollection`, `MilitaryServiceRepository`, `NarrativeManuscriptCollection`, `NarrativeManuscriptRepository`, `NaturalizationCollection`, `NaturalizationRepository`, `NewspaperClipCollection`, `NewspaperClipRepository`, `OrganizationMembershipCollection`, `OrganizationMembershipRepository`, `OrganizationRepository`, `OrganizationRosterCollection`, `OrganizationRosterRepository`, `OtherMiscellaneousCollection`, `OtherMiscellaneousRepository`, `PeriodicalArticleCollection`, `PeriodicalArticleRepository`, `PopulationScheduleCollection`, `PopulationScheduleRepository`, `ProbateCollection`, `ProbateRepository`, `PublicationCollection`, `PublicationRepository`, `QueryBuilder`, `QueryValidationError`, `RecordNotFoundError`, `RepositoryError`, `SiteRepository`, `SiteXRefCollection`, `SiteXRefRepository`, `SortOrder`, `SupplementalScheduleCollection`, `SupplementalScheduleRepository`, `SurnameXRefCollection`, `SurnameXRefRepository`, `TaxAssessmentCollection`, `TaxAssessmentRepository`, `build_insert_sql`, `build_upsert_sql`, `validate_sql_identifier`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: c5b51ea1a4c64f73 -->
