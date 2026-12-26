# AgentTrace

**A Bounded-Recovery and Observability Engine for AI Workflows**

AgentTrace is an AI workflow reliability engineering project that demonstrates how multi-step workflows can detect execution failures, classify errors, apply controlled recovery strategies, enforce execution budgets, and persist structured traces for observability.

It combines a Python/FastAPI backend, React dashboard, PostgreSQL persistence, and a Go-based egress gateway.

> **Project scope:** AgentTrace is an engineering prototype with simulated workflow scenarios and a separately implemented HTTP tool integration. It is not a production autonomous-agent platform.

## Key Features

- Multi-step workflow orchestration.
- Structured execution records and error metadata.
- Rule-based failure classification.
- Retry eligibility and recovery decisions.
- Exponential backoff and HTTP `Retry-After` handling.
- Bounded retries using attempt and time budgets.
- HTTP request safety checks and idempotency-aware retry behaviour.
- JSONL and PostgreSQL trace persistence.
- Trace filtering, pagination, and analytics.
- FastAPI endpoints and interactive API documentation.
- React-based workflow and recovery dashboard.
- Go egress proxy with authentication and hostname allowlisting.
- Automated backend and Go tests through GitHub Actions.

## Architecture

```mermaid
flowchart TD
    UI[React Dashboard] --> API[FastAPI Backend]
    API --> WF[Workflow Engine]
    WF --> EX[Execution Engine]
    EX --> FC[Failure Classifier]
    FC --> RE[Recovery Engine]
    RE --> BC[Budget Controller]
    RE --> EX
    WF --> TS[Trace Store]
    RE --> TS
    TS --> PG[(PostgreSQL)]
    TS --> JL[JSONL Storage]
    API --> AN[Trace Analytics]
    AN --> UI
    EX --> HT[HTTP Tool]
    HT -. Optional proxy routing .-> GW[Go Egress Gateway]
```

## Technology Stack

| Layer | Technology |
|---|---|
| Backend | Python, FastAPI, Pydantic |
| Frontend | React, Vite, JavaScript |
| Database | PostgreSQL |
| Local trace storage | JSONL |
| Database driver | Psycopg |
| HTTP integration | HTTPX |
| Egress gateway | Go |
| Testing | Pytest, HTTPX MockTransport, Go testing |
| CI | GitHub Actions |
| Backend hosting | Render |
| Database hosting | Neon |
| Frontend hosting | Vercel |

## Core Components

| Component | Responsibility |
|---|---|
| WorkflowEngine | Coordinates multiple workflow steps |
| ExecutionEngine | Executes actions and captures execution details |
| FailureClassifier | Classifies failures and determines retry eligibility |
| RecoveryEngine | Controls retries and recovery decisions |
| BudgetController | Enforces total attempts and elapsed-time limits |
| HTTPTool | Performs restricted HTTP requests and captures structured failures |
| TraceStore | Persists and queries execution events |
| PostgresTraceStore | Stores trace events in PostgreSQL |
| TraceAnalytics | Calculates workflow and recovery metrics |
| Go Egress Gateway | Authenticated, hostname-restricted outbound CONNECT proxy |

## Recovery Workflow

1. A workflow step starts execution.
2. ExecutionEngine records the attempt and captures its result.
3. Failed execution is passed to FailureClassifier.
4. The classifier identifies the failure category and retry eligibility.
5. RecoveryEngine checks the attempt and time budgets.
6. If eligible, the recovery engine schedules a retry using the configured delay policy.
7. HTTP Retry-After metadata is considered when available.
8. Execution events are persisted.
9. TraceAnalytics calculates recovery and execution metrics.

## HTTP Tool Integration

AgentTrace includes a restricted HTTP tool that supports GET and POST requests.

Implemented safeguards include:

