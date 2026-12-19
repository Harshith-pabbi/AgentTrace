from app.recovery.engine import RecoveryEngine


def test_recovery_emits_expected_event_sequence():
    calls = {"count": 0}

    def unstable_action():
        calls["count"] += 1

        if calls["count"] < 3:
            raise ConnectionError("Temporary network failure")

        return "Recovered"

    engine = RecoveryEngine(max_attempts=5, base_delay=0)

    result = engine.run(
        "unstable_task",
        unstable_action,
        workflow_id="wf-demo"
    )

    event_types = [
        event["event_type"] for event in result["events"]
    ]

    assert result["status"] == "success"
    assert result["attempts"] == 3
    assert result["recovered"] is True

    assert event_types[0] == "step_started"
    assert event_types.count("attempt_started") == 3
    assert event_types.count("attempt_failed") == 2
    assert event_types.count("failure_diagnosed") == 2
    assert event_types.count("retry_scheduled") == 2
    assert event_types[-1] == "recovered"


def test_recovery_events_share_workflow_and_step_ids():
    engine = RecoveryEngine(max_attempts=1, base_delay=0)

    result = engine.run(
        "simple_task",
        lambda: "Done",
        workflow_id="wf-events"
    )

    events = result["events"]

    assert all(event["workflow_id"] == "wf-events" for event in events)
    assert all(event["step_id"] == result["step_id"] for event in events)
    assert all(event["step_name"] == "simple_task" for event in events)
