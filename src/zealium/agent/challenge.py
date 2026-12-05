"""Challenge detection: names the vendor, decides nothing.

Detection reads the document for vendor signatures that a bot wall leaves
behind: script hosts, iframe hosts, cookie names and page markers. The task
runner decides what to do with the answer through the policy.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

SIGNATURE_SCRIPT = r"""
(() => {
  const html = document.documentElement ? document.documentElement.outerHTML : '';
  let cookies = '';
  try { cookies = document.cookie || ''; } catch (error) { cookies = ''; }
  const signatures = [
    ['cloudflare', 'challenges.cloudflare.com'],
    ['cloudflare', 'cf-chl'],
    ['cloudflare', '__cf_bm'],
    ['datadome', 'datadome'],
    ['kasada', 'ips.js'],
    ['kasada', 'kpsdk'],
    ['perimeterx', '_px'],
    ['imperva', 'reese84'],
    ['hcaptcha', 'hcaptcha.com'],
    ['recaptcha', 'recaptcha/api.js']
  ];
  const hit = signatures.find(([, marker]) => html.includes(marker) || cookies.includes(marker));
  return hit ? hit[0] : null;
})()
"""


@dataclass(frozen=True, slots=True)
class Challenge:
    vendor: str
    url: str


async def detect(page: Any) -> Challenge | None:
    """Return the vendor whose challenge is on the page, if any."""

    vendor = await page.evaluate(SIGNATURE_SCRIPT)
    if not vendor:
        return None
    url = await page.url()
    return Challenge(vendor=str(vendor), url=url)
