from __future__ import annotations

import ipaddress
import socket
from dataclasses import dataclass, field
from urllib.parse import urlparse

import httpx

from flowcraft.config import get_settings
from flowcraft.engine.expressions import render_value
from flowcraft.engine.nodes.base import NodeContext, NodeResult


class PrivateIPBlocked(ValueError):
    pass


@dataclass(frozen=True)
class RequestTarget:
    """Where to actually connect, plus what to send so the request still reads as the original URL."""

    url: str
    headers: dict[str, str] = field(default_factory=dict)
    extensions: dict[str, str] = field(default_factory=dict)


def _is_blocked(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    return bool(
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_reserved
        or ip.is_multicast
        or ip.is_unspecified
    )


def resolve_public_address(hostname: str) -> str:
    """Resolve `hostname` once and return an address that is safe to connect to.

    Every address the name resolves to must be public. Callers connect to the
    returned address, so a second DNS answer cannot redirect the request.
    """
    if not hostname:
        raise PrivateIPBlocked("HTTP request without a host is blocked")

    try:
        literal = ipaddress.ip_address(hostname)
    except ValueError:
        literal = None
    if literal is not None:
        if _is_blocked(literal):
            raise PrivateIPBlocked(f"HTTP to private/reserved address blocked: {hostname}")
        return str(literal)

    try:
        infos = socket.getaddrinfo(hostname, None, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise ValueError(f"DNS lookup failed for {hostname}") from exc

    addresses = sorted({info[4][0] for info in infos})
    if not addresses:
        raise ValueError(f"DNS lookup returned no addresses for {hostname}")
    for addr in addresses:
        if _is_blocked(ipaddress.ip_address(addr)):
            raise PrivateIPBlocked(f"HTTP to private/reserved address blocked: {hostname}")
    return addresses[0]


def build_target(url: str) -> RequestTarget:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise ValueError(f"Unsupported URL scheme: {parsed.scheme}")
    if get_settings().allow_private_http:
        return RequestTarget(url=url)

    hostname = parsed.hostname or ""
    address = resolve_public_address(hostname)

    host_part = f"[{address}]" if ":" in address else address
    port_part = f":{parsed.port}" if parsed.port else ""
    pinned_url = parsed._replace(netloc=f"{host_part}{port_part}").geturl()
    return RequestTarget(
        url=pinned_url,
        headers={"Host": f"{hostname}{port_part}"},
        # TLS still validates the certificate against the original host name.
        extensions={"sni_hostname": hostname} if parsed.scheme == "https" else {},
    )


def assert_url_allowed(url: str) -> None:
    build_target(url)


def run_http(ctx: NodeContext) -> NodeResult:
    cfg = render_value(ctx.config, ctx.context)
    url = str(cfg.get("url") or "")
    method = str(cfg.get("method") or "GET").upper()
    headers = dict(cfg.get("headers") or {})
    body = cfg.get("body")
    timeout = float(cfg.get("timeout") or 15)

    target = build_target(url)
    headers.update(target.headers)

    with httpx.Client(timeout=timeout, follow_redirects=False) as client:
        resp = client.request(
            method,
            target.url,
            headers=headers,
            json=body if isinstance(body, (dict, list)) else None,
            content=None if isinstance(body, (dict, list)) else body,
            extensions=target.extensions or None,
        )

    content_type = resp.headers.get("content-type", "")
    try:
        data = resp.json() if "json" in content_type else resp.text
    except Exception:
        data = resp.text

    if resp.status_code >= 400 and cfg.get("fail_on_error", True):
        raise RuntimeError(f"HTTP {resp.status_code}: {resp.text[:500]}")

    return NodeResult(
        output={
            "status_code": resp.status_code,
            "headers": dict(resp.headers),
            "body": data,
        }
    )
