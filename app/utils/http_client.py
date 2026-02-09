from __future__ import annotations

import json
import logging
import random
import threading
import time
from dataclasses import dataclass
from typing import Optional
from urllib.parse import urlparse

import requests

from app.utils.ttl_cache import TTLCache

log = logging.getLogger(__name__)


@dataclass
class FetchResult:
    ok: bool
    status_code: int | None
    text: str | None
    error: str | None
    duration_ms: int
    cached: bool


class PoliteHttpClient:
    def __init__(
        self,
        *,
        user_agent: str,
        timeout_s: float,
        max_retries: int,
        backoff_base_s: float,
        fetch_cache_ttl_s: int,
        per_site_min_interval_s: float,
        allowed_domains: set[str],
    ):
        self.user_agent = user_agent
        self.timeout_s = timeout_s
        self.max_retries = max_retries
        self.backoff_base_s = backoff_base_s
        self.allowed_domains = allowed_domains

        self._fetch_cache = TTLCache[str, str](ttl_s=fetch_cache_ttl_s, max_items=4096)
        self._site_lock = threading.Lock()
        self._last_site_request_at: dict[str, float] = {}
        self._per_site_min_interval_s = per_site_min_interval_s

        self._session = requests.Session()

    def _enforce_allowlist(self, url: str) -> None:
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower()
        if host not in self.allowed_domains:
            raise ValueError(f"Outbound request blocked (domain not allowlisted): {host}")

    def _pace(self, url: str) -> None:
        host = (urlparse(url).hostname or "").lower()
        with self._site_lock:
            last = self._last_site_request_at.get(host)
            now = time.time()
            if last is not None:
                wait_s = self._per_site_min_interval_s - (now - last)
                if wait_s > 0:
                    time.sleep(wait_s)
            self._last_site_request_at[host] = time.time()

    def get_text(self, url: str, *, use_cache: bool = True) -> FetchResult:
        self._enforce_allowlist(url)
        start = time.time()

        if use_cache:
            cached = self._fetch_cache.get(url)
            if cached is not None:
                return FetchResult(
                    ok=True,
                    status_code=200,
                    text=cached,
                    error=None,
                    duration_ms=int((time.time() - start) * 1000),
                    cached=True,
                )

        headers = {"User-Agent": self.user_agent, "Accept": "text/html,application/xhtml+xml"}

        last_err: Optional[str] = None
        last_status: Optional[int] = None

        for attempt in range(self.max_retries + 1):
            try:
                self._pace(url)
                r = self._session.get(url, headers=headers, timeout=self.timeout_s)
                last_status = r.status_code
                if 200 <= r.status_code < 300:
                    text = r.text
                    if use_cache:
                        self._fetch_cache.set(url, text)
                    dur = int((time.time() - start) * 1000)
                    log.info(
                        json.dumps(
                            {
                                "event": "fetch_ok",
                                "url": url,
                                "status": r.status_code,
                                "duration_ms": dur,
                                "cached": False,
                            }
                        )
                    )
                    return FetchResult(
                        ok=True,
                        status_code=r.status_code,
                        text=text,
                        error=None,
                        duration_ms=dur,
                        cached=False,
                    )

                last_err = f"HTTP {r.status_code}"
            except Exception as e:
                last_err = str(e)

            # backoff before retry
            if attempt < self.max_retries:
                sleep_s = self.backoff_base_s * (2**attempt) + random.random() * 0.1
                time.sleep(sleep_s)

        dur = int((time.time() - start) * 1000)
        log.warning(
            json.dumps(
                {
                    "event": "fetch_failed",
                    "url": url,
                    "status": last_status,
                    "duration_ms": dur,
                    "error": last_err,
                }
            )
        )
        return FetchResult(
            ok=False,
            status_code=last_status,
            text=None,
            error=last_err or "fetch_failed",
            duration_ms=dur,
            cached=False,
        )


