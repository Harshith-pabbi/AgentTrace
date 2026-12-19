CREATE TABLE IF NOT EXISTS trace_events (
    event_id TEXT PRIMARY KEY,
    workflow_id TEXT,
    step_id TEXT,
    step_name TEXT NOT NULL,
    event_type TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    details JSONB NOT NULL DEFAULT '{}'::jsonb,
    event_data JSONB NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_trace_events_workflow
    ON trace_events (workflow_id);

CREATE INDEX IF NOT EXISTS idx_trace_events_step
    ON trace_events (step_name);

CREATE INDEX IF NOT EXISTS idx_trace_events_type
    ON trace_events (event_type);

CREATE INDEX IF NOT EXISTS idx_trace_events_occurred
    ON trace_events (occurred_at DESC);
