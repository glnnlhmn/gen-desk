<!--Path: src/gda/util/id/README.md-->
# SmartID & Source UUIDv4 Mechanics (src/gda/util/id)

## Architectural Role
Pure string-level identifier primitives for 6+ digit SmartID formatting, parsing, verification, and high-water sequence scanning (smart) alongside lowercase RFC 4122 UUIDv4 minting and verification (source).

## Quality Gate & Verification Status
- **Quality Gate:** 100.00% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gda/test_util/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module      | Version         | Canonical Description                                                                    |
| :---------- | :-------------- | :--------------------------------------------------------------------------------------- |
| `smart.py`  | `1.0.0+build.4` | Pure string-level SmartID mechanics: format, verify, parse, and high-water max scanning. |
| `source.py` | `1.0.0+build.2` | Pure string-level UUIDv4 (SourceID) mechanics: mint and strict canonical verify.         |

## Public Exports & Consumption Contract
Modules export public interfaces explicitly declared in `__all__`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gdrm`).
<!-- gdrm-hash: aa7cd15f5c453024 -->
