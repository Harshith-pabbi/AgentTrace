import json

from app.tracing.event import create_event
from app.tracing.storage import TraceStore


def test_append_and_read_events(tmp_path):
    file_path = tmp_path / "events.jsonl"
    store = TraceStore(str(file_path))

    events = [
        create_event("wf-001", "search", "step_started"),
        create_event("wf-001", "search", "step_succeeded")
    ]

    store.append_events(events)

    loaded = store.read_events()

    assert len(loaded) == 2
    assert loaded[0]["event_type"] == "step_started"
    assert loaded[1]["event_type"] == "step_succeeded"


def test_storage_uses_valid_jsonl_format(tmp_path):
    file_path = tmp_path / "events.jsonl"
    store = TraceStore(str(file_path))

    event = create_event("wf-001", "search", "step_started")
    store.append_events([event])

    lines = file_path.read_text(encoding="utf-8").splitlines()

    assert len(lines) == 1
    assert json.loads(lines[0]) == event


def test_append_preserves_existing_events(tmp_path):
    file_path = tmp_path / "events.jsonl"
    store = TraceStore(str(file_path))

    first = create_event("wf-001", "search", "step_started")
    second = create_event("wf-001", "search", "step_succeeded")

    store.append_events([first])
    store.append_events([second])

    loaded = store.read_events()

    assert len(loaded) == 2
    assert loaded[0]["event_id"] == first["event_id"]
    assert loaded[1]["event_id"] == second["event_id"]


def test_read_events_returns_empty_list_for_empty_file(tmp_path):
    file_path = tmp_path / "events.jsonl"
    store = TraceStore(str(file_path))

    assert store.read_events() == []


def test_query_events_filters_by_workflow(tmp_path):
    store = TraceStore(str(tmp_path / "events.jsonl"))

    events = [
        create_event("wf-001", "search", "step_started"),
        create_event("wf-002", "search", "step_started"),
    ]

    store.append_events(events)

    result = store.query_events(workflow_id="wf-001")

    assert len(result) == 1
    assert result[0]["workflow_id"] == "wf-001"


def test_query_events_filters_by_step_and_event_type(tmp_path):
    store = TraceStore(str(tmp_path / "events.jsonl"))

    events = [
        create_event("wf-001", "search", "step_started"),
        create_event("wf-001", "search", "step_succeeded"),
        create_event("wf-001", "report", "step_started"),
    ]

    store.append_events(events)

    result = store.query_events(
        step_name="search",
        event_type="step_succeeded"
    )

    assert len(result) == 1
    assert result[0]["step_name"] == "search"
    assert result[0]["event_type"] == "step_succeeded"

def test_query_events_page_returns_newest_first(tmp_path):
    store = TraceStore(str(tmp_path / "events.jsonl"))

    events = [
        create_event("wf-001", "search", "step_started"),
        create_event("wf-001", "search", "attempt_failed"),
        create_event("wf-001", "search", "step_succeeded"),
    ]

    store.append_events(events)

    total, page = store.query_events_page(limit=3, offset=0)

    expected = sorted(
        events,
        key=lambda event: (event["timestamp"], event["event_id"]),
        reverse=True,
    )

    assert total == 3
    assert page == expected


def test_query_events_page_returns_non_overlapping_pages(tmp_path):
    store = TraceStore(str(tmp_path / "events.jsonl"))

    events = [
        create_event("wf-001", "search", "step_started"),
        create_event("wf-001", "search", "attempt_failed"),
        create_event("wf-001", "search", "step_succeeded"),
        create_event("wf-002", "report", "step_started"),
    ]

    store.append_events(events)

    total_first, first_page = store.query_events_page(limit=2, offset=0)
    total_second, second_page = store.query_events_page(limit=2, offset=2)

    first_ids = {event["event_id"] for event in first_page}
    second_ids = {event["event_id"] for event in second_page}

    assert total_first == 4
    assert total_second == 4
    assert len(first_page) == 2
    assert len(second_page) == 2
    assert first_ids.isdisjoint(second_ids)


def test_query_events_page_returns_empty_for_offset_beyond_results(tmp_path):
    store = TraceStore(str(tmp_path / "events.jsonl"))

    store.append_events([
        create_event("wf-001", "search", "step_started"),
    ])

    total, page = store.query_events_page(limit=5, offset=10)

    assert total == 1
    assert page == []


def test_query_events_page_applies_filters(tmp_path):
    store = TraceStore(str(tmp_path / "events.jsonl"))

    store.append_events([
        create_event("wf-001", "search", "step_started"),
        create_event("wf-001", "search", "attempt_failed"),
        create_event("wf-002", "report", "attempt_failed"),
    ])

    total, page = store.query_events_page(
        workflow_id="wf-001",
        event_type="attempt_failed",
        limit=10,
        offset=0,
    )

    assert total == 1
    assert len(page) == 1
    assert page[0]["workflow_id"] == "wf-001"
    assert page[0]["event_type"] == "attempt_failed"
