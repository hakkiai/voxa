"""Shared, adaptive concurrency control.

The speech and translation services both throttle callers who send too much at once, and
every running dub shares them. This limiter:

- serves the most urgent waiter first (lowest priority value), so the chunk the viewer is
  about to reach is never stuck behind work for chunks far ahead;
- adapts its width (additive increase, multiplicative decrease, like TCP congestion control):
  every refusal from the service narrows it, a run of successes widens it back up to the
  configured maximum. It runs as fast as the service allows and backs off before it blocks us.
"""

import asyncio
import heapq
import itertools
from contextlib import asynccontextmanager

_GROW_AFTER = 8  # successes needed before allowing one more request in flight


class PriorityLimiter:
    def __init__(self, slots: int) -> None:
        self._maximum = max(1, slots)
        self._capacity = self._maximum
        self._busy = 0
        self._successes = 0
        self._waiters: list[tuple[tuple, int, asyncio.Future]] = []
        self._order = itertools.count()

    @property
    def capacity(self) -> int:
        return self._capacity

    async def acquire(self, priority: tuple) -> None:
        if self._busy < self._capacity and not self._waiters:
            self._busy += 1
            return
        future = asyncio.get_running_loop().create_future()
        entry = (priority, next(self._order), future)
        heapq.heappush(self._waiters, entry)
        try:
            await future
        except asyncio.CancelledError:
            if future.done() and not future.cancelled():
                # The slot was handed over just as we were cancelled: give it back.
                self.release()
            elif entry in self._waiters:
                self._waiters.remove(entry)
                heapq.heapify(self._waiters)
            raise

    def release(self) -> None:
        self._busy -= 1
        self._wake()

    def _wake(self) -> None:
        while self._waiters and self._busy < self._capacity:
            _, _, future = heapq.heappop(self._waiters)
            if not future.done():
                self._busy += 1  # the slot passes straight to this waiter
                future.set_result(None)

    def succeeded(self) -> None:
        self._successes += 1
        if self._successes >= _GROW_AFTER and self._capacity < self._maximum:
            self._capacity += 1
            self._successes = 0
            self._wake()

    def throttled(self) -> None:
        self._successes = 0
        self._capacity = max(1, self._capacity // 2)

    @asynccontextmanager
    async def slot(self, priority: tuple):
        await self.acquire(priority)
        try:
            yield
        finally:
            self.release()
