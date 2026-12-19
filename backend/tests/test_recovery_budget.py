from app.recovery.engine import RecoveryEngine
from app.recovery.budget import BudgetController


def test_recovery_stops_when_global_attempt_budget_is_exhausted():
    calls = {"count": 0}

    def unstable_action():
        calls["count"] += 1
        raise ConnectionError("Network connection failed")

    budget = BudgetController(
        max_total_attempts=2,
        max_execution_seconds=30
    )

    engine = RecoveryEngine(
        max_attempts=5,
        base_delay=0,
        budget=budget
    )

    result = engine.run("unstable_task", unstable_action)

    assert result["status"] == "failed"
    assert result["attempts"] == 2
    assert calls["count"] == 2
    assert len(result["attempt_history"]) == 2
    assert result["budget"]["total_attempts"] == 2
    assert result["budget"]["budget_available"] is False


def test_recovery_does_not_execute_when_budget_is_already_exhausted():
    calls = {"count": 0}

    def action():
        calls["count"] += 1
        return "Done"

    budget = BudgetController(
        max_total_attempts=1,
        max_execution_seconds=30
    )
    budget.record_attempt()

    engine = RecoveryEngine(
        max_attempts=5,
        base_delay=0,
        budget=budget
    )

    result = engine.run("blocked_task", action)

    assert result["status"] == "failed"
    assert result["attempts"] == 0
    assert calls["count"] == 0
    assert result["execution"] is None
    assert result["budget"]["budget_available"] is False
