from app.tracing.event import create_event

event = create_event(
    workflow_id="wf-demo",
    step_name="fetch_data",
    event_type="retry_scheduled",
    details={
        "attempt": 2,
        "delay_seconds": 0.2,
        "reason": "Temporary network failure"
    }
)

print(event)
