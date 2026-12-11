
import { useState } from "react";
import "./App.css";

const API = "http://127.0.0.1:8001";

function App() {
  const [scenario, setScenario] = useState("transient");
  const [failures, setFailures] = useState(1);

  const [recoveryResult, setRecoveryResult] = useState(null);
  const [recoveryLoading, setRecoveryLoading] = useState(false);

  const [steps, setSteps] = useState([
    { name: "Fetch customer data", scenario: "transient", failures_before_success: 1 },
    { name: "Validate response", scenario: "validation", failures_before_success: 0 },
  ]);

  const [workflowResult, setWorkflowResult] = useState(null);
  const [workflowLoading, setWorkflowLoading] = useState(false);
  const [error, setError] = useState("");

  const [recoveryRuns, setRecoveryRuns] = useState(0);
  const [workflowRuns, setWorkflowRuns] = useState(0);
  const [successfulRuns, setSuccessfulRuns] = useState(0);

  async function runRecovery() {
    setRecoveryLoading(true);
    setRecoveryResult(null);
    setError("");

    try {
      const response = await fetch(`${API}/demo/recovery`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          scenario,
          failures_before_success: Number(failures),
        }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Recovery request failed");
      }

      setRecoveryResult(data);
      setRecoveryRuns((n) => n + 1);

      if (data.status === "success") {
        setSuccessfulRuns((n) => n + 1);
      }
    } catch (err) {
      setError(err.message || "Recovery API request failed");
    } finally {
      setRecoveryLoading(false);
    }
  }

  async function runWorkflow() {
    setWorkflowLoading(true);
    setWorkflowResult(null);
    setError("");

    try {
      const response = await fetch(`${API}/demo/workflow`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          steps: steps.map((step) => ({
            name: step.name,
            scenario: step.scenario,
            failures_before_success: Number(step.failures_before_success),
          })),
          stop_on_failure: true,
        }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Workflow request failed");
      }

      setWorkflowResult(data);
      setWorkflowRuns((n) => n + 1);

      if (data.workflow_status === "completed") {
        setSuccessfulRuns((n) => n + 1);
      }
    } catch (err) {
      setError(err.message || "Workflow API request failed");
    } finally {
      setWorkflowLoading(false);
    }
  }

  function updateStep(index, field, value) {
    setSteps((previous) =>
      previous.map((step, i) =>
        i === index
          ? {
            ...step,
            [field]:
              field === "failures_before_success"
                ? Number(value)
                : value,
          }
          : step
      )
    );
  }

  function addStep() {
    if (steps.length >= 10) return;

    setSteps((previous) => [
      ...previous,
      {
        name: `Workflow step ${previous.length + 1}`,
        scenario: "transient",
        failures_before_success: 1,
      },
    ]);
  }

  function removeStep(index) {
    if (steps.length <= 1) return;
    setSteps((previous) => previous.filter((_, i) => i !== index));
  }

  return (
    <div className="agenttrace">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon">A</div>
          <div>
            <strong>AgentTrace</strong>
            <span>AI RELIABILITY PLATFORM</span>
          </div>
        </div>

        <div className="nav-label">WORKSPACE</div>

        <nav className="navigation">
          <a className="nav-item active" href="#overview">
            <span>▦</span> Overview
          </a>
          <a className="nav-item" href="#recovery">
            <span>⟳</span> Recovery Lab
          </a>
          <a className="nav-item" href="#workflow">
            <span>⑂</span> Workflow Builder
          </a>
          <a className="nav-item" href="#activity">
            <span>≋</span> Execution Trace
          </a>
        </nav>

        <div className="sidebar-bottom">
          <div className="connection-card">
            <span className="live-dot" />
            <div>
              <strong>Local API</strong>
              <small>127.0.0.1:8001</small>
            </div>
          </div>
          <div className="sidebar-footer">AgentTrace · v0.3</div>
        </div>
      </aside>

      <main className="main-content">
        <header className="topbar">
          <div className="breadcrumb">Workspace <span>/</span> Overview</div>
          <div className="topbar-right">
            <span className="environment">LOCAL ENVIRONMENT</span>
            <div className="avatar">H</div>
          </div>
        </header>

        <div className="content">
          <section id="overview" className="page-heading">
            <div>
              <div className="eyebrow">RELIABILITY OBSERVABILITY</div>
              <h1>System Overview</h1>
              <p>Monitor execution behavior, recovery attempts, and workflow resilience.</p>
            </div>
            <div className="system-status">
              <span className="live-dot" />
              Local environment
            </div>
          </section>

          {error && (
            <div className="error-banner">
              <strong>Request failed</strong>
              <span>{error}</span>
              <button onClick={() => setError("")}>×</button>
            </div>
          )}

          <section className="metrics-grid">
            <Metric
              label="Recovery Executions"
              value={recoveryRuns}
              icon="⟳"
              color="purple"
              detail="Recovery playground runs"
            />
            <Metric
              label="Workflow Executions"
              value={workflowRuns}
              icon="⑂"
              color="blue"
              detail="Workflow builder runs"
            />
            <Metric
              label="Successful Runs"
              value={successfulRuns}
              icon="✓"
              color="green"
              detail="Successful API responses"
            />
            <Metric
              label="Configured Steps"
              value={steps.length}
              icon="≋"
              color="orange"
              detail="Current workflow"
            />
          </section>

          <section className="overview-grid">
            <div className="surface">
              <div className="surface-heading">
                <div>
                  <h2>Recovery Playground</h2>
                  <p>Simulate failures and evaluate retry behavior.</p>
                </div>
                <span className="section-icon purple">⟳</span>
              </div>

              <div id="recovery" className="form-grid">
                <label>
                  Failure scenario
                  <select value={scenario} onChange={(e) => setScenario(e.target.value)}>
                    <option value="transient">Transient timeout</option>
                    <option value="validation">Validation error</option>
                    <option value="persistent_network">Persistent network failure</option>
                  </select>
                </label>

                <label>
                  Failures before success
                  <select value={failures} onChange={(e) => setFailures(Number(e.target.value))}>
                    <option value={0}>0 failures</option>
                    <option value={1}>1 failure</option>
                    <option value={2}>2 failures</option>
                  </select>
                </label>
              </div>

              <button className="primary-button" onClick={runRecovery} disabled={recoveryLoading}>
                {recoveryLoading ? <><Spinner /> Executing recovery...</> : <>Run Recovery Test <span>→</span></>}
              </button>

              {recoveryResult && (
                <div className="inline-result">
                  <Result title="Latest Recovery Execution" data={recoveryResult} />
                </div>
              )}
            </div>

            <div className="surface status-surface">
              <div className="surface-heading">
                <div>
                  <h2>System Status</h2>
                  <p>Local development services</p>
                </div>
                <span className="section-icon green">⌁</span>
              </div>

              <div className="service-row">
                <div className="service-symbol">API</div>
                <div className="service-info">
                  <strong>FastAPI Backend</strong>
                  <small>127.0.0.1:8001</small>
                </div>
                <span className="status-pill"><span className="live-dot" /> Configured</span>
              </div>

              <div className="service-row">
                <div className="service-symbol frontend-symbol">UI</div>
                <div className="service-info">
                  <strong>React Frontend</strong>
                  <small>localhost:5173</small>
                </div>
                <span className="status-pill"><span className="live-dot" /> Active</span>
              </div>

              <div className="notice">
                <span>ⓘ</span>
                Service indicators show configured local endpoints, not independent health checks.
              </div>
            </div>
          </section>

          <section id="workflow" className="surface workflow-surface">
            <div className="surface-heading workflow-heading">
              <div>
                <div className="eyebrow">ORCHESTRATION</div>
                <h2>Workflow Builder</h2>
                <p>Compose multi-step executions and observe failure propagation.</p>
              </div>
              <div className="workflow-count">{steps.length} / 10 steps</div>
            </div>

            <div className="workflow-list">
              {steps.map((step, index) => (
                <article className="workflow-step" key={index}>
                  <div className="step-number">{String(index + 1).padStart(2, "0")}</div>
                  <div className="step-fields">
                    <label>
                      Step name
                      <input
                        value={step.name}
                        onChange={(e) => updateStep(index, "name", e.target.value)}
                        placeholder="Enter step name"
                      />
                    </label>
                    <label>
                      Failure type
                      <select
                        value={step.scenario}
                        onChange={(e) => updateStep(index, "scenario", e.target.value)}
                      >
                        <option value="transient">Transient timeout</option>
                        <option value="validation">Validation error</option>
                        <option value="persistent_network">Persistent network failure</option>
                      </select>
                    </label>
                    <label>
                      Failures
                      <select
                        value={step.failures_before_success}
                        onChange={(e) => updateStep(index, "failures_before_success", e.target.value)}
                      >
                        <option value={0}>0</option>
                        <option value={1}>1</option>
                        <option value={2}>2</option>
                      </select>
                    </label>
                  </div>
                  <button
                    className="remove-button"
                    title="Remove step"
                    onClick={() => removeStep(index)}
                    disabled={steps.length <= 1}
                  >
                    ×
                  </button>
                </article>
              ))}
            </div>

            <div className="workflow-actions">
              <button className="outline-button" onClick={addStep} disabled={steps.length >= 10}>
                + Add workflow step
              </button>
              <button className="primary-button" onClick={runWorkflow} disabled={workflowLoading}>
                {workflowLoading ? <><Spinner /> Executing workflow...</> : <>Execute Workflow <span>→</span></>}
              </button>
            </div>

            {workflowResult && (
              <div id="activity" className="workflow-result">
                <Result title="Workflow Execution Trace" data={workflowResult} />
              </div>
            )}
          </section>

          <footer className="page-footer">
            <span>AgentTrace</span>
            <span>Workflow reliability experimentation · Local prototype</span>
          </footer>
        </div>
      </main>
    </div>
  );
}

