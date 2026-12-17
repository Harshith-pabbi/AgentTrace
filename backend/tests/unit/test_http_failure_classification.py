from app.diagnosis.classifier import FailureClassifier


def test_rate_limit_is_retryable():
    result = FailureClassifier().classify("HTTPStatusError", "Too Many Requests", 429)
    assert result["category"] == "rate_limit"
    assert result["retryable"] is True


def test_server_error_is_retryable():
    result = FailureClassifier().classify("HTTPStatusError", "Server Error", 503)
    assert result["category"] == "http_server_error"
    assert result["retryable"] is True


def test_client_error_is_not_retryable():
    result = FailureClassifier().classify("HTTPStatusError", "Not Found", 404)
    assert result["category"] == "http_client_error"
    assert result["retryable"] is False


def test_httpx_connect_error_is_retryable():
    result = FailureClassifier().classify("ConnectError", "connection failed")
    assert result["category"] == "network"
    assert result["retryable"] is True


def test_validation_error_is_not_retryable():
    result = FailureClassifier().classify("ValueError", "invalid input")
    assert result["category"] == "validation"
    assert result["retryable"] is False
