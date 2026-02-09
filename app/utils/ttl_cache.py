from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Any, Callable, Generic, Optional, TypeVar

K = TypeVar("K")
V = TypeVar("V")


@dataclass
class _Entry(Generic[V]):
    value: V
    expires_at: float


class TTLCache(Generic[K, V]):
    """
    Tiny in-memory TTL cache. Thread-safe and good enough for an MVP.
    """

    def __init__(self, ttl_s: int, max_items: int = 2048, time_fn: Callable[[], float] = time.time):
        self.ttl_s = ttl_s
        self.max_items = max_items
        self._time = time_fn
        self._lock = threading.Lock()
        self._data: dict[K, _Entry[V]] = {}

    def get(self, key: K) -> Optional[V]:
        now = self._time()
        with self._lock:
            ent = self._data.get(key)
            if ent is None:
                return None
            if ent.expires_at <= now:
                self._data.pop(key, None)
                return None
            return ent.value

    def set(self, key: K, value: V, ttl_s: Optional[int] = None) -> None:
        ttl = self.ttl_s if ttl_s is None else ttl_s
        now = self._time()
        with self._lock:
            if len(self._data) >= self.max_items:
                # cheap eviction: drop expired first, else pop an arbitrary item
                self._purge_expired_locked(now)
                if len(self._data) >= self.max_items and self._data:
                    self._data.pop(next(iter(self._data)))
            self._data[key] = _Entry(value=value, expires_at=now + ttl)

    def delete(self, key: K) -> None:
        with self._lock:
            self._data.pop(key, None)

    def _purge_expired_locked(self, now: float) -> None:
        expired = [k for k, v in self._data.items() if v.expires_at <= now]
        for k in expired:
            self._data.pop(k, None)

    def purge_expired(self) -> int:
        now = self._time()
        with self._lock:
            before = len(self._data)
            self._purge_expired_locked(now)
            return before - len(self._data)


