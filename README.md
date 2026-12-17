# AgentTrace

**A bounded-recovery and observability engine for multi-step AI workflows.**

AgentTrace demonstrates how a workflow runner can classify execution failures, decide whether retry is appropriate, enforce attempt/time budgets, and persist structured execution traces for later analysis.

The current project is an engineering prototype. Its demo API scenarios are simulated; a separate allowlisted HTTP GET adapter provides a narrow real-service integration. It is not a production autonomous-agent platform.

## Problem

A multi-step AI workflow can fail because of timeouts, transient network problems, rate limits, invalid inputs, or unavailable dependencies. Blindly retrying every failure can waste time and resources, while stopping immediately can make recoverable workflows unnecessarily fragile.

AgentTrace separates execution, diagnosis, recovery policy, budget enforcement, and trace persistence into distinct components.

## Implemented capabilities

- Multi-step workflow orchestration.
- Execution records with status, error details, timestamps, and latency.
- Failure classification for network, timeout, rate-limit, authentication, validation, and unknown failures.
- Retry eligibility decisions based on the current classifier.
- Exponential retry delay with a configurable base delay.
- Per-step maximum attempts and a shared attempt/time budget.
- JSONL trace persistence and event querying.
- Trace analytics for attempts, failed attempts, recovered steps, failed steps, and recovery success rate.
- FastAPI endpoints for simulated recovery and workflow scenarios.
- Allowlisted HTTP GET tool adapter with request timeouts and redirects disabled.
- HTTP failure classification: retry rate limits and 5xx responses; stop on ordinary 4xx responses.
- Isolated pytest suite for the HTTP adapter, failure classifier, and recovery engine.
- GitHub Actions CI workflow for backend tests.
- React + Vite dashboard.

## Architecture

```mermaid
flowchart TD
    U[React dashboard / API client] --> API[FastAPI]
    API --> W[Workflow Engine]
    W --> E[Execution Engine]
    E -->|failure details| C[Failure Classifier]
    C --> R[Recovery Engine]
    R --> B[Budget Controller]
    R -->|retry when allowed| E
    W --> T[Trace Store]
    R --> T
    T --> A[Trace Analytics]
    A --> API
    API --> U
```

### Recovery flow

1. A workflow step is executed.
2. The execution engine captures success or structured error information.
3. On failure, the classifier assigns a category, severity, retryability, and recommended action.
4. The recovery engine checks retry limits and the shared budget.
5. If retry is allowed, it waits using an exponential delay and executes the step again.
6. Events are persisted to JSONL, and analytics summarize workflow outcomes.

### Core modules

| Module | Responsibility |
|---|---|
| `engine/workflow.py` | Coordinates ordered workflow steps |
| `engine/executor.py` | Runs an action and captures execution metadata |
| `diagnosis/classifier.py` | Maps errors to categories and retryability |
| `recovery/engine.py` | Applies bounded recovery policy |
| `recovery/budget.py` | Enforces total attempt and elapsed-time limits |
| `tracing/event.py` | Creates structured trace events |
| `tracing/storage.py` | Appends, reads, and filters JSONL events |
| `evaluation/trace_analytics.py` | Aggregates recovery and execution metrics |
| `main.py` | Exposes the FastAPI API |

## Technology

| Area | Technology |
|---|---|
| Backend | Python, FastAPI, Pydantic, Uvicorn |
| Frontend | React, Vite, JavaScript |
| Persistence | JSON Lines (JSONL) |
| Testing | pytest, HTTPX MockTransport |
| Development | Git, PowerShell, npm |

## Repository structure

```text
AgentTrace/
├── backend/
│   ├── app/
│   │   ├── diagnosis/
│   │   ├── engine/
│   │   ├── evaluation/
│   │   ├── recovery/
│   │   ├── tracing/
│   │   └── main.py
│   ├── data/traces/
│   ├── tests/
│   └── requirements.txt
├── docs/screenshots/dashboard.png
├── frontend/
│   ├── src/
│   ├── package.json
│   └── package-lock.json
└── README.md
```

## Setup (Windows PowerShell)

### Prerequisites

- Python 3.10 or newer
- Node.js and npm
- Git

### 1. Clone

```powershell
git clone https://github.com/Harshith-pabbi/AgentTrace.git
cd AgentTrace
```

### 2. Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 3. Start the API

