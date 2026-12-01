"""Run macOS system DNS in a fresh process when the development server is forked."""

import asyncio
import ipaddress
import json
import socket
import sys

from aiohttp.abc import AbstractResolver, ResolveResult

# macOS Network.framework may abort in getaddrinfo in a forked Gunicorn worker.
# Exec a clean interpreter solely for DNS. aiohttp still verifies the hostname
# and certificate and performs all media-service requests itself.
_LOOKUP = """
import json, socket, sys
host, port, family = sys.argv[1:]
answers = socket.getaddrinfo(host, int(port), int(family), socket.SOCK_STREAM)
print(json.dumps([(af, proto, addr[0]) for af, _, proto, _, addr in answers]))
"""


class MacDevelopmentResolver(AbstractResolver):
    async def resolve(self, host: str, port: int = 0, family: int = socket.AF_INET):
        process = await asyncio.create_subprocess_exec(
            sys.executable,
            "-I",
            "-S",
            "-c",
            _LOOKUP,
            host,
            str(port),
            str(int(family)),
            env={},
            stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
        try:
            result, _ = await asyncio.wait_for(process.communicate(), timeout=4)
        finally:
            if process.returncode is None:
                process.kill()
                await process.wait()
        if process.returncode:
            raise OSError("Could not resolve the media service.")
        return [
            ResolveResult(
                hostname=host,
                host=str(ipaddress.ip_address(address)),
                port=port,
                family=af,
                proto=protocol,
                flags=socket.AI_NUMERICHOST,
            )
            for af, protocol, address in json.loads(result)
        ]

    async def close(self):
        pass
