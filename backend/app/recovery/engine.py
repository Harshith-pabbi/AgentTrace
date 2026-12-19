import time
import uuid

from app.engine.executor import ExecutionEngine
from app.diagnosis.classifier import FailureClassifier
from app.recovery.budget import BudgetController
from app.tracing.event import create_event
from app.tracing.storage import TraceStore


class RecoveryEngine:

    def __init__(
        self,
        max_attempts=3,
        base_delay=1,
        budget=None,
        trace_store=None
    ):
        self.executor = ExecutionEngine()
        self.classifier = FailureClassifier()
        self.max_attempts = max_attempts
        self.base_delay = base_delay
        self.budget = budget or BudgetController()
        self.trace_store = trace_store or TraceStore()

    def run(
        self,
        step_name,
        action,
        *args,
        workflow_id=None,
        **kwargs
    ):
        step_id = str(uuid.uuid4())

        attempts = 0
        diagnosis = None
        result = None

        attempt_history = []
        events = []

        trace_persistence_status = "pending"
        trace_persistence_error = None

        def emit(event_type, details=None):
            events.append(
                create_event(
                    workflow_id=workflow_id,
                    step_name=step_name,
                    event_type=event_type,
                    details=details,
                    step_id=step_id
                )
            )

        def persist_events():
            nonlocal trace_persistence_status
            nonlocal trace_persistence_error

            try:
                self.trace_store.append_events(events)
                trace_persistence_status = "persisted"

            except Exception as exc:
                trace_persistence_status = "failed"
                trace_persistence_error = {
                    "type": type(exc).__name__,
                    "message": str(exc)
                }

        def build_response(status):
            return {
                "step_id": step_id,
                "workflow_id": workflow_id,
                "step_name": step_name,
                "status": status,
                "attempts": attempts,
                "recovered": status == "success" and attempts > 1,
                "diagnosis": diagnosis,
                "execution": result,
                "attempt_history": attempt_history,
                "events": events,
                "budget": self.budget.get_status(),
                "trace_persistence_status": trace_persistence_status,
                "trace_persistence_error": trace_persistence_error
            }

        emit("step_started")

        while attempts < self.max_attempts:

            if not self.budget.can_execute():
                emit(
                    "budget_exhausted",
                    self.budget.get_status()
                )
                break

            self.budget.record_attempt()
            attempts += 1

            emit(
                "attempt_started",
                {"attempt": attempts}
            )

            result = self.executor.execute(
                step_name,
                action,
                *args,
                workflow_id=workflow_id,
                **kwargs
            )

            attempt_history.append(result)

            if result["status"] == "success":

                emit(
                    "recovered" if attempts > 1 else "step_succeeded",
                    {"attempt": attempts}
                )

                persist_events()

                return build_response("success")

            error = result["error"]

            emit(
                "attempt_failed",
                {
                    "attempt": attempts,
                    "error_type": error["type"],
                    "error_message": error["message"]
                }
            )

            diagnosis = self.classifier.classify(
                error["type"],
                error["message"],
                status_code=error.get("status_code"),
                retry_after=error.get("retry_after"),
                method=error.get("method"),
                retry_safe=error.get("retry_safe"),
                structured_error_type=error.get("error_type"),
            )

            emit("failure_diagnosed", diagnosis)

            if not diagnosis["retryable"]:
                emit(
                    "recovery_stopped",
                    {"reason": "non_retryable"}
                )
                break

            if attempts >= self.max_attempts:
                emit(
                    "recovery_stopped",
                    {"reason": "max_attempts"}
                )
                break

            delay = self.base_delay * (2 ** (attempts - 1))
            remaining = self.budget.remaining_time()

            if remaining <= 0:
                emit(
                    "budget_exhausted",
                    self.budget.get_status()
                )
                break

            actual_delay = min(delay, remaining)

            emit(
                "retry_scheduled",
                {
                    "next_attempt": attempts + 1,
                    "delay_seconds": actual_delay
                }
            )

            time.sleep(actual_delay)

        emit("step_failed")

        persist_events()

        return build_response("failed")
