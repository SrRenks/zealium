"""Package version, taken from the installed metadata when available."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("zealium")
except PackageNotFoundError:  # running from a source checkout
    __version__ = "1.0.0rc1"
