import time
import uuid
from datetime import datetime, timezone
from typing import Callable


class ExecutionEngine:

    def __init__(self):
        self.execution_logs = []

    def execute(
        self,
        step_name: str,
        action: Callable,
        *args,
        workflow_id: str = None,
        **kwargs
    ) -> dict:

        execution_id = str(uuid.uuid4())
        start_time = datetime.now(timezone.utc)
        start_clock = time.perf_counter()

        try:
            result = action(*args, **kwargs)
            status = "success"
            error = None

        except Exception as exception:
            result = None
            status = "failed"

            error = {
                "type": type(exception).__name__,
                "message": str(exception)
            }

            # Preserve only explicitly supported diagnostic metadata.
            for attribute in (
                "error_type",
                "status_code",
                "retry_after",
                "method",
                "retry_safe",
            ):
                value = getattr(exception, attribute, None)
                if value is not None:
                    error[attribute] = value

        end_clock = time.perf_counter()
        end_time = datetime.now(timezone.utc)

        execution_record = {
            "execution_id": execution_id,
            "workflow_id": workflow_id,
            "step_name": step_name,
            "status": status,
            "result": result,
            "error": error,
            "started_at": start_time.isoformat(),
            "finished_at": end_time.isoformat(),
            "latency_ms": round(
                (end_clock - start_clock) * 1000, 2
            )
        }

        self.execution_logs.append(execution_record)

        return execution_record
