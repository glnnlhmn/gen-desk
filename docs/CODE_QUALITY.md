<!-- Path: docs/CODE_QUALITY.md -->
# Gen-Desk Code Quality & Telemetry Standards (`v1.1.1`)

Authoritative quality gates, static analysis rules, test governance, and verified telemetry baseline for **Gen-Desk** (`gen-desk`, package `gen_desk`).

---

## 1. Automated Quality Gates

Every pull request targeting `main` must pass all five automated verification gates before merge:

| Gate | Tool / Configuration | Hard Threshold |
| :--- | :--- | :--- |
| **Test Coverage** | `pytest --cov=gen_desk --cov-branch --cov-fail-under=95` | **>= 95.00%** workspace statement & branch coverage (100.00% target) |
| **Static Type Safety** | `mypy src tests` (`pydantic.mypy` plugin, Python 3.13) | **0 errors** (`check_untyped_defs = true`, `warn_return_any = true`) |
| **Linting & Formatting** | `ruff check src tests` & `ruff format --check src tests` | **0 errors** (100-column width, LF line endings, rules `E, W, F, I, UP, B`) |
| **Cyclomatic Complexity** | `radon cc` / `ruff` McCabe gate (`max-complexity = 10`) | **<= 10** per function/method (Grade A/B; **0 Grade C+ symbols**) |
| **Maintainability Index** | `radon mi` | **Grade A** (`MI >= 20.0`) across 100% of source modules |
| **Architectural Hygiene** | `gd-metrics --project gen-desk --scope gen_desk` | **0 boundary violations**, **0 smoke inflation**, PEP 440 `__version__` parity |

---

## 2. Verified `v1.1.1` Telemetry Baseline (`gen_desk`)

Captured via `gd-metrics --project gen-desk --scope gen_desk --no-sheets` (`2026-12-12T20:11:42Z`) across all 9 `src/gen_desk/` subpackages (`Tiers 0–5+`):

| Batch ID | Tier & Scope | Files | LOC | LLOC | SLOC | (C+Doc)/SLOC | Avg CC | CC C+ | MI < A | Stmt / Branch Cov | Mypy / Ruff |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `GenDesk-Core` | Tier 0 (`gen_desk`) | 31 | 4,428 | 2,134 | 2,854 | 26.6% | 2.25 | 0 | 0 | 100.0% / 100.0% | 0 / 0 |
| `GenDesk-Util-IO` | Tier 1 (`gen_desk`) | 12 | 1,391 | 637 | 848 | 29.4% | 4.12 | 0 | 0 | 100.0% / 100.0% | 0 / 0 |
| `GenDesk-Model` | Tiers 2–3 (`gen_desk`) | 134 | 27,101 | 12,613 | 20,770 | 9.4% | 3.03 | 0 | 0 | 100.0% / 100.0% | 0 / 0 |
| `GenDesk-DB` | Tier 4 (`gen_desk`) | 29 | 5,575 | 1,747 | 4,302 | 7.2% | 2.50 | 0 | 0 | 100.0% / 100.0% | 0 / 0 |
| `GenDesk-Entity` | Tier 5+ (`gen_desk`) | 35 | 7,245 | 3,139 | 5,385 | 10.5% | 3.12 | 0 | 0 | 100.0% / 100.0% | 0 / 0 |
| `GenDesk-Repository` | Tier 5+ (`gen_desk`) | 48 | 7,030 | 3,339 | 4,876 | 8.2% | 1.69 | 0 | 0 | 100.0% / 100.0% | 0 / 0 |
| `GenDesk-Engine-Manager` | Tier 5+ (`gen_desk`) | 10 | 620 | 392 | 383 | 13.8% | 2.56 | 0 | 0 | 100.0% / 100.0% | 0 / 0 |
| **TOTAL / WORKSPACE** | **All `gen_desk` Batches** | **299** | **53,390** | **24,001** | **39,418** | **10.9%** | **2.72** | **0** | **0** | **100.0% / 100.0%** | **0 / 0** |

### Baseline Audit Highlights

* **Zero Complexity or Maintainability Hotspots:** Every symbol across all 299 files in `src/gen_desk/` has cyclomatic complexity $\le 10$ (average `2.72`) and Maintainability Index Grade A (`0` hotspots).
* **Zero Architectural Boundary Violations:** All cross-module imports strictly respect the Tier 0 $\rightarrow$ Tier 5+ dependency hierarchy (`0` upward or circular imports).
* **100.00% Statement & Branch Coverage:** Every executable branch across all 7 telemetry batches is covered by unit, regression, integration, property-based (Hypothesis), and contract tests (`0` missing lines, `0` smoke-inflation flags).
* **Consolidated Test Module Naming:** The 37 `MISSING_TEST_FILE` hygiene flags in `GenDesk-Core` (4) and `GenDesk-Model` (33) correspond to modules tested via multi-module test suites (such as `test_constants.py`, `test_population_schedules.py`, and `test_supplemental_schedules.py`) that achieve 100.0% branch coverage without 1:1 file naming.

---

## 3. Module & Test Hygiene Conventions

1. **Module Headers & Exports:** Every module under `src/` and `tests/` starts with `# Path: <relative/path>.py`, declares `from __future__ import annotations`, defines a PEP 440 `__version__` (`1.1.1+build.1`), and declares an explicit, sorted `__all__`.
2. **Pytest Taxonomy Markers:** Every test function must declare at least one registered marker in `pyproject.toml`:
   * `@pytest.mark.unit` — Isolated in-memory tests with zero disk I/O.
   * `@pytest.mark.regression` — Boundary, edge-case, and defect-guard tests.
   * `@pytest.mark.integration` — Multi-component, SQLite, or filesystem tests.
   * `@pytest.mark.integrity` — Whole-package schema, enum parity, and contract tests.
   * `@pytest.mark.smoke` — Fast pre-commit sanity checks (`< 5s`, capped at 1 per test file to prevent smoke inflation).
3. **Local Temp Isolation:** Pytest temporary directories (`--basetemp=C:/gen_desk_local/gtemp/pytest_tmp`) and `gd-metrics` reports (`C:/gen_desk_local/reports/gen-desk/`) reside outside Google Drive to prevent file-locking contention.

---

## 4. Standard Verification Commands

```bash
# Run full test suite with statement & branch coverage
pytest --cov=gen_desk --cov-branch --cov-report=term-missing

# Run static type checking and linting
mypy src tests
ruff check src tests
ruff format --check src tests

# Run full telemetry scorecard (local JSON snapshot)
gd-metrics --project gen-desk --scope gen_desk --no-sheets
```