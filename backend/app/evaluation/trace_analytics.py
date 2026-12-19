from collections import Counter, defaultdict


class TraceAnalytics:

    def _execution_key(self, event):
        step_id = event.get("step_id")

        if step_id:
            return ("step_id", step_id)

        # Compatibility with older events without step_id.
        return (
            "legacy",
            event.get("workflow_id"),
            event.get("step_name")
        )

    def summarize(self, events):
        if not events:
            return {
                "total_events": 0,
                "workflow_steps": 0,
                "attempts": 0,
                "failed_attempts": 0,
                "recovered_steps": 0,
                "failed_steps": 0,
                "first_attempt_successes": 0,
                "completed_steps": 0,
                "recovery_success_rate": 0.0,
                "overall_success_rate": 0.0,
                "average_attempts_per_completed_step": 0.0,
                "failure_categories": {}
            }

        steps = defaultdict(list)

        attempts = 0
        failed_attempts = 0
        failure_categories = Counter()

        for event in events:
            key = self._execution_key(event)
            steps[key].append(event)

            event_type = event.get("event_type")

            if event_type == "attempt_started":
                attempts += 1

            elif event_type == "attempt_failed":
                failed_attempts += 1

            elif event_type == "failure_diagnosed":
                details = event.get("details") or {}
                category = details.get("category")

                if category:
                    failure_categories[category] += 1

        recovered_steps = 0
        failed_steps = 0
        first_attempt_successes = 0
        completed_attempts = 0
        completed_steps = 0

        for step_events in steps.values():
            event_types = {
                event.get("event_type")
                for event in step_events
            }

            step_attempts = sum(
                event.get("event_type") == "attempt_started"
                for event in step_events
            )

            if "recovered" in event_types:
                recovered_steps += 1
                completed_steps += 1
                completed_attempts += step_attempts

            elif "step_failed" in event_types:
                failed_steps += 1
                completed_steps += 1
                completed_attempts += step_attempts

            elif "step_succeeded" in event_types:
                first_attempt_successes += 1
                completed_steps += 1
                completed_attempts += step_attempts

        completed_recovery_outcomes = (
            recovered_steps + failed_steps
        )

        recovery_rate = (
            recovered_steps / completed_recovery_outcomes * 100
            if completed_recovery_outcomes
            else 0.0
        )

        successful_steps = (
            recovered_steps + first_attempt_successes
        )

        overall_success_rate = (
            successful_steps / completed_steps * 100
            if completed_steps
            else 0.0
        )

        average_attempts = (
            completed_attempts / completed_steps
            if completed_steps
            else 0.0
        )

        return {
            "total_events": len(events),
            "workflow_steps": len(steps),
            "attempts": attempts,
            "failed_attempts": failed_attempts,
            "recovered_steps": recovered_steps,
            "failed_steps": failed_steps,
            "first_attempt_successes": first_attempt_successes,
            "completed_steps": completed_steps,
            "recovery_success_rate": round(recovery_rate, 2),
            "overall_success_rate": round(overall_success_rate, 2),
            "average_attempts_per_completed_step": round(
                average_attempts, 2
            ),
            "failure_categories": dict(failure_categories)
        }
