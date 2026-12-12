<!--Path: src/gen_desk/util/id/README.md-->
# Package Documentation (src/gen_desk/util/id)

## Architectural Role
Identifier mechanics package for SmartID (smart) and UUIDv4 (source) primitives.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_util/test_id/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module      | Version         | Canonical Description                                                                    |
| :---------- | :-------------- | :--------------------------------------------------------------------------------------- |
| `smart.py`  | `1.1.1+build.1` | Pure string-level SmartID mechanics: format, verify, parse, and high-water max scanning. |
| `source.py` | `1.1.1+build.1` | Pure string-level UUIDv4 (SourceID) mechanics: mint and strict canonical verify.         |

## Public Exports & Consumption Contract
Modules export public interfaces explicitly declared in `__all__`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: 02cb79ecf10dc29a -->
