from app.engine.workflow import WorkflowEngine


def test_successful_multi_step_workflow():
    workflow = [
        {"name": "search", "action": lambda: "Data retrieved"},
        {"name": "process", "action": lambda: "Data processed"},
        {"name": "report", "action": lambda: "Report generated"},
    ]

    engine = WorkflowEngine(base_delay=0)
    result = engine.run_workflow(workflow)

    assert result["workflow_status"] == "completed"
    assert result["total_steps"] == 3
    assert result["executed_steps"] == 3
    assert all(step["status"] == "success" for step in result["results"])


def test_workflow_stops_after_failure_by_default():
    calls = []

    def search():
        calls.append("search")
        return "Found"

    def fail():
        calls.append("process")
        raise ValueError("Invalid input validation")

    def report():
        calls.append("report")
        return "Generated"

    workflow = [
        {"name": "search", "action": search},
        {"name": "process", "action": fail},
        {"name": "report", "action": report},
    ]

    engine = WorkflowEngine(base_delay=0)
    result = engine.run_workflow(workflow)

    assert result["workflow_status"] == "failed"
    assert result["total_steps"] == 3
    assert result["executed_steps"] == 2
    assert calls == ["search", "process"]


def test_workflow_can_continue_after_failure():
    calls = []

    def fail():
        calls.append("failed_step")
        raise ValueError("Invalid input validation")

    def report():
        calls.append("report_step")
        return "Report generated"

    workflow = [
        {"name": "process", "action": fail},
        {"name": "report", "action": report},
    ]

    engine = WorkflowEngine(base_delay=0)
    result = engine.run_workflow(workflow, stop_on_failure=False)

    assert result["workflow_status"] == "failed"
    assert result["executed_steps"] == 2
    assert calls == ["failed_step", "report_step"]
    assert result["results"][1]["status"] == "success"


def test_all_steps_share_the_same_workflow_id():
    workflow = [
        {"name": "step_one", "action": lambda: "One"},
        {"name": "step_two", "action": lambda: "Two"},
    ]

    engine = WorkflowEngine(base_delay=0)
    result = engine.run_workflow(workflow)

    workflow_id = result["workflow_id"]

    assert workflow_id
    assert all(
        step["workflow_id"] == workflow_id
        for step in result["results"]
    )


def test_empty_workflow_completes_without_executing_steps():
    engine = WorkflowEngine(base_delay=0)
    result = engine.run_workflow([])

    assert result["workflow_status"] == "completed"
    assert result["total_steps"] == 0
    assert result["executed_steps"] == 0
    assert result["results"] == []
