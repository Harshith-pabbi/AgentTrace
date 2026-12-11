import time

from app.recovery.engine import RecoveryEngine


class MemoryTraceStore:

    def __init__(self):
        self.events = []

    def append_events(self, events):
        self.events.extend(events)


SCENARIOS = [
    "transient",
    "validation",
    "persistent_network"
]


def create_action(scenario):
    state = {"calls": 0}

    def action():
        state["calls"] += 1
        call = state["calls"]

        if scenario == "transient":
            if call <= 2:
                raise ConnectionError("Temporary network failure")
            return "success"

        if scenario == "validation":
            raise ValueError("Invalid input validation")

        if scenario == "persistent_network":
            raise ConnectionError("Network unavailable")

    return action, state


def baseline_retry(action, max_attempts=3):
    attempts = 0
    started = time.perf_counter()

    while attempts < max_attempts:
        attempts += 1

        try:
            action()
            status = "success"
            break
        except Exception:
            status = "failed"

    elapsed_ms = (time.perf_counter() - started) * 1000

    return {
        "status": status,
        "attempts": attempts,
        "latency_ms": round(elapsed_ms, 2)
    }


def run_agenttrace(action):
    engine = RecoveryEngine(
        max_attempts=3,
        base_delay=0,
        trace_store=MemoryTraceStore()
    )

    started = time.perf_counter()

    result = engine.run(
        step_name="benchmark_task",
        action=action,
        workflow_id="benchmark"
    )

    elapsed_ms = (time.perf_counter() - started) * 1000

    return {
        "status": result["status"],
        "attempts": result["attempts"],
        "latency_ms": round(elapsed_ms, 2)
    }


print("Retry Strategy Benchmark")
print("=" * 75)

for scenario in SCENARIOS:

    baseline_action, _ = create_action(scenario)
    agent_action, _ = create_action(scenario)

    baseline = baseline_retry(baseline_action)
    agenttrace = run_agenttrace(agent_action)

    print(f"\nScenario: {scenario}")

    print(
        f"Baseline:   status={baseline['status']}, "
        f"attempts={baseline['attempts']}, "
        f"latency={baseline['latency_ms']} ms"
    )

    print(
        f"AgentTrace: status={agenttrace['status']}, "
        f"attempts={agenttrace['attempts']}, "
        f"latency={agenttrace['latency_ms']} ms"
    )

