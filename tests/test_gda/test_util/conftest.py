"""Path: tests/test_gda/test_util/conftest.py

Shared in-memory fixtures for gda.util.id, gda.util.text, and gda.util.phonetics tests.
"""

from __future__ import annotations

import pytest

__version__ = "1.0.0+build.3"

__all__ = [
    "sample_corrupt_smart_ids",
    "sample_diacritic_text",
    "sample_smart_id_batch",
]


@pytest.fixture
def sample_smart_id_batch() -> list[str]:
    """Provide a mixed-prefix batch of valid SmartIDs for sequence and max-scan tests."""
    return [
        "IND-000500",
        "LOC-000010",
        "FAM-009999",
        "LOC-000250",
        "LOC-000003",
    ]


@pytest.fixture
def sample_corrupt_smart_ids() -> list[str]:
    """Provide representative malformed SmartIDs including symbol and short-prefix corruption."""
    return [
        "%!000001",
        "WR#0001",
        "PR-1",
        "LOC-00000",
        "LOC-bad",
    ]


@pytest.fixture
def sample_diacritic_text() -> str:
    """Provide a diacritic-rich genealogical name sample for text and phonetic tests."""
    return "José Müller-Østergaard"
