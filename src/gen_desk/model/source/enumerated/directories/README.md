<!--Path: src/gen_desk/model/source/enumerated/directories/README.md-->
# Package Documentation (src/gen_desk/model/source/enumerated/directories)

## Architectural Role
City, business, farmers', and civic/voter directory enumeration records.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_model/test_source/test_enumerated/test_directories/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module    | Version         | Canonical Description                                                   |
| :-------- | :-------------- | :---------------------------------------------------------------------- |
| `base.py` | `1.1.1+build.1` | City, business, farmers', and civic/voter directory enumeration models. |

## Public Exports & Consumption Contract
Exports: `DirectoryEntry`, `DirectoryRollRecord`, `ResidentialStatus`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: 10ffc8d94711c1af -->
