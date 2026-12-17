class FailureClassifier:
    """Classify execution failures into retry policy decisions."""

    def classify(self, error_type: str, error_message: str, status_code: int | None = None):
        message = error_message.lower()
        error_type = error_type.lower()

        if status_code == 429 or "429" in message or "rate limit" in message:
            return self._result("rate_limit", "medium", True, "exponential_backoff")

        import re
        detected_status = status_code
        if detected_status is None:
            match = re.search(r"\\b([45]\\d\\d)\\b", message)
            detected_status = int(match.group(1)) if match else None
        if detected_status is not None:
            if 500 <= detected_status <= 599:
                return self._result("http_server_error", "high", True, "retry_with_backoff")
            if 400 <= detected_status <= 499:
                return self._result("http_client_error", "medium", False, "inspect_request")

        if "401" in message or "authentication" in message:
            return self._result("authentication", "high", False, "request_human_intervention")

        if any(token in error_type for token in ("connection", "connecterror", "network", "remoteprotocol")) or any(
            token in message for token in ("connection", "network")
        ):
            return self._result("network", "medium", True, "retry_with_backoff")

        if any(token in error_type for token in ("timeout", "readtimeout", "writetimeout", "connecttimeout")) or "timeout" in message:
            return self._result("timeout", "medium", True, "retry_with_timeout_adjustment")

        if "validation" in message or "valueerror" in error_type:
            return self._result("validation", "low", False, "repair_input")

        return self._result("unknown", "high", False, "diagnose_before_recovery")

    @staticmethod
    def _result(category, severity, retryable, recommended_action):
        return {
            "category": category,
            "severity": severity,
            "retryable": retryable,
            "recommended_action": recommended_action,
        }
