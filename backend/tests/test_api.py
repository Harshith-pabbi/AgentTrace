from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_root_endpoint():
    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["status"] == "running"
    assert response.json()["docs"] == "/docs"


def test_health_endpoint():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "service": "AgentTrace",
    }


def test_recovery_transient_failure_eventually_succeeds():
    response = client.post(
        "/demo/recovery",
        json={
            "scenario": "transient",
            "failures_before_success": 1,
        },
    )

    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "success"
    assert result["attempts"] == 2


def test_recovery_validation_failure_stops():
    response = client.post(
        "/demo/recovery",
        json={"scenario": "validation"},
    )

    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "failed"
    assert result["attempts"] == 1


def test_recovery_persistent_network_failure_stops_after_three_attempts():
    response = client.post(
        "/demo/recovery",
        json={"scenario": "persistent_network"},
    )

    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "failed"
    assert result["attempts"] == 3


def test_recovery_rejects_invalid_scenario():
    response = client.post(
        "/demo/recovery",
        json={"scenario": "unknown"},
    )

    assert response.status_code == 422


def test_recovery_rejects_excessive_failures_before_success():
    response = client.post(
        "/demo/recovery",
        json={
            "scenario": "transient",
            "failures_before_success": 5,
        },
    )

    assert response.status_code == 422


def test_workflow_executes_multiple_steps():
    response = client.post(
        "/demo/workflow",
        json={
            "steps": [
                {"name": "step_one", "scenario": "transient"},
                {"name": "step_two", "scenario": "transient"},
            ],
        },
    )

    assert response.status_code == 200
    result = response.json()
    assert result["workflow_status"] == "completed"
    assert result["executed_steps"] == 2


def test_workflow_stops_after_non_retryable_failure():
    response = client.post(
        "/demo/workflow",
        json={
            "steps": [
                {"name": "step_one", "scenario": "validation"},
                {"name": "step_two", "scenario": "transient"},
            ],
        },
    )

    assert response.status_code == 200
    result = response.json()
    assert result["workflow_status"] == "failed"
    assert result["executed_steps"] == 1


def test_workflow_rejects_empty_steps():
    response = client.post(
        "/demo/workflow",
        json={"steps": []},
    )

    assert response.status_code == 422


# -------------------------
# Execution Trace API Tests
# -------------------------

