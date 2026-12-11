
from app.recovery.budget import BudgetController


budget = BudgetController(
    max_total_attempts=3,
    max_execution_seconds=30
)

print("Initial:", budget.get_status())

for i in range(3):
    if budget.can_execute():
        budget.record_attempt()
        print("Attempt recorded:", i + 1)

print("Final:", budget.get_status())

print("Can execute again:", budget.can_execute())
