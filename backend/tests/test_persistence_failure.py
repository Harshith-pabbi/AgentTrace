from app.recovery.engine import RecoveryEngine


class BrokenTraceStore:

    def append_events(self, events):
        raise OSError("Trace storage unavailable")


engine = RecoveryEngine(
    max_attempts=1,
    base_delay=0,
    trace_store=BrokenTraceStore()
)

result = engine.run(
    step_name="test_action",
    action=lambda: "success"
)

print("Execution status:", result["status"])
print("Result:", result["execution"]["result"])
print("Trace persistence:", result["trace_persistence_status"])
print("Persistence error:", result["trace_persistence_error"])

assert result["status"] == "success"
assert result["trace_persistence_status"] == "failed"
assert result["trace_persistence_error"]["type"] == "OSError"

print("All assertions passed.")
