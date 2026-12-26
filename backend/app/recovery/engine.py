
import time
import uuid
import math
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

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
        trace_store=None,
        max_retry_after_seconds=30,
    ):
        if (
            isinstance(max_retry_after_seconds, bool)
            or not isinstance(max_retry_after_seconds, (int, float))
        ):
            raise ValueError(
                "max_retry_after_seconds must be a finite non-negative number"
            )

        try:
            is_finite = math.isfinite(max_retry_after_seconds)
        except OverflowError:
            is_finite = False

        if not is_finite or max_retry_after_seconds < 0:
            raise ValueError(
                "max_retry_after_seconds must be a finite non-negative number"
            )

        self.executor = ExecutionEngine()
        self.classifier = FailureClassifier()
        self.max_attempts = max_attempts
        self.base_delay = base_delay
        self.max_retry_after_seconds = max_retry_after_seconds
        self.budget = budget or BudgetController()
        self.trace_store = trace_store or TraceStore()

    @staticmethod
    def _parse_retry_after(value):
        if value is None:
            return None

        value = str(value).strip()

        if not value:
            return None

        try:
            seconds = float(value)

            if math.isfinite(seconds) and seconds >= 0:
                return seconds

            return None

        except ValueError:
            pass

        try:
            retry_date = parsedate_to_datetime(value)

            if retry_date.tzinfo is None:
                retry_date = retry_date.replace(
                    tzinfo=timezone.utc
                )

            seconds = (
                retry_date - datetime.now(timezone.utc)
            ).total_seconds()

            return max(0.0, seconds)

        except (TypeError, ValueError, OverflowError):
            return None

    def run(
        self,
        step_name,
        action,
        *args,
        workflow_id=None,
        **kwargs,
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
                    step_id=step_id,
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
                    "message": str(exc),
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
                "trace_persistence_error": trace_persistence_error,
            }

        emit("step_started")

        while attempts < self.max_attempts:

            if not self.budget.can_execute():
                emit(
                    "budget_exhausted",
                    self.budget.get_status(),
                )
                break

            self.budget.record_attempt()
            attempts += 1

            emit(
                "attempt_started",
                {"attempt": attempts},
            )

            result = self.executor.execute(
                step_name,
                action,
                *args,
                workflow_id=workflow_id,
                **kwargs,
            )

            attempt_history.append(result)

            if result["status"] == "success":
                emit(
                    "recovered" if attempts > 1 else "step_succeeded",
                    {"attempt": attempts},
                )

                persist_events()
                return build_response("success")

            error = result["error"]

            emit(
                "attempt_failed",
                {
                    "attempt": attempts,
                    "error_type": error["type"],
                    "error_message": error["message"],
                },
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
                    {"reason": "non_retryable"},
                )
                break

            if attempts >= self.max_attempts:
                emit(
                    "recovery_stopped",
                    {"reason": "max_attempts"},
                )
                break

            exponential_delay = (
                self.base_delay * (2 ** (attempts - 1))
            )

            retry_after = self._parse_retry_after(
                error.get("retry_after")
            )

            if retry_after is not None:
                if retry_after > self.max_retry_after_seconds:
                    emit(
                        "recovery_stopped",
                        {
                            "reason": "retry_after_exceeds_max_delay",
                            "retry_after_seconds": retry_after,
                        },
                    )
                    break

                delay = retry_after
                delay_source = "retry_after"

            else:
                delay = exponential_delay
                delay_source = "exponential_backoff"

            remaining = self.budget.remaining_time()

            if remaining <= 0 or delay >= remaining:
                emit(
                    "budget_exhausted",
                    {
                        "reason": "retry_delay_exceeds_remaining_budget",
                        "delay_seconds": delay,
                        "remaining_seconds": max(0.0, remaining),
                    },
                )
                break

            emit(
                "retry_scheduled",
                {
                    "next_attempt": attempts + 1,
                    "delay_seconds": delay,
                    "delay_source": delay_source,
                },
            )

            time.sleep(delay)

        emit("step_failed")

        persist_events()

        return build_response("failed")
