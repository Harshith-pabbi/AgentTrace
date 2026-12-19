
import socket

import httpx

from app.engine.workflow import WorkflowEngine
from app.tools.http_tool import HTTPTool


class InMemoryTraceStore:
    def __init__(self):
        self.persisted_events = []

    def append_events(self, events):
        self.persisted_events.extend(events)


def public_resolver(*args, **kwargs):
    return [
        (
            socket.AF_INET,
            socket.SOCK_STREAM,
            6,
            "",
            ("93.184.216.34", 443),
        )
    ]


def test_http_get_recovers_inside_workflow():
    calls = {"count": 0}

    def handler(request):
        calls["count"] += 1

        if calls["count"] == 1:
            return httpx.Response(503)

        return httpx.Response(
            200,
            json={"message": "Recovered successfully"},
        )

    transport = httpx.MockTransport(handler)

    http_tool = HTTPTool(
        allowed_hosts=["api.example.com"],
        resolver=public_resolver,
        transport=transport,
    )

    trace_store = InMemoryTraceStore()

    workflow_engine = WorkflowEngine(
        max_attempts=3,
        base_delay=0,
        max_total_attempts=5,
        max_execution_seconds=30,
        trace_store=trace_store,
    )

    workflow = [
        {
            "name": "external_http_get",
            "action": lambda: http_tool.request(
                "GET",
                "https://api.example.com/data",
            ),
        }
    ]

    result = workflow_engine.run_workflow(workflow)

    assert result["workflow_status"] == "completed"
    assert result["executed_steps"] == 1

    step = result["results"][0]

    assert step["status"] == "success"
    assert step["attempts"] == 2
    assert step["recovered"] is True

    assert calls["count"] == 2

    assert step["diagnosis"]["category"] == "server_error"
    assert step["diagnosis"]["retryable"] is True

    assert step["execution"]["result"]["status"] == "success"
    assert (
        step["execution"]["result"]["body"]["message"]
        == "Recovered successfully"
    )

    assert step["trace_persistence_status"] == "persisted"
    assert len(trace_store.persisted_events) > 0


def test_http_post_without_idempotency_does_not_retry():
    calls = {"count": 0}

    def handler(request):
        calls["count"] += 1
        return httpx.Response(503)

    transport = httpx.MockTransport(handler)

    http_tool = HTTPTool(
        allowed_hosts=["api.example.com"],
        resolver=public_resolver,
        transport=transport,
    )

    workflow_engine = WorkflowEngine(
        max_attempts=3,
        base_delay=0,
        max_total_attempts=5,
        max_execution_seconds=30,
        trace_store=InMemoryTraceStore(),
    )

    workflow = [
        {
            "name": "unsafe_http_post",
            "action": lambda: http_tool.request(
                "POST",
                "https://api.example.com/data",
                json_body={"task": "create"},
            ),
        }
    ]

    result = workflow_engine.run_workflow(workflow)

    assert result["workflow_status"] == "failed"

    step = result["results"][0]

    assert step["status"] == "failed"
    assert step["attempts"] == 1
    assert step["diagnosis"]["retryable"] is False
    assert calls["count"] == 1
