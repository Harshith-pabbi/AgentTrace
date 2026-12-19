import os
from datetime import datetime

from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool


class PostgresTraceStore:
    """PostgreSQL trace storage backed by a bounded connection pool."""

    def __init__(
        self,
        database_url=None,
        min_size=1,
        max_size=10,
        timeout=10,
    ):
        self.database_url = database_url or os.getenv("DATABASE_URL")

        if not self.database_url:
            raise ValueError("DATABASE_URL is not configured")

        if min_size < 1 or max_size < min_size:
            raise ValueError("Invalid connection pool size")

        self.pool = ConnectionPool(
            conninfo=self.database_url,
            min_size=min_size,
            max_size=max_size,
            timeout=timeout,
            open=True,
        )

        self.pool.wait(timeout=timeout)

    def append_events(self, events):
        if not events:
            return

        rows = []

        for event in events:
            timestamp = event.get("timestamp")

            if not timestamp:
                raise ValueError("Trace event is missing timestamp")

            occurred_at = datetime.fromisoformat(
                timestamp.replace("Z", "+00:00")
            )

            if occurred_at.tzinfo is None:
                raise ValueError(
                    "Trace event timestamp must include timezone"
                )

            rows.append((
                event["event_id"],
                event.get("workflow_id"),
                event.get("step_id"),
                event["step_name"],
                event["event_type"],
                occurred_at,
                Jsonb(event.get("details") or {}),
                Jsonb(event),
            ))

        query = """
            INSERT INTO trace_events (
                event_id,
                workflow_id,
                step_id,
                step_name,
                event_type,
                occurred_at,
                details,
                event_data
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """

        with self.pool.connection() as conn:
            with conn.cursor() as cursor:
                cursor.executemany(query, rows)

    def read_events(self):
        query = """
            SELECT event_data
            FROM trace_events
            ORDER BY occurred_at ASC, event_id ASC
        """

        with self.pool.connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(query)
                return [row[0] for row in cursor.fetchall()]

    def query_events(
        self,
        workflow_id=None,
        step_name=None,
        event_type=None,
    ):
        conditions = []
        params = []

        if workflow_id is not None:
            conditions.append("workflow_id = %s")
            params.append(workflow_id)

        if step_name is not None:
            conditions.append("step_name = %s")
            params.append(step_name)

        if event_type is not None:
            conditions.append("event_type = %s")
            params.append(event_type)

        query = """
            SELECT event_data
            FROM trace_events
        """

        if conditions:
            query += " WHERE " + " AND ".join(conditions)

        query += " ORDER BY occurred_at ASC, event_id ASC"

        with self.pool.connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(query, params)
                return [row[0] for row in cursor.fetchall()]

    def query_events_page(
        self,
        workflow_id=None,
        step_name=None,
        event_type=None,
        limit=100,
        offset=0,
    ):
        if limit < 1 or offset < 0:
            raise ValueError("Invalid pagination parameters")

        conditions = []
        params = []

        if workflow_id is not None:
            conditions.append("workflow_id = %s")
            params.append(workflow_id)

        if step_name is not None:
            conditions.append("step_name = %s")
            params.append(step_name)

        if event_type is not None:
            conditions.append("event_type = %s")
            params.append(event_type)

        where_clause = (
            " WHERE " + " AND ".join(conditions)
            if conditions else ""
        )

        count_query = (
            "SELECT COUNT(*) FROM trace_events" + where_clause
        )

        page_query = """
            SELECT event_data
            FROM trace_events
        """ + where_clause + """
            ORDER BY occurred_at DESC, event_id DESC
            LIMIT %s OFFSET %s
        """

        with self.pool.connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(count_query, params)
                total = cursor.fetchone()[0]

                cursor.execute(
                    page_query,
                    params + [limit, offset],
                )
                page = [row[0] for row in cursor.fetchall()]

        return total, page

    def check_connection(self):
        """Verify database connectivity and required trace storage schema."""
        with self.pool.connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute("SELECT 1 FROM trace_events LIMIT 0")
                return True

    def close(self):
        """Close the PostgreSQL connection pool."""
        self.pool.close()
