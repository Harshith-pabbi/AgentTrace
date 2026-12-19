
import ipaddress
import json
import os
import socket
from urllib.parse import urlsplit

import httpx


class HTTPToolError(RuntimeError):
    """Sanitized HTTP tool failure with structured diagnostic metadata."""

    def __init__(
        self,
        message,
        error_type="HTTPToolError",
        status_code=None,
        retry_after=None,
        method=None,
        retry_safe=None,
    ):
        super().__init__(message)
        self.error_type = error_type
        self.status_code = status_code
        self.retry_after = retry_after
        self.method = method
        self.retry_safe = retry_safe


class HTTPTool:
    """Restricted HTTPS client with optional authenticated egress proxy."""

    def __init__(
        self,
        allowed_hosts=None,
        timeout_seconds=10.0,
        max_response_bytes=1_000_000,
        resolver=None,
        transport=None,
        proxy_url=None,
        proxy_username=None,
        proxy_password=None,
        require_proxy=None,
    ):
        configured_hosts = (
            allowed_hosts
            if allowed_hosts is not None
            else os.getenv("AGENTTRACE_HTTP_ALLOWED_HOSTS", "")
        )

        if isinstance(configured_hosts, str):
            configured_hosts = configured_hosts.split(",")

        self.allowed_hosts = {
            host.strip().lower().rstrip(".")
            for host in configured_hosts
            if host.strip()
        }

        if timeout_seconds <= 0 or timeout_seconds > 30:
            raise ValueError("timeout_seconds must be between 0 and 30")

        if max_response_bytes <= 0:
            raise ValueError("max_response_bytes must be positive")

        self.timeout_seconds = timeout_seconds
        self.max_response_bytes = max_response_bytes
        self.resolver = resolver or socket.getaddrinfo
        self.transport = transport

        self.proxy_url = (
            proxy_url
            if proxy_url is not None
            else os.getenv("AGENTTRACE_EGRESS_PROXY_URL", "").strip() or None
        )

        self.proxy_username = (
            proxy_username
            if proxy_username is not None
            else os.getenv("AGENTTRACE_EGRESS_PROXY_USERNAME")
        )

        self.proxy_password = (
            proxy_password
            if proxy_password is not None
            else os.getenv("AGENTTRACE_EGRESS_PROXY_PASSWORD")
        )

        if require_proxy is None:
            require_proxy = (
                os.getenv("AGENTTRACE_HTTP_REQUIRE_PROXY", "false").lower()
                in {"1", "true", "yes", "on"}
            )

        self.require_proxy = bool(require_proxy)

        if self.require_proxy and not self.proxy_url:
            raise HTTPToolError(
                "Egress proxy is required but not configured",
                error_type="ConfigurationError",
            )

        if bool(self.proxy_username) != bool(self.proxy_password):
            raise HTTPToolError(
                "Both egress proxy username and password are required",
                error_type="ConfigurationError",
            )

        if (self.proxy_username or self.proxy_password) and not self.proxy_url:
            raise HTTPToolError(
                "Proxy credentials cannot be configured without a proxy URL",
                error_type="ConfigurationError",
            )

        self.proxy = None

        if self.proxy_url:
            self._validate_proxy_configuration()

            try:
                auth = None

                if self.proxy_username and self.proxy_password:
                    auth = (self.proxy_username, self.proxy_password)

                self.proxy = httpx.Proxy(
                    self.proxy_url,
                    auth=auth,
                )
            except (TypeError, ValueError):
                raise HTTPToolError(
                    "Invalid egress proxy configuration",
                    error_type="ConfigurationError",
                )

    def _validate_proxy_configuration(self):
        try:
            parsed = urlsplit(self.proxy_url)
            hostname = parsed.hostname
            port = parsed.port
        except (TypeError, ValueError):
            raise HTTPToolError(
                "Invalid egress proxy URL",
                error_type="ConfigurationError",
            )

        if (
            parsed.scheme.lower() not in {"http", "https"}
            or not hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
            or parsed.path not in {"", "/"}
            or (port is not None and not 1 <= port <= 65535)
        ):
            raise HTTPToolError(
                "Invalid egress proxy URL configuration",
                error_type="ConfigurationError",
            )

    def _validate_url(self, url):
        if not self.allowed_hosts:
            raise HTTPToolError(
                "No approved HTTP API hosts are configured",
                error_type="ConfigurationError",
            )

        try:
            parsed = urlsplit(url)
            hostname = parsed.hostname
            port = parsed.port
        except (TypeError, ValueError):
            raise HTTPToolError(
                "Invalid request URL",
                error_type="URLValidationError",
            )

        if (
            parsed.scheme.lower() != "https"
            or not hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.fragment
            or port not in (None, 443)
        ):
            raise HTTPToolError(
                "Only approved HTTPS URLs on port 443 are permitted",
                error_type="URLValidationError",
            )

        hostname = hostname.lower().rstrip(".")

        if hostname not in self.allowed_hosts:
            raise HTTPToolError(
                "Request hostname is not approved",
                error_type="URLValidationError",
            )

        try:
            ipaddress.ip_address(hostname)
            raise HTTPToolError(
                "IP-address URLs are not permitted",
                error_type="URLValidationError",
            )
        except ValueError:
            pass

        try:
            addresses = self.resolver(
                hostname,
                443,
                type=socket.SOCK_STREAM,
            )
        except OSError:
            raise HTTPToolError(
                "Could not resolve the approved API hostname",
                error_type="NetworkError",
            )

        if not addresses:
            raise HTTPToolError(
                "API hostname did not resolve",
                error_type="NetworkError",
            )

        for address in addresses:
            try:
                ip = ipaddress.ip_address(address[4][0])
            except (ValueError, IndexError, TypeError):
                raise HTTPToolError(
                    "API hostname returned an invalid address",
                    error_type="URLValidationError",
                )

            if not ip.is_global:
                raise HTTPToolError(
                    "API hostname resolves to a non-public address",
                    error_type="URLValidationError",
                )

    def request(
        self,
        method,
        url,
        *,
        headers=None,
        params=None,
        json_body=None,
        data=None,
    ):
        method = method.upper()

        if method not in {"GET", "POST"}:
            raise HTTPToolError(
                "Only GET and POST requests are supported",
                error_type="MethodNotAllowed",
            )

        if self.require_proxy and not self.proxy:
            raise HTTPToolError(
                "Egress proxy is required but unavailable",
                error_type="ConfigurationError",
            )

        if self.proxy and self.transport is not None:
            raise HTTPToolError(
                "Custom test transport cannot be combined with proxy routing",
                error_type="ConfigurationError",
            )

        self._validate_url(url)

        safe_headers = dict(headers or {})

        forbidden_headers = {
            "host",
            "connection",
            "content-length",
            "transfer-encoding",
            "proxy-authorization",
            "proxy-connection",
        }

        if any(
            key.lower() in forbidden_headers
            for key in safe_headers
        ):
            raise HTTPToolError(
                "One or more request headers are not permitted",
                error_type="HeaderValidationError",
            )

        idempotency_key_present = any(
            key.lower() == "idempotency-key" and bool(value)
            for key, value in safe_headers.items()
        )

        retry_safe = (
            method == "GET"
            or (method == "POST" and idempotency_key_present)
        )

        timeout = httpx.Timeout(self.timeout_seconds)

        client_options = {
            "timeout": timeout,
            "follow_redirects": False,
            "trust_env": False,
        }

        if self.transport is not None:
            client_options["transport"] = self.transport

        if self.proxy is not None:
            client_options["proxy"] = self.proxy

        try:
            with httpx.Client(**client_options) as client:
                with client.stream(
                    method,
                    url,
                    headers=safe_headers,
                    params=params,
                    json=json_body,
                    data=data,
                ) as response:

                    if response.status_code >= 400:
                        raise HTTPToolError(
                            f"HTTP request failed with status {response.status_code}",
                            error_type="HTTPStatusError",
                            status_code=response.status_code,
                            retry_after=response.headers.get("Retry-After"),
                            method=method,
                            retry_safe=retry_safe,
                        )

                    if 300 <= response.status_code < 400:
                        raise HTTPToolError(
                            "HTTP redirects are not permitted",
                            error_type="RedirectError",
                            status_code=response.status_code,
                        )

                    body = bytearray()

                    for chunk in response.iter_bytes():
                        body.extend(chunk)

                        if len(body) > self.max_response_bytes:
                            raise HTTPToolError(
                                "HTTP response exceeded the configured size limit",
                                error_type="ResponseTooLarge",
                            )

                    content = bytes(body)
                    content_type = response.headers.get(
                        "content-type",
                        "",
                    )

                    if "application/json" in content_type.lower():
                        try:
                            parsed_body = json.loads(content)
                        except (ValueError, UnicodeDecodeError):
                            raise HTTPToolError(
                                "API returned invalid JSON",
                                error_type="InvalidResponseError",
                                status_code=response.status_code,
                            )
                    else:
                        parsed_body = content.decode(
                            "utf-8",
                            errors="replace",
                        )

                    return {
                        "status": "success",
                        "status_code": response.status_code,
                        "body": parsed_body,
                        "content_type": content_type,
                        "bytes_received": len(content),
                    }

        except HTTPToolError:
            raise
        except httpx.ProxyError:
            raise HTTPToolError(
                "Egress proxy connection or authentication failed",
                error_type="ProxyError",
                method=method,
                retry_safe=False,
            )
        except httpx.TimeoutException:
            raise HTTPToolError(
                "HTTP request timed out",
                error_type="TimeoutError",
                method=method,
                retry_safe=retry_safe,
            )
        except httpx.ConnectError:
            raise HTTPToolError(
                "Could not connect to the approved API",
                error_type="ConnectionError",
                method=method,
                retry_safe=retry_safe,
            )
        except httpx.RequestError:
            raise HTTPToolError(
                "HTTP request failed",
                error_type="NetworkError",
                method=method,
                retry_safe=retry_safe,
            )
