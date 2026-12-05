"""CLI smoke tests."""

from __future__ import annotations

from pathlib import Path

from zealium.cli import main


def test_version(capsys) -> None:
    assert main(["version"]) == 0
    output = capsys.readouterr().out.strip()
    assert output.startswith("zealium ")


def test_profiles_list_handles_missing_root(capsys, tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("ZEALIUM_HOME", str(tmp_path / "absent"))
    assert main(["profiles", "list"]) == 0
    assert "no profiles" in capsys.readouterr().out


def test_profiles_list_prints_names(capsys, tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "alpha").mkdir()
    (tmp_path / "beta").mkdir()
    monkeypatch.setenv("ZEALIUM_HOME", str(tmp_path))
    assert main(["profiles", "list"]) == 0
    assert capsys.readouterr().out.split() == ["alpha", "beta"]
