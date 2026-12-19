import json
from pathlib import Path


class TraceStore:

    def __init__(self, file_path="data/traces/events.jsonl"):
        self.file_path = Path(file_path)
        self.file_path.parent.mkdir(parents=True, exist_ok=True)

    def append_events(self, events):
        with self.file_path.open("a", encoding="utf-8") as file:
            for event in events:
                file.write(json.dumps(event) + "\n")

    def read_events(self):
        if not self.file_path.exists():
            return []

        events = []

        with self.file_path.open("r", encoding="utf-8") as file:
            for line in file:
                if line.strip():
                    events.append(json.loads(line))

        return events

    def query_events(
        self,
        workflow_id=None,
        step_name=None,
        event_type=None
    ):
        events = self.read_events()

        if workflow_id is not None:
            events = [
                event for event in events
                if event["workflow_id"] == workflow_id
            ]

        if step_name is not None:
            events = [
                event for event in events
                if event["step_name"] == step_name
            ]

        if event_type is not None:
            events = [
                event for event in events
                if event["event_type"] == event_type
            ]

        return events

    def query_events_page(
        self,
        workflow_id=None,
        step_name=None,
        event_type=None,
        limit=100,
        offset=0,
    ):
        if limit < 1 or offset < 0:
            raise ValueError("Invalid pagination parameters")

        events = self.query_events(
            workflow_id=workflow_id,
            step_name=step_name,
            event_type=event_type,
        )

        events.sort(
            key=lambda event: (
                event.get("timestamp", ""),
                event.get("event_id", ""),
            ),
            reverse=True,
        )

        total = len(events)
        page = events[offset:offset + limit]

        return total, page
