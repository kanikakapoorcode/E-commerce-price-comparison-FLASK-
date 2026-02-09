from __future__ import annotations

from flask import jsonify, request

from app.extensions import rate_limiter


def get_client_ip() -> str:
    # basic support for reverse proxy headers
    xff = request.headers.get("X-Forwarded-For")
    if xff:
        return xff.split(",")[0].strip()
    return request.remote_addr or "unknown"


def json_error(message: str, *, status_code: int, code: str = "error", details=None, extra_headers=None):
    payload = {"error": {"code": code, "message": message, "details": details}}
    resp = jsonify(payload)
    resp.status_code = status_code
    if extra_headers:
        for k, v in extra_headers.items():
            resp.headers[k] = v
    return resp


def enforce_rate_limit():
    if rate_limiter is None:
        return None
    ip = get_client_ip()
    rl = rate_limiter.check(ip)
    if not rl.allowed:
        return json_error(
            "Rate limit exceeded",
            status_code=429,
            code="rate_limited",
            details={"retry_after_s": rl.retry_after_s},
            extra_headers={"Retry-After": str(rl.retry_after_s)},
        )
    return None


