<!--Path: src/gen_desk/entity/README.md-->
# Package Documentation (src/gen_desk/entity)

## Architectural Role
Domain entity collection managers, validation services, and persistence gateways.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_entity/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Subpackages
- **[facts/](facts/README.md)**: Authoritative evidentiary fact entity management subpackage.
- **[families/](families/README.md)**: Authoritative domestic family unit entity management subpackage.
- **[individuals/](individuals/README.md)**: Authoritative individual persona entity management subpackage.
- **[locations/](locations/README.md)**: Authoritative jurisdiction and location entity management subpackage.
- **[organizations/](organizations/README.md)**: Authoritative voluntary association and institutional organization entity management subpackage.
- **[sites/](sites/README.md)**: Authoritative physical site entity management subpackage.

## Module Inventory & Descriptions

| Module           | Version         | Canonical Description                                                                       |
| :--------------- | :-------------- | :------------------------------------------------------------------------------------------ |
| `_base.py`       | `1.1.1+build.1` | Shared generic base collection and secondary-index helpers for gen_desk.entity managers.    |
| `_io.py`         | `1.1.1+build.1` | Shared SQLite persistence, JSON import/export, and hydration helpers for gen_desk.entity.   |
| `_lifecycle.py`  | `1.1.1+build.1` | Shared graveyard lifecycle (tombstone / undelete) helpers for gen_desk.entity managers.     |
| `_validation.py` | `1.1.1+build.1` | Shared URN, tombstone, cycle-detection, and secondary-index validators for gen_desk.entity. |

## Public Exports & Consumption Contract
Exports: `FactError`, `FactNotFoundError`, `FactValidationError`, `Facts`, `Families`, `FamilyError`, `FamilyNotFoundError`, `FamilyValidationError`, `IndividualError`, `IndividualNotFoundError`, `IndividualValidationError`, `Individuals`, `LocationError`, `LocationHierarchyError`, `LocationNotFoundError`, `Locations`, `OrganizationError`, `OrganizationHierarchyError`, `OrganizationNotFoundError`, `OrganizationValidationError`, `Organizations`, `SiteError`, `SiteNotFoundError`, `SiteValidationError`, `Sites`, `facts`, `families`, `individuals`, `locations`, `organizations`, `sites`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: b14361a377654e71 -->
