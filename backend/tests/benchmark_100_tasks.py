import random
import time
from collections import defaultdict

from app.recovery.engine import RecoveryEngine


class MemoryTraceStore:

    def append_events(self, events):
        pass


def create_workload(count=100, seed=42):
    rng = random.Random(seed)
    workload = []

    for i in range(count):
        roll = rng.random()

        if roll < 0.20:
            scenario = ("validation", None)
        elif roll < 0.40:
            scenario = ("persistent_network", None)
        else:
            scenario = ("transient", rng.randint(0, 2))

        workload.append(scenario)

    return workload


def make_action(scenario):
    kind, failures_before_success = scenario
    state = {"calls": 0}

    def action():
        state["calls"] += 1

        if kind == "validation":
            raise ValueError("Invalid input")

        if kind == "persistent_network":
            raise ConnectionError("Network unavailable")

        if state["calls"] <= failures_before_success:
            raise ConnectionError("Temporary network failure")

        return "success"

    return action


def run_baseline(scenario):
    action = make_action(scenario)
    attempts = 0
    status = "failed"

    for _ in range(3):
        attempts += 1

        try:
            action()
            status = "success"
            break
        except Exception:
            pass

    return status, attempts


def run_agenttrace(scenario):
    engine = RecoveryEngine(
        max_attempts=3,
        base_delay=0,
        trace_store=MemoryTraceStore()
    )

    result = engine.run(
        step_name="benchmark",
        action=make_action(scenario),
        workflow_id="benchmark"
    )

    return result["status"], result["attempts"]


workload = create_workload(100)

results = defaultdict(lambda: {
    "successes": 0,
    "attempts": 0
})

for scenario in workload:

    baseline_status, baseline_attempts = run_baseline(scenario)
    agent_status, agent_attempts = run_agenttrace(scenario)

    results["Baseline"]["successes"] += (
        baseline_status == "success"
    )
    results["Baseline"]["attempts"] += baseline_attempts

    results["AgentTrace"]["successes"] += (
        agent_status == "success"
    )
    results["AgentTrace"]["attempts"] += agent_attempts

    assert baseline_status == agent_status


print("100-Task Benchmark")
print("=" * 55)

for strategy, metrics in results.items():
    print(f"\n{strategy}")
    print("Success rate:", metrics["successes"], "%")
    print("Total attempts:", metrics["attempts"])
    print("Average attempts:", round(metrics["attempts"] / 100, 2))

saved = (
    results["Baseline"]["attempts"]
    - results["AgentTrace"]["attempts"]
)

print("\nAttempts saved:", saved)
print(
    "Attempt reduction:",
    round(
        saved / results["Baseline"]["attempts"] * 100,
        2
    ),
    "%"
)

print("\nAll paired outcomes matched.")
