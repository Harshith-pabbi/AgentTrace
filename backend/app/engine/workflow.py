import uuid

from app.recovery.engine import RecoveryEngine
from app.recovery.budget import BudgetController


class WorkflowEngine:

    def __init__(
        self,
        max_attempts=3,
        base_delay=0.2,
        max_total_attempts=10,
        max_execution_seconds=60,
        trace_store=None,
    ):
        self.budget = BudgetController(
            max_total_attempts=max_total_attempts,
            max_execution_seconds=max_execution_seconds,
        )

        self.recovery_engine = RecoveryEngine(
            max_attempts=max_attempts,
            base_delay=base_delay,
            budget=self.budget,
            trace_store=trace_store,
        )

    def run_workflow(
        self,
        workflow: list,
        stop_on_failure: bool = True,
    ):
        workflow_id = str(uuid.uuid4())
        workflow_results = []

        for step in workflow:
            result = self.recovery_engine.run(
                step["name"],
                step["action"],
                workflow_id=workflow_id,
            )

            workflow_results.append(result)

            if result["status"] == "failed" and stop_on_failure:
                break

        return {
            "workflow_id": workflow_id,
            "workflow_status": (
                "failed"
                if any(
                    result["status"] == "failed"
                    for result in workflow_results
                )
                else "completed"
            ),
            "total_steps": len(workflow),
            "executed_steps": len(workflow_results),
            "budget": self.budget.get_status(),
            "results": workflow_results,
        }
