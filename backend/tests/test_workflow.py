
from app.engine.workflow import WorkflowEngine


def search_data():
    return "Data retrieved"


def process_data():
    return "Data processed"


def generate_report():
    return "Report generated"


def failing_task():
    raise RuntimeError("API connection failed")


workflow = [
    {
        "name": "search",
        "action": search_data
    },
    {
        "name": "process",
        "action": failing_task
    },
    {
        "name": "report",
        "action": generate_report
    }
]

engine = WorkflowEngine()

result = engine.run_workflow(workflow)

print(result)
