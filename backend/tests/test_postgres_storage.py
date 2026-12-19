import os
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from psycopg.errors import UniqueViolation

from app.tracing.event import create_event
from app.tracing.postgres_storage import PostgresTraceStore


@pytest.fixture
def postgres_store():
    database_url = os.getenv("AGENTTRACE_TEST_DATABASE_URL")

    if not database_url:
        pytest.skip(
            "Set AGENTTRACE_TEST_DATABASE_URL to run PostgreSQL integration tests."
        )

    store = PostgresTraceStore(
        database_url=database_url,
        min_size=1,
        max_size=2,
        timeout=10,
    )

    workflow_id = f"pytest-{uuid.uuid4()}"

    try:
        yield store, workflow_id
    finally:
        try:
            with store.pool.connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute(
                        "DELETE FROM trace_events WHERE workflow_id = %s",
                        (workflow_id,),
                    )
        finally:
            store.close()


def make_test_events(workflow_id):
    base_time = datetime(2026, 1, 1, tzinfo=timezone.utc)

    events = []

    for index, event_type in enumerate([
        "step_started",
        "attempt_failed",
        "failure_diagnosed",
        "recovered",
    ]):
        event = create_event(
            workflow_id,
            "integration_step",
            event_type,
        )
        event["timestamp"] = (
            base_time + timedelta(seconds=index)
        ).isoformat()
        events.append(event)

    return events


def test_postgres_append_and_read_events(postgres_store):
    store, workflow_id = postgres_store
    events = make_test_events(workflow_id)

    store.append_events(events)

    loaded = store.query_events(workflow_id=workflow_id)

    assert len(loaded) == 4
    assert {event["event_id"] for event in loaded} == {
        event["event_id"] for event in events
    }


def test_postgres_query_filters_events(postgres_store):
    store, workflow_id = postgres_store
    events = make_test_events(workflow_id)

    store.append_events(events)

    result = store.query_events(
        workflow_id=workflow_id,
        event_type="attempt_failed",
    )

    assert len(result) == 1
    assert result[0]["event_type"] == "attempt_failed"


def test_postgres_pagination_returns_newest_first(postgres_store):
    store, workflow_id = postgres_store
    events = make_test_events(workflow_id)

    store.append_events(events)

    total, page = store.query_events_page(
        workflow_id=workflow_id,
        limit=2,
        offset=0,
    )

    assert total == 4
    assert len(page) == 2
    assert page[0]["event_id"] == events[3]["event_id"]
    assert page[1]["event_id"] == events[2]["event_id"]


def test_postgres_pagination_returns_correct_offset(postgres_store):
    store, workflow_id = postgres_store
    events = make_test_events(workflow_id)

    store.append_events(events)

    total, page = store.query_events_page(
        workflow_id=workflow_id,
        limit=2,
        offset=2,
    )

    assert total == 4
    assert len(page) == 2
    assert page[0]["event_id"] == events[1]["event_id"]
    assert page[1]["event_id"] == events[0]["event_id"]


def test_postgres_pagination_returns_empty_page_after_end(postgres_store):
    store, workflow_id = postgres_store
    events = make_test_events(workflow_id)

    store.append_events(events)

    total, page = store.query_events_page(
        workflow_id=workflow_id,
        limit=2,
        offset=10,
    )

    assert total == 4
    assert page == []


def test_postgres_rejects_duplicate_event_id(postgres_store):
    store, workflow_id = postgres_store
    event = make_test_events(workflow_id)[0]

    store.append_events([event])

    with pytest.raises(UniqueViolation):
        store.append_events([event])

    loaded = store.query_events(workflow_id=workflow_id)

    assert len(loaded) == 1
    assert loaded[0]["event_id"] == event["event_id"]
