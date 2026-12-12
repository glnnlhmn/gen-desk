"""Path: src/gen_desk/engine/__init__.py

Kinship graph analysis, plausibility engines, and relationship resolvers.
"""

from __future__ import annotations

from gen_desk.engine.fact_resolver import FactParticipantResolver
from gen_desk.engine.media_resolver import MediaXRefResolver
from gen_desk.engine.resolver import IndividualFamilyResolver

__version__ = "1.0.1+build.1"

__all__ = [
    "FactParticipantResolver",
    "IndividualFamilyResolver",
    "MediaXRefResolver",
]
