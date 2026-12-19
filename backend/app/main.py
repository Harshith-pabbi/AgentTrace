from contextlib import asynccontextmanager
import os
import uuid
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# Load backend/.env without overriding environment variables set externally.
ENV_FILE = Path(__file__).resolve().parents[1] / ".env"
load_dotenv(dotenv_path=ENV_FILE, override=False)

from app.recovery.engine import RecoveryEngine
from app.engine.workflow import WorkflowEngine
from app.tracing.factory import (
    create_trace_store,
    close_postgres_trace_store,
    check_storage_ready,
)
from app.evaluation.trace_analytics import TraceAnalytics


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    close_postgres_trace_store()


app = FastAPI(
    title="AgentTrace",
    description="AI Workflow Reliability and Recovery Engine",
    version="0.3.0",
    lifespan=lifespan,
)


default_frontend_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]

configured_origins = os.getenv("FRONTEND_ORIGINS")

if configured_origins is None:
    allowed_origins = default_frontend_origins
else:
    allowed_origins = [
        origin.strip().rstrip("/")
        for origin in configured_origins.split(",")
        if origin.strip()
    ]

if not allowed_origins:
    raise RuntimeError(
        "FRONTEND_ORIGINS must contain at least one allowed origin"
    )

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization"],
)


class RecoveryRequest(BaseModel):
    scenario: Literal[
        "transient", "validation", "persistent_network"
    ] = "transient"

    failures_before_success: int = Field(default=1, ge=0, le=2)


class WorkflowStepRequest(BaseModel):
    name: str

    scenario: Literal[
        "transient", "validation", "persistent_network"
    ] = "transient"

    failures_before_success: int = Field(default=1, ge=0, le=2)


class WorkflowRequest(BaseModel):
    steps: list[WorkflowStepRequest] = Field(min_length=1, max_length=10)
    stop_on_failure: bool = True


def make_action(scenario: str, failures_before_success: int = 0):
    state = {"failures": 0}

    def action():
        if scenario == "validation":
            raise ValueError("Simulated non-retryable validation error")

        if scenario == "persistent_network":
            raise ConnectionError("Simulated persistent network failure")

        if state["failures"] < failures_before_success:
            state["failures"] += 1
            raise TimeoutError("Simulated transient timeout")

        return {
            "message": "Action completed successfully",
            "scenario": scenario,
        }

    return action


@app.get("/")
def home():
    return {
        "message": "Welcome to AgentTrace",
        "status": "running",
        "docs": "/docs",
    }


@app.get("/health")
def health():
    return {"status": "healthy", "service": "AgentTrace"}



@app.get("/ready")
def readiness():
    try:
        ready = check_storage_ready()

        if not ready:
            raise HTTPException(
                status_code=503,
                detail="Storage is not ready",
            )

        return {
            "status": "ready",
            "service": "AgentTrace",
            "storage": "available",
        }

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Storage is unavailable",
        )


@app.post("/demo/recovery")
def demo_recovery(request: RecoveryRequest):
    trace_store = create_trace_store()

    engine = RecoveryEngine(
        max_attempts=3,
        base_delay=0.1,
        trace_store=trace_store,
    )

    action = make_action(
        request.scenario,
        request.failures_before_success,
    )

    workflow_id = str(uuid.uuid4())
    return engine.run(
        step_name="demo_recovery",
        action=action,
        workflow_id=workflow_id,
    )


@app.post("/demo/workflow")
def demo_workflow(request: WorkflowRequest):
    trace_store = create_trace_store()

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
        trace_store=trace_store,
    )

    return engine.run_workflow(
        workflow=workflow,
        stop_on_failure=request.stop_on_failure,
    )


@app.get("/traces")
def get_execution_traces(
    workflow_id: str | None = None,
    step_name: str | None = None,
    event_type: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
):
    trace_store = create_trace_store()

    total, page = trace_store.query_events_page(
        workflow_id=workflow_id,
        step_name=step_name,
        event_type=event_type,
        limit=limit,
        offset=offset,
    )

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "count": len(page),
        "filters": {
            "workflow_id": workflow_id,
            "step_name": step_name,
            "event_type": event_type,
        },
        "events": page,
    }


@app.get("/analytics")
def get_execution_analytics():
    trace_store = create_trace_store()
    events = trace_store.read_events()

    analytics = TraceAnalytics()
    summary = analytics.summarize(events)

    return {
        "source": "persisted_trace_store",
        "metrics": summary,
    }
