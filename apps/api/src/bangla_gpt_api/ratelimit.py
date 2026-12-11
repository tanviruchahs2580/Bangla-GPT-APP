"""Pluggable rate-limiting backends.

``memory`` – sliding window, per-process (default; dev/small deployments).
``redis`` – fixed-window INCR/EXPIRE counters shared by all workers/pods,
              so limits survive horizontal scaling. If Redis is unreachable
              the limiter either fails open (allow) or closed (raise),
              controlled by ``RATE_LIMIT_FAIL_OPEN``.
"""

import logging
import math
import time
from collections import defaultdict, deque
from typing import Protocol, cast

logger = logging.getLogger(__name__)

#: Both backends count in one-minute windows.
WINDOW_SECONDS = 60.0

#: Per-socket Redis deadlines. A limiter backend that answers slowly must
#: not hold the request open: the fallback posture (fail-open/closed) is
#: decided the moment the backend misses this bound.
REDIS_SOCKET_TIMEOUT_SECONDS = 1.0

#: INCR + set TTL on first hit, atomically (audit OPS-13). KEYS[1] is the
#: window counter, ARGV[1] its TTL in seconds (window 60s + grace).
_INCR_WITH_TTL_LUA = """
local count = redis.call('INCR', KEYS[1])
if count == 1 then
  redis.call('EXPIRE', KEYS[1], ARGV[1])
end
return count
"""


class RateLimitBackendError(RuntimeError):
    """Raised when the configured backend cannot be reached (fail-closed)."""


class RateLimiter(Protocol):
    def check(self, key: str, limit: int) -> bool:
        """Return True when the request is allowed under ``limit``/minute."""
        ...

    def retry_after(self, key: str) -> int:
        """Seconds until a request rejected right now may be retried.

        Used to fill the ``Retry-After`` header on a 429 so a throttled
        client waits instead of polling (API-05). Always at least 1.
        """
        ...


class MemoryRateLimiter:
    """Sliding-window limiter with a bounded key space.

    ``max_keys`` bounds memory when unique IPs/keys churn (national-scale
    traffic behind one proxy): once exceeded, keys with no hits inside the
    60s window are evicted, then the least-recently-hit keys are dropped.
    """

    def __init__(self, max_keys: int = 10_000) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._max_keys = max_keys

    def _evict(self, now: float) -> None:
        if len(self._hits) < self._max_keys:
            return
        stale = [k for k, dq in self._hits.items() if not dq or now - dq[-1] >= WINDOW_SECONDS]
        for k in stale:
            del self._hits[k]
        # Make room for the key about to be inserted so len never exceeds
        # max_keys after check completes.
        if len(self._hits) >= self._max_keys:
            overflow = sorted(self._hits.items(), key=lambda kv: kv[1][-1])
            for k, _ in overflow[: len(self._hits) - self._max_keys + 1]:
                del self._hits[k]

    def check(self, key: str, limit: int) -> bool:
        now = time.monotonic()
        self._evict(now)
        hits = self._hits[key]
        while hits and now - hits[0] >= WINDOW_SECONDS:
            hits.popleft()
        if len(hits) >= limit:
            return False
        hits.append(now)
        return True

    def retry_after(self, key: str) -> int:
        """Seconds until the oldest hit leaves the sliding window.

        The window admits a new request as soon as the hit that made it full
        expires, so the wait is measured from that oldest hit. A key with no
        live hits is not throttled and gets the floor value.
        """
        now = time.monotonic()
        hits = self._hits.get(key)
        if hits is None:
            return 1
        while hits and now - hits[0] >= WINDOW_SECONDS:
            hits.popleft()
        if not hits:
            return 1
        return max(1, math.ceil(hits[0] + WINDOW_SECONDS - now))


class RedisRateLimiter:
    def __init__(self, url: str, *, fail_open: bool = False) -> None:
        import redis  # imported lazily; declared as a hard dependency

        self._fail_open = fail_open
        self._redis: redis.Redis = redis.Redis.from_url(
            url,
            socket_connect_timeout=REDIS_SOCKET_TIMEOUT_SECONDS,
            socket_timeout=REDIS_SOCKET_TIMEOUT_SECONDS,
            decode_responses=True,
        )

    def check(self, key: str, limit: int) -> bool:
        import redis.exceptions

        window = int(time.time() // 60)
        name = f"rl:{key}:{window}"
        try:
            # Audit OPS-13 (2026-12-11): INCR+EXPIRE as separate calls left a
            # crash window in which a first-hit key got no TTL (memory
            # litter; the window-embedded key bounded the blast radius).
            # One Lua script makes counter and TTL atomic.
            count = int(cast(int, self._redis.eval(_INCR_WITH_TTL_LUA, 1, name, "75")))
            return count <= limit
        except redis.exceptions.RedisError:
            logger.warning("rate_limit_backend_unreachable", extra={"backend": "redis"})
            if self._fail_open:
                return True
            raise RateLimitBackendError("Redis rate-limit backend unreachable") from None

    def retry_after(self, key: str) -> int:
        """Seconds until the fixed window rolls over."""
        return max(1, math.ceil(60 - time.time() % 60))


def build_limiter(settings) -> RateLimiter:  # noqa: ANN001 (Settings import cycle)
    """Build the counting backend only.

    Rate-limit *rules* (which route, which limit) are owned by
    ``initialize.middleware_stack.build_middleware_stack`` — the limiter
    itself only answers "is this identity within its window".
    """
    from bangla_gpt_api.config import Settings

    if not isinstance(settings, Settings):
        raise TypeError("build_limiter expects a Settings instance")
    if settings.rate_limit_backend == "redis":
        if not settings.redis_url:
            raise ValueError("RATE_LIMIT_BACKEND=redis requires REDIS_URL")
        return RedisRateLimiter(settings.redis_url, fail_open=settings.rate_limit_fail_open)
    return MemoryRateLimiter()
