<!--Path: src/gen_desk/model/entity/README.md-->
# Package Documentation (src/gen_desk/model/entity)

## Architectural Role
Authoritative domain entity dataclass definitions extending BaseEntity.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_model/test_entity/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module                | Version         | Canonical Description                                                                          |
| :-------------------- | :-------------- | :--------------------------------------------------------------------------------------------- |
| `fact.py`             | `1.1.1+build.1` | Genealogical fact and life event entity model representing historical assertions.              |
| `fact_participant.py` | `1.1.1+build.1` | Associative participant value object for genealogical Fact assertions.                         |
| `family.py`           | `1.1.1+build.1` | Genealogical family entity model representing nuclear and domestic relations.                  |
| `individual.py`       | `1.1.1+build.1` | Genealogical individual entity model extending BaseEntity[IndividualID].                       |
| `location.py`         | `1.1.1+build.1` | Jurisdictional boundary and administrative entity model.                                       |
| `organization.py`     | `1.1.1+build.1` | Voluntary association, fraternal society, religious body, and civic organization entity model. |
| `site.py`             | `1.1.1+build.1` | Physical venue and archival site entity model implementations.                                 |

## Public Exports & Consumption Contract
Exports: `Fact`, `FactParticipant`, `Family`, `Individual`, `Location`, `Organization`, `OrganizationEntityModel`, `Site`, `SiteEntityModel`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: 78474327e4a1a121 -->
