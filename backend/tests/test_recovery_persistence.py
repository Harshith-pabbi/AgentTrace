from app.recovery.engine import RecoveryEngine
from app.recovery.budget import BudgetController
from app.tracing.storage import TraceStore


def test_recovery_events_are_persisted(tmp_path):
    file_path = tmp_path / "integration_test.jsonl"
    store = TraceStore(str(file_path))

    calls = {"count": 0}

    def unstable_action():
        calls["count"] += 1

        if calls["count"] < 3:
            raise ConnectionError("Temporary network failure")

        return "Recovered"

    budget = BudgetController(
        max_total_attempts=5,
        max_execution_seconds=30
    )

    engine = RecoveryEngine(
        max_attempts=5,
        base_delay=0,
        budget=budget,
        trace_store=store
    )

    result = engine.run(
        "unstable_task",
        unstable_action,
        workflow_id="wf-persistence-demo"
    )

    saved_events = store.read_events()

    assert result["status"] == "success"
    assert result["attempts"] == 3
    assert result["trace_persistence_status"] == "persisted"
    assert len(saved_events) == len(result["events"])
    assert [
        event["event_id"] for event in saved_events
    ] == [
        event["event_id"] for event in result["events"]
    ]
    assert all(
        event["workflow_id"] == "wf-persistence-demo"
        for event in saved_events
    )
