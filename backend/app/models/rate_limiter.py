from __future__ import annotations

import asyncio
import time


class TokenBucket:
    def __init__(self, rate: float, burst: int = 1) -> None:
        if rate <= 0:
            raise ValueError("rate must be > 0")
        self.rate = rate
        self.burst = max(1, burst)
        self._tokens = float(self.burst)
        self._updated_at = time.monotonic()
        self._lock = asyncio.Lock()

    def _refill(self) -> None:
        now = time.monotonic()
        elapsed = now - self._updated_at
        self._tokens = min(self.burst, self._tokens + elapsed * self.rate)
        self._updated_at = now

    async def acquire(self) -> float:
        waited = 0.0
        async with self._lock:
            while True:
                self._refill()
                if self._tokens >= 1.0:
                    self._tokens -= 1.0
                    return waited

                need = 1.0 - self._tokens
                delay = need / self.rate
                await asyncio.sleep(delay)
                waited += delay


class RateLimiterRegistry:

    def __init__(self) -> None:
        self._buckets: dict[str, TokenBucket] = {}
        self._lock = asyncio.Lock()

    async def acquire(self, key: str, rate: float, burst: int = 1) -> float:
        async with self._lock:
            if key not in self._buckets:
                self._buckets[key] = TokenBucket(rate=rate, burst=burst)
            bucket = self._buckets[key]
        return await bucket.acquire()

    def reset(self) -> None:
        self._buckets.clear()


limiter_registry = RateLimiterRegistry()