function Metric({ label, value, icon, color, detail }) {
  return (
    <article className="metric-card">
      <div className={`metric-icon ${color}`}>{icon}</div>
      <div className="metric-label">{label}</div>
      <div className="metric-value">{value}</div>
      <div className="metric-detail">{detail}</div>
    </article>
  );
}

function Result({ title, data }) {
  const status = data.workflow_status || data.status || "completed";
  const successful = status === "success" || status === "completed";

  return (
    <div className="result-panel">
      <div className="result-heading">
        <div>
          <h3>{title}</h3>
          <p>Latest API response</p>
        </div>
        <span className={`result-status ${successful ? "success" : "failed"}`}>
          {status}
        </span>
      </div>

      <div className="result-stats">
        {data.attempts !== undefined && (
          <div><small>Attempts</small><strong>{data.attempts}</strong></div>
        )}
        {data.executed_steps !== undefined && (
          <div><small>Executed steps</small><strong>{data.executed_steps} / {data.total_steps}</strong></div>
        )}
        {data.recovered !== undefined && (
          <div><small>Recovered</small><strong>{data.recovered ? "Yes" : "No"}</strong></div>
        )}
      </div>

      {Array.isArray(data.results) && (
        <div className="trace-steps">
          {data.results.map((step, index) => (
            <div className="trace-row" key={step.step_id || index}>
              <span className={`trace-indicator ${step.status === "success" ? "ok" : "bad"}`}>
                {step.status === "success" ? "✓" : "×"}
              </span>
              <span className="trace-name">{step.step_name}</span>
              <span className={`trace-state ${step.status}`}>{step.status}</span>
              <span className="trace-attempts">{step.attempts} attempt(s)</span>
            </div>
          ))}
        </div>
      )}

      <details className="json-details">
        <summary>Inspect raw execution JSON <span>⌄</span></summary>
        <pre>{JSON.stringify(data, null, 2)}</pre>
      </details>
    </div>
  );
}

function Spinner() {
  return <span className="spinner" aria-hidden="true" />;
}

export default App;
