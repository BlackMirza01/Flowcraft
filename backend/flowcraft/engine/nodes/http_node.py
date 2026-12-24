from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse

import httpx

from flowcraft.config import get_settings
from flowcraft.engine.expressions import render_value
from flowcraft.engine.nodes.base import NodeContext, NodeResult


class PrivateIPBlocked(ValueError):
    pass


def _is_private_host(hostname: str) -> bool:
    """Resolve hostname and reject anything that lands on a private/reserved address."""
    if not hostname:
        return True
    # Literal IPs first.
    try:
        ip = ipaddress.ip_address(hostname)
        return bool(
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_multicast
            or ip.is_unspecified
        )
    except ValueError:
        pass

    try:
        infos = socket.getaddrinfo(hostname, None)
    except socket.gaierror as exc:
        raise ValueError(f"DNS lookup failed for {hostname}") from exc

    for info in infos:
        addr = info[4][0]
        ip = ipaddress.ip_address(addr)
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_multicast
            or ip.is_unspecified
        ):
            return True
    return False


def assert_url_allowed(url: str) -> None:
    settings = get_settings()
    if settings.allow_private_http:
        return
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise ValueError(f"Unsupported URL scheme: {parsed.scheme}")
    host = parsed.hostname or ""
    if _is_private_host(host):
        raise PrivateIPBlocked(f"HTTP to private/reserved address blocked: {host}")


def run_http(ctx: NodeContext) -> NodeResult:
    cfg = render_value(ctx.config, ctx.context)
    url = str(cfg.get("url") or "")
    method = str(cfg.get("method") or "GET").upper()
    headers = dict(cfg.get("headers") or {})
    body = cfg.get("body")
    timeout = float(cfg.get("timeout") or 15)

    assert_url_allowed(url)

    with httpx.Client(timeout=timeout, follow_redirects=False) as client:
        resp = client.request(method, url, headers=headers, json=body if isinstance(body, (dict, list)) else None, content=None if isinstance(body, (dict, list)) else body)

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