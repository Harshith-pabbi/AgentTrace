from app.evaluation.trace_analytics import TraceAnalytics


def make_event(step, event_type):
    return {
        "workflow_id": "wf-mixed",
        "step_name": step,
        "event_type": event_type
    }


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

print("Mixed Outcome Analytics")
print("----------------------")

for key, value in summary.items():
    print(f"{key}: {value}")

assert summary["workflow_steps"] == 3
assert summary["attempts"] == 4
assert summary["failed_attempts"] == 2
assert summary["recovered_steps"] == 1
assert summary["failed_steps"] == 1
assert summary["recovery_success_rate"] == 50.0

print("All assertions passed.")
