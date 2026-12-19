from app.engine.workflow import WorkflowEngine


def test_global_budget_is_shared_across_workflow_steps(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    calls = {"first": 0, "second": 0}

    def first_failure():
        calls["first"] += 1
        raise ConnectionError("Network connection failed")

    def second_failure():
        calls["second"] += 1
        raise ConnectionError("Network connection failed")

    workflow = [
        {"name": "first_task", "action": first_failure},
        {"name": "second_task", "action": second_failure}
    ]

    engine = WorkflowEngine(
        max_attempts=5,
        base_delay=0,
        max_total_attempts=3,
        max_execution_seconds=30
    )

    result = engine.run_workflow(
        workflow,
        stop_on_failure=False
    )

    assert result["workflow_status"] == "failed"
    assert result["budget"]["total_attempts"] == 3
    assert result["executed_steps"] == 2

    assert calls["first"] == 3
    assert calls["second"] == 0

    assert result["results"][0]["attempts"] == 3
    assert result["results"][1]["attempts"] == 0
    assert result["results"][1]["status"] == "failed"
