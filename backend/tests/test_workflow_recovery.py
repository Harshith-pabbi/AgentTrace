
from app.engine.workflow import WorkflowEngine

attempts = 0


def search():
    return "Search completed"


def unstable_api():
    global attempts
    attempts += 1

    if attempts < 3:
        raise ConnectionError("API connection failed")

    return "API recovered"


def report():
    return "Report generated"


workflow = [
    {"name": "search", "action": search},
    {"name": "api_call", "action": unstable_api},
    {"name": "report", "action": report}
]

engine = WorkflowEngine(
    max_attempts=3,
    base_delay=0.2
)

result = engine.run_workflow(workflow)

print(result)
