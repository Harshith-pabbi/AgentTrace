import pytest


@pytest.fixture(autouse=True)
def isolate_test_filesystem(tmp_path, monkeypatch):
    """Isolate filesystem and use JSONL for ordinary API tests."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("TRACE_STORAGE_BACKEND", "jsonl")
