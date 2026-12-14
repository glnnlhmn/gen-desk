<!--Path: src/gen_desk/manager/README.md-->
# Package Documentation (src/gen_desk/manager)

## Architectural Role
Domain governance, reference resolution, and controlled vocabulary management.

## Quality Gate & Verification Status
- **Quality Gate:** >= 95.0% Statement & Branch Coverage
- **Verification Suite:** `tests/test_gen_desk/test_manager/`
- **Operational Invariant:** In-memory verification, hermetic test isolation, zero warnings.

## Subpackages
- **[referencer/](referencer/README.md)**: Canonical URN minting, URI resolution, and colloquial geographic mapping.
- **[vocab/](vocab/README.md)**: Controlled vocabulary token governance, taxonomy indexing, and drift detection.

## Public Exports & Consumption Contract
Modules export public interfaces explicitly declared in `__all__`.

---
<!-- Generated dynamically by `gd-readme` -->
<!-- gd-readme-hash: e12db8551dd7f65b -->
