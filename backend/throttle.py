"""Request limits kept in memory. Titan runs one worker, so one copy is enough."""

import hmac
import os
from collections import defaultdict, deque
from threading import Lock
from time import monotonic

from fastapi import HTTPException

attempts = defaultdict(deque)
lock = Lock()
WINDOW = 300


def client_address(request):
    """Return the visitor address and whether it can be trusted.

    Behind the Cloudflare proxy every request reaches this service from the same
    few addresses. The proxy names the visitor and proves itself with a secret.
    """
    secret = os.getenv("PROXY_SECRET", "")
    if secret and hmac.compare_digest(
        request.headers.get("x-proxy-secret", "").encode(), secret.encode()
    ):
        return request.headers.get("x-client-ip", "")[:64] or "unknown", True
    return (request.client.host if request.client else "local"), False


def _recent(bucket, window, moment):
    while bucket and bucket[0] <= moment - window:
        bucket.popleft()


def limit(key, most, window=WINDOW):
    moment = monotonic()
    with lock:
        if len(attempts) > 5000:
            for old in list(attempts):
                _recent(attempts[old], max(window, WINDOW), moment)
                if not attempts[old]:
                    del attempts[old]
        bucket = attempts[key]
        _recent(bucket, window, moment)
        if len(bucket) >= most:
            raise HTTPException(429, "Too many attempts. Try again in five minutes")
        bucket.append(moment)


def forget(key):
    with lock:
        attempts.pop(key, None)


def limit_visitor(request, action, most):
    """An address we cannot trust may be shared by everyone, so it gets more room."""
    address, trusted = client_address(request)
    limit(f"{action}:{address}", most if trusted else most * 15)
