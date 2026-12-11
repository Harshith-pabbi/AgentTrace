from app.recovery.engine import RecoveryEngine
from app.recovery.budget import BudgetController

counter = 0

def unstable_action():
    global counter
    counter += 1

    if counter < 3:
        raise ConnectionError("Temporary network failure")

    return "Recovered successfully"

budget = BudgetController(
    max_total_attempts=5,
    max_execution_seconds=30
)

engine = RecoveryEngine(
    max_attempts=5,
    base_delay=0.1,
    budget=budget
)

result = engine.run("unstable_task", unstable_action)

print("Status:", result["status"])
print("Attempts:", result["attempts"])
print("History length:", len(result["attempt_history"]))
print("Attempt statuses:", [
    item["status"] for item in result["attempt_history"]
])
