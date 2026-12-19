from app.recovery.budget import BudgetController


def test_new_budget_allows_execution():
    budget = BudgetController(
        max_total_attempts=3,
        max_execution_seconds=30
    )

    assert budget.can_execute() is True
    assert budget.total_attempts == 0


def test_attempt_limit_stops_execution():
    budget = BudgetController(
        max_total_attempts=3,
        max_execution_seconds=30
    )

    for _ in range(3):
        assert budget.can_execute() is True
        budget.record_attempt()

    assert budget.total_attempts == 3
    assert budget.can_execute() is False


def test_time_limit_stops_execution():
    budget = BudgetController(
        max_total_attempts=10,
        max_execution_seconds=10
    )

    # Simulate that the execution time limit has expired.
    budget.start_time -= 11

    assert budget.can_execute() is False
    assert budget.remaining_time() == 0


def test_remaining_time_never_becomes_negative():
    budget = BudgetController(
        max_total_attempts=10,
        max_execution_seconds=5
    )

    budget.start_time -= 10

    assert budget.remaining_time() == 0
    assert budget.get_status()["remaining_time_seconds"] == 0
    assert budget.get_status()["budget_available"] is False
