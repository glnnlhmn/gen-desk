<!--Path: src/gda/entity/README.md-->
# Domain Entity Collection Managers & Relational Authorities (src/gda/entity)

## Architectural Role
Top-level package facade uniting the shared BaseEntityCollection foundation (_base, _lifecycle, _validation) with atomic evolve() updates and the six in-memory domain entity collection managers (Facts, Families, Individuals, Locations, Organizations, Sites).

## Quality Gate & Verification Status
- **Quality Gate:** 100.00% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gda/test_entity/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Subpackages
- **[facts/](facts/README.md)**: Authoritative evidentiary fact entity management subpackage.
- **[families/](families/README.md)**: Authoritative domestic family unit entity management subpackage.
- **[individuals/](individuals/README.md)**: Authoritative individual persona entity management subpackage.
- **[locations/](locations/README.md)**: Authoritative jurisdiction and location entity management subpackage.
- **[organizations/](organizations/README.md)**: Authoritative voluntary association and institutional organization entity management subpackage.
- **[sites/](sites/README.md)**: Authoritative physical site entity management subpackage.

## Module Inventory & Descriptions

| Module           | Version         | Canonical Description                                                                  |
| :--------------- | :-------------- | :------------------------------------------------------------------------------------- |
| `_base.py`       | `1.0.0+build.4` | Shared generic base collection and secondary-index helpers for gda.entity managers.    |
| `_io.py`         | `1.0.0+build.2` | Shared SQLite persistence, JSON import/export, and hydration helpers for gda.entity.   |
| `_lifecycle.py`  | `1.0.0+build.1` | Shared graveyard lifecycle (tombstone / undelete) helpers for gda.entity managers.     |
| `_validation.py` | `1.0.0+build.1` | Shared URN, tombstone, cycle-detection, and secondary-index validators for gda.entity. |

## Public Exports & Consumption Contract
Exports: `FactError`, `FactNotFoundError`, `FactValidationError`, `Facts`, `Families`, `FamilyError`, `FamilyNotFoundError`, `FamilyValidationError`, `IndividualError`, `IndividualNotFoundError`, `IndividualValidationError`, `Individuals`, `LocationError`, `LocationHierarchyError`, `LocationNotFoundError`, `Locations`, `OrganizationError`, `OrganizationHierarchyError`, `OrganizationNotFoundError`, `OrganizationValidationError`, `Organizations`, `SiteError`, `SiteNotFoundError`, `SiteValidationError`, `Sites`, `facts`, `families`, `individuals`, `locations`, `organizations`, `sites`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gdrm`).
<!-- gdrm-hash: 1f2919351d0d54eb -->
