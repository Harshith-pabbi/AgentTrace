from app.engine.workflow import WorkflowEngine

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
    base_delay=0.1,
    max_total_attempts=3,
    max_execution_seconds=30
)

result = engine.run_workflow(workflow, stop_on_failure=False)

print("Calls:", calls)
print("Budget:", result["budget"])
print("Executed steps:", result["executed_steps"])
print("Workflow status:", result["workflow_status"])
