"""A bounded, allowlisted HTTP GET adapter for AgentTrace.

Only GET is implemented because it is idempotent by definition at the HTTP
semantics level. Redirects are disabled so an allowlisted host cannot redirect
the client to an untrusted destination.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from urllib.parse import urlparse

import httpx


class HttpGetTool:
    """Call an allowlisted HTTP endpoint and raise typed errors on failure."""

    def __init__(
        self,
        allowed_hosts: Sequence[str],
        timeout_seconds: float = 5.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        hosts = {host.strip().lower() for host in allowed_hosts if host.strip()}
        if not hosts:
            raise ValueError("At least one allowed host must be configured")
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be greater than zero")

        self.allowed_hosts = hosts
        self.client = httpx.Client(
            timeout=httpx.Timeout(timeout_seconds),
            transport=transport,
            follow_redirects=False,
        )

    def _validate_url(self, url: str) -> None:
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("URL must use http or https and include a hostname")
        if parsed.username or parsed.password:
            raise ValueError("Credentials must not be embedded in URLs")

        hostname = parsed.hostname.lower()
        allowed = any(
            hostname == host or hostname.endswith("." + host)
            for host in self.allowed_hosts
        )
        if not allowed:
            raise ValueError(f"Host is not allowlisted: {hostname}")

    def get(
        self,
        url: str,
        params: Mapping[str, str] | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> dict:
        self._validate_url(url)
        response = self.client.get(url, params=params, headers=headers)
        response.raise_for_status()

        content_type = response.headers.get("content-type", "").lower()
        payload = response.json() if "json" in content_type else response.text
        return {
            "status_code": response.status_code,
            "url": str(response.url),
            "data": payload,
        }

    def close(self) -> None:
        self.client.close()

    def __enter__(self) -> "HttpGetTool":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
