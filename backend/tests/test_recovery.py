from app.recovery.engine import RecoveryEngine
from app.recovery.budget import BudgetController


class InMemoryTraceStore:
    def __init__(self):
        self.persisted_events = []

    def append_events(self, events):
        self.persisted_events.extend(events)


def test_first_attempt_success():
    store = InMemoryTraceStore()
    engine = RecoveryEngine(
        max_attempts=3,
        base_delay=0,
        trace_store=store
    )

    result = engine.run(
        "success_task",
        lambda: "Task completed"
    )

    assert result["status"] == "success"
    assert result["attempts"] == 1
    assert result["recovered"] is False
    assert result["execution"]["result"] == "Task completed"
    assert result["trace_persistence_status"] == "persisted"
    assert len(store.persisted_events) > 0


def test_transient_failure_recovers_on_second_attempt():
    store = InMemoryTraceStore()
    calls = {"count": 0}

    def unstable_action():
        calls["count"] += 1

        if calls["count"] == 1:
            raise ConnectionError("Network connection failed")

        return "Recovered successfully"

    engine = RecoveryEngine(
        max_attempts=3,
        base_delay=0,
        trace_store=store
    )

    result = engine.run("transient_task", unstable_action)

    assert result["status"] == "success"
    assert result["attempts"] == 2
    assert result["recovered"] is True
    assert calls["count"] == 2
    assert result["diagnosis"]["category"] == "network"
    assert len(result["attempt_history"]) == 2
    assert result["trace_persistence_status"] == "persisted"


def test_persistent_failure_stops_at_max_attempts():
    calls = {"count": 0}

    def permanent_network_failure():
        calls["count"] += 1
        raise ConnectionError("Network connection failed")

    engine = RecoveryEngine(
        max_attempts=3,
        base_delay=0
    )

    result = engine.run(
        "persistent_failure",
        permanent_network_failure
    )

    assert result["status"] == "failed"
    assert result["attempts"] == 3
    assert calls["count"] == 3
    assert result["recovered"] is False
    assert result["diagnosis"]["retryable"] is True
    assert len(result["attempt_history"]) == 3


def test_non_retryable_validation_failure_stops_immediately():
    calls = {"count": 0}

    def invalid_action():
        calls["count"] += 1
        raise ValueError("Invalid input validation")

    engine = RecoveryEngine(
        max_attempts=3,
        base_delay=0
    )

    result = engine.run("validation_task", invalid_action)

    assert result["status"] == "failed"
    assert result["attempts"] == 1
    assert calls["count"] == 1
    assert result["diagnosis"]["category"] == "validation"
    assert result["diagnosis"]["retryable"] is False
    assert len(result["attempt_history"]) == 1


def test_global_attempt_budget_stops_recovery():
    calls = {"count": 0}

    def unstable_action():
        calls["count"] += 1
        raise ConnectionError("Network connection failed")

    budget = BudgetController(
        max_total_attempts=2,
        max_execution_seconds=30
    )

    engine = RecoveryEngine(
        max_attempts=5,
        base_delay=0,
        budget=budget
    )

    result = engine.run("budget_limited_task", unstable_action)

    assert result["status"] == "failed"
    assert result["attempts"] == 2
    assert calls["count"] == 2
    assert result["budget"]["total_attempts"] == 2
    assert result["budget"]["budget_available"] is False

def test_http_get_503_recovers_on_second_attempt():
    from app.tools.http_tool import HTTPToolError

    store = InMemoryTraceStore()
    calls = {"count": 0}

    def unstable_http_get():
        calls["count"] += 1

        if calls["count"] == 1:
            raise HTTPToolError(
                "HTTP request failed with status 503",
                error_type="HTTPStatusError",
                status_code=503,
                method="GET",
                retry_safe=True,
            )

        return {"status": "success", "body": {"message": "Recovered"}}

    engine = RecoveryEngine(
        max_attempts=3,
        base_delay=0,
        trace_store=store,
    )

    result = engine.run("http_get_task", unstable_http_get)

    assert result["status"] == "success"
    assert result["attempts"] == 2
    assert result["recovered"] is True
    assert calls["count"] == 2

    assert result["diagnosis"]["category"] == "server_error"
    assert result["diagnosis"]["retryable"] is True

    first_error = result["attempt_history"][0]["error"]
    assert first_error["status_code"] == 503
    assert first_error["method"] == "GET"
    assert first_error["retry_safe"] is True

    assert result["trace_persistence_status"] == "persisted"


def test_http_post_503_without_idempotency_stops_immediately():
    from app.tools.http_tool import HTTPToolError

    calls = {"count": 0}

    def unsafe_http_post():
        calls["count"] += 1

        raise HTTPToolError(
            "HTTP request failed with status 503",
            error_type="HTTPStatusError",
            status_code=503,
            method="POST",
            retry_safe=False,
        )

    engine = RecoveryEngine(
        max_attempts=3,
        base_delay=0,
    )

    result = engine.run("http_post_task", unsafe_http_post)

    assert result["status"] == "failed"
    assert result["attempts"] == 1
    assert calls["count"] == 1

    assert result["diagnosis"]["category"] == "server_error"
    assert result["diagnosis"]["retryable"] is False

    assert result["attempt_history"][0]["error"]["method"] == "POST"
    assert result["attempt_history"][0]["error"]["retry_safe"] is False
