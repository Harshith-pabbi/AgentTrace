import pytest

from app.diagnosis.classifier import FailureClassifier


@pytest.fixture
def classifier():
    return FailureClassifier()


@pytest.mark.parametrize(
    "error_type,error_message,expected",
    [
        (
            "ConnectionError",
            "API connection failed",
            {
                "category": "network",
                "severity": "medium",
                "retryable": True,
                "recommended_action": "retry_with_backoff",
            },
        ),
        (
            "TimeoutError",
            "Request timeout",
            {
                "category": "timeout",
                "severity": "medium",
                "retryable": True,
                "recommended_action": "retry_with_timeout_adjustment",
            },
        ),
        (
            "RuntimeError",
            "HTTP 429 rate limit exceeded",
            {
                "category": "rate_limit",
                "severity": "medium",
                "retryable": True,
                "recommended_action": "exponential_backoff",
            },
        ),
        (
            "RuntimeError",
            "HTTP 401 authentication failed",
            {
                "category": "authentication",
                "severity": "high",
                "retryable": False,
                "recommended_action": "request_human_intervention",
            },
        ),
        (
            "ValueError",
            "Invalid input validation",
            {
                "category": "validation",
                "severity": "low",
                "retryable": False,
                "recommended_action": "repair_input",
            },
        ),
        (
            "RuntimeError",
            "Something unexpected happened",
            {
                "category": "unknown",
                "severity": "high",
                "retryable": False,
                "recommended_action": "diagnose_before_recovery",
            },
        ),
    ],
)
def test_failure_classification(classifier, error_type, error_message, expected):
    result = classifier.classify(error_type, error_message)

    assert result == expected


def test_classification_is_case_insensitive(classifier):
    result = classifier.classify(
        "RUNTIMEERROR",
        "HTTP 429 RATE LIMIT EXCEEDED"
    )

    assert result["category"] == "rate_limit"
    assert result["retryable"] is True


def test_authentication_failure_is_not_retryable(classifier):
    result = classifier.classify(
        "RuntimeError",
        "Authentication failed with HTTP 401"
    )

    assert result["retryable"] is False
    assert result["recommended_action"] == "request_human_intervention"

@pytest.mark.parametrize(
    "status_code,retry_safe,expected_category,expected_retryable",
    [
        (401, True, "authentication", False),
        (403, True, "authentication", False),
        (400, True, "validation", False),
        (422, True, "validation", False),
        (429, True, "rate_limit", True),
        (429, False, "rate_limit", False),
        (500, True, "server_error", True),
        (502, True, "server_error", True),
        (503, True, "server_error", True),
        (503, False, "server_error", False),
        (408, True, "timeout", True),
        (504, False, "timeout", False),
    ],
)
def test_structured_http_classification(
    classifier,
    status_code,
    retry_safe,
    expected_category,
    expected_retryable,
):
    result = classifier.classify(
        "HTTPToolError",
        f"HTTP request failed with status {status_code}",
        status_code=status_code,
        method="GET",
        retry_safe=retry_safe,
        structured_error_type="HTTPStatusError",
    )

    assert result["category"] == expected_category
    assert result["retryable"] is expected_retryable


def test_structured_post_without_idempotency_is_not_retryable(classifier):
    result = classifier.classify(
        "HTTPToolError",
        "HTTP request failed with status 503",
        status_code=503,
        method="POST",
        retry_safe=False,
        structured_error_type="HTTPStatusError",
    )

    assert result["retryable"] is False


def test_structured_post_with_idempotency_can_be_retryable(classifier):
    result = classifier.classify(
        "HTTPToolError",
        "HTTP request failed with status 503",
        status_code=503,
        method="POST",
        retry_safe=True,
        structured_error_type="HTTPStatusError",
    )

    assert result["retryable"] is True
