"""Command line entry point.

Only commands that actually work are exposed. Doctor and benchmark grow in the
verification phase; advertising them early would be a placeholder.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from ._version import __version__
from .browser.profile_store import ProfileStore


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    arguments = parser.parse_args(argv)
    if arguments.command == "version":
        print(f"zealium {__version__}")
        return 0
    if arguments.command == "profiles":
        return _list_profiles()
    parser.print_help()
    return 2


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="zealium", description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("version", help="print the engine version")
    profiles = subparsers.add_parser("profiles", help="manage profiles")
    profiles.add_argument("action", choices=["list"], help="action to run")
    return parser


def _list_profiles() -> int:
    root = Path(os.environ.get("ZEALIUM_HOME", "~/.zealium")).expanduser()
    store = ProfileStore(root)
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
