"""Vendor marker detection and IP redaction for detector surveys."""

from __future__ import annotations

import ipaddress
import re

MARKERS: dict[str, tuple[str, ...]] = {
    "cloudflare-turnstile": (r"challenges\.cloudflare\.com", r"cf-turnstile"),
    "recaptcha": (r"google\.com/recaptcha", r"gstatic\.com/recaptcha", r"g-recaptcha"),
    "hcaptcha": (r"hcaptcha\.com", r"h-captcha"),
    "datadome": (r"captcha-delivery\.com",),
    "kasada": (r"kpsdk",),
    "perimeterx-human": (r"px-captcha", r"perimeterx"),
    "arkose": (r"arkoselabs\.com", r"funcaptcha"),
    "fingerprintjs": (r"fingerprintjs", r"fpjs"),
    "browserleaks": (r"browserleaks",),
}
CHALLENGE_MARKERS = {
    "cloudflare-turnstile",
    "recaptcha",
    "hcaptcha",
    "datadome",
    "kasada",
    "perimeterx-human",
    "arkose",
}

_ATTRIBUTES = re.compile(r'(?:src|href|class|id)="([^"]*)"', re.IGNORECASE)
_IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
_IPV6 = re.compile(r"\b(?:[0-9a-fA-F]{0,4}:){2,7}[0-9a-fA-F]{0,4}\b")


def detect_markers(html: str) -> list[str]:
    """Return vendor markers found in element attributes, not prose."""

    haystack = " ".join(_ATTRIBUTES.findall(html)).lower()
    return sorted(
        name
        for name, patterns in MARKERS.items()
        if any(re.search(pattern, haystack) for pattern in patterns)
    )


def _redact_match(match: re.Match[str]) -> str:
    token = match.group(0)
    try:
        ipaddress.ip_address(token)
    except ValueError:
        return token
    return "[redacted-ip]"


def redact(text: str) -> str:
    """Replace IP addresses and leave times and other colon text alone."""

    return _IPV6.sub(_redact_match, _IPV4.sub(_redact_match, text))
