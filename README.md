# AgentTrace

### A Self-Debugging AI Workflow Reliability Engine

AgentTrace is an AI workflow reliability platform that detects failed execution steps, classifies failures, selects recovery strategies, applies bounded retries, and records execution traces for debugging and analytics.

Instead of treating every failure as terminal, AgentTrace attempts controlled recovery while respecting retry and execution budgets.

---

## Table of Contents

- [Overview](#overview)
- [Problem Statement](#problem-statement)
- [Solution](#solution)
- [Key Features](#key-features)
- [Architecture](#architecture)
- [Recovery Workflow](#recovery-workflow)
- [Failure Classification](#failure-classification)
- [Technology Stack](#technology-stack)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
- [Running the Application](#running-the-application)
- [API](#api)
- [Testing](#testing)
- [Trace Analytics](#trace-analytics)
- [Example Scenarios](#example-scenarios)
- [Limitations](#limitations)
- [Roadmap](#roadmap)
- [Author](#author)

---

## Overview

Modern AI applications often depend on multi-step workflows involving API calls, data retrieval, validation, and tool execution.

A single temporary failure can interrupt an entire workflow.

AgentTrace explores how AI-oriented workflows can become more reliable through:

- Failure classification
- Recovery strategy selection
- Controlled retry execution
- Retry budget enforcement
- Workflow orchestration
- Persistent execution traces
- Recovery analytics

## Dashboard Preview

<p align="center">
  <img src="docs/screenshots/dashboard.png" alt="AgentTrace Dashboard Preview" width="100%"/>
</p>

<p align="center">
  <em>AgentTrace — AI Workflow Reliability Dashboard</em>
</p>

The project currently provides a locally runnable prototype with a FastAPI backend and React dashboard.

---

## Problem Statement

AI-powered workflows are vulnerable to:

- Temporary network failures
- External service errors
- Invalid outputs
- Data validation failures
- Repeated execution attempts
- Unobservable recovery behavior

Naive retry mechanisms can waste time and resources by retrying failures that are unlikely to succeed.

AgentTrace separates failure diagnosis from recovery execution and tracks what happened during each attempt.

---

## Solution

AgentTrace provides a modular workflow execution and recovery system.

When an execution step fails, the system can:

1. Capture the failure.
2. Classify the failure type.
3. Determine whether recovery should be attempted.
4. Check retry and execution budgets.
5. Schedule or perform another attempt when permitted.
6. Record execution events.
7. Report the final workflow outcome.

The objective is to make workflow behavior more observable, controlled, and easier to debug.

---

## Key Features

### Failure Classification

Identifies failure categories such as network-related and validation failures.

### Controlled Recovery

Attempts recovery for eligible failures instead of blindly retrying every error.

### Retry Budget Management

Limits repeated attempts and prevents unlimited retry loops.

### Workflow Orchestration

Executes multi-step workflows and supports stopping execution after a failed step.

### Execution Trace Persistence

Records workflow events in JSONL format for later inspection.

### Trace Querying

Supports retrieving and inspecting workflow execution history.

### Trace Analytics

Summarizes execution behavior, including:

- Total events
- Workflow steps
- Attempts
- Failed attempts
- Recovered steps
- Failed steps
- Recovery success rate

### Interactive Dashboard

A React-based interface provides workflow interaction and visibility into recovery behavior.

---

## Architecture

```mermaid
flowchart TD
    U[User / Dashboard] --> API[FastAPI Backend]
    API --> W[Workflow Engine]
    W --> E[Execution Engine]
    E --> F[Failure Classifier]
    F --> R[Recovery Engine]
    R --> B[Budget Controller]
    R --> E
    W --> T[Trace Store]
    R --> T
    T --> A[Trace Analytics]
    API --> A
    API --> UI[Dashboard Response]
```

### Core Components

| Component | Responsibility |
|---|---|
| Workflow Engine | Coordinates multi-step execution |
| Execution Engine | Executes individual workflow steps |
| Failure Classifier | Categorizes execution failures |
| Recovery Engine | Controls recovery and retry behavior |
| Budget Controller | Enforces attempt and execution limits |
| Trace Store | Persists workflow events |
| Trace Analytics | Computes execution and recovery metrics |
| FastAPI | Exposes backend functionality |
| React Dashboard | Provides an interactive user interface |

---

## Recovery Workflow

```mermaid
flowchart TD
    A[Start Workflow Step] --> B[Execute Step]
    B --> C{Successful?}
    C -->|Yes| D[Record Success]
    C -->|No| E[Classify Failure]
    E --> F{Recoverable?}
    F -->|No| G[Record Terminal Failure]
    F -->|Yes| H{Budget Available?}
    H -->|No| G
    H -->|Yes| I[Schedule Retry]
    I --> B
    D --> J[Continue Workflow]
    G --> K[Return Failure]
```

Recovery is bounded by configured retry and execution limits.

---

## Failure Classification

AgentTrace currently demonstrates failure classification with scenarios including:

| Failure Category | Typical Behavior |
|---|---|
| Network | May be eligible for retry |
| Validation | Treated as a non-retryable failure in tested scenarios |

Retry eligibility depends on the failure classification and recovery policy.

---

## Technology Stack

### Backend

- Python
- FastAPI
- Uvicorn
- Pydantic

### Frontend

- React
- Vite
- JavaScript
- CSS

### Observability and Storage

- JSONL-based trace persistence
- Trace querying
- Trace analytics

### Development

- Git
- GitHub
- Python virtual environments
- PowerShell

---

## Project Structure

```text
AgentTrace/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── execution/
│   │   ├── recovery/
│   │   ├── workflow/
│   │   ├── evaluation/
│   │   └── ...
│   ├── tests/
│   ├── data/
│   │   └── traces/
│   └── requirements.txt
│
├── frontend/
│   ├── src/
│   ├── public/
│   ├── package.json
│   └── ...
│
├── .gitignore
└── README.md
```

> Directory names may evolve as the project develops. Refer to the repository for the current implementation.

---

## Getting Started

### Prerequisites

Install:

- Python 3.11+
- Node.js
- npm
- Git

### Clone the Repository

```bash
git clone https://github.com/Harshith-pabbi/AgentTrace.git
cd AgentTrace
```

---

## Running the Application

Run the backend and frontend in separate terminals.

### 1. Backend Setup

```powershell
cd backend

python -m venv .venv

.\.venv\Scripts\Activate.ps1

pip install -r requirements.txt
```

### 2. Start the Backend

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8001 --reload
```

Backend:

http://127.0.0.1:8001

Health endpoint:

http://127.0.0.1:8001/health

API documentation:

http://127.0.0.1:8001/docs

### 3. Frontend Setup

Open another PowerShell terminal:

```powershell
cd frontend

npm install

npm run dev
```

Frontend:

http://localhost:5173

Keep both terminal sessions running while using the application.

---

## API

AgentTrace exposes backend functionality through FastAPI.

Interactive API documentation is available at:

http://127.0.0.1:8001/docs

Use the Swagger interface to inspect available routes, request schemas, and responses.

### Health Check

```http
GET /health
```

Example response:

```json
{
  "status": "healthy",
  "service": "AgentTrace"
}
```

> Confirm endpoint names and request schemas against the running Swagger documentation. This README does not invent unverified API routes.

---

## Testing

AgentTrace includes tests covering workflow execution and recovery behavior.

Areas exercised during development include:

- Workflow execution
- Recovery success and failure
- Retry budget enforcement
- Global attempt limits
- Recovery budget handling
- Event creation
- Trace persistence
- Trace querying
- Trace analytics
- Mixed workflow outcomes

Run tests from the backend directory using the test commands supported by the repository.

For example, if pytest is installed and the tests are compatible:

```powershell
python -m pytest
```

Some tests may also be runnable as Python modules:

```powershell
python -m tests.test_workflow
python -m tests.test_recovery
python -m tests.test_budget
python -m tests.test_trace_storage
python -m tests.test_trace_analytics
```

Run only modules that exist in the current checkout.

---

## Trace Analytics

AgentTrace records execution events and derives workflow-level metrics.

Example metrics include:

| Metric | Meaning |
|---|---|
| Total Events | Number of recorded trace events |
| Workflow Steps | Number of workflow steps represented |
| Attempts | Total execution attempts |
| Failed Attempts | Attempts that ended in failure |
| Recovered Steps | Steps that eventually succeeded after recovery |
| Failed Steps | Steps that ended unsuccessfully |
| Recovery Success Rate | Recovery outcome rate calculated by the analytics implementation |

These metrics help analyze execution reliability and recovery behavior.

---

## Example Scenarios

### Transient Failure

A simulated operation fails temporarily and succeeds on a subsequent attempt.

Expected behavior:

- Failure is captured.
- Recovery eligibility is evaluated.
- Retry occurs within the configured budget.
- Final success is recorded.

### Persistent Network Failure

A simulated network operation continues to fail.

Expected behavior:

- Failures are recorded.
- Retry attempts remain bounded.
- Workflow eventually reports failure when recovery limits are reached.

### Validation Failure

A simulated validation error is classified as non-retryable in the tested scenario.

Expected behavior:

- Failure is classified.
- Recovery is not repeatedly attempted.
- The step returns a failure outcome.

### Multi-Step Workflow

A workflow executes multiple steps and handles step-level failures according to its configuration.

---

## Limitations

AgentTrace is currently a portfolio and engineering prototype.

It should not yet be described as a production-grade autonomous agent platform.

Current limitations include:

- Demonstration-oriented execution scenarios
- No claim of production-scale distributed execution
- No demonstrated multi-tenant isolation
- No comprehensive authentication and authorization layer
- No demonstrated deployment-level monitoring
- Recovery policies require further evaluation on real workloads
- Reliability metrics need larger, representative datasets
- Persistence and operational behavior require further hardening

These limitations are part of the planned engineering work.

---

## Roadmap

Potential future improvements:

- Integrate real external tool execution
- Add configurable recovery policies
- Introduce exponential backoff and jitter
- Add structured failure taxonomy
- Add workflow-level cost tracking
- Improve trace visualization
- Add comprehensive automated test coverage
- Add CI pipelines
- Add Docker-based deployment
- Add production observability
- Evaluate recovery strategies on realistic workloads
- Add LLM-assisted diagnosis with bounded and auditable decisions

---

## Author

**Harshith Pabbi**

Aspiring AI Engineer | AI Systems | Workflow Reliability | Backend Engineering

GitHub:  
https://github.com/Harshith-pabbi

Project Repository:  
https://github.com/Harshith-pabbi/AgentTrace

---

## Disclaimer

AgentTrace is an experimental engineering project built for learning, experimentation, and demonstrating workflow reliability concepts.

It is not presented as a production-ready reliability service.
