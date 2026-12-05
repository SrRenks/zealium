"""Apply resolved identity values to a target session.

Only fields that differ from the host are overridden, so a profile that already
matches its machine sends nothing. Every override is a decision the validator
already accepted; this module does not decide anything.
"""

from __future__ import annotations

from ..cdp.session import Session
from ..identity.facts import HostFacts
from ..types import Identity


async def apply_overrides(session: Session, identity: Identity, host: HostFacts) -> None:
    """Send the per-session overrides the identity requires."""

    if identity.timezone and identity.timezone != host.timezone:
        await session.send("Emulation.setTimezoneOverride", {"timezoneId": identity.timezone})
    if identity.locale and identity.locale.lower() != host.locale.lower():
        await session.send("Emulation.setLocaleOverride", {"locale": identity.locale})