From the `backend/` directory:

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8001 --reload
```

- API root: http://127.0.0.1:8001/
- Health check: http://127.0.0.1:8001/health
- Interactive API docs: http://127.0.0.1:8001/docs

### 4. Start the frontend

Open a second terminal at the repository root:

```powershell
cd frontend
npm ci
npm run dev
```

The Vite development server is normally available at http://localhost:5173. Keep both terminals running while using the application.

### 5. Build and lint the frontend

From `frontend/`:

```powershell
npm run lint
npm run build
```

## API examples

The current API provides:

- `GET /` – service information.
- `GET /health` – health check.
- `POST /demo/recovery` – run one simulated recovery scenario.
- `POST /demo/workflow` – run a multi-step simulated workflow.

Interactive schemas are available at `http://127.0.0.1:8001/docs`.

Example recovery request:

```json
{
  "scenario": "transient",
  "failures_before_success": 1
}
```

Supported scenario values are `transient`, `validation`, and `persistent_network`. These demo endpoints deliberately simulate failures. The separate `HttpGetTool` adapter below is the real HTTP integration; it is currently a Python component, not an additional public API route.

## Real HTTP tool integration

The backend includes `app.tools.http_get.HttpGetTool`, a callable HTTP GET adapter intended to run inside the existing recovery engine.

```python
from app.recovery.engine import RecoveryEngine
from app.tools.http_get import HttpGetTool

with HttpGetTool(
    allowed_hosts=["api.github.com"],
    timeout_seconds=4.0,
) as http_tool:
    engine = RecoveryEngine(max_attempts=3, base_delay=0.5)
    result = engine.run(
        step_name="read_public_api",
        action=http_tool.get,
        url="https://api.github.com/repos/psf/requests",
    )
    print(result["status"], result["attempts"], result["execution"])
```

Safety boundaries:
- Only GET is implemented. Do not wrap non-idempotent POST/PUT/PATCH operations in automatic retries without idempotency keys and a server-side deduplication contract.
- Every host must be explicitly allowlisted. The adapter rejects embedded URL credentials and non-HTTP(S) URLs.
- Request timeouts are explicit and redirects are disabled to prevent redirect-based allowlist bypass.
- HTTP 429 and 5xx failures are classified as retryable; ordinary 4xx responses are not. Retry-After handling and jitter are not implemented yet.
- This is a reusable Python adapter, not a new public FastAPI endpoint.

## Automated tests and CI

The new isolated pytest suite lives in `backend/tests/unit/`. It uses HTTPX `MockTransport`, so tests do not depend on live external services.

Run locally from `backend/`:

```powershell
python -m pip install -r requirements.txt
python -m pytest -q
```

The existing `backend/tests/` root also contains older executable demo scripts. They are intentionally excluded from pytest collection because several execute actions and write trace files during import.

GitHub Actions runs the isolated backend pytest suite on pushes to `main` and feature branches, and on pull requests targeting `main`. The workflow is in `.github/workflows/ci.yml`.

## Dashboard

A dashboard screenshot is available at [docs/screenshots/dashboard.png](docs/screenshots/dashboard.png). The frontend is a local React/Vite application; the repository does not currently provide a hosted public demo.

## Design decisions

- **Separate diagnosis from execution:** failure classification does not itself execute a retry.
- **Bound retries:** per-step attempts and a shared attempt/time budget limit repeated work.
- **Record trace events:** recovery decisions can be inspected rather than hidden in console output.
- **Keep the prototype deterministic:** the API exposes controlled simulated scenarios so behavior can be demonstrated consistently.

## Known limitations

- The demo API routes still use simulated actions; the new HTTP GET adapter is a separate callable integration component.
- The classifier is rule-based; it is not an LLM-based diagnosis model.
- Retry delay uses exponential growth but does not yet add jitter.
- JSONL storage is suitable for a local prototype, not concurrent distributed workloads.
- Authentication, authorization, multi-tenant isolation, distributed workers, and production monitoring are not implemented.
- The legacy scenario scripts are not yet converted into automated pytest tests; the new pytest suite covers the adapter, classifier, and core recovery paths.
- Recovery effectiveness has not been benchmarked on a representative real-world workload.

## Roadmap

1. Expand pytest coverage to workflow orchestration, persistence failures, trace storage, and analytics.
2. Add Retry-After support and jitter for retryable HTTP responses.
3. Add safe write-operation support only with idempotency keys and explicit server guarantees.
4. Add per-workflow cost and latency budgets.
5. Add persistent storage options and operational observability.
6. Evaluate recovery policies on reproducible workload datasets.

## Author

**Harshith Pabbi**  
Aspiring AI Engineer | AI Systems | Workflow Reliability | Backend Engineering

- GitHub: https://github.com/Harshith-pabbi
- Repository: https://github.com/Harshith-pabbi/AgentTrace

**Project status:** Local prototype with simulated FastAPI scenarios, a separately callable allowlisted HTTP GET adapter, bounded recovery, JSONL traces, pytest coverage, GitHub Actions CI, analytics, and a React dashboard. Production capabilities are not claimed.
