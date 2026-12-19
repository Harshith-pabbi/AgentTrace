from app.evaluation.trace_analytics import TraceAnalytics


def make_event(step, event_type):
    return {
        "workflow_id": "wf-mixed",
        "step_name": step,
        "event_type": event_type
    }


def test_analytics_handles_mixed_recovery_outcomes():
    events = [
        # Recovered after retry
        make_event("search", "attempt_started"),
        make_event("search", "attempt_failed"),
        make_event("search", "attempt_started"),
        make_event("search", "recovered"),

        # Permanently failed
        make_event("billing", "attempt_started"),
        make_event("billing", "attempt_failed"),
        make_event("billing", "failure_diagnosed"),
        make_event("billing", "step_failed"),

        # Incomplete execution
        make_event("report", "step_started"),
        make_event("report", "attempt_started")
    ]

    summary = TraceAnalytics().summarize(events)

    assert summary["total_events"] == 10
    assert summary["workflow_steps"] == 3
    assert summary["attempts"] == 4
    assert summary["failed_attempts"] == 2
    assert summary["recovered_steps"] == 1
    assert summary["failed_steps"] == 1
    assert summary["recovery_success_rate"] == 50.0


def test_incomplete_steps_are_excluded_from_recovery_rate():
    events = [
        make_event("search", "attempt_started"),
        make_event("search", "recovered"),
        make_event("report", "step_started"),
        make_event("report", "attempt_started")
    ]

    summary = TraceAnalytics().summarize(events)

    assert summary["recovered_steps"] == 1
    assert summary["failed_steps"] == 0
    assert summary["recovery_success_rate"] == 100.0

def test_standalone_executions_with_same_name_are_counted_separately():
    events = [
        {
            "workflow_id": None,
            "step_id": "execution-001",
            "step_name": "demo_recovery",
            "event_type": "attempt_started"
        },
        {
            "workflow_id": None,
            "step_id": "execution-001",
            "step_name": "demo_recovery",
            "event_type": "step_succeeded"
        },
        {
            "workflow_id": None,
            "step_id": "execution-002",
            "step_name": "demo_recovery",
            "event_type": "attempt_started"
        },
        {
            "workflow_id": None,
            "step_id": "execution-002",
            "step_name": "demo_recovery",
            "event_type": "attempt_failed"
        },
        {
            "workflow_id": None,
            "step_id": "execution-002",
            "step_name": "demo_recovery",
            "event_type": "step_failed"
        }
    ]

    summary = TraceAnalytics().summarize(events)

    assert summary["workflow_steps"] == 2
    assert summary["completed_steps"] == 2
    assert summary["first_attempt_successes"] == 1
    assert summary["failed_steps"] == 1
    assert summary["overall_success_rate"] == 50.0


def test_analytics_counts_failure_categories_and_attempt_average():
    events = [
        {
            "workflow_id": "wf-001",
            "step_id": "step-001",
            "step_name": "search",
            "event_type": "attempt_started"
        },
        {
            "workflow_id": "wf-001",
            "step_id": "step-001",
            "step_name": "search",
            "event_type": "attempt_failed"
        },
        {
            "workflow_id": "wf-001",
            "step_id": "step-001",
            "step_name": "search",
            "event_type": "failure_diagnosed",
            "details": {"category": "timeout"}
        },
        {
            "workflow_id": "wf-001",
            "step_id": "step-001",
            "step_name": "search",
            "event_type": "attempt_started"
        },
        {
            "workflow_id": "wf-001",
            "step_id": "step-001",
            "step_name": "search",
            "event_type": "recovered"
        },
        {
            "workflow_id": "wf-001",
            "step_id": "step-002",
            "step_name": "validate",
            "event_type": "attempt_started"
        },
        {
            "workflow_id": "wf-001",
            "step_id": "step-002",
            "step_name": "validate",
            "event_type": "step_succeeded"
        }
    ]

    summary = TraceAnalytics().summarize(events)

    assert summary["workflow_steps"] == 2
    assert summary["attempts"] == 3
    assert summary["failed_attempts"] == 1
    assert summary["recovered_steps"] == 1
    assert summary["first_attempt_successes"] == 1
    assert summary["completed_steps"] == 2
    assert summary["recovery_success_rate"] == 100.0
    assert summary["overall_success_rate"] == 100.0
    assert summary["average_attempts_per_completed_step"] == 1.5
    assert summary["failure_categories"] == {"timeout": 1}
