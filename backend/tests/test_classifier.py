
from app.diagnosis.classifier import FailureClassifier


classifier = FailureClassifier()


errors = [
    ("ConnectionError", "API connection failed"),
    ("TimeoutError", "Request timeout"),
    ("RuntimeError", "HTTP 429 rate limit exceeded"),
    ("RuntimeError", "HTTP 401 authentication failed"),
    ("ValueError", "Invalid input validation"),
    ("RuntimeError", "Something unexpected happened")
]


for error_type, error_message in errors:

    result = classifier.classify(
        error_type,
        error_message
    )

    print("\nOriginal Error:", error_message)
    print("Diagnosis:", result)
