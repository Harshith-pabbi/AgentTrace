import pytest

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

def test_retry_after_numeric_value_controls_retry_delay(monkeypatch):
    from app.tools.http_tool import HTTPToolError

    delays = []
    calls = {"count": 0}

    monkeypatch.setattr(
        "app.recovery.engine.time.sleep",
        lambda seconds: delays.append(seconds)
    )

    def unstable_action():
        calls["count"] += 1
        if calls["count"] == 1:
            raise HTTPToolError(
                "Service unavailable",
                error_type="HTTPStatusError",
                status_code=503,
                method="GET",
                retry_safe=True,
                retry_after="4",
            )
        return "Recovered"

    engine = RecoveryEngine(max_attempts=3, base_delay=1)
    result = engine.run("retry_after_numeric", unstable_action)

    assert result["status"] == "success"
    assert result["attempts"] == 2
    assert delays == [4.0]

    retry_event = next(
        event for event in result["events"]
        if event["event_type"] == "retry_scheduled"
    )
    assert retry_event["details"]["delay_source"] == "retry_after"
    assert retry_event["details"]["delay_seconds"] == 4.0


def test_invalid_retry_after_uses_exponential_backoff(monkeypatch):
    from app.tools.http_tool import HTTPToolError

    delays = []
    calls = {"count": 0}

    monkeypatch.setattr(
        "app.recovery.engine.time.sleep",
        lambda seconds: delays.append(seconds)
    )

    def unstable_action():
        calls["count"] += 1
        if calls["count"] == 1:
            raise HTTPToolError(
                "Service unavailable",
                error_type="HTTPStatusError",
                status_code=503,
                method="GET",
                retry_safe=True,
                retry_after="invalid",
            )
        return "Recovered"

    engine = RecoveryEngine(max_attempts=3, base_delay=2)
    result = engine.run("invalid_retry_after", unstable_action)

    assert result["status"] == "success"
    assert delays == [2]

    retry_event = next(
        event for event in result["events"]
        if event["event_type"] == "retry_scheduled"
    )
    assert retry_event["details"]["delay_source"] == "exponential_backoff"


def test_retry_after_above_maximum_stops_recovery(monkeypatch):
    from app.tools.http_tool import HTTPToolError

    calls = {"count": 0}
    delays = []

    monkeypatch.setattr(
        "app.recovery.engine.time.sleep",
        lambda seconds: delays.append(seconds)
    )

    def failing_action():
        calls["count"] += 1
        raise HTTPToolError(
            "Service unavailable",
            error_type="HTTPStatusError",
            status_code=503,
            method="GET",
            retry_safe=True,
            retry_after="60",
        )

    engine = RecoveryEngine(
        max_attempts=3,
        base_delay=1,
        max_retry_after_seconds=30,
    )
    result = engine.run("retry_after_too_large", failing_action)

    assert result["status"] == "failed"
    assert result["attempts"] == 1
    assert calls["count"] == 1
    assert delays == []

    stopped_event = next(
        event for event in result["events"]
        if event["event_type"] == "recovery_stopped"
    )
    assert stopped_event["details"]["reason"] == (
        "retry_after_exceeds_max_delay"
    )


def test_retry_delay_exceeding_remaining_budget_stops_recovery(monkeypatch):
    from app.tools.http_tool import HTTPToolError

    class LimitedBudget:
        def can_execute(self):
            return True

        def record_attempt(self):
            pass

        def remaining_time(self):
            return 1.0

        def get_status(self):
            return {
                "budget_available": True,
                "remaining_time_seconds": 1.0,
            }

    calls = {"count": 0}
    delays = []

    monkeypatch.setattr(
        "app.recovery.engine.time.sleep",
        lambda seconds: delays.append(seconds)
    )

    def failing_action():
        calls["count"] += 1
        raise HTTPToolError(
            "Service unavailable",
            error_type="HTTPStatusError",
            status_code=503,
            method="GET",
            retry_safe=True,
            retry_after="2",
        )

    engine = RecoveryEngine(
        max_attempts=3,
        base_delay=1,
        budget=LimitedBudget(),
    )
    result = engine.run("retry_budget_limit", failing_action)

    assert result["status"] == "failed"
    assert result["attempts"] == 1
    assert calls["count"] == 1
    assert delays == []

    budget_event = next(
        event for event in result["events"]
        if event["event_type"] == "budget_exhausted"
    )
    assert budget_event["details"]["reason"] == (
        "retry_delay_exceeds_remaining_budget"
    )


def test_retry_after_parser_supports_http_dates(monkeypatch):
    from datetime import datetime, timedelta, timezone
    from email.utils import format_datetime

    fixed_now = datetime(2030, 1, 1, tzinfo=timezone.utc)

    class FixedDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return fixed_now

    monkeypatch.setattr(
        "app.recovery.engine.datetime",
        FixedDateTime,
    )

    future_date = fixed_now + timedelta(seconds=10)
    header = format_datetime(future_date, usegmt=True)

    delay = RecoveryEngine._parse_retry_after(header)

    assert delay == 10.0


@pytest.mark.parametrize(
    "invalid_value",
    [
        -1,
        -0.5,
        float("nan"),
        float("inf"),
        float("-inf"),
        10**1000,
        True,
        False,
        "30",
        None,
    ],
)
def test_recovery_engine_rejects_invalid_max_retry_after(invalid_value):
    with pytest.raises(
        ValueError,
        match="finite non-negative number",
    ):
        RecoveryEngine(max_retry_after_seconds=invalid_value)


def test_recovery_engine_accepts_zero_max_retry_after():
    engine = RecoveryEngine(max_retry_after_seconds=0)
    assert engine.max_retry_after_seconds == 0


@pytest.mark.parametrize(
    "value",
    [
        "-1",
        "NaN",
        "Infinity",
        "-Infinity",
    ],
)
def test_retry_after_parser_rejects_invalid_numeric_values(value):
    assert RecoveryEngine._parse_retry_after(value) is None


def test_retry_after_parser_accepts_zero():
    assert RecoveryEngine._parse_retry_after("0") == 0.0

def test_retry_delay_equal_to_remaining_budget_stops_recovery(monkeypatch):
    from app.tools.http_tool import HTTPToolError

    class ExactBoundaryBudget:
        def can_execute(self):
            return True

        def record_attempt(self):
            pass

        def remaining_time(self):
            return 1.0

        def get_status(self):
            return {
                "budget_available": True,
                "remaining_time_seconds": 1.0,
            }

    calls = {"count": 0}
    delays = []

    monkeypatch.setattr(
        "app.recovery.engine.time.sleep",
        lambda seconds: delays.append(seconds),
    )

    def failing_action():
        calls["count"] += 1
        raise HTTPToolError(
            "Service unavailable",
            error_type="HTTPStatusError",
            status_code=503,
            method="GET",
            retry_safe=True,
            retry_after="1",
        )

    engine = RecoveryEngine(
        max_attempts=3,
        base_delay=1,
        budget=ExactBoundaryBudget(),
    )

    result = engine.run("retry_exact_budget_boundary", failing_action)

    assert result["status"] == "failed"
    assert result["attempts"] == 1
    assert calls["count"] == 1
    assert delays == []

    budget_event = next(
        event for event in result["events"]
        if event["event_type"] == "budget_exhausted"
    )

    assert budget_event["details"]["reason"] == (
        "retry_delay_exceeds_remaining_budget"
    )
