"""Path: src/gda/model/entity/_compat/__init__.py

Temporary backward-compatibility mutator mixins for gda.model.entity models.

Operational Role:
    Isolates legacy scalar update_* wrapper methods as thin delegates to
    BaseEntity.evolve(**changes) so concrete entity modules shrink immediately
    while keeping downstream gda.entity collections and tests green through
    Batch 5. Scheduled for complete removal in B5-SUNSET-1.

Classes:
    FactLegacyMutatorsMixin: Legacy scalar mutators for Fact.
    FamilyLegacyMutatorsMixin: Legacy union mutators for Family.
    IndividualLegacyMutatorsMixin: Legacy scalar/vital mutators for Individual.
    LocationLegacyMutatorsMixin: Legacy scalar mutators for Location.
    OrganizationLegacyMutatorsMixin: Legacy scalar mutators for Organization.
    SiteLegacyMutatorsMixin: Legacy scalar mutators for Site.
"""

from __future__ import annotations

from gda.model.entity._compat.fact import FactLegacyMutatorsMixin
from gda.model.entity._compat.family import FamilyLegacyMutatorsMixin
from gda.model.entity._compat.individual import IndividualLegacyMutatorsMixin
from gda.model.entity._compat.location import LocationLegacyMutatorsMixin
from gda.model.entity._compat.organization import OrganizationLegacyMutatorsMixin
from gda.model.entity._compat.site import SiteLegacyMutatorsMixin

__version__ = "1.0.0+build.1"

__all__ = [
    "FactLegacyMutatorsMixin",
    "FamilyLegacyMutatorsMixin",
    "IndividualLegacyMutatorsMixin",
    "LocationLegacyMutatorsMixin",
    "OrganizationLegacyMutatorsMixin",
    "SiteLegacyMutatorsMixin",
]
