<!--Path: src/gen_desk/model/source/military/awards/README.md-->
# Package Documentation (src/gen_desk/model/source/military/awards)

## Architectural Role
Military awards, valor decorations, unit citations, and campaign medals.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_model/test_source/test_military/test_awards/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module    | Version         | Canonical Description                                                       |
| :-------- | :-------------- | :-------------------------------------------------------------------------- |
| `base.py` | `1.1.1+build.1` | Military awards, decorations, citations, and campaign medal entity records. |

## Public Exports & Consumption Contract
Exports: `AwardScope`, `MilitaryAwardRecord`, `MilitaryAwardTier`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: 9af47528c48236be -->
