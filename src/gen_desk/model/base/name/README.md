<!--Path: src/gen_desk/model/base/name/README.md-->
# Package Documentation (src/gen_desk/model/base/name)

## Architectural Role
Onomastic domain composites for personal names and historical entity appellations.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_model/test_base/test_name/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module        | Version         | Canonical Description                                                                          |
| :------------ | :-------------- | :--------------------------------------------------------------------------------------------- |
| `_helpers.py` | `1.1.1+build.1` | Shared validation, assembly, and copy-on-write lifecycle helpers for gen_desk.model.base.name. |
| `person.py`   | `1.1.1+build.1` | Personal onomastic composite models (NameBase and NamePerson).                                 |
| `thing.py`    | `1.1.1+build.1` | Historical variant and non-person entity appellation models (HistoricVariant, NameThing).      |

## Public Exports & Consumption Contract
Exports: `CanonicalName`, `HistoricNameType`, `HistoricVariant`, `HistoricalName`, `NameBase`, `NameLifecycleMixin`, `NamePerson`, `NameThing`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: 524f4cccf229f738 -->
