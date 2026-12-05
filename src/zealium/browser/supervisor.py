"""Process supervision: stop the whole browser tree, never leave orphans.

Chrome spawns a zygote, renderers, a GPU process and utility processes. Killing
only the parent leaves the rest running, which is both a resource leak and a
privacy leak (the profile stays in use). POSIX uses the process group; Windows
uses taskkill /T.
"""

from __future__ import annotations

import asyncio
import os
import signal
import subprocess
from contextlib import suppress


async def stop_process(
    process: asyncio.subprocess.Process,
    *,
    timeout: float = 5.0,
) -> None:
    """Terminate a browser process tree and wait for it to exit."""

    if process.returncode is not None:
        return
    if os.name == "nt":
        await _stop_windows(process, timeout)
        return
    _signal_group(process.pid, signal.SIGTERM)
    try:
        await asyncio.wait_for(process.wait(), timeout)
        return
    except asyncio.TimeoutError:
        pass
    _signal_group(process.pid, signal.SIGKILL)
    with suppress(asyncio.TimeoutError):
        await asyncio.wait_for(process.wait(), 2.0)


def _signal_group(pid: int, number: int) -> None:
    try:
        os.killpg(os.getpgid(pid), number)
    except (ProcessLookupError, PermissionError):
        return


async def _stop_windows(process: asyncio.subprocess.Process, timeout: float) -> None:
    subprocess.run(
        ["taskkill", "/T", "/F", "/PID", str(process.pid)],
        capture_output=True,
        check=False,
    )
    with suppress(asyncio.TimeoutError):
        await asyncio.wait_for(process.wait(), timeout)