- HTTPS-only destination validation.
- Explicit hostname allowlisting.
- Public IP address validation.
- Request timeout limits.
- Maximum response size.
- Redirects disabled.
- Restricted request methods and headers.
- Retry-safety metadata.
- POST retry eligibility only when an Idempotency-Key is supplied.
- Optional authenticated egress proxy configuration.

The repository also includes HTTP workflow integration tests using a mocked transport. These verify the actual HTTP tool and workflow recovery interaction without depending on an external API.

## Egress Gateway

The Go gateway provides an optional outbound HTTPS CONNECT proxy.

Its implemented controls include:

- Basic proxy authentication.
- Approved hostname allowlisting.
- DNS resolution and public IP validation.
- Direct dialing to validated IP addresses.
- Restricted CONNECT port.
- Rejection of unsafe destinations.

The gateway is a separately runnable component. Its existence does not mean all backend traffic is automatically routed through it; proxy configuration is required.

## API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/` | Service information |
| GET | `/health` | Application health |
| GET | `/ready` | Storage readiness |
| POST | `/demo/recovery` | Execute a simulated recovery scenario |
| POST | `/demo/workflow` | Execute a simulated multi-step workflow |
| GET | `/traces` | Retrieve filtered and paginated trace events |
| GET | `/analytics` | Retrieve persisted execution analytics |
| GET | `/docs` | Interactive Swagger documentation |

### Example recovery request

```json
{
  "scenario": "transient",
  "failures_before_success": 1
}
```

Supported demo scenarios:

- `transient`
- `validation`
- `persistent_network`

These demo scenarios intentionally simulate failures for repeatable demonstrations. They are not live external service calls.

## Repository Structure

```text
AgentTrace/
├── .github/
│   └── workflows/
│       └── ci.yml
├── backend/
│   ├── app/
│   │   ├── diagnosis/
│   │   ├── engine/
│   │   ├── evaluation/
│   │   ├── recovery/
│   │   ├── tools/
│   │   └── tracing/
│   ├── migrations/
│   ├── tests/
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   └── run_migrations.py
├── frontend/
│   ├── src/
│   ├── package.json
│   └── package-lock.json
├── gateway/
│   ├── main.go
│   ├── go.mod
│   └── go.sum
├── render.yaml
└── README.md
```

## Local Development Setup

### Prerequisites

- Python 3.11
- Node.js and npm
- Go version compatible with `gateway/go.mod`
- PostgreSQL for database integration tests
- Git

### 1. Clone the repository

```powershell
git clone https://github.com/Harshith-pabbi/AgentTrace.git
cd AgentTrace
```

### 2. Backend setup

```powershell
cd backend

python -m venv .venv
.\.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
pip install -r requirements-dev.txt
```

### 3. Configure backend environment

Create `backend/.env` for local configuration if required.

Example:

```env
TRACE_STORAGE_BACKEND=jsonl
FRONTEND_ORIGINS=http://localhost:5173
```

For PostgreSQL:

```env
TRACE_STORAGE_BACKEND=postgres
DATABASE_URL=postgresql://USER:PASSWORD@localhost:5432/agenttrace
DB_POOL_MIN_SIZE=1
DB_POOL_MAX_SIZE=5
DB_POOL_TIMEOUT=10
```

Use your own local database credentials. Do not commit `.env` or production secrets.

### 4. Run database migration

From `backend/`:

```powershell
python run_migrations.py
```

This requires `DATABASE_URL` to be configured.

### 5. Start backend

From `backend/`:

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8001 --reload
```

Backend:

- http://127.0.0.1:8001
- http://127.0.0.1:8001/health
- http://127.0.0.1:8001/ready
- http://127.0.0.1:8001/docs

### 6. Start frontend

Open a separate terminal:

```powershell
cd frontend

npm ci
npm run dev
```

Frontend:

http://localhost:5173

For a local production build:

```powershell
npm run lint
npm run build
```

### 7. Test the Go gateway

From the repository root:

```powershell
cd gateway

