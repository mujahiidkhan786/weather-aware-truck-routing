"""Resilient JSON-over-HTTP helper: timeouts, retries with backoff, rate-limit handling."""
import logging
import random
import time
from typing import Any, Callable

import requests
from django.conf import settings

from .exceptions import UpstreamError, UpstreamRateLimited

logger = logging.getLogger(__name__)
_session = requests.Session()
_RETRY_STATUSES = {429, 500, 502, 503, 504}
_MAX_BACKOFF_SECONDS = 8.0


def _sleep(seconds: float) -> None:  # separate function so tests can patch it
    time.sleep(seconds)


def get_json(url: str, params: dict[str, Any], *, service: str, status_errors: dict[int, Callable[[], Exception]] | None = None) -> Any:
    """GET `url` and decode JSON. Retries transient failures; raises UpstreamError subclasses.
    `status_errors` maps a non-retryable HTTP status to a factory for a more specific exception."""
    attempts = max(1, settings.HTTP_MAX_RETRIES)
    last_status: int | None = None
    for attempt in range(1, attempts + 1):
        try:
            response = _session.get(url, params=params, timeout=settings.HTTP_TIMEOUT_SECONDS)
        except (requests.Timeout, requests.ConnectionError) as exc:
            logger.warning("%s request failed (attempt %s/%s): %s", service, attempt, attempts, type(exc).__name__)
            last_status = None
        else:
            if response.status_code == 200:
                try:
                    return response.json()
                except ValueError as exc:
                    raise UpstreamError(f"{service} returned an invalid response.") from exc
            last_status = response.status_code
            if response.status_code not in _RETRY_STATUSES:
                # 4xx other than 429: not retryable. Do not echo upstream bodies (may contain tokens).
                logger.warning("%s returned HTTP %s", service, response.status_code)
                if status_errors and response.status_code in status_errors:
                    raise status_errors[response.status_code]()
                raise UpstreamError(f"{service} rejected the request (HTTP {response.status_code}).")
            logger.warning("%s returned HTTP %s (attempt %s/%s)", service, response.status_code, attempt, attempts)

        if attempt < attempts:
            retry_after = None
            if last_status == 429:
                try:
                    retry_after = float(response.headers.get("Retry-After", ""))
                except (ValueError, UnboundLocalError):
                    retry_after = None
            delay = retry_after if retry_after is not None else (2 ** (attempt - 1)) * 0.5 + random.uniform(0, 0.25)
            _sleep(min(delay, _MAX_BACKOFF_SECONDS))

    if last_status == 429:
        raise UpstreamRateLimited(f"{service} is rate-limiting requests. Please retry shortly.")
    raise UpstreamError(f"{service} is temporarily unavailable. Please try again.")
