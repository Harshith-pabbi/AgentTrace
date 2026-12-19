from datetime import datetime
from uuid import UUID

from app.tracing.event import create_event


def test_event_contains_required_fields():
    event = create_event(
        workflow_id="wf-demo",
        step_name="fetch_data",
        event_type="retry_scheduled"
    )

    assert event["workflow_id"] == "wf-demo"
    assert event["step_name"] == "fetch_data"
    assert event["event_type"] == "retry_scheduled"


def test_event_id_is_valid_uuid():
    event = create_event("wf-demo", "fetch_data", "step_started")

    UUID(event["event_id"])


def test_event_timestamp_is_valid():
    event = create_event("wf-demo", "fetch_data", "step_started")

    timestamp = datetime.fromisoformat(event["timestamp"])

    assert timestamp.tzinfo is not None


def test_event_preserves_details():
    details = {
        "attempt": 2,
        "delay_seconds": 0.2,
        "reason": "Temporary network failure"
    }

    event = create_event(
        "wf-demo",
        "fetch_data",
        "retry_scheduled",
        details=details
    )

    assert event["details"] == details


def test_event_preserves_step_id():
    event = create_event(
        "wf-demo",
        "fetch_data",
        "step_started",
        step_id="step-001"
    )

    assert event["step_id"] == "step-001"


def test_event_defaults_to_empty_details():
    event = create_event("wf-demo", "fetch_data", "step_started")

    assert event["details"] == {}
