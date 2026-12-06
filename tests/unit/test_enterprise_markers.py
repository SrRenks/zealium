"""Vendor marker detection and redaction for the enterprise matrix."""

from __future__ import annotations

from benchmarks.enterprise import detect_markers, redact


def test_markers_come_from_element_attributes() -> None:
    html = (
        '<script src="https://www.google.com/recaptcha/api.js"></script>'
        '<div class="cf-turnstile"></div>'
        '<iframe src="https://hcaptcha.com/1/api.js"></iframe>'
    )
    assert detect_markers(html) == ["cloudflare-turnstile", "hcaptcha", "recaptcha"]


def test_prose_does_not_create_a_marker() -> None:
    assert detect_markers("<p>We use Cloudflare Turnstile and reCAPTCHA.</p>") == []


def test_hcaptcha_compat_query_does_not_claim_recaptcha() -> None:
    html = '<iframe src="https://hcaptcha.com/captcha.html?recaptchacompat=true"></iframe>'
    assert detect_markers(html) == ["hcaptcha"]


def test_redact_removes_ips_but_keeps_times() -> None:
    text = "ip 203.0.113.7 and 2001:db8::1 at 10:50:03"
    assert redact(text) == "ip [redacted-ip] and [redacted-ip] at 10:50:03"
