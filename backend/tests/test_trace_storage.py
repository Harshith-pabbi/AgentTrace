from app.tracing.storage import TraceStore
from app.tracing.event import create_event

store = TraceStore("data/traces/test_events.jsonl")

events = [
    create_event(
        workflow_id="wf-001",
        step_name="search",
        event_type="step_started"
    ),
    create_event(
        workflow_id="wf-001",
        step_name="search",
        event_type="step_succeeded"
    )
]

store.append_events(events)

loaded = store.read_events()

print("Events written:", len(events))
print("Events read:", len(loaded))
print("Event types:", [event["event_type"] for event in loaded])
print("Storage file:", store.file_path.resolve())
