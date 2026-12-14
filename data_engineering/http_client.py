"""Resilient HTTP client with polite rate limiting and exponential backoff retries."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

import httpx

RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


class RateLimitedHttpClient:
    """Synchronous HTTP client enforcing request spacing and retries."""

    def __init__(
        self,
        *,
        timeout_seconds: float = 20.0,
        max_retries: int = 3,
        backoff_base_seconds: float = 0.5,
        min_interval_seconds: float = 0.0,
        transport: httpx.BaseTransport | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
        user_agent: str = "PharmaGuard-AI/0.1.0 (Research Prototype)",
    ) -> None:
        self.max_retries = max_retries
        self.backoff_base_seconds = backoff_base_seconds
        self.min_interval_seconds = min_interval_seconds
        self._sleep = sleep_fn
        self._last_request_ts: float | None = None
        self._client = httpx.Client(
            timeout=timeout_seconds,
            transport=transport,
            headers={"User-Agent": user_agent},
            follow_redirects=True,
        )

    def close(self) -> None:
        """Close underlying httpx Client."""
        self._client.close()

    def __enter__(self) -> RateLimitedHttpClient:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def _throttle(self) -> None:
        if self.min_interval_seconds <= 0 or self._last_request_ts is None:
            return
        elapsed = time.monotonic() - self._last_request_ts
        remaining = self.min_interval_seconds - elapsed
        if remaining > 0:
            self._sleep(remaining)

    def get(
        self,
        url: str,
        *,
        params: dict[str, Any] | None = None,
    ) -> httpx.Response:
        """Perform GET request with retries on transient HTTP/network errors."""
        last_exc: Exception | None = None
        for attempt in range(self.max_retries + 1):
            self._throttle()
            try:
                self._last_request_ts = time.monotonic()
                response = self._client.get(url, params=params)
                if response.status_code not in RETRYABLE_STATUS_CODES:
                    response.raise_for_status()
                    return response

                if attempt == self.max_retries:
                    response.raise_for_status()

                retry_after = response.headers.get("Retry-After")
                delay = (
                    float(retry_after)
                    if retry_after and retry_after.isdigit()
                    else self.backoff_base_seconds * (2**attempt)
                )
                self._sleep(delay)
            except httpx.TransportError as exc:
                last_exc = exc
                if attempt == self.max_retries:
                    raise
                self._sleep(self.backoff_base_seconds * (2**attempt))

        if last_exc is not None:
            raise last_exc
        raise RuntimeError("Unexpected retry loop exit")
