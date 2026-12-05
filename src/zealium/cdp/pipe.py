"""The Chromium DevTools pipe transport.

There is no TCP port and no websocket. On POSIX the browser reads commands from
fd 3 and writes responses to fd 4, so the child is started through ``sh`` which
duplicates the two pipe ends onto those descriptors before exec. On Windows a
process has no fd 3/4; the browser adopts inherited handles passed through
``--remote-debugging-io-pipes``.

A daemon thread reads and decodes frames; the event loop stays free, and writes
run in a worker thread so a stalled browser cannot block the loop.
"""

from __future__ import annotations

import asyncio
import os
import subprocess
import threading
from collections.abc import Callable, Sequence
from typing import Any

from ..errors import TransportError
from .framing import Decoder

_POSIX_EXEC = 'exec "$0" "$@" 3<&0 4>&1 0</dev/null 1>/dev/null'

FrameHandler = Callable[[dict[str, Any]], None]
CloseHandler = Callable[[BaseException | None], None]


class PipeTransport:
    """A live CDP pipe attached to one browser process."""

    def __init__(
        self,
        *,
        command_fd: int,
        response_fd: int,
        process: asyncio.subprocess.Process,
        loop: asyncio.AbstractEventLoop,
    ) -> None:
        self._command_fd = command_fd
        self._response_fd = response_fd
        self._process = process
        self._loop = loop
        self._write_lock = asyncio.Lock()
        self._closed = False
        self._close_notified = False
        self._reader: threading.Thread | None = None
        self._on_frame: FrameHandler | None = None
        self._on_close: CloseHandler | None = None

    @property
    def process(self) -> asyncio.subprocess.Process:
        return self._process

    @classmethod
    async def spawn(
        cls,
        command: Sequence[str],
        *,
        stderr: Any = subprocess.DEVNULL,
    ) -> "PipeTransport":
        """Start a browser command and wire its CDP pipe."""

        loop = asyncio.get_running_loop()
        if os.name == "nt":
            return await cls._spawn_windows(command, stderr, loop)
        return await cls._spawn_posix(command, stderr, loop)

    @classmethod
    async def _spawn_posix(
        cls,
        command: Sequence[str],
        stderr: Any,
        loop: asyncio.AbstractEventLoop,
    ) -> "PipeTransport":
        command_read, command_write = os.pipe()
        response_read, response_write = os.pipe()
        try:
            process = await asyncio.create_subprocess_exec(
                "sh",
                "-c",
                _POSIX_EXEC,
                command[0],
                *command[1:],
                stdin=command_read,
                stdout=response_write,
                stderr=stderr,
                start_new_session=True,
            )
        except BaseException:
            for descriptor in (command_read, command_write, response_read, response_write):
                cls._close_fd(descriptor)
            raise
        cls._close_fd(command_read)
        cls._close_fd(response_write)
        return cls(
            command_fd=command_write,
            response_fd=response_read,
            process=process,
            loop=loop,
        )

    @classmethod
    async def _spawn_windows(
        cls,
        command: Sequence[str],
        stderr: Any,
        loop: asyncio.AbstractEventLoop,
    ) -> "PipeTransport":
        import msvcrt

        command_read, command_write = os.pipe()
        response_read, response_write = os.pipe()
        read_handle = msvcrt.get_osfhandle(command_read)
        write_handle = msvcrt.get_osfhandle(response_write)
        os.set_handle_inheritable(read_handle, True)
        os.set_handle_inheritable(write_handle, True)
        full_command = [
            *command,
            f"--remote-debugging-io-pipes={read_handle},{write_handle}",
        ]
        try:
            process = await asyncio.create_subprocess_exec(
                *full_command,
                stderr=stderr,
                close_fds=False,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
        except BaseException:
            for descriptor in (command_read, command_write, response_read, response_write):
                cls._close_fd(descriptor)
            raise
        cls._close_fd(command_read)
        cls._close_fd(response_write)
        return cls(
            command_fd=command_write,
            response_fd=response_read,
            process=process,
            loop=loop,
        )

    def start(self, on_frame: FrameHandler, on_close: CloseHandler) -> None:
        """Begin reading frames; call exactly once."""

        if self._reader is not None:
            raise RuntimeError("transport already started")
        self._on_frame = on_frame
        self._on_close = on_close
        self._reader = threading.Thread(
            target=self._read_loop,
            name="zealium-cdp-reader",
            daemon=True,
        )
        self._reader.start()

    def _read_loop(self) -> None:
        decoder = Decoder()
        failure: BaseException | None = None
        try:
            while True:
                if self._closed:
                    return
                chunk = self._read_chunk()
                if not chunk:
                    break
                for message in decoder.feed(chunk):
                    self._loop.call_soon_threadsafe(self._on_frame, message)
        except TransportError as exc:
            failure = exc
        finally:
            self._deliver_close(failure)

    def _read_chunk(self) -> bytes:
        while True:
            try:
                return os.read(self._response_fd, 65536)
            except InterruptedError:
                continue
            except OSError as exc:
                raise TransportError(
                    "CDP pipe read failed",
                    context={"error": str(exc)},
                ) from exc

    def _deliver_close(self, failure: BaseException | None) -> None:
        if self._close_notified:
            return
        self._close_notified = True
        self._closed = True
        if self._on_close is not None:
            self._loop.call_soon_threadsafe(self._on_close, failure)

    async def write(self, data: bytes) -> None:
        """Write one framed message, off the event loop."""

        if self._closed:
            raise TransportError("CDP pipe is closed")
        async with self._write_lock:
            try:
                await asyncio.to_thread(self._write_all, data)
            except OSError as exc:
                raise TransportError(
                    "CDP pipe write failed",
                    context={"error": str(exc)},
                ) from exc

    def _write_all(self, data: bytes) -> None:
        view = memoryview(data)
        while view:
            written = os.write(self._command_fd, view)
            view = view[written:]

    async def close(self) -> None:
        """Close the write side; the process owns the read side."""

        if self._closed:
            return
        self._closed = True
        self._close_fd(self._command_fd)
        self._command_fd = -1

    @staticmethod
    def _close_fd(descriptor: int) -> None:
        try:
            os.close(descriptor)
        except OSError:
            pass
