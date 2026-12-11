from app.tracing.storage import TraceStore


store = TraceStore("data/traces/integration_test.jsonl")

events = store.read_events()

if not events:
    print("No events found. Run the persistence test first.")
else:
    workflow_id = events[0]["workflow_id"]

    workflow_events = store.query_events(
        workflow_id=workflow_id
    )

    failed_events = store.query_events(
        workflow_id=workflow_id,
        event_type="attempt_failed"
    )

    print("Workflow ID:", workflow_id)
    print("Workflow event count:", len(workflow_events))
    print("Failure event count:", len(failed_events))
    print("Failure messages:")

    for event in failed_events:
        print(event["details"]["error_message"])
