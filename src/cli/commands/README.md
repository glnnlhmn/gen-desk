<!--Path: src/cli/commands/README.md-->
# Package Documentation (src/cli/commands)

## Architectural Role
Operational CLI command suite for Genealogy Digital Archive pipelines.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_cli/test_commands/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module              | Version         | Canonical Description                                                                      |
| :------------------ | :-------------- | :----------------------------------------------------------------------------------------- |
| `load_locations.py` | `1.0.1+build.1` | Operational CLI command for bulk loading and validating location intake archives.          |
| `load_setup.py`     | `1.0.1+build.1` | Operational CLI command for bulk loading baseline setup data into an environment database. |

## Public Exports & Consumption Contract
Exports: `SetupLoader`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: 42607f64d04f6fe8 -->
