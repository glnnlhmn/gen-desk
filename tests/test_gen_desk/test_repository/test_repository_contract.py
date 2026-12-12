"""Path: tests/test_gen_desk/test_repository/test_repository_contract.py

Package facade and layer boundary contract tests for gda.repository.

Operational Role:
    1:1 verification suite for src/gen_desk/repository/__init__.py. Validates that
    __all__ is alphabetically sorted, every exported repository, collection,
    query helper, and exception resolves cleanly, and gda.repository enforces
    strict architectural layer boundaries.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

import gen_desk.repository as repo_pkg

__version__ = "1.1.1+build.1"

FORBIDDEN_IMPORT_PREFIXES = (
    "cli",
    "system",
    "gen_desk.engine",
    "gen_desk.manager",
)


# ==============================================================================
# GROUP 1: Smoke & Primary Entrypoints
# Note: Public __all__ manifest sorting and symbol resolution smoke checks.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.smoke
@pytest.mark.integrity
def test_repository_package_dunder_all_sorted_and_resolvable() -> None:
    """Verify gda.repository.__all__ is sorted and every exported symbol resolves."""
    assert repo_pkg.__all__ == sorted(repo_pkg.__all__)
    assert len(repo_pkg.__all__) == len(set(repo_pkg.__all__))
    for symbol_name in repo_pkg.__all__:
        assert hasattr(repo_pkg, symbol_name), f"Missing exported symbol: {symbol_name}"


# ==============================================================================
# GROUP 2: Core Logic & Happy Paths
# Note: Core base class and query symbol identity checks.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
def test_repository_core_exports_identity() -> None:
    """Verify top-level gda.repository re-exports match their canonical submodules."""
    from gen_desk.repository.base import BaseSQLiteRepository
    from gen_desk.repository.collection import BaseSourceCollection
    from gen_desk.repository.xref._base import BaseXRefCollection

    assert repo_pkg.BaseSQLiteRepository is BaseSQLiteRepository
    assert repo_pkg.BaseSourceCollection is BaseSourceCollection
    assert repo_pkg.BaseXRefCollection is BaseXRefCollection


# ==============================================================================
# GROUP 3: Edge Cases & Boundary Conditions
# Note: Placeholder group for boundary parity across repository contract tests.
# ==============================================================================


# ==============================================================================
# GROUP 4: Error Handling & Validation Failures
# Note: Placeholder group for negative contract checks.
# ==============================================================================


# ==============================================================================
# GROUP 5: Filesystem, CLI & Integration
# Note: Placeholder group for integration contract checks.
# ==============================================================================


# ==============================================================================
# GROUP 6: Integrity & Invariants
# Note: AST import boundary enforcement across all src/gen_desk/repository modules.
# ==============================================================================


@pytest.mark.unit
@pytest.mark.integrity
def test_repository_layer_import_boundaries(workspace_root: Path) -> None:
    """Verify no module in src/gen_desk/repository imports higher-tier or UI packages."""
    repo_root = workspace_root / "src" / "gen_desk" / "repository"
    violations: list[str] = []

    for py_file in sorted(repo_root.rglob("*.py")):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                modules = [node.module]
            else:
                continue
            for mod in modules:
                if mod.startswith(FORBIDDEN_IMPORT_PREFIXES):
                    rel = py_file.relative_to(workspace_root).as_posix()
                    violations.append(f"{rel}:{node.lineno} imports {mod}")

    assert violations == []
