class FailureClassifier:

    def classify(
        self,
        error_type: str,
        error_message: str,
        *,
        status_code=None,
        retry_after=None,
        method=None,
        retry_safe=None,
        structured_error_type=None,
    ):
        message = error_message.lower()
        error_type = error_type.lower()
        structured_type = (structured_error_type or "").lower()

        # Structured HTTP status classification.
        if status_code is not None:
            # Authentication and authorization failures.
            if status_code in (401, 403):
                return self._result(
                    "authentication",
                    "high",
                    False,
                    "request_human_intervention"
                )

            # Invalid client requests are not automatically recoverable.
            if status_code in (400, 404, 422):
                return self._result(
                    "validation",
                    "low",
                    False,
                    "repair_input"
                )

            # Rate limiting.
            if status_code == 429:
                return self._result(
                    "rate_limit",
                    "medium",
                    retry_safe is True,
                    "exponential_backoff"
                )

            # Request or gateway timeout.
            if status_code in (408, 504):
                return self._result(
                    "timeout",
                    "medium",
                    retry_safe is True,
                    "retry_with_timeout_adjustment"
                )

            # Temporary server-side failures.
            if status_code in (500, 502, 503):
                return self._result(
                    "server_error",
                    "medium",
                    retry_safe is True,
                    "retry_with_backoff"
                )

            return self._result(
                "http_error",
                "high",
                False,
                "diagnose_before_recovery"
            )

        # Structured transport failures.
        if structured_type in ("timeouterror", "timeoutexception"):
            return self._result(
                "timeout",
                "medium",
                retry_safe is True,
                "retry_with_timeout_adjustment"
            )

        if structured_type in (
            "connectionerror",
            "networkerror",
        ):
            return self._result(
                "network",
                "medium",
                retry_safe is True,
                "retry_with_backoff"
            )

        # Backward-compatible text-based classification.
        if "401" in message or "authentication" in message:
            return self._result(
                "authentication",
                "high",
                False,
                "request_human_intervention"
            )

        if "429" in message or "rate limit" in message:
            return self._result(
                "rate_limit",
                "medium",
                True,
                "exponential_backoff"
            )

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

        if "timeout" in message or "timeout" in error_type:
            return self._result(
                "timeout",
                "medium",
                True,
                "retry_with_timeout_adjustment"
            )

        if "validation" in message or "valueerror" in error_type:
            return self._result(
                "validation",
                "low",
                False,
                "repair_input"
            )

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
