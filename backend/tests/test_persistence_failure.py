from app.recovery.engine import RecoveryEngine


class BrokenTraceStore:

    def append_events(self, events):
        raise OSError("Trace storage unavailable")


def test_trace_persistence_failure_does_not_fail_execution():
    engine = RecoveryEngine(
        max_attempts=1,
        base_delay=0,
        trace_store=BrokenTraceStore()
    )

    result = engine.run(
        step_name="test_action",
        action=lambda: "success"
    )

    assert result["status"] == "success"
    assert result["execution"]["result"] == "success"

    assert result["trace_persistence_status"] == "failed"
    assert result["trace_persistence_error"]["type"] == "OSError"
    assert (
        result["trace_persistence_error"]["message"]
        == "Trace storage unavailable"
    )


def test_trace_persistence_failure_does_not_hide_execution_failure():
    engine = RecoveryEngine(
        max_attempts=1,
        base_delay=0,
        trace_store=BrokenTraceStore()
    )

    def failing_action():
        raise ValueError("Invalid input validation")

    result = engine.run(
        step_name="failing_action",
        action=failing_action
    )

    assert result["status"] == "failed"
    assert result["execution"]["status"] == "failed"
    assert result["trace_persistence_status"] == "failed"
    assert result["trace_persistence_error"]["type"] == "OSError"
