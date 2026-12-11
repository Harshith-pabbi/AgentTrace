from app.recovery.engine import RecoveryEngine
from app.recovery.budget import BudgetController
from app.tracing.storage import TraceStore

counter = 0

def unstable_action():
    global counter
    counter += 1

    if counter < 3:
        raise ConnectionError("Temporary network failure")

    return "Recovered"

store = TraceStore("data/traces/integration_test.jsonl")

budget = BudgetController(
    max_total_attempts=5,
    max_execution_seconds=30
)

engine = RecoveryEngine(
    max_attempts=5,
    base_delay=0.1,
    budget=budget,
    trace_store=store
)

result = engine.run(
    "unstable_task",
    unstable_action,
    workflow_id="wf-persistence-demo"
)

saved_events = store.read_events()

print("Recovery status:", result["status"])
print("Attempts:", result["attempts"])
print("Events in result:", len(result["events"]))
print("Events persisted:", len(saved_events))
print("Persisted types:", [
    event["event_type"] for event in saved_events
])
