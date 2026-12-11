
import time


class BudgetController:

    def __init__(
        self,
        max_total_attempts=10,
        max_execution_seconds=60
    ):
        self.max_total_attempts = max_total_attempts
        self.max_execution_seconds = max_execution_seconds

        self.total_attempts = 0
        self.start_time = time.monotonic()

    def can_execute(self):

        elapsed = time.monotonic() - self.start_time

        if self.total_attempts >= self.max_total_attempts:
            return False

        if elapsed >= self.max_execution_seconds:
            return False

        return True

    def record_attempt(self):
        self.total_attempts += 1

    def remaining_time(self):
        elapsed = time.monotonic() - self.start_time

        return max(
            0,
            self.max_execution_seconds - elapsed
        )

    def get_status(self):
        return {
            "total_attempts": self.total_attempts,
            "max_total_attempts": self.max_total_attempts,
            "remaining_time_seconds": round(
                self.remaining_time(), 2
            ),
            "budget_available": self.can_execute()
        }
