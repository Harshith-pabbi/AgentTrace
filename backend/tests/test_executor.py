from datetime import datetime
from uuid import UUID

from app.engine.executor import ExecutionEngine


def successful_action():
    return "Task completed"


def failing_action():
    raise ValueError("Simulated tool failure")


def add_numbers(a, b):
    return a + b


def test_successful_execution():
    engine = ExecutionEngine()

    result = engine.execute("success_test", successful_action)

    assert result["status"] == "success"
    assert result["result"] == "Task completed"
    assert result["error"] is None


def test_failed_execution():
    engine = ExecutionEngine()

    result = engine.execute("failure_test", failing_action)

    assert result["status"] == "failed"
    assert result["result"] is None
    assert result["error"]["type"] == "ValueError"
    assert result["error"]["message"] == "Simulated tool failure"


def test_execution_with_arguments():
    engine = ExecutionEngine()

    result = engine.execute("addition", add_numbers, 10, 20)

    assert result["status"] == "success"
    assert result["result"] == 30


def test_execution_records_workflow_id():
    engine = ExecutionEngine()

    result = engine.execute(
        "workflow_step",
        successful_action,
        workflow_id="workflow-001"
    )

    assert result["workflow_id"] == "workflow-001"
    assert result["step_name"] == "workflow_step"


def test_execution_record_contains_valid_metadata():
    engine = ExecutionEngine()

    result = engine.execute("metadata_test", successful_action)

    # Verify execution ID format.
    UUID(result["execution_id"])

    # Verify timestamps are valid ISO-formatted datetimes.
    datetime.fromisoformat(result["started_at"])
    datetime.fromisoformat(result["finished_at"])

    assert result["latency_ms"] >= 0


def test_execution_history_records_success_and_failure():
    engine = ExecutionEngine()

    engine.execute("success_test", successful_action)
    engine.execute("failure_test", failing_action)

    assert len(engine.execution_logs) == 2
    assert engine.execution_logs[0]["status"] == "success"
    assert engine.execution_logs[1]["status"] == "failed"


def test_execution_failure_does_not_stop_later_execution():
    engine = ExecutionEngine()

    failed = engine.execute("failure_test", failing_action)
    successful = engine.execute("success_test", successful_action)

    assert failed["status"] == "failed"
    assert successful["status"] == "success"
    assert len(engine.execution_logs) == 2

def test_execution_preserves_structured_http_error_metadata():
    from app.tools.http_tool import HTTPToolError

    def failing_http_action():
        raise HTTPToolError(
            "HTTP request failed with status 429",
            error_type="HTTPStatusError",
            status_code=429,
            retry_after="5",
            method="GET",
            retry_safe=True,
        )

    engine = ExecutionEngine()
    result = engine.execute("http_test", failing_http_action)

    error = result["error"]

    assert result["status"] == "failed"
    assert error["type"] == "HTTPToolError"
    assert error["error_type"] == "HTTPStatusError"
    assert error["status_code"] == 429
    assert error["retry_after"] == "5"
    assert error["method"] == "GET"
    assert error["retry_safe"] is True
