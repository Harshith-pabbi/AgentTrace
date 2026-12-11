
from app.engine.executor import ExecutionEngine


def successful_action():
    return "Task completed"


def failing_action():
    raise ValueError("Simulated tool failure")


engine = ExecutionEngine()

print(engine.execute("success_test", successful_action))
print(engine.execute("failure_test", failing_action))

print("\nExecution Logs:")
print(engine.execution_logs)
