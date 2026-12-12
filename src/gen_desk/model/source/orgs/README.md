<!--Path: src/gda/model/source/orgs/README.md-->
# Package Documentation (src/gda/model/source/orgs)

## Architectural Role
Organizational affiliation and enumerated membership roster source records.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gda/test_model/test_source/test_orgs/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Module Inventory & Descriptions

| Module          | Version         | Canonical Description                                                               |
| :-------------- | :-------------- | :---------------------------------------------------------------------------------- |
| `membership.py` | `1.0.1+build.1` | Evidentiary record models for individual organization memberships and affiliations. |
| `roster.py`     | `1.0.1+build.1` | Tabulated organization roster, lodge directory, and society roll domain models.     |

## Public Exports & Consumption Contract
Exports: `OrganizationMembershipRecord`, `OrganizationRosterEntry`, `OrganizationRosterRecord`.

---
Generated dynamically by `gen_desk_tools.readme_gen` (`gd-readme`).
<!-- gdrm-hash: f5343c831f7bac10 -->
