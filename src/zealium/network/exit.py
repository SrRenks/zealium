"""Direct-exit probes that run inside the browser.

The probe fetches Cloudflare's trace and ipinfo from the page, so it uses the
same network path as the session. It is for direct egress only; proxy exits
need the proxy under test and are a separate, asset-gated exercise.
"""

from __future__ import annotations

from typing import Any

TRACE_URL = "https://www.cloudflare.com/cdn-cgi/trace"
IPINFO_URL = "https://ipinfo.io/json"

PROBE_SCRIPT = """
(async () => {
  const out = {};
  try {
    const response = await fetch(%r, {cache: 'no-store'});
    out.trace = await response.text();
  } catch (error) {
    out.trace_error = String(error);
  }
  try {
    const response = await fetch(%r, {cache: 'no-store'});
    out.ipinfo = await response.json();
  } catch (error) {
    out.ipinfo_error = String(error);
  }
  return out;
})()
""" % (TRACE_URL, IPINFO_URL)


def parse_trace(text: str) -> dict[str, str]:
    """Parse Cloudflare's key=value trace body."""

    values: dict[str, str] = {}
    for line in text.splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip()
    return values


def evaluate_exit(payload: dict[str, Any]) -> dict[str, Any]:
    """Compare the trace and ipinfo answers without trusting either alone."""

    trace = parse_trace(str(payload.get("trace") or ""))
    ipinfo = payload.get("ipinfo") if isinstance(payload.get("ipinfo"), dict) else {}
    codes: list[str] = []
    if not trace:
        codes.append("trace_missing")
    if not ipinfo:
        codes.append("ipinfo_missing")
    trace_ip = trace.get("ip")
    info_ip = str(ipinfo.get("ip") or "")
    if trace_ip and info_ip and trace_ip != info_ip:
        codes.append("exit_ip_mismatch")
    if trace_ip and not info_ip:
        codes.append("ipinfo_ip_missing")
    trace_country = trace.get("loc")
    info_country = str(ipinfo.get("country") or "")
    if trace_country and info_country and trace_country != info_country:
        codes.append("country_mismatch")
    if not info_country:
        codes.append("country_missing")
    if not str(ipinfo.get("timezone") or ""):
        codes.append("timezone_missing")
    return {
        "verdict": "ok" if not codes else "fail",
        "codes": codes,
        "ip": trace_ip or info_ip or None,
        "country": trace_country or info_country or None,
        "timezone": ipinfo.get("timezone"),
        "org": ipinfo.get("org"),
        "trace": trace,
        "ipinfo": ipinfo,
    }


async def probe_exit(page: Any) -> dict[str, Any]:
    """Fetch both probes in the page and evaluate the egress."""

    payload = await page.evaluate(PROBE_SCRIPT)
    if not isinstance(payload, dict):
        return {
            "verdict": "fail",
            "codes": ["probe_failed"],
            "ip": None,
            "country": None,
            "timezone": None,
            "org": None,
            "trace": {},
            "ipinfo": {},
        }
    return evaluate_exit(payload)
