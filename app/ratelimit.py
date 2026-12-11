import threading
import time
from collections import deque


class RateLimiter:
    """Global sliding-window limit (requests per minute) that protects the model quota.

    A limit of 0 disables it. It is per process and in memory, which is enough for a
    single-instance demo deployment.
    """

    def __init__(self, limit_per_minute: int) -> None:
        self._limit = limit_per_minute
        self._stamps: deque[float] = deque()
        self._lock = threading.Lock()

    def allow(self) -> bool:
        if self._limit <= 0:
            return True
        now = time.monotonic()
        with self._lock:
            while self._stamps and now - self._stamps[0] > 60:
                self._stamps.popleft()
            if len(self._stamps) >= self._limit:
                return False
            self._stamps.append(now)
            return True
