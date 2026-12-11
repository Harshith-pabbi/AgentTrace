
from app.recovery.engine import RecoveryEngine


def permanent_failure():
    raise ValueError("Invalid input validation")


engine = RecoveryEngine(
    max_attempts=3,
    base_delay=0.2
)

result = engine.run(
    "validation_test",
    permanent_failure
)

print(result)
