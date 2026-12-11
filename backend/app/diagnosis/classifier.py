
class FailureClassifier:

    def classify(self, error_type: str, error_message: str):

        message = error_message.lower()
        error_type = error_type.lower()

        # Authentication failures
        if "401" in message or "authentication" in message:
            return self._result(
                "authentication",
                "high",
                False,
                "request_human_intervention"
            )

        # Rate limiting
        if "429" in message or "rate limit" in message:
            return self._result(
                "rate_limit",
                "medium",
                True,
                "exponential_backoff"
            )

        # Network failures
        if (
            "connection" in message
            or "network" in message
            or "connectionerror" in error_type
        ):
            return self._result(
                "network",
                "medium",
                True,
                "retry_with_backoff"
            )

        # Timeout failures
        if "timeout" in message or "timeout" in error_type:
            return self._result(
                "timeout",
                "medium",
                True,
                "retry_with_timeout_adjustment"
            )

        # Validation failures
        if "validation" in message or "valueerror" in error_type:
            return self._result(
                "validation",
                "low",
                False,
                "repair_input"
            )

        # Unknown failures
        return self._result(
            "unknown",
            "high",
            False,
            "diagnose_before_recovery"
        )

    def _result(
        self,
        category,
        severity,
        retryable,
        recommended_action
    ):
        return {
            "category": category,
            "severity": severity,
            "retryable": retryable,
            "recommended_action": recommended_action
        }
