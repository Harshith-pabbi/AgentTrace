from app.evaluation.trace_analytics import TraceAnalytics


def test_empty_events_return_zero_metrics():
    summary = TraceAnalytics().summarize([])

    assert summary["total_events"] == 0
    assert summary["workflow_steps"] == 0
    assert summary["attempts"] == 0
    assert summary["failed_attempts"] == 0
    assert summary["recovered_steps"] == 0
    assert summary["failed_steps"] == 0
    assert summary["first_attempt_successes"] == 0
    assert summary["completed_steps"] == 0
    assert summary["recovery_success_rate"] == 0.0
    assert summary["overall_success_rate"] == 0.0
    assert summary["average_attempts_per_completed_step"] == 0.0
    assert summary["failure_categories"] == {}
