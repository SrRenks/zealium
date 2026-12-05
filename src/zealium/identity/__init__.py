"""Identity resolution: host facts, exit geo and constraint checks.

The engine treats a declared identity as a set of constraints. It resolves the
unset fields from what the machine and the exit IP actually say, then refuses
any combination that contradicts those facts. A contradiction is an error, not
something to paper over with a patch.
"""

from .constraints import validate, violations
from .derive import resolve
from .facts import GeoFacts, HostFacts

__all__ = ["GeoFacts", "HostFacts", "resolve", "validate", "violations"]
