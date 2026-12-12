<!--Path: src/gen_desk/model/base/README.md-->
# Package Documentation (src/gen_desk/model/base)

## Architectural Role
Foundational composite value objects, entity envelopes, and lifecycle mixins.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_model/test_base/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Subpackages
- **[name/](name/README.md)**: Onomastic domain composites for personal names and historical entity appellations.
- **[source/](source/README.md)**: Foundational documentary source citations, metadata headers, and base record models.

## Module Inventory & Descriptions

| Module           | Version         | Canonical Description                                                                |
| :--------------- | :-------------- | :----------------------------------------------------------------------------------- |
| `_coerce.py`     | `1.1.1+build.1` | Shared internal coercion and JSON parsing helpers for gen_desk.model.base.           |
| `address.py`     | `1.1.1+build.1` | Structured postal address representation using Pydantic dataclasses.                 |
| `age.py`         | `1.1.1+build.1` | Age record representation using Pydantic dataclasses.                                |
| `association.py` | `1.1.1+build.1` | Associated participant representation using Pydantic dataclasses.                    |
| `audit.py`       | `1.1.1+build.1` | Immutable temporal audit stamping for archive records and entities.                  |
| `date.py`        | `1.1.1+build.1` | Composite historical event dates and temporal bounding ranges.                       |
| `entity.py`      | `1.1.1+build.1` | Foundational base entity schemas and lifecycle mixin for domain entities and assets. |
| `envelope.py`    | `1.1.1+build.1` | Administrative collection envelope using Pydantic dataclasses.                       |
| `family.py`      | `1.1.1+build.1` | Relational value objects representing domestic unions and pedigree linkages.         |
| `geo.py`         | `1.1.1+build.1` | Composite geospatial coordinate base structures.                                     |
| `media.py`       | `1.1.1+build.1` | Digital media asset metadata representation using Pydantic dataclasses.              |
| `note.py`        | `1.1.1+build.1` | Embedded research note value object for entities and archival records.               |
| `tombstone.py`   | `1.1.1+build.1` | Generic soft-deletion and record-supersession tombstone lifecycle primitives.        |
| `transcript.py`  | `1.1.1+build.1` | Archival text transcription and abstract composite value object.                     |

## Public Exports & Consumption Contract
Exports: `Address`, `Age`, `AssociatedIndividual`, `AuditStamp`, `BaseEntity`, `BaseEntityGUID`, `CanonicalName`, `ChildLink`, `Coordinates`, `DocumentSide`, `EntityLifecycleMixin`, `EventDate`, `FamilyUnion`, `HistoricVariant`, `HistoricalName`, `Legibility`, `Media`, `NameBase`, `NameLifecycleMixin`, `NamePerson`, `NameThing`, `Note`, `RecordMetadata`, `RegistryEnvelope`, `SourceRecord`, `SourceReference`, `TextQuality`, `TimePeriod`, `Tombstone`, `Transcript`, `is_tombstoned`, `stamp_tombstone`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: d5f27218ac1f1659 -->
