import time
from collections import defaultdict, deque

from fastapi import HTTPException

_hits: dict[str, deque] = defaultdict(deque)


def check_rate_limit(key: str, limit: int, window: int = 60) -> None:
    """Allow at most `limit` calls per `window` seconds for a key, else raise 429.

    Counters live in process memory: they reset on restart and are not shared
    between instances, which is enough for a single Render instance.
    """
    now = time.monotonic()
    hits = _hits[key]
    while hits and now - hits[0] > window:
        hits.popleft()
    if len(hits) >= limit:
        raise HTTPException(status_code=429, detail="Too many requests")
    hits.append(now)
