"""HTTP clients for fetching other people's websites from inside our network.

The website check and the site-builder research fetch whatever URL a
prospect row carries, and follow redirects. Without a guard that reached
127.0.0.1, the cloud metadata address and anything else on the private
network, and with TLS verification off it accepted any certificate.

Every request a client from here sends (the first one and each redirect)
first resolves its host and refuses private, loopback, link-local,
reserved and multicast addresses. TLS stays verified; a site whose
certificate fails is reported as such (`is_tls_error`), not fetched anyway.

The resolve-then-connect gap (DNS rebinding) is not closed here; the
callers are admin-triggered and the answers are only scored, never shown.
"""
from __future__ import annotations

import asyncio
import ipaddress
import socket
import ssl


class BlockedAddress(Exception):
    """The URL points at an address on our side of the internet."""


def _blocked_ip(ip: ipaddress._BaseAddress) -> bool:
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved
            or ip.is_multicast or ip.is_unspecified or not ip.is_global)


async def check_host(host: str) -> None:
    """Raise BlockedAddress unless every address `host` resolves to is public."""
    host = (host or "").strip("[]").lower()
    if not host:
        raise BlockedAddress("no host")
    if host == "localhost" or host.endswith((".localhost", ".local", ".internal")):
        raise BlockedAddress(host)
    try:
        ips = [ipaddress.ip_address(host)]
    except ValueError:
        # A name that does not resolve raises socket.gaierror: unreachable,
        # which is what the caller reports for it anyway.
        infos = await asyncio.get_running_loop().getaddrinfo(host, None, type=socket.SOCK_STREAM)
        ips = [ipaddress.ip_address(i[4][0].split("%")[0]) for i in infos]
    if not ips or any(_blocked_ip(ip) for ip in ips):
        raise BlockedAddress(host)


async def _guard(request) -> None:
    await check_host(request.url.host)


def client(**kw):
    """An httpx.AsyncClient that refuses private addresses and verifies TLS."""
    import httpx
    kw.pop("verify", None)
    hooks = kw.pop("event_hooks", {}) or {}
    hooks = {**hooks, "request": [_guard, *hooks.get("request", [])]}
    return httpx.AsyncClient(verify=True, event_hooks=hooks, **kw)


def is_tls_error(exc: BaseException) -> bool:
    """True when a request failed because the certificate did not verify."""
    seen = 0
    while exc is not None and seen < 6:
        if isinstance(exc, ssl.SSLError):
            return True
        text = str(exc)
        if "CERTIFICATE_VERIFY_FAILED" in text or "certificate verify failed" in text \
                or "SSLCertVerificationError" in text or "WRONG_VERSION_NUMBER" in text:
            return True
        exc = exc.__cause__ or exc.__context__
        seen += 1
    return False


def is_blocked(exc: BaseException) -> bool:
    seen = 0
    while exc is not None and seen < 6:
        if isinstance(exc, BlockedAddress):
            return True
        exc = exc.__cause__ or exc.__context__
        seen += 1
    return False