go test ./...
go build -o agenttrace-egress.exe .
```

The gateway requires its runtime configuration before it can serve proxy traffic.

## Testing

### Backend tests

Run from `backend/` with the virtual environment activated:

```powershell
python -m pytest -q
```

PostgreSQL integration tests require a dedicated test database configured through:

```powershell
$env:AGENTTRACE_TEST_DATABASE_URL = "postgresql://USER:PASSWORD@localhost:5432/agenttrace_test"
```

Do not point integration tests at the production database.

### Frontend checks

From `frontend/`:

```powershell
npm ci
npm run lint
npm run build
```

### Go checks

From `gateway/`:

```powershell
go test ./...
go build -o agenttrace-egress.exe .
```

### Continuous Integration

GitHub Actions runs:

- Backend tests with a PostgreSQL service.
- Database migration setup.
- Go gateway tests.
- Go gateway build.

The actual GitHub Actions result should be checked after pushing the final changes.

## Deployment

The intended hosting arrangement is:

| Service | Platform |
|---|---|
| React frontend | Vercel |
| FastAPI backend | Render |
| PostgreSQL | Neon |

### Backend environment variables

Configure these in the Render service:

```env
TRACE_STORAGE_BACKEND=postgres
DATABASE_URL=<Neon PostgreSQL connection string>
FRONTEND_ORIGINS=<Vercel production origin>
DB_POOL_MIN_SIZE=1
DB_POOL_MAX_SIZE=5
DB_POOL_TIMEOUT=10
```

The Render configuration also uses the Python version specified in `render.yaml` and starts the service after running database migrations.

### Frontend environment variable

Configure this in Vercel:

```env
VITE_API_URL=https://YOUR-RENDER-SERVICE.onrender.com
```

Use the actual deployed Render service URL. Redeploy the frontend after changing build-time environment variables.

### Deployment verification

After deployment, verify:

1. Render service starts successfully.
2. `/health` returns a healthy response.
3. `/ready` confirms database readiness.
4. `/docs` loads.
5. Vercel frontend loads.
6. Browser requests to the backend succeed without CORS errors.
7. Recovery and workflow demos execute.
8. Trace events appear in the execution trace view.
9. Analytics reflect persisted events.
10. Trace data remains available after a backend restart.

Render Free services may sleep when idle, so the first request can be slower.

## Engineering Decisions

**Separation of responsibilities:** Execution, classification, recovery, budget enforcement, and persistence are implemented as separate components.

**Bounded retries:** Retry attempts and execution time are constrained by a shared budget.

**Retry safety:** HTTP retries depend on method and idempotency metadata rather than blindly retrying every request.

**Persistence:** PostgreSQL supports deployed trace storage, while JSONL supports lightweight local development.

**Deterministic demonstrations:** Simulated API scenarios make recovery behaviour reproducible.

## Current Limitations

- Demo API endpoints use simulated actions.
- Failure classification is rule-based, not LLM-based.
- The project does not yet provide production-grade authentication or multi-tenant access control.
- JSONL storage is intended for local prototype use, not distributed concurrent workloads.
- The Go gateway is a separately configured component.
- Recovery effectiveness has not been benchmarked against a representative production workload.
- Deployment and external infrastructure availability depend on the selected hosting providers.

## Future Improvements

- More real external tool adapters.
- Configurable recovery policies.
- Retry jitter and advanced backoff strategies.
- Stronger API authentication and rate limiting.
- Distributed execution and worker coordination.
- Production metrics and alerting.
- Reproducible recovery-policy benchmarks.

## Author

**Harshith Pabbi**

AI Engineering | Backend Systems | Workflow Reliability

- GitHub: https://github.com/Harshith-pabbi
- Project repository: https://github.com/Harshith-pabbi/AgentTrace

---

**Project status:** Engineering prototype with workflow orchestration, bounded recovery, HTTP tool integration, trace persistence, analytics, React dashboard, Go egress gateway, and automated test infrastructure.