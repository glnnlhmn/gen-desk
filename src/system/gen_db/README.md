<!--Path: src/system/gen_db/README.md-->
# Package Documentation (src/system/gen_db)

## Architectural Role
Database provisioning and environment setup subsystem facade.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_system/test_gen_db/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module                   | Version         | Canonical Description                                                                 |
| :----------------------- | :-------------- | :------------------------------------------------------------------------------------ |
| `create_dev_database.py` | `1.0.1+build.1` | Provision and initialize GDA SQLite environment databases (DEV, TEST, STAGING, PROD). |

## Public Exports & Consumption Contract
Exports: `create_environment_database`, `main`, `parse_args`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: 009efee6cafd858e -->
