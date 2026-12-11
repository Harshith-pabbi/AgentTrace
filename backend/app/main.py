
from typing import Literal

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.recovery.engine import RecoveryEngine
from app.engine.workflow import WorkflowEngine


app = FastAPI(
    title="AgentTrace",
    description="AI Workflow Reliability and Recovery Engine",
    version="0.3.0",
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# -------------------------
# Request Models
# -------------------------

class RecoveryRequest(BaseModel):
    scenario: Literal[
        "transient",
        "validation",
        "persistent_network"
    ] = "transient"

    failures_before_success: int = Field(
        default=1,
        ge=0,
        le=2,
    )


class WorkflowStepRequest(BaseModel):
    name: str

    scenario: Literal[
        "transient",
        "validation",
        "persistent_network"
    ] = "transient"

    failures_before_success: int = Field(
        default=1,
        ge=0,
        le=2,
    )


class WorkflowRequest(BaseModel):
    steps: list[WorkflowStepRequest] = Field(
        min_length=1,
        max_length=10,
    )

    stop_on_failure: bool = True


# -------------------------
# Demo Action Factory
# -------------------------

def make_action(
    scenario: str,
    failures_before_success: int = 0,
):
    state = {"failures": 0}

    def action():
        if scenario == "validation":
            raise ValueError(
                "Simulated non-retryable validation error"
            )

        if scenario == "persistent_network":
            raise ConnectionError(
                "Simulated persistent network failure"
            )

        if state["failures"] < failures_before_success:
            state["failures"] += 1

            raise TimeoutError(
                "Simulated transient timeout"
            )

        return {
            "message": "Action completed successfully",
            "scenario": scenario,
        }

    return action


# -------------------------
# Basic Routes
# -------------------------

@app.get("/")
def home():
    return {
        "message": "Welcome to AgentTrace",
        "status": "running",
        "docs": "/docs",
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "service": "AgentTrace",
    }


# -------------------------
# Recovery Demo
# -------------------------

@app.post("/demo/recovery")
def demo_recovery(request: RecoveryRequest):
    engine = RecoveryEngine(
        max_attempts=3,
        base_delay=0.1,
    )

    action = make_action(
        request.scenario,
        request.failures_before_success,
    )

    result = engine.run(
        step_name="demo_recovery",
        action=action,
    )

    return result


# -------------------------
# Workflow Demo
# -------------------------

@app.post("/demo/workflow")
def demo_workflow(request: WorkflowRequest):

    workflow = [
        {
            "name": step.name,
            "action": make_action(
                step.scenario,
                step.failures_before_success,
            ),
        }
        for step in request.steps
    ]

    engine = WorkflowEngine(
        max_attempts=3,
        base_delay=0.1,
    )

    result = engine.run_workflow(
        workflow=workflow,
        stop_on_failure=request.stop_on_failure,
    )

    return result
