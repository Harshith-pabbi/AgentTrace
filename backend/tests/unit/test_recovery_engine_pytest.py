from app.recovery.engine import RecoveryEngine
from app.recovery.budget import BudgetController
from app.tracing.storage import TraceStore


def test_recovers_after_one_transient_failure(tmp_path, monkeypatch):
    monkeypatch.setattr("app.recovery.engine.time.sleep", lambda _: None)
    calls = {"count": 0}

    def flaky_action():
        calls["count"] += 1
        if calls["count"] == 1:
            raise TimeoutError("temporary timeout")
        return {"ok": True}

    engine = RecoveryEngine(
        max_attempts=3,
        base_delay=0,
        budget=BudgetController(max_total_attempts=5, max_execution_seconds=30),
        trace_store=TraceStore(tmp_path / "trace.jsonl"),
    )
    result = engine.run("fetch_status", flaky_action, workflow_id="test-workflow")

    assert result["status"] == "success"
    assert result["attempts"] == 2
    assert result["recovered"] is True
    assert result["trace_persistence_status"] == "persisted"
    assert calls["count"] == 2


def test_does_not_retry_validation_failure(tmp_path, monkeypatch):
    monkeypatch.setattr("app.recovery.engine.time.sleep", lambda _: None)

    def invalid_action():
        raise ValueError("invalid validation input")

    engine = RecoveryEngine(
        max_attempts=3,
        base_delay=0,
        budget=BudgetController(max_total_attempts=5, max_execution_seconds=30),
        trace_store=TraceStore(tmp_path / "trace.jsonl"),
    )
    result = engine.run("validate", invalid_action, workflow_id="test-workflow")

    assert result["status"] == "failed"
    assert result["attempts"] == 1
    assert result["diagnosis"]["retryable"] is False
    assert result["trace_persistence_status"] == "persisted"


def test_stops_when_global_attempt_budget_is_exhausted(tmp_path, monkeypatch):
    monkeypatch.setattr("app.recovery.engine.time.sleep", lambda _: None)
    budget = BudgetController(max_total_attempts=1, max_execution_seconds=30)

    def always_fails():
        raise TimeoutError("temporary timeout")

    engine = RecoveryEngine(
        max_attempts=3,
        base_delay=0,
        budget=budget,
        trace_store=TraceStore(tmp_path / "trace.jsonl"),
    )
    first = engine.run("first", always_fails, workflow_id="test-workflow")
    second = engine.run("second", always_fails, workflow_id="test-workflow")

    assert first["attempts"] == 1
    assert first["status"] == "failed"
    assert second["attempts"] == 0
    assert second["status"] == "failed"
    assert second["budget"]["budget_available"] is False
