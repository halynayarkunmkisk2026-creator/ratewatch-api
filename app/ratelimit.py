import time
from collections import defaultdict, deque
from threading import Lock


class SlidingWindowLimiter:
    """Обмеження частоти: не більше `limit` запитів за `window` секунд на ключ."""

    def __init__(self, limit: int, window: float = 60.0):
        self.limit = limit
        self.window = window
        self._hits: dict[str, deque] = defaultdict(deque)
        self._lock = Lock()

    def check(self, bucket: str) -> tuple[bool, int]:
        """Повертає (дозволено, секунд до звільнення місця)."""
        now = time.monotonic()
        with self._lock:
            hits = self._hits[bucket]
            while hits and now - hits[0] >= self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                return False, max(1, int(self.window - (now - hits[0])) + 1)
            hits.append(now)
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()
