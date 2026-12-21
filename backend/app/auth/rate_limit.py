"""In-memory login rate limiting.

Failed login attempts are counted per account (normalized email) and
per client IP in a sliding window. Successful logins reset the account
counter but not the IP counter.

PRODUCTION LIMITATION -- read before public deployment:

* State lives in the memory of a single Python process. It is lost on
  every restart and is NOT shared between uvicorn/gunicorn workers or
  between backend instances. With N workers or instances an attacker
  effectively gets N times the configured number of attempts.
* This limiter is therefore only suitable for local development and for
  a deployment with exactly one backend worker process.
* Before public production use with multiple workers or instances, a
  shared rate limiter is required, for example backed by Redis (or an
  equivalent rate limit at the reverse proxy that sees all traffic).
  Implement it behind the same interface (``retry_after``,
  ``register_failure``, ``reset_account``) and provide it through the
  ``get_login_rate_limiter`` dependency.
* Behind a reverse proxy, uvicorn must be started with
  ``--proxy-headers --forwarded-allow-ips=<proxy address>``. Otherwise
  every request appears to come from the proxy, and the per-IP limit
  applies to all users together.
"""

import math
import threading
import time
from collections import deque
from collections.abc import Callable


_MAX_TRACKED_KEYS = 10_000


class LoginRateLimiter:
    def __init__(
        self,
        *,
        max_attempts_per_account: int,
        max_attempts_per_ip: int,
        window_seconds: int,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._limits = {
            "account": max_attempts_per_account,
            "ip": max_attempts_per_ip,
        }
        self._window = float(window_seconds)
        self._clock = clock
        self._failures: dict[tuple[str, str], deque[float]] = {}
        self._lock = threading.Lock()

    def retry_after(self, *, account: str, ip: str) -> int | None:
        """Return seconds to wait if either key is blocked, else None."""
        with self._lock:
            now = self._clock()
            waits = [
                self._wait_for(("account", account), now),
                self._wait_for(("ip", ip), now),
            ]
        blocked = [wait for wait in waits if wait is not None]
        return max(blocked) if blocked else None

    def register_failure(self, *, account: str, ip: str) -> None:
        with self._lock:
            now = self._clock()
            if len(self._failures) >= _MAX_TRACKED_KEYS:
                self._prune_all(now)
            for key in (("account", account), ("ip", ip)):
                self._failures.setdefault(key, deque()).append(now)

    def reset_account(self, account: str) -> None:
        with self._lock:
            self._failures.pop(("account", account), None)

    def _wait_for(self, key: tuple[str, str], now: float) -> int | None:
        attempts = self._failures.get(key)
        if attempts is None:
            return None

        self._prune(attempts, now)
        if not attempts:
            del self._failures[key]
            return None

        if len(attempts) < self._limits[key[0]]:
            return None

        return max(1, math.ceil(attempts[0] + self._window - now))

    def _prune(self, attempts: deque[float], now: float) -> None:
        while attempts and attempts[0] <= now - self._window:
            attempts.popleft()

    def _prune_all(self, now: float) -> None:
        for key in list(self._failures):
            attempts = self._failures[key]
            self._prune(attempts, now)
            if not attempts:
                del self._failures[key]
