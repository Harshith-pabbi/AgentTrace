from app.engine.workflow import WorkflowEngine


def test_workflow_recovers_transient_failure():
    calls = {"api": 0}

    def search():
        return "Search completed"

    def unstable_api():
        calls["api"] += 1

        if calls["api"] < 3:
            raise ConnectionError("API connection failed")

        return "API recovered"

    def report():
        return "Report generated"

    workflow = [
        {"name": "search", "action": search},
        {"name": "api_call", "action": unstable_api},
        {"name": "report", "action": report},
    ]

    engine = WorkflowEngine(max_attempts=3, base_delay=0)
    result = engine.run_workflow(workflow)

    assert result["workflow_status"] == "completed"
    assert result["executed_steps"] == 3
    assert calls["api"] == 3

    api_result = result["results"][1]
    assert api_result["status"] == "success"
    assert api_result["attempts"] == 3
    assert api_result["recovered"] is True
    assert api_result["diagnosis"]["category"] == "network"


def test_workflow_uses_shared_global_attempt_budget():
    calls = {"first": 0, "second": 0}

    def first_step():
        calls["first"] += 1
        raise ConnectionError("Network connection failed")

    def second_step():
        calls["second"] += 1
        return "Completed"

    workflow = [
        {"name": "first", "action": first_step},
        {"name": "second", "action": second_step},
    ]

    engine = WorkflowEngine(
        max_attempts=3,
        base_delay=0,
        max_total_attempts=1,
        max_execution_seconds=30
    )

    result = engine.run_workflow(workflow, stop_on_failure=False)

    assert result["workflow_status"] == "failed"
    assert result["executed_steps"] == 2
    assert result["budget"]["total_attempts"] == 1
    assert calls["first"] == 1
    assert calls["second"] == 0
    assert result["results"][1]["attempts"] == 0
    assert result["results"][1]["status"] == "failed"
