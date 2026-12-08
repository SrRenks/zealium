"""Capture Chrome's HTTP/2 preface and SETTINGS through a loopback TLS listener."""

from __future__ import annotations

import asyncio
import base64
import os
import ssl
import subprocess
import tempfile
from pathlib import Path

import pytest

from zealium.network.http2 import (
    PREFACE,
    baseline_for,
    compare_settings,
    parse_settings,
)

EXECUTABLE = os.environ.get("ZEALIUM_CHROME")

pytestmark = [
    pytest.mark.chrome,
    pytest.mark.skipif(not EXECUTABLE, reason="ZEALIUM_CHROME is not set"),
]


def _certificate(directory: Path) -> tuple[Path, Path, str]:
    key = directory / "key.pem"
    cert = directory / "cert.pem"
    subprocess.run(
        [
            "openssl",
            "req",
            "-x509",
            "-newkey",
            "rsa:2048",
            "-nodes",
            "-keyout",
            str(key),
            "-out",
            str(cert),
            "-days",
            "1",
            "-subj",
            "/CN=localhost",
            "-addext",
            "subjectAltName=DNS:localhost",
        ],
        check=True,
        capture_output=True,
    )
    public_pem = subprocess.run(
        ["openssl", "x509", "-in", str(cert), "-pubkey", "-noout"],
        check=True,
        capture_output=True,
    ).stdout
    public_der = subprocess.run(
        ["openssl", "pkey", "-pubin", "-outform", "DER"],
        input=public_pem,
        check=True,
        capture_output=True,
    ).stdout
    digest = subprocess.run(
        ["openssl", "dgst", "-sha256", "-binary"],
        input=public_der,
        check=True,
        capture_output=True,
    ).stdout
    return key, cert, base64.b64encode(digest).decode("ascii")


async def _capture(ssl_context: ssl.SSLContext) -> tuple[int, asyncio.Future[bytes]]:
    future: asyncio.Future[bytes] = asyncio.get_running_loop().create_future()

    async def handler(reader, writer):
        try:
            preface = await asyncio.wait_for(reader.readexactly(len(PREFACE)), 15)
            header = await asyncio.wait_for(reader.readexactly(9), 15)
            length = int.from_bytes(header[:3], "big")
            payload = await asyncio.wait_for(reader.readexactly(length), 15)
            if not future.done():
                future.set_result(preface + header + payload)
        except Exception:
            return
        finally:
            writer.close()

    server = await asyncio.start_server(handler, "127.0.0.1", 0, ssl=ssl_context)
    return int(server.sockets[0].getsockname()[1]), future


def test_chrome_http2_settings_are_captured() -> None:
    async def scenario() -> None:
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            key, cert, spki = _certificate(directory)
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.load_cert_chain(cert, key)
            context.set_alpn_protocols(["h2"])
            port, future = await _capture(context)
            process = subprocess.Popen(
                [
                    EXECUTABLE,
                    "--headless=new",
                    "--ignore-certificate-errors",
                    f"--ignore-certificate-errors-spki-list={spki}",
                    f"--user-data-dir={directory / 'chrome'}",
                    "--no-first-run",
                    f"https://localhost:{port}/",
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            try:
                captured = await asyncio.wait_for(future, 20)
            finally:
                process.terminate()
                process.wait(timeout=10)
            assert captured.startswith(PREFACE)
            pairs = parse_settings(captured)
            assert pairs
            assert any(key in {1, 2, 4, 6} for key, _ in pairs)
            version = subprocess.run(
                [EXECUTABLE, "--version"],
                capture_output=True,
                text=True,
                check=True,
            ).stdout
            baseline = baseline_for(version)
            if baseline is not None:
                comparison = compare_settings(pairs, baseline)
                assert comparison["ok"], comparison

    asyncio.run(scenario())
