from app.tracing.storage import TraceStore
from app.tracing.event import create_event


def test_query_returns_events_for_selected_workflow(tmp_path):
    store = TraceStore(str(tmp_path / "events.jsonl"))

    events = [
        create_event("wf-001", "search", "step_started"),
        create_event("wf-001", "search", "attempt_failed"),
        create_event("wf-002", "billing", "step_started"),
    ]

    store.append_events(events)

    result = store.query_events(workflow_id="wf-001")

    assert len(result) == 2
    assert all(event["workflow_id"] == "wf-001" for event in result)


def test_query_returns_only_failed_attempts(tmp_path):
    store = TraceStore(str(tmp_path / "events.jsonl"))

    events = [
        create_event("wf-001", "search", "step_started"),
        create_event(
            "wf-001",
            "search",
            "attempt_failed",
            details={"error_message": "Network connection failed"}
        ),
        create_event("wf-001", "search", "recovered"),
    ]

    store.append_events(events)

    result = store.query_events(
        workflow_id="wf-001",
        event_type="attempt_failed"
    )

    assert len(result) == 1
    assert result[0]["details"]["error_message"] == "Network connection failed"


def test_query_returns_empty_list_when_no_events_match(tmp_path):
    store = TraceStore(str(tmp_path / "events.jsonl"))

    store.append_events([
        create_event("wf-001", "search", "step_started")
    ])

    result = store.query_events(workflow_id="wf-999")

    assert result == []
