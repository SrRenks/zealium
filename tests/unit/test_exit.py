"""Exit probe parsing and comparison."""

from __future__ import annotations

from zealium.network.exit import evaluate_exit, parse_trace


def test_parse_trace_reads_key_values() -> None:
    values = parse_trace("ip=203.0.113.9\nloc=BR\ntls=TLSv1.3\n")
    assert values["ip"] == "203.0.113.9"
    assert values["loc"] == "BR"


def test_consistent_exit_passes() -> None:
    report = evaluate_exit(
        {
            "trace": "ip=203.0.113.9\nloc=BR\nhttp=http/2\n",
            "ipinfo": {
                "ip": "203.0.113.9",
                "country": "BR",
                "timezone": "America/Sao_Paulo",
                "org": "AS64500 Example",
            },
        }
    )
    assert report["verdict"] == "ok"
    assert report["codes"] == []
    assert report["country"] == "BR"


def test_mismatched_exit_fails_closed() -> None:
    report = evaluate_exit(
        {
            "trace": "ip=203.0.113.9\nloc=BR\n",
            "ipinfo": {
                "ip": "198.51.100.4",
                "country": "US",
                "timezone": "America/New_York",
            },
        }
    )
    assert report["verdict"] == "fail"
    assert "exit_ip_mismatch" in report["codes"]
    assert "country_mismatch" in report["codes"]


def test_missing_probes_fail() -> None:
    report = evaluate_exit({})
    assert report["verdict"] == "fail"
    assert "trace_missing" in report["codes"]
    assert "ipinfo_missing" in report["codes"]
