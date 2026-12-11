from collections import defaultdict


class TraceAnalytics:

    def summarize(self, events):
        if not events:
            return {
                "total_events": 0,
                "workflow_steps": 0,
                "attempts": 0,
                "failed_attempts": 0,
                "recovered_steps": 0,
                "failed_steps": 0,
                "recovery_success_rate": 0.0
            }

        steps = defaultdict(list)

        for event in events:
            key = (
                event.get("workflow_id"),
                event.get("step_name")
            )
            steps[key].append(event)

        attempts = sum(
            event["event_type"] == "attempt_started"
            for event in events
        )

        failed_attempts = sum(
            event["event_type"] == "attempt_failed"
            for event in events
        )

        recovered_steps = 0
        failed_steps = 0

        for step_events in steps.values():
            event_types = {
                event["event_type"]
                for event in step_events
            }

            if "recovered" in event_types:
                recovered_steps += 1
            elif "step_failed" in event_types:
                failed_steps += 1

        completed_recovery_outcomes = (
            recovered_steps + failed_steps
        )

        recovery_rate = (
            recovered_steps / completed_recovery_outcomes * 100
            if completed_recovery_outcomes
            else 0.0
        )

        return {
            "total_events": len(events),
            "workflow_steps": len(steps),
            "attempts": attempts,
            "failed_attempts": failed_attempts,
            "recovered_steps": recovered_steps,
            "failed_steps": failed_steps,
            "recovery_success_rate": round(recovery_rate, 2)
        }
