<!--Path: src/gda/db/schema/README.md-->
# Package Documentation (src/gda/db/schema)

## Architectural Role
Schema management facade for GDA persistence layer.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gda/test_db/test_schema/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Subpackages
- **[migrations/](migrations/README.md)**: Migration registry and automated script discovery for GDA DB schema.

## Module Inventory & Descriptions

| Module       | Version         | Canonical Description                                             |
| :----------- | :-------------- | :---------------------------------------------------------------- |
| `manager.py` | `1.0.1+build.1` | Schema migration engine and DDL execution coordinator for GDA DB. |

## Public Exports & Consumption Contract
Exports: `MIGRATION_REGISTRY`, `Migration`, `SchemaManager`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: 1235fb2f6090f108 -->
