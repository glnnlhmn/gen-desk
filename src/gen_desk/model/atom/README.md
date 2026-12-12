<!--Path: src/gen_desk/model/atom/README.md-->
# Package Documentation (src/gen_desk/model/atom)

## Architectural Role
Atomic identification, temporal, metric, and spatial primitives package.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_model/test_atom/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module      | Version         | Canonical Description                                                              |
| :---------- | :-------------- | :--------------------------------------------------------------------------------- |
| `date.py`   | `1.1.1+build.1` | Atomic temporal value primitives for calendar dates and UTC timestamps.            |
| `gender.py` | `1.1.1+build.1` | Biological sex and gender at birth atomic value object representation.             |
| `geo.py`    | `1.1.1+build.1` | Geographic coordinate scalar primitives using Pydantic dataclasses.                |
| `id.py`     | `1.1.1+build.1` | Canonical domain entity identifier primitives using Pydantic dataclasses.          |
| `scalar.py` | `1.1.1+build.1` | Domain scalar metrics and code primitives using Pydantic dataclasses.              |
| `urn.py`    | `1.1.1+build.1` | Archival Uniform Resource Name (URN) atomic primitives using Pydantic dataclasses. |
| `year.py`   | `1.1.1+build.1` | Core atomic calendar year primitives and lifecycle year subclasses.                |

## Public Exports & Consumption Contract
Exports: `AhnentafelNumber`, `ArchivalURN`, `AtomID`, `BirthYear`, `CemeteryPlotUrn`, `CensusUrn`, `ConfidenceScore`, `DateString`, `DeathYear`, `DraftRecordID`, `FactID`, `FamilyID`, `GenderAtom`, `HistoricalYear`, `IndividualID`, `IsoTimestamp`, `Latitude`, `LocationID`, `Longitude`, `MediaID`, `MilitaryDraftUrn`, `NewsCategoryCode`, `NoteID`, `OrganizationID`, `PubCode`, `QuayScore`, `RepositoryID`, `ServiceRecordID`, `SiteID`, `SourceID`, `SourceURN`, `TranscriptID`, `UUIDv4Str`, `VitalCertificateUrn`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: 8edca245cb27f040 -->
