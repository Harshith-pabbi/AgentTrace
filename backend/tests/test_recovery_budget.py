from app.recovery.engine import RecoveryEngine
from app.recovery.budget import BudgetController

counter = 0

def unstable_action():
    global counter
    counter += 1
    raise ConnectionError("Network connection failed")

budget = BudgetController(
    max_total_attempts=2,
    max_execution_seconds=30
)

engine = RecoveryEngine(
    max_attempts=5,
    base_delay=0.1,
    budget=budget
)

result = engine.run("unstable_task", unstable_action)

print(result)
print("Action calls:", counter)
