<!--Path: src/gda/model/base/name/README.md-->
# Package Documentation (src/gda/model/base/name)

## Architectural Role
Architectural subsystem package.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_name/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions
| Module | Version | Canonical Description |
| :--- | :--- | :--- |
| `_helpers.py` | `1.0.0+build.1` | Shared validation, assembly, and copy-on-write lifecycle helpers for gda.model.base.name. |
| `person.py` | `1.0.0+build.3` | Personal onomastic composite models (NameBase and NamePerson). |
| `thing.py` | `1.0.0+build.2` | Historical variant and non-person entity appellation models (HistoricVariant, NameThing). |

## Public Exports & Consumption Contract
Exports: `CanonicalName`, `HistoricNameType`, `HistoricVariant`, `HistoricalName`, `NameBase`, `NameLifecycleMixin`, `NamePerson`, `NameThing`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gdrm`).
<!-- gdrm-hash: 189b7d0fa81895c2 -->
