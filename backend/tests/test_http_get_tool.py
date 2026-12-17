import httpx
import pytest

from app.tools.http_get import HttpGetTool


def test_get_returns_json_for_allowlisted_host():
    def handler(request):
        return httpx.Response(200, json={"message": "ok"}, request=request)

    with HttpGetTool(["example.test"], transport=httpx.MockTransport(handler)) as tool:
        result = tool.get("https://api.example.test/status")

    assert result["status_code"] == 200
    assert result["data"] == {"message": "ok"}
    assert result["url"] == "https://api.example.test/status"


def test_get_returns_text_for_non_json_response():
    transport = httpx.MockTransport(
        lambda request: httpx.Response(200, text="healthy", request=request)
    )
    with HttpGetTool(["example.test"], transport=transport) as tool:
        result = tool.get("https://example.test/health")
    assert result["data"] == "healthy"


@pytest.mark.parametrize("url", [
    "file:///etc/passwd",
    "https://not-allowed.test/data",
    "https://user:password@example.test/data",
])
def test_rejects_unsafe_or_untrusted_urls(url):
    with HttpGetTool(["example.test"]) as tool:
        with pytest.raises(ValueError):
            tool.get(url)


def test_requires_allowlist():
    with pytest.raises(ValueError, match="allowed host"):
        HttpGetTool([])


def test_rejects_non_positive_timeout():
    with pytest.raises(ValueError, match="timeout_seconds"):
        HttpGetTool(["example.test"], timeout_seconds=0)


def test_does_not_follow_redirects():
    def handler(request):
        return httpx.Response(302, headers={"Location": "https://evil.test/"}, request=request)

    with HttpGetTool(["example.test"], transport=httpx.MockTransport(handler)) as tool:
        with pytest.raises(httpx.HTTPStatusError):
            tool.get("https://example.test/redirect")
