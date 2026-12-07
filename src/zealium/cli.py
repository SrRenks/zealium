"""Command line entry point.

Only commands that actually work are exposed. Doctor and benchmark grow in the
verification phase; advertising them early would be a placeholder.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

from ._version import __version__
from .api.zealium import Zealium
from .browser.profile_store import ProfileStore
from .diagnostics import run_doctor
from .errors import InstallError
from .installer import download_chrome_for_testing, install_archive


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    arguments = parser.parse_args(argv)
    if arguments.command == "version":
        print(f"zealium {__version__}")
        return 0
    if arguments.command == "profiles":
        return _profiles(arguments)
    if arguments.command == "browser":
        return _browser(arguments)
    if arguments.command == "doctor":
        return _doctor(arguments)
    if arguments.command == "install":
        return _install(arguments)
    parser.print_help()
    return 2


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="zealium", description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("version", help="print the engine version")
    profiles = subparsers.add_parser("profiles", help="manage profiles")
    profiles.add_argument("action", choices=["list", "health"], help="action to run")
    profiles.add_argument("name", nargs="?", help="profile name for health")
    profiles.add_argument("--json", action="store_true", help="print health as JSON")
    profiles.add_argument("--profiles-dir", default=None, help="profiles root")
    browser = subparsers.add_parser("browser", help="inspect an external browser binary")
    browser.add_argument("action", choices=["check"], help="action to run")
    browser.add_argument("--executable", required=True, help="browser binary to inspect")
    doctor = subparsers.add_parser("doctor", help="measure a profile against its identity")
    doctor.add_argument("--profile", required=True, help="profile name to open")
    doctor.add_argument("--headless", action="store_true", help="run the browser headless")
    doctor.add_argument("--json", action="store_true", help="print the report as JSON")
    doctor.add_argument("--executable", default=None, help="browser binary to use")
    doctor.add_argument("--profiles-dir", default="~/.zealium", help="profiles root")
    install = subparsers.add_parser("install", help="install a browser build")
    install.add_argument("--dest", default="~/.zealium/browsers", help="installation directory")
    install.add_argument("--channel", default="stable", help="Chrome for Testing channel")
    install.add_argument("--archive", default=None, help="install from a local zip instead")
    install.add_argument("--sha256", default=None, help="expected archive digest")
    return parser


def _profiles_root(arguments: argparse.Namespace) -> Path:
    value = getattr(arguments, "profiles_dir", None) or os.environ.get("ZEALIUM_HOME", "~/.zealium")
    return Path(value).expanduser()


def _profiles(arguments: argparse.Namespace) -> int:
    if arguments.action == "health":
        return _profile_health(arguments)
    return _list_profiles(_profiles_root(arguments))


def _profile_health(arguments: argparse.Namespace) -> int:
    if not getattr(arguments, "name", None):
        print("profiles health needs a profile name", file=sys.stderr)
        return 2
    store = ProfileStore(_profiles_root(arguments))
    profile = store.get(arguments.name)
    from .diagnostics.profile import profile_health

    report = profile_health(profile)
    if arguments.json:
        print(json.dumps(report, indent=2))
        return 0
    print(f"{report['profile']}: {report['verdict']}")
    for code in report["codes"]:
        print(f"  {code}")
    return 0


def _list_profiles(root: Path | str = "~/.zealium") -> int:
    store = ProfileStore(Path(root).expanduser())
    if not store.root.is_dir():
        print(f"no profiles under {store.root}")
        return 0
    names = sorted(path.name for path in store.root.iterdir() if path.is_dir())
    if not names:
        print(f"no profiles under {store.root}")
        return 0
    for name in names:
        print(name)
    return 0


def _browser(arguments: argparse.Namespace) -> int:
    from .browser.compat import verify_executable

    report = verify_executable(arguments.executable)
    print(json.dumps(report, indent=2))
    return 0 if report["supported"] else 1


def _doctor(arguments: argparse.Namespace) -> int:
    return asyncio.run(_run_doctor(arguments))


async def _run_doctor(arguments: argparse.Namespace) -> int:
    async with Zealium(
        profiles_dir=arguments.profiles_dir,
        executable=arguments.executable,
    ) as engine:
        browser = await engine.open(engine.profile(arguments.profile), headless=arguments.headless)
        try:
            report = await run_doctor(browser)
        finally:
            await browser.close()
    if arguments.json:
        print(json.dumps(report.to_dict(), indent=2))
    else:
        for check in report.checks:
            status = "pass" if check.passed else "fail"
            print(f"{status}  {check.name}: {check.detail}")
        print(f"score {report.score} ({report.passed}/{len(report.checks)})")
    return 0 if not report.failed else 1


def _install(arguments: argparse.Namespace) -> int:
    destination = Path(arguments.dest).expanduser()
    try:
        if arguments.archive:
            binary = install_archive(
                Path(arguments.archive).expanduser(),
                destination,
                expected_sha256=arguments.sha256,
            )
        else:
            binary = download_chrome_for_testing(destination, channel=arguments.channel)
    except InstallError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(binary)
    return 0
