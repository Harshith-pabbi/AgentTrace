import { useState } from "react";
import "./App.css";

const API = (import.meta.env.VITE_API_URL || (import.meta.env.DEV ? "http://127.0.0.1:8001" : "")).replace(/\/+$/, "");
const PAGE_SIZE = 20;

const NAV_ITEMS = [
  { id: "overview", icon: "▦", label: "Overview" },
  { id: "recovery", icon: "⟳", label: "Recovery Lab" },
  { id: "workflow", icon: "⑂", label: "Workflow Builder" },
  { id: "activity", icon: "≋", label: "Execution Trace" },
];

function App() {
  const [activeView, setActiveView] = useState("overview");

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

  const [analytics, setAnalytics] = useState(null);
  const [analyticsLoading, setAnalyticsLoading] = useState(false);
  const [analyticsError, setAnalyticsError] = useState("");

  const [traceEvents, setTraceEvents] = useState([]);
  const [traceTotal, setTraceTotal] = useState(0);
  const [traceLoading, setTraceLoading] = useState(false);
  const [traceError, setTraceError] = useState("");
  const [traceOffset, setTraceOffset] = useState(0);
  const [workflowFilter, setWorkflowFilter] = useState("");
  const [stepFilter, setStepFilter] = useState("");
  const [eventFilter, setEventFilter] = useState("");
  const [expandedEvents, setExpandedEvents] = useState({});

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
      await loadAnalytics();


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
      await loadAnalytics();


    } catch (err) {
      setError(err.message || "Workflow API request failed");
    } finally {
      setWorkflowLoading(false);
    }
  }

  async function loadAnalytics() {
    setAnalyticsLoading(true);
    setAnalyticsError("");

    try {
      const response = await fetch(`${API}/analytics`);
      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Could not retrieve analytics");
      }

      setAnalytics(data.metrics);
    } catch (err) {
      setAnalyticsError(err.message || "Analytics API request failed");
    } finally {
      setAnalyticsLoading(false);
    }
  }

  async function loadTraces(nextOffset = traceOffset) {
    setTraceLoading(true);
    setTraceError("");

    try {
      const params = new URLSearchParams({
        limit: String(PAGE_SIZE),
        offset: String(nextOffset),
      });

      if (workflowFilter.trim()) {
        params.set("workflow_id", workflowFilter.trim());
      }

      if (stepFilter.trim()) {
        params.set("step_name", stepFilter.trim());
      }

      if (eventFilter) {
        params.set("event_type", eventFilter);
      }

      const response = await fetch(`${API}/traces?${params.toString()}`);
      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Could not retrieve execution traces");
      }

      setTraceEvents(data.events || []);
      setTraceTotal(data.total || 0);
      setTraceOffset(nextOffset);
    } catch (err) {
      setTraceError(err.message || "Trace API request failed");
      setTraceEvents([]);
      setTraceTotal(0);
    } finally {
      setTraceLoading(false);
    }
  }


  function applyTraceFilters() {
    loadTraces(0);
  }

  function clearTraceFilters() {
    setWorkflowFilter("");
    setStepFilter("");
    setEventFilter("");
    setTraceOffset(0);

    setTraceLoading(true);
    setTraceError("");

    fetch(`${API}/traces?limit=${PAGE_SIZE}&offset=0`)
      .then(async (response) => {
        const data = await response.json();
        if (!response.ok) {
          throw new Error(data.detail || "Could not retrieve traces");
        }
        setTraceEvents(data.events || []);
        setTraceTotal(data.total || 0);
      })
      .catch((err) => {
        setTraceError(err.message || "Trace API request failed");
        setTraceEvents([]);
        setTraceTotal(0);
      })
      .finally(() => setTraceLoading(false));
  }

  function updateStep(index, field, value) {
    setSteps((previous) =>
      previous.map((step, i) =>
        i === index
          ? {
              ...step,
              [field]:
                field === "failures_before_success" ? Number(value) : value,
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

  function toggleEvent(eventId) {
    setExpandedEvents((previous) => ({
      ...previous,
      [eventId]: !previous[eventId],
    }));
  }

  function formatTimestamp(timestamp) {
    if (!timestamp) return "Timestamp unavailable";

    const date = new Date(timestamp);
    if (Number.isNaN(date.getTime())) return timestamp;

    return date.toLocaleString();
  }

  function getEventClass(eventType) {
    if (!eventType) return "";
    if (eventType.includes("failed") || eventType.includes("stopped")) return "failed";
    if (eventType.includes("recovered") || eventType.includes("succeeded")) return "success";
    if (eventType.includes("retry") || eventType.includes("diagnosed")) return "warning";
    return "";
  }

  const currentTitle =
    NAV_ITEMS.find((item) => item.id === activeView)?.label || "Overview";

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
          {NAV_ITEMS.map((item) => (
            <button
              key={item.id}
              type="button"
              className={`nav-item ${activeView === item.id ? "active" : ""}`}
              onClick={() => {
                setActiveView(item.id);
                setError("");
                if (item.id === "activity") {
                  loadTraces(0);
                }
                if (item.id === "overview") {
                  loadAnalytics();
                }
              }}
            >
              <span>{item.icon}</span> {item.label}
            </button>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="connection-card">
            <span className="live-dot" />
            <div>
              <strong>Backend API</strong>
              <small>{API || "Same-origin API"}</small>
            </div>
          </div>
          <div className="sidebar-footer">AgentTrace · v0.3</div>
        </div>
      </aside>

      <main className="main-content">
        <header className="topbar">
          <div className="breadcrumb">Workspace <span>/</span> {currentTitle}</div>
          <div className="topbar-right">
            <span className="environment">{import.meta.env.DEV ? "DEVELOPMENT ENVIRONMENT" : "DEPLOYED ENVIRONMENT"}</span>
            <div className="avatar">H</div>
          </div>
        </header>

        <div className="content">
          {error && (
            <div className="error-banner">
              <strong>Request failed</strong>
              <span>{error}</span>
              <button onClick={() => setError("")}>×</button>
            </div>
          )}

          {activeView === "overview" && (
            <>
              <section className="page-heading">
                <div>
                  <div className="eyebrow">RELIABILITY OBSERVABILITY</div>
                  <h1>System Overview</h1>
                  <p>Monitor execution behavior, recovery attempts, and workflow resilience.</p>
                </div>
                <div className="system-status">
                  <span className="live-dot" />
                  {import.meta.env.DEV ? "Development environment" : "Deployed environment"}
                </div>
              </section>

              <section className="metrics-grid">
                <Metric
                  label="Total Events"
                  value={analytics?.total_events ?? "—"}
                  icon="≋"
                  color="purple"
                  detail="Persisted trace events"
                />
                <Metric
                  label="Execution Steps"
                  value={analytics?.workflow_steps ?? "—"}
                  icon="⑂"
                  color="blue"
                  detail="Unique execution steps"
                />
                <Metric
                  label="Overall Step Success"
                  value={analytics ? `${analytics.overall_success_rate}%` : "—"}
                  icon="✓"
                  color="green"
                  detail="Successful / completed steps"
                />
                <Metric
                  label="Recovery Success Rate"
                  value={analytics ? `${analytics.recovery_success_rate}%` : "—"}
                  icon="⟳"
                  color="orange"
                  detail="Recovered / recovery outcomes"
                />
              </section>

              <section className="surface analytics-summary">
                <div className="surface-heading">
                  <div>
                    <h2>Execution Analytics</h2>
                    <p>Calculated from persisted backend trace events.</p>
                  </div>
                  <button
                    className="outline-button"
                    onClick={loadAnalytics}
                    disabled={analyticsLoading}
                  >
                    {analyticsLoading ? "Refreshing..." : "↻ Refresh analytics"}
                  </button>
                </div>

                {analyticsError && (
                  <div className="error-banner">
                    <strong>Analytics unavailable</strong>
                    <span>{analyticsError}</span>
                  </div>
                )}

                {!analytics && analyticsLoading ? (
                  <div className="trace-empty">
                    <Spinner /> Loading persisted analytics...
                  </div>
                ) : analytics ? (
                  <>
                    <div className="analytics-details">
                      <div>
                        <small>Attempts</small>
                        <strong>{analytics.attempts}</strong>
                      </div>
                      <div>
                        <small>Failed attempts</small>
                        <strong>{analytics.failed_attempts}</strong>
                      </div>
                      <div>
                        <small>Recovered steps</small>
                        <strong>{analytics.recovered_steps}</strong>
                      </div>
                      <div>
                        <small>Failed steps</small>
                        <strong>{analytics.failed_steps}</strong>
                      </div>
                      <div>
                        <small>Average attempts / completed step</small>
                        <strong>{analytics.average_attempts_per_completed_step}</strong>
                      </div>
                    </div>

                    <div className="failure-categories">
                      <h3>Failure Diagnosis Categories</h3>
                      {Object.keys(analytics.failure_categories || {}).length === 0 ? (
                        <p>No failure diagnoses recorded.</p>
                      ) : (
                        Object.entries(analytics.failure_categories).map(([category, count]) => (
                          <div className="failure-category-row" key={category}>
                            <span>{category}</span>
                            <strong>{count}</strong>
                          </div>
                        ))
                      )}
                    </div>
                  </>
                ) : (
                  <p className="analytics-empty">
                    Analytics have not been loaded. Use Refresh analytics to retrieve them.
                  </p>
                )}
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

                  <div className="form-grid">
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
                      <small>{API || "Same-origin API"}</small>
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

              <div className="surface">
                <div className="surface-heading">
                  <div>
                    <h2>Execution History</h2>
                    <p>Inspect persisted events from previous runs.</p>
                  </div>
                  <button className="outline-button" onClick={() => setActiveView("activity")}>
                    Open Execution Trace →
                  </button>
                </div>
              </div>
            </>
          )}

          {activeView === "recovery" && (
            <>
              <section className="page-heading">
                <div>
                  <div className="eyebrow">FAILURE HANDLING</div>
                  <h1>Recovery Lab</h1>
                  <p>Test failure classification, retry decisions, and bounded recovery behavior.</p>
                </div>
              </section>

              <div className="surface">
                <div className="surface-heading">
                  <div>
                    <h2>Recovery Playground</h2>
                    <p>Choose a simulated failure scenario and execute a recovery test.</p>
                  </div>
                  <span className="section-icon purple">⟳</span>
                </div>

                <div className="form-grid">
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
                    <Result title="Recovery Execution Result" data={recoveryResult} />
                  </div>
                )}
              </div>
            </>
          )}

          {activeView === "workflow" && (
            <>
              <section className="page-heading">
                <div>
                  <div className="eyebrow">ORCHESTRATION</div>
                  <h1>Workflow Builder</h1>
                  <p>Compose multi-step executions and observe failure propagation.</p>
                </div>
              </section>

              <section className="surface workflow-surface">
                <div className="surface-heading workflow-heading">
                  <div>
                    <h2>Configure Workflow</h2>
                    <p>Build a sequence of simulated execution steps.</p>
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
                          <select value={step.scenario} onChange={(e) => updateStep(index, "scenario", e.target.value)}>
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
                  <div className="workflow-result">
                    <Result title="Workflow Execution Result" data={workflowResult} />
                  </div>
                )}
              </section>
            </>
          )}

          {activeView === "activity" && (
            <>
              <section className="page-heading">
                <div>
                  <div className="eyebrow">PERSISTED OBSERVABILITY</div>
                  <h1>Execution Trace</h1>
                  <p>Explore recorded workflow and recovery events from the backend trace store.</p>
                </div>
                <button className="outline-button" onClick={() => loadTraces(0)} disabled={traceLoading}>
                  {traceLoading ? "Refreshing..." : "↻ Refresh traces"}
                </button>
              </section>

              <section className="metrics-grid">
                <Metric label="Total Events" value={traceTotal} icon="≋" color="purple" detail="Matching persisted events" />
                <Metric label="Events on Page" value={traceEvents.length} icon="▤" color="blue" detail="Current result page" />
                <Metric label="Current Page" value={Math.floor(traceOffset / PAGE_SIZE) + 1} icon="#" color="green" detail="Trace pagination" />
                <Metric label="Page Size" value={PAGE_SIZE} icon="☷" color="orange" detail="Events per page" />
              </section>

              <section className="surface trace-explorer">
                <div className="surface-heading">
                  <div>
                    <h2>Filter Execution Events</h2>
                    <p>Filter the persisted trace records returned by the API.</p>
                  </div>
                </div>

                <div className="trace-filters">
                  <label>
                    Workflow ID
                    <input
                      value={workflowFilter}
                      onChange={(e) => setWorkflowFilter(e.target.value)}
                      placeholder="Enter workflow ID"
                    />
                  </label>
                  <label>
                    Step name
                    <input
                      value={stepFilter}
                      onChange={(e) => setStepFilter(e.target.value)}
                      placeholder="Enter step name"
                    />
                  </label>
                  <label>
                    Event type
                    <select value={eventFilter} onChange={(e) => setEventFilter(e.target.value)}>
                      <option value="">All event types</option>
                      <option value="step_started">step_started</option>
                      <option value="attempt_started">attempt_started</option>
                      <option value="attempt_failed">attempt_failed</option>
                      <option value="failure_diagnosed">failure_diagnosed</option>
                      <option value="retry_scheduled">retry_scheduled</option>
                      <option value="recovered">recovered</option>
                      <option value="step_succeeded">step_succeeded</option>
                      <option value="recovery_stopped">recovery_stopped</option>
                      <option value="budget_exhausted">budget_exhausted</option>
                      <option value="step_failed">step_failed</option>
                    </select>
                  </label>
                </div>

                <div className="trace-filter-actions">
                  <button className="primary-button" onClick={applyTraceFilters} disabled={traceLoading}>
                    Apply Filters
                  </button>
                  <button className="outline-button" onClick={clearTraceFilters} disabled={traceLoading}>
                    Clear Filters
                  </button>
                </div>
              </section>

              {traceError && (
                <div className="error-banner">
                  <strong>Trace retrieval failed</strong>
                  <span>{traceError}</span>
                  <button onClick={() => setTraceError("")}>×</button>
                </div>
              )}

              <section className="surface trace-explorer">
                <div className="surface-heading">
                  <div>
                    <h2>Recorded Events</h2>
                    <p>{traceTotal} matching event(s) · Newest first</p>
                  </div>
                  <span className="workflow-count">
                    {traceLoading ? "Loading..." : `${traceEvents.length} displayed`}
                  </span>
                </div>

                {traceLoading ? (
                  <div className="trace-empty"><Spinner /> Loading persisted events...</div>
                ) : traceEvents.length === 0 ? (
                  <div className="trace-empty">
                    No trace events found. Run a recovery test or workflow, then refresh this page.
                  </div>
                ) : (
                  <div className="event-list">
                    {traceEvents.map((event, index) => {
                      const eventId = event.event_id || `${event.timestamp}-${index}`;
                      const expanded = Boolean(expandedEvents[eventId]);

                      return (
                        <article className="event-card" key={eventId}>
                          <div className="event-main">
                            <div className={`event-marker ${getEventClass(event.event_type)}`} />
                            <div className="event-content">
                              <div className="event-title-row">
                                <strong>{event.event_type || "Unknown event"}</strong>
                                <span className={`event-badge ${getEventClass(event.event_type)}`}>
                                  {event.event_type || "unknown"}
                                </span>
                              </div>
                              <div className="event-meta">
                                <span>{event.step_name || "Unnamed step"}</span>
                                <span>{formatTimestamp(event.timestamp)}</span>
                              </div>
                              <div className="event-identifiers">
                                <span>Workflow: {event.workflow_id || "Standalone execution"}</span>
                                {event.step_id && <span>Step ID: {event.step_id}</span>}
                              </div>
                              <button className="event-details-button" onClick={() => toggleEvent(eventId)}>
                                {expanded ? "Hide event details ↑" : "View event details ↓"}
                              </button>
                              {expanded && (
                                <pre className="event-json">
                                  {JSON.stringify(event.details || {}, null, 2)}
                                </pre>
                              )}
                            </div>
                          </div>
                        </article>
                      );
                    })}
                  </div>
                )}

                <div className="trace-pagination">
                  <span>
                    Showing {traceTotal === 0 ? 0 : traceOffset + 1}–{Math.min(traceOffset + traceEvents.length, traceTotal)} of {traceTotal}
                  </span>
                  <div>
                    <button
                      className="outline-button"
                      onClick={() => loadTraces(Math.max(0, traceOffset - PAGE_SIZE))}
                      disabled={traceLoading || traceOffset === 0}
                    >
                      ← Previous
                    </button>
                    <button
                      className="outline-button"
                      onClick={() => loadTraces(traceOffset + PAGE_SIZE)}
                      disabled={traceLoading || traceOffset + PAGE_SIZE >= traceTotal}
                    >
                      Next →
                    </button>
                  </div>
                </div>
              </section>
            </>
          )}

          <footer className="page-footer">
            <span>AgentTrace</span>
            <span>Workflow reliability experimentation · AgentTrace</span>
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
