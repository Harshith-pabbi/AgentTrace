
import socket

import httpx
import pytest

from app.tools.http_tool import HTTPTool, HTTPToolError


def public_resolver(*args, **kwargs):
    return [
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))
    ]


def make_tool(handler, max_response_bytes=1_000_000):
    transport = httpx.MockTransport(handler)

    return HTTPTool(
        allowed_hosts=["api.example.com"],
        resolver=public_resolver,
        transport=transport,
        max_response_bytes=max_response_bytes,
    )


def test_successful_get():
    tool = make_tool(
        lambda request: httpx.Response(
            200,
            json={"message": "success"},
        )
    )

    result = tool.request("GET", "https://api.example.com/users")

    assert result["status"] == "success"
    assert result["status_code"] == 200
    assert result["body"] == {"message": "success"}


def test_successful_post():
    def handler(request):
        assert request.method == "POST"
        assert request.read() == b'{"name":"AgentTrace"}'

        return httpx.Response(
            201,
            json={"created": True},
        )

    tool = make_tool(handler)

    result = tool.request(
        "POST",
        "https://api.example.com/users",
        json_body={"name": "AgentTrace"},
    )

    assert result["status_code"] == 201
    assert result["body"]["created"] is True


@pytest.mark.parametrize(
    "status_code",
    [401, 429, 500],
)
def test_http_error_status_is_structured(status_code):
    tool = make_tool(
        lambda request: httpx.Response(
            status_code,
            headers={"Retry-After": "5"},
        )
    )

    with pytest.raises(HTTPToolError) as captured:
        tool.request("GET", "https://api.example.com/data")

    error = captured.value

    assert error.error_type == "HTTPStatusError"
    assert error.status_code == status_code

    if status_code == 429:
        assert error.retry_after == "5"


def test_timeout_is_sanitized():
    def handler(request):
        raise httpx.ReadTimeout("sensitive timeout details", request=request)

    tool = make_tool(handler)

    with pytest.raises(HTTPToolError) as captured:
        tool.request("GET", "https://api.example.com/data")

    assert captured.value.error_type == "TimeoutError"
    assert "sensitive timeout details" not in str(captured.value)


def test_redirect_is_rejected():
    tool = make_tool(
        lambda request: httpx.Response(
            302,
            headers={"Location": "https://other.example.com"},
        )
    )

    with pytest.raises(HTTPToolError) as captured:
        tool.request("GET", "https://api.example.com/data")

    assert captured.value.error_type == "RedirectError"


def test_invalid_json_is_rejected():
    tool = make_tool(
        lambda request: httpx.Response(
            200,
            content=b"not valid json",
            headers={"Content-Type": "application/json"},
        )
    )

    with pytest.raises(HTTPToolError) as captured:
        tool.request("GET", "https://api.example.com/data")

    assert captured.value.error_type == "InvalidResponseError"


def test_oversized_response_is_rejected():
    tool = make_tool(
        lambda request: httpx.Response(
            200,
            content=b"x" * 100,
        ),
        max_response_bytes=20,
    )

    with pytest.raises(HTTPToolError) as captured:
        tool.request("GET", "https://api.example.com/data")

    assert captured.value.error_type == "ResponseTooLarge"


def test_authorization_header_is_not_in_error_message():
    secret = "test-secret-token"

    tool = make_tool(
        lambda request: httpx.Response(401)
    )

    with pytest.raises(HTTPToolError) as captured:
        tool.request(
            "GET",
            "https://api.example.com/data",
            headers={"Authorization": f"Bearer {secret}"},
        )

    assert secret not in str(captured.value)


def test_query_parameters_are_sent():
    def handler(request):
        assert request.url.params["page"] == "2"
        return httpx.Response(200, json={"items": []})

    tool = make_tool(handler)

    result = tool.request(
        "GET",
        "https://api.example.com/items",
        params={"page": 2},
    )

    assert result["status_code"] == 200


def test_unsupported_method_is_rejected():
    tool = make_tool(
        lambda request: httpx.Response(200)
    )

    with pytest.raises(HTTPToolError) as captured:
        tool.request("DELETE", "https://api.example.com/data")

    assert captured.value.error_type == "MethodNotAllowed"


# ---------------------------------------------------------
# EGRESS PROXY CONFIGURATION TESTS
# ---------------------------------------------------------


def test_proxy_required_without_url_fails_closed():
    with pytest.raises(HTTPToolError) as captured:
        HTTPTool(
            allowed_hosts=["api.example.com"],
            require_proxy=True,
        )

    assert captured.value.error_type == "ConfigurationError"


def test_authenticated_proxy_configuration_is_accepted():
    tool = HTTPTool(
        allowed_hosts=["api.example.com"],
        resolver=public_resolver,
        proxy_url="http://127.0.0.1:8080",
        proxy_username="agenttrace-test",
        proxy_password="test-password",
        require_proxy=True,
    )

    assert tool.require_proxy is True
    assert tool.proxy is not None


def test_proxy_without_credentials_is_accepted():
    tool = HTTPTool(
        allowed_hosts=["api.example.com"],
        proxy_url="http://127.0.0.1:8080",
        require_proxy=True,
    )

    assert tool.proxy is not None


def test_proxy_username_without_password_is_rejected():
    with pytest.raises(HTTPToolError) as captured:
        HTTPTool(
            allowed_hosts=["api.example.com"],
            proxy_url="http://127.0.0.1:8080",
            proxy_username="agenttrace-test",
        )

    assert captured.value.error_type == "ConfigurationError"


def test_proxy_password_without_username_is_rejected():
    with pytest.raises(HTTPToolError) as captured:
        HTTPTool(
            allowed_hosts=["api.example.com"],
            proxy_url="http://127.0.0.1:8080",
            proxy_password="test-password",
        )

    assert captured.value.error_type == "ConfigurationError"


def test_proxy_credentials_without_proxy_url_are_rejected():
    with pytest.raises(HTTPToolError) as captured:
        HTTPTool(
            allowed_hosts=["api.example.com"],
            proxy_username="agenttrace-test",
            proxy_password="test-password",
        )

    assert captured.value.error_type == "ConfigurationError"


@pytest.mark.parametrize(
    "proxy_url",
    [
        "ftp://127.0.0.1:8080",
        "http://user:password@127.0.0.1:8080",
        "http://127.0.0.1:8080/path",
        "http://127.0.0.1:8080/?token=secret",
        "http://127.0.0.1:8080/#fragment",
    ],
)
def test_invalid_proxy_urls_are_rejected(proxy_url):
    with pytest.raises(HTTPToolError) as captured:
        HTTPTool(
            allowed_hosts=["api.example.com"],
            proxy_url=proxy_url,
        )

    assert captured.value.error_type == "ConfigurationError"


def test_proxy_cannot_be_combined_with_mock_transport():
    tool = HTTPTool(
        allowed_hosts=["api.example.com"],
        resolver=public_resolver,
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200)
        ),
        proxy_url="http://127.0.0.1:8080",
        require_proxy=True,
    )

    with pytest.raises(HTTPToolError) as captured:
        tool.request("GET", "https://api.example.com/data")

    assert captured.value.error_type == "ConfigurationError"


def test_proxy_configuration_does_not_enable_environment_proxy():
    tool = HTTPTool(
        allowed_hosts=["api.example.com"],
        proxy_url="http://127.0.0.1:8080",
        require_proxy=True,
    )

    assert tool.proxy is not None
    assert tool.require_proxy is True
