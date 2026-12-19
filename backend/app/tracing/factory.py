import os
from functools import lru_cache

from app.tracing.storage import TraceStore
from app.tracing.postgres_storage import PostgresTraceStore


def create_trace_store():
    backend = os.getenv("TRACE_STORAGE_BACKEND", "jsonl").lower()

    if backend == "jsonl":
        return TraceStore()

    if backend == "postgres":
        return get_postgres_trace_store()

    raise ValueError(
        f"Unsupported TRACE_STORAGE_BACKEND: {backend}"
    )


@lru_cache(maxsize=1)
def get_postgres_trace_store():
    return PostgresTraceStore(
        min_size=int(os.getenv("DB_POOL_MIN_SIZE", "1")),
        max_size=int(os.getenv("DB_POOL_MAX_SIZE", "10")),
        timeout=float(os.getenv("DB_POOL_TIMEOUT", "10")),
    )


def close_postgres_trace_store():
    if get_postgres_trace_store.cache_info().currsize:
        store = get_postgres_trace_store()
        store.close()
        get_postgres_trace_store.cache_clear()



def check_storage_ready():
    """Check whether the configured trace storage can be accessed."""
    backend = os.getenv("TRACE_STORAGE_BACKEND", "jsonl").lower()

    if backend == "postgres":
        return get_postgres_trace_store().check_connection()

    if backend == "jsonl":
        TraceStore().read_events()
        return True

    raise ValueError(
        f"Unsupported TRACE_STORAGE_BACKEND: {backend}"
    )
