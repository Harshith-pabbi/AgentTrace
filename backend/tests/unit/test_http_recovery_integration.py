import httpx

from app.recovery.budget import BudgetController
from app.recovery.engine import RecoveryEngine
from app.tools.http_get import HttpGetTool
from app.tracing.storage import TraceStore


def test_recovery_engine_retries_http_503_then_succeeds(tmp_path, monkeypatch):
    monkeypatch.setattr("app.recovery.engine.time.sleep", lambda _: None)
    calls = {"count": 0}

    def handler(request):
        calls["count"] += 1
        if calls["count"] == 1:
            return httpx.Response(503, text="temporarily unavailable", request=request)
        return httpx.Response(200, json={"status": "ready"}, request=request)

    with HttpGetTool(
        ["service.example.test"],
        transport=httpx.MockTransport(handler),
    ) as tool:
        engine = RecoveryEngine(
            max_attempts=3,
            base_delay=0,
            budget=BudgetController(max_total_attempts=5, max_execution_seconds=30),
            trace_store=TraceStore(tmp_path / "http-recovery.jsonl"),
        )
        result = engine.run(
            "read_service_status",
            tool.get,
            "https://service.example.test/status",
            workflow_id="http-integration-test",
        )

    assert result["status"] == "success"
    assert result["attempts"] == 2
    assert result["recovered"] is True
    assert result["execution"]["result"]["data"] == {"status": "ready"}
    assert calls["count"] == 2


def test_recovery_engine_does_not_retry_http_404(tmp_path, monkeypatch):
    monkeypatch.setattr("app.recovery.engine.time.sleep", lambda _: None)
    calls = {"count": 0}

    def handler(request):
        calls["count"] += 1
        return httpx.Response(404, text="not found", request=request)

    with HttpGetTool(
        ["service.example.test"],
        transport=httpx.MockTransport(handler),
    ) as tool:
        engine = RecoveryEngine(
            max_attempts=3,
            base_delay=0,
            budget=BudgetController(max_total_attempts=5, max_execution_seconds=30),
            trace_store=TraceStore(tmp_path / "http-404.jsonl"),
        )
        result = engine.run(
            "read_missing_resource",
            tool.get,
            "https://service.example.test/missing",
            workflow_id="http-404-test",
        )

    assert result["status"] == "failed"
    assert result["attempts"] == 1
    assert result["diagnosis"]["retryable"] is False
    assert calls["count"] == 1
