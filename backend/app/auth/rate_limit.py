from __future__ import annotations

from collections import OrderedDict, deque
from datetime import UTC, datetime, timedelta
from threading import Lock


class LoginRateLimiter:
    """Bounded, process-local control for the single-worker localhost POC."""

    def __init__(self, *, max_attempts: int, lockout_minutes: int, max_entries: int = 1024) -> None:
        self.max_attempts = max_attempts
        self.lockout = timedelta(minutes=lockout_minutes)
        self.max_entries = max_entries
        self._entries: OrderedDict[str, deque[datetime]] = OrderedDict()
        self._locked_until: dict[str, datetime] = {}
        self._lock = Lock()

    def is_limited(self, *keys: str) -> bool:
        now = datetime.now(UTC)
        with self._lock:
            return any(self._locked_until.get(key, now) > now for key in keys)

    def failure(self, *keys: str) -> bool:
        now = datetime.now(UTC)
        with self._lock:
            locked = False
            for key in keys:
                attempts = self._entries.setdefault(key, deque())
                self._entries.move_to_end(key)
                while attempts and attempts[0] <= now - self.lockout:
                    attempts.popleft()
                attempts.append(now)
                if len(attempts) >= self.max_attempts:
                    self._locked_until[key] = now + self.lockout
                    locked = True
            while len(self._entries) > self.max_entries:
                discarded, _ = self._entries.popitem(last=False)
                self._locked_until.pop(discarded, None)
            return locked

    def success(self, *keys: str) -> None:
        with self._lock:
            for key in keys:
                self._entries.pop(key, None)
                self._locked_until.pop(key, None)
