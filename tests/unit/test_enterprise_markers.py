"""Vendor marker detection for the enterprise scenario matrix."""

from __future__ import annotations

from benchmarks.enterprise import detect_markers, redact


def test_markers_are_detected_from_page_source() -> None:
    html = (
        '<script src="https://www.google.com/recaptcha/api.js"></script>'
        '<div class="cf-turnstile"></div>'
        '<iframe src="https://hcaptcha.com/1/api.js"></iframe>'
    )
    assert detect_markers(html) == ["cloudflare-turnstile", "hcaptcha", "recaptcha"]


def test_empty_page_has_no_markers() -> None:
    assert detect_markers("<html><body>ok</body></html>") == []


def test_redact_removes_ip_addresses() -> None:
    assert redact("ip 203.0.113.7 and 2001:db8::1") == "ip [redacted-ip] and [redacted-ip]"
