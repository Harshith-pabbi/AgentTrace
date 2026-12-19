from app.recovery.engine import RecoveryEngine


class InMemoryTraceStore:
    def __init__(self):
        self.events = []

    def append_events(self, events):
        self.events.extend(events)


def test_attempt_history_records_all_attempts_in_order():
    calls = {"count": 0}

    def unstable_action():
        calls["count"] += 1

        if calls["count"] < 3:
            raise ConnectionError("Temporary network failure")

        return "Recovered successfully"

    engine = RecoveryEngine(
        max_attempts=5,
        base_delay=0,
        trace_store=InMemoryTraceStore()
    )

    result = engine.run("unstable_task", unstable_action)

    history = result["attempt_history"]

    assert result["status"] == "success"
    assert result["attempts"] == 3
    assert len(history) == 3

    assert [item["status"] for item in history] == [
        "failed", "failed", "success"
    ]

    assert history[0]["error"]["type"] == "ConnectionError"
    assert history[1]["error"]["type"] == "ConnectionError"
    assert history[2]["result"] == "Recovered successfully"


def test_attempt_history_preserves_distinct_execution_ids():
    calls = {"count": 0}

    def unstable_action():
        calls["count"] += 1

        if calls["count"] == 1:
            raise ConnectionError("Temporary network failure")

        return "Done"

    engine = RecoveryEngine(
        max_attempts=3,
        base_delay=0,
        trace_store=InMemoryTraceStore()
    )

    result = engine.run("history_task", unstable_action)

    execution_ids = [
        item["execution_id"]
        for item in result["attempt_history"]
    ]

    assert len(execution_ids) == 2
    assert len(set(execution_ids)) == 2