def test_traces_returns_persisted_recovery_events():
    recovery = client.post(
        "/demo/recovery",
        json={
            "scenario": "transient",
            "failures_before_success": 1,
        },
    )

    assert recovery.status_code == 200
    recovery_data = recovery.json()

    assert recovery_data["trace_persistence_status"] == "persisted"

    workflow_id = recovery_data["workflow_id"]
    assert workflow_id

    assert all(
        event["workflow_id"] == workflow_id
        for event in recovery_data["events"]
    )

    response = client.get(
        "/traces",
        params={"workflow_id": workflow_id},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 7
    assert data["count"] == 7

    event_types = {
        event["event_type"] for event in data["events"]
    }

    assert "step_started" in event_types
    assert "attempt_failed" in event_types
    assert "failure_diagnosed" in event_types
    assert "retry_scheduled" in event_types
    assert "recovered" in event_types


def test_traces_filter_by_workflow_id():
    workflow = client.post(
        "/demo/workflow",
        json={
            "steps": [
                {"name": "customer_fetch", "scenario": "transient"},
            ],
        },
    )

    assert workflow.status_code == 200

    workflow_id = workflow.json()["workflow_id"]

    response = client.get(
        "/traces",
        params={"workflow_id": workflow_id},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] > 0
    assert all(
        event["workflow_id"] == workflow_id
        for event in data["events"]
    )


def test_traces_filter_by_step_name():
    workflow = client.post(
        "/demo/workflow",
        json={
            "steps": [
                {"name": "customer_fetch", "scenario": "transient"},
                {"name": "customer_validate", "scenario": "transient"},
            ],
        },
    )

    assert workflow.status_code == 200

    response = client.get(
        "/traces",
        params={"step_name": "customer_validate"},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] > 0
    assert all(
        event["step_name"] == "customer_validate"
        for event in data["events"]
    )


def test_traces_filter_by_event_type():
    client.post(
        "/demo/recovery",
        json={"scenario": "validation"},
    )

    response = client.get(
        "/traces",
        params={"event_type": "attempt_failed"},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert all(
        event["event_type"] == "attempt_failed"
        for event in data["events"]
    )


def test_traces_pagination():
    client.post(
        "/demo/recovery",
        json={
            "scenario": "transient",
            "failures_before_success": 1,
        },
    )

    response = client.get(
        "/traces",
        params={
            "step_name": "demo_recovery",
            "limit": 2,
            "offset": 0,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 7
    assert data["count"] == 2
    assert data["limit"] == 2
    assert data["offset"] == 0


def test_traces_returns_empty_results_for_unknown_step():
    response = client.get(
        "/traces",
        params={"step_name": "unknown_step"},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 0
    assert data["count"] == 0
    assert data["events"] == []


# -------------------------
# Analytics API Tests
# -------------------------

def test_analytics_returns_zero_metrics_for_empty_trace_store():
    response = client.get("/analytics")

    assert response.status_code == 200

    data = response.json()

    assert data["source"] == "persisted_trace_store"
    assert data["metrics"]["total_events"] == 0
    assert data["metrics"]["workflow_steps"] == 0
    assert data["metrics"]["attempts"] == 0
    assert data["metrics"]["failed_attempts"] == 0
    assert data["metrics"]["completed_steps"] == 0
    assert data["metrics"]["overall_success_rate"] == 0.0
    assert data["metrics"]["failure_categories"] == {}


def test_analytics_summarizes_persisted_recovery_execution():
    recovery = client.post(
        "/demo/recovery",
        json={
            "scenario": "transient",
            "failures_before_success": 1,
        },
    )

    assert recovery.status_code == 200
    assert recovery.json()["trace_persistence_status"] == "persisted"

    response = client.get("/analytics")

    assert response.status_code == 200

    metrics = response.json()["metrics"]

    assert metrics["total_events"] == 7
    assert metrics["workflow_steps"] == 1
    assert metrics["attempts"] == 2
    assert metrics["failed_attempts"] == 1
    assert metrics["recovered_steps"] == 1
    assert metrics["failed_steps"] == 0
    assert metrics["completed_steps"] == 1
    assert metrics["recovery_success_rate"] == 100.0
    assert metrics["overall_success_rate"] == 100.0
    assert metrics["average_attempts_per_completed_step"] == 2.0
    assert metrics["failure_categories"] == {"timeout": 1}


def test_traces_pagination_returns_newest_first_and_no_duplicates():
    recovery = client.post(
        "/demo/recovery",
        json={
            "scenario": "transient",
            "failures_before_success": 1,
        },
    )

    assert recovery.status_code == 200

    first_response = client.get(
        "/traces",
        params={"step_name": "demo_recovery", "limit": 3, "offset": 0},
    )
    second_response = client.get(
        "/traces",
        params={"step_name": "demo_recovery", "limit": 3, "offset": 3},
    )

    assert first_response.status_code == 200
    assert second_response.status_code == 200

    first = first_response.json()
    second = second_response.json()

    assert first["total"] == 7
    assert second["total"] == 7
    assert first["count"] == 3
    assert second["count"] == 3

    first_ids = {event["event_id"] for event in first["events"]}
    second_ids = {event["event_id"] for event in second["events"]}

    assert first_ids.isdisjoint(second_ids)

    timestamps = [
        event["timestamp"] for event in first["events"]
    ]
    assert timestamps == sorted(timestamps, reverse=True)


def test_traces_pagination_returns_empty_page_after_last_event():
    recovery = client.post(
        "/demo/recovery",
        json={
            "scenario": "transient",
            "failures_before_success": 1,
        },
    )

    assert recovery.status_code == 200

    response = client.get(
        "/traces",
        params={"step_name": "demo_recovery", "limit": 5, "offset": 20},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 7
    assert data["count"] == 0
    assert data["events"] == []

# -------------------------
# Readiness API Tests
# -------------------------

def test_readiness_returns_200_when_storage_is_available(monkeypatch):
    monkeypatch.setattr(
        "app.main.check_storage_ready",
        lambda: True,
    )

    response = client.get("/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "service": "AgentTrace",
        "storage": "available",
    }


def test_readiness_returns_503_when_storage_is_not_ready(monkeypatch):
    monkeypatch.setattr(
        "app.main.check_storage_ready",
        lambda: False,
    )

    response = client.get("/ready")

    assert response.status_code == 503
    assert response.json()["detail"] == "Storage is not ready"


def test_readiness_hides_storage_exception_details(monkeypatch):
    def raise_storage_error():
        raise RuntimeError("Sensitive database connection details")

    monkeypatch.setattr(
        "app.main.check_storage_ready",
        raise_storage_error,
    )

    response = client.get("/ready")

    assert response.status_code == 503
    assert response.json()["detail"] == "Storage is unavailable"
    assert "Sensitive database connection details" not in response.text
