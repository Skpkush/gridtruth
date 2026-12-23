"""GET with retries. Errors never contain the request URL, which can hold the API key."""

import time

import requests

RETRY_STATUS = {429, 500, 502, 503, 504}


class SourceError(RuntimeError):
    """A source could not be read, or returned something we refuse to store."""


def get_json(url, params, *, attempts=5, timeout=60, sleep=time.sleep):
    reason = "no attempt made"
    for attempt in range(attempts):
        if attempt:
            sleep(min(2**attempt, 30))
        try:
            response = requests.get(url, params=params, timeout=timeout)
        except requests.RequestException as exc:
            reason = type(exc).__name__
            continue
        if response.status_code == 200:
            try:
                return response.json()
            except ValueError:
                reason = "response was not valid JSON"
                continue
        reason = f"HTTP {response.status_code}"
        if response.status_code not in RETRY_STATUS:
            break
    raise SourceError(f"{url}: {reason}") from None
